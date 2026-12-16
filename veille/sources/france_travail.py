"""Source : API France Travail « Offres d'emploi v2 » (OAuth2 client credentials)."""
import re
import time

import requests

from ..models import Offre
from ..normalisation import (detecter_teletravail, duree_en_mois, normaliser_contrat_ft,
                             parser_salaire_ft)
from ..texte import resume

NOM = "France Travail"
URL_TOKEN = "https://entreprise.francetravail.fr/connexion/oauth2/access_token"
URL_RECHERCHE = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"
URL_OFFRE = "https://candidat.francetravail.fr/offres/recherche/detail/{id}"
VALEURS_PUBLIEE_DEPUIS = [1, 3, 7, 14, 31]   # seules valeurs acceptées par l'API
TAILLE_PAGE = 150                             # maximum par appel


def obtenir_token(cles: dict) -> str:
    r = requests.post(
        URL_TOKEN,
        params={"realm": "/partenaire"},
        data={"grant_type": "client_credentials", "client_id": cles["FT_CLIENT_ID"],
              "client_secret": cles["FT_CLIENT_SECRET"], "scope": cles["FT_SCOPE"]},
        timeout=30,
    )
    if r.status_code != 200:
        # le corps d'erreur OAuth (ex. invalid_scope) ne contient pas les clés
        raise RuntimeError(f"token refusé (HTTP {r.status_code}) : {r.text[:200]}")
    return r.json()["access_token"]


def _publiee_depuis(jours: int) -> int:
    return next((v for v in VALEURS_PUBLIEE_DEPUIS if v >= jours), 31)


def _vers_offre(o: dict) -> Offre | None:
    if o.get("alternance"):          # exclusion : offres en alternance
        return None
    lieu = o.get("lieuTravail") or {}
    salaire_min, salaire_max = parser_salaire_ft((o.get("salaire") or {}).get("libelle", ""))
    description = o.get("description", "")
    id_ft = o["id"]
    url = (o.get("origineOffre") or {}).get("urlOrigine") or URL_OFFRE.format(id=id_ft)
    libelle_contrat = o.get("typeContratLibelle", "")
    return Offre(
        id=f"ft-{id_ft}",
        titre=o.get("intitule", "").strip(),
        entreprise=((o.get("entreprise") or {}).get("nom") or "").strip(),
        lieu=re.sub(r"^\d+\s*-\s*", "", lieu.get("libelle", "")).strip().title(),
        teletravail=detecter_teletravail(o.get("intitule", ""), description),
        contrat=normaliser_contrat_ft(o.get("typeContrat", ""), libelle_contrat),
        duree_mois=duree_en_mois(libelle_contrat) if o.get("typeContrat") == "CDD" else None,
        salaire_min=salaire_min, salaire_max=salaire_max,
        date=(o.get("dateCreation") or "")[:10],
        source=NOM, url=url,
        description=description, description_courte=resume(description),
        lat=lieu.get("latitude"), lon=lieu.get("longitude"),
    )


def _rechercher(session, ctx, mots_cles: str, zone: str, cfg: dict) -> list[dict]:
    """Une recherche, paginée par tranches de 150. Renvoie les offres brutes."""
    params = {"motsCles": mots_cles, "publieeDepuis": _publiee_depuis(ctx.jours)}
    if zone != "france":
        lieu = ctx.config["lieux"][zone]
        params.update(commune=lieu["insee"], distance=lieu.get("rayon_recherche_km", lieu["rayon_km"]))
    resultats, debut = [], 0
    while debut < cfg.get("max_offres_par_recherche", 450):
        params["range"] = f"{debut}-{debut + TAILLE_PAGE - 1}"
        r = session.get(URL_RECHERCHE, params=params, timeout=30)
        if r.status_code == 429:                       # trop d'appels : on patiente
            time.sleep(float(r.headers.get("Retry-After", 2)))
            r = session.get(URL_RECHERCHE, params=params, timeout=30)
        if r.status_code == 204:                       # aucun résultat
            break
        if r.status_code not in (200, 206):
            raise RuntimeError(f"HTTP {r.status_code} : {r.text[:200]}")
        lot = r.json().get("resultats", [])
        resultats += lot
        # 206 = résultat partiel, il en reste ; 200 = tout est là
        if r.status_code == 200 or len(lot) < TAILLE_PAGE:
            break
        debut += TAILLE_PAGE
        time.sleep(cfg.get("pause_secondes", 0.2))
    return resultats


def collecter(ctx) -> list[Offre]:
    cfg = ctx.config["sources"]["france_travail"]
    if not (ctx.cles["FT_CLIENT_ID"] and ctx.cles["FT_CLIENT_SECRET"]):
        raise RuntimeError("clés FT_CLIENT_ID / FT_CLIENT_SECRET absentes")
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {obtenir_token(ctx.cles)}",
                            "Accept": "application/json"})
    offres: dict[str, Offre] = {}
    for recherche in cfg["recherches"]:
        for zone in recherche["zones"]:
            etiquette = f"{recherche['mots_cles']} @ {zone}"
            try:
                bruts = _rechercher(session, ctx, recherche["mots_cles"], zone, cfg)
            except Exception as e:                     # une recherche en échec n'arrête pas les autres
                ctx.erreur(NOM, f"{etiquette} : {e}")
                continue
            ctx.noter(f"{NOM} · {etiquette} : {len(bruts)} offres")
            for o in bruts:
                offre = _vers_offre(o)
                if offre is None:
                    continue
                offre = offres.setdefault(offre.id, offre)
                offre.zones_requete.add(zone)
            time.sleep(cfg.get("pause_secondes", 0.2))
    return list(offres.values())
