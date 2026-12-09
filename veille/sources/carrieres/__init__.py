"""Source : pages carrières des entreprises cibles, via les flux publics de leur plateforme.

Chaque plateforme a son module (greenhouse.py, lever.py…) avec une fonction
recuperer(identifiant, session) -> list[dict] au format commun :
  {id, titre, lieu, pays, teletravail ("total"/"hybride"/""), date, url, description, contrat}
Pour ajouter une plateforme : créer le module et l'ajouter à PLATEFORMES.
"""
import requests

from ...models import Offre
from ...normalisation import detecter_teletravail
from ...texte import contient_une, normaliser, resume
from . import ashby, greenhouse, jazzhr, lever, recruiterbox, smartrecruiters, teamtailor

NOM = "Pages carrières"
PLATEFORMES = {
    "greenhouse": greenhouse,
    "lever": lever,
    "teamtailor": teamtailor,
    "jazzhr": jazzhr,
    "recruiterbox": recruiterbox,
    "smartrecruiters": smartrecruiters,
    "ashby": ashby,
}
EN_FRANCE = ["france", "fr"]


def est_en_france(brut: dict, config) -> bool:
    pays = normaliser(brut.get("pays", ""))
    if pays:
        return pays in EN_FRANCE
    lieu = normaliser(brut.get("lieu", ""))
    villes = [v for l in config["lieux"].values() for v in l.get("villes", [])] + ["france", "paris"]
    return contient_une(lieu, villes)


def classer_remote(lieu: str, titre: str, description: str, reglages: dict) -> str:
    """Pour une offre remote à l'étranger : 'ok', 'exclu' (réservée à un pays) ou 'a_verifier'."""
    acceptees = reglages.get("zones_acceptees", [])
    texte_lieu = normaliser(f"{lieu} {titre}")
    if contient_une(texte_lieu, acceptees):
        return "ok"
    neutres = set(normaliser(" ".join(reglages.get("mots_neutres", []))).split())
    reste = [m for m in normaliser(lieu).split() if m not in neutres]
    if reste:                       # "Remote - Malta", "Remote - US or Canada"…
        return "exclu"
    if contient_une(normaliser(description), reglages.get("restrictions_description", [])):
        return "exclu"
    return "a_verifier"             # "Remote" sans précision


def _vers_offre(brut: dict, entreprise: dict, config) -> Offre | None:
    reglages = config["sources"]["carrieres"].get("remote", {})
    teletravail = brut.get("teletravail") or detecter_teletravail(brut["titre"], brut.get("lieu", ""),
                                                                   brut.get("description", ""))
    offre = Offre(
        id=f"{entreprise['plateforme']}-{entreprise['id']}-{brut['id']}",
        titre=brut["titre"].strip(),
        entreprise=entreprise["nom"],
        lieu=brut.get("lieu", ""),
        teletravail=teletravail,
        contrat=brut.get("contrat", ""),
        date=brut.get("date", ""),
        source=f"Carrières {entreprise['nom']}",
        url=brut.get("url", ""),
        description=brut.get("description", ""),
        description_courte=resume(brut.get("description", "")),
        pays="FR" if est_en_france(brut, config) else "ETRANGER",
        sans_limite_date=bool(config["fraicheur"].get("carrieres_sans_limite")),
    )
    if offre.pays != "FR":
        if offre.teletravail != "total":
            return None                       # à l'étranger : télétravail total obligatoire
        verdict = classer_remote(offre.lieu, offre.titre, offre.description, reglages)
        if verdict == "exclu":
            return None
        if verdict == "a_verifier":
            offre.remarques.append("remote, pays à vérifier")
    return offre


def collecter(ctx) -> list[Offre]:
    cfg = ctx.config["sources"]["carrieres"]
    session = requests.Session()
    session.headers.update({"User-Agent": "veille-emploi/1.0 (outil personnel de recherche d'emploi)"})
    offres = []
    for entreprise in cfg["entreprises"]:
        plateforme = entreprise.get("plateforme", "aucune")
        if plateforme == "aucune":
            continue                          # listées en bas de la page (pas de flux public)
        module = PLATEFORMES.get(plateforme)
        if module is None:
            ctx.erreur(NOM, f"{entreprise['nom']} : plateforme inconnue « {plateforme} »")
            continue
        try:
            bruts = module.recuperer(entreprise["id"], session)
        except Exception as e:                # une entreprise en échec n'arrête pas les autres
            ctx.erreur(NOM, f"{entreprise['nom']} ({plateforme}) : {type(e).__name__} {e}")
            continue
        gardees = [o for o in (_vers_offre(b, entreprise, ctx.config) for b in bruts) if o]
        ctx.noter(f"{NOM} · {entreprise['nom']} ({plateforme}) : {len(bruts)} offres, "
                  f"{len(gardees)} en France ou en remote acceptable")
        offres += gardees
    return offres


def sans_flux(config) -> list[dict]:
    """Entreprises de la liste sans flux public (affichées en bas de la page)."""
    return [{"nom": e["nom"], "raison": e.get("raison", "")}
            for e in config["sources"].get("carrieres", {}).get("entreprises", [])
            if e.get("plateforme", "aucune") == "aucune"]
