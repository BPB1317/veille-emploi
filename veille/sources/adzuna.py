"""Source : API Adzuna (pays configurable, fr par défaut). Quota strict par exécution."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

from ..models import Offre
from ..normalisation import (corriger_contrat, detecter_teletravail, normaliser_contrat_adzuna,
                             teletravail_refuse)
from ..texte import nettoyer_html, resume

NOM = "Adzuna"
URL_RECHERCHE = "https://api.adzuna.com/v1/api/jobs/{pays}/search/{page}"
CHAMPS_RECHERCHE = ("title_only", "what", "what_or", "what_phrase", "what_exclude")


class BudgetEpuise(Exception):
    pass


def nettoyer_url(url: str) -> str:
    """Retire les paramètres de suivi (utm_*) : Adzuna y met l'App ID (utm_source)."""
    morceaux = urlsplit(url or "")
    params = [(k, v) for k, v in parse_qsl(morceaux.query, keep_blank_values=True) if not k.startswith("utm_")]
    return urlunsplit(morceaux._replace(query=urlencode(params)))


def _vers_offre(o: dict) -> Offre:
    titre = nettoyer_html(o.get("title", ""))
    description = nettoyer_html(o.get("description", ""))
    predit = str(o.get("salary_is_predicted", "0")) == "1"   # salaire estimé par Adzuna : ignoré
    contrat, duree = corriger_contrat(
        normaliser_contrat_adzuna(o.get("contract_type"), o.get("contract_time")), titre, description)
    return Offre(
        id=f"adzuna-{o['id']}",
        titre=titre,
        entreprise=nettoyer_html((o.get("company") or {}).get("display_name", "")),
        lieu=(o.get("location") or {}).get("display_name", ""),
        teletravail=detecter_teletravail(titre, description),
        contrat=contrat, duree_mois=duree,
        salaire_min=None if predit else o.get("salary_min"),
        salaire_max=None if predit else o.get("salary_max"),
        date=(o.get("created") or "")[:10],
        source=NOM, url=nettoyer_url(o.get("redirect_url", "")),
        description=description, description_courte=resume(description),
        lat=o.get("latitude"), lon=o.get("longitude"),
    )


class _Compteur:
    """Compte les appels et refuse d'en faire plus que le budget."""
    def __init__(self, budget: int):
        self.budget, self.appels = budget, 0

    def prendre(self):
        if self.appels >= self.budget:
            raise BudgetEpuise()
        self.appels += 1


def _une_recherche(ctx, cfg, params: dict, pages: int, compteur: _Compteur, jours: int) -> tuple[list, object]:
    """Pagine une recherche. Renvoie (offres brutes, total annoncé par Adzuna)."""
    resultats, total = [], "?"
    par_page = int(cfg.get("resultats_par_page", 50))
    for page in range(1, pages + 1):
        compteur.prendre()
        r = requests.get(
            URL_RECHERCHE.format(pays=cfg.get("pays", "fr"), page=page),
            params={**params, "max_days_old": jours, "results_per_page": par_page,
                    "sort_by": "date", "app_id": ctx.cles["ADZUNA_APP_ID"],
                    "app_key": ctx.cles["ADZUNA_APP_KEY"]},
            headers={"Accept": "application/json"}, timeout=30,
        )
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code} {r.text[:150]}")
        donnees = r.json()
        lot = donnees.get("results", [])
        resultats += lot
        if page == 1:
            total = donnees.get("count", "?")
        if len(lot) < par_page:
            break
    return resultats, total


def collecter(ctx) -> list[Offre]:
    cfg = ctx.config["sources"]["adzuna"]
    if not (ctx.cles["ADZUNA_APP_ID"] and ctx.cles["ADZUNA_APP_KEY"]):
        raise RuntimeError("clés ADZUNA_APP_ID / ADZUNA_APP_KEY absentes")
    compteur = _Compteur(int(cfg.get("max_appels", 25)))
    deja_faites = set()          # pour ne jamais payer deux fois la même requête
    offres: dict[str, Offre] = {}

    try:
        for recherche in cfg["recherches"]:
            base = {k: recherche[k] for k in CHAMPS_RECHERCHE if recherche.get(k)}
            for zone in recherche.get("zones", ["france"]):
                params = dict(base)
                if zone != "france":
                    lieu = ctx.config["lieux"][zone]
                    params.update(where=lieu["adzuna_where"], distance=lieu.get("rayon_recherche_km", lieu["rayon_km"]))
                etiquette = " ".join(f"{k}={v}" for k, v in base.items()) + f" @ {zone}"
                cle = tuple(sorted(params.items()))
                if cle in deja_faites:
                    ctx.noter(f"{NOM} · {etiquette} : doublon de requête, sautée")
                    continue
                deja_faites.add(cle)
                try:
                    bruts, total = _une_recherche(ctx, cfg, params, int(recherche.get("pages", 1)), compteur,
                                                  int(recherche.get("jours", ctx.jours)))
                except BudgetEpuise:
                    raise
                except requests.RequestException as e:
                    ctx.erreur(NOM, f"{etiquette} : {type(e).__name__}")   # pas d'URL : elle contient la clé
                    continue
                except Exception as e:
                    ctx.erreur(NOM, f"{etiquette} : {e}")
                    continue
                for o in bruts:
                    offre = offres.setdefault(f"adzuna-{o['id']}", _vers_offre(o))
                    offre.zones_requete.add(zone)
                    if recherche.get("jours"):
                        offre.sans_limite_date = True     # recherche plus longue que l'affichage habituel
                    if recherche.get("teletravail_suppose") and not offre.teletravail \
                            and not teletravail_refuse(offre.titre, offre.description):
                        offre.teletravail = recherche["teletravail_suppose"]
                ctx.noter(f"{NOM} · {etiquette} : {len(bruts)} offres (total annoncé {total})")
    except BudgetEpuise:
        ctx.erreur(NOM, f"budget de {compteur.budget} appels atteint, recherches suivantes sautées")
    ctx.noter(f"{NOM} : {compteur.appels} appel(s) utilisé(s) sur {compteur.budget}")
    return list(offres.values())
