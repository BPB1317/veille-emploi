"""Source : mes propres e-mails d'alerte emploi LinkedIn, lus dans Gmail (IMAP, lecture seule).

Aucun accès au site LinkedIn : on lit seulement les e-mails reçus sous un libellé Gmail.
La boîte est ouverte en lecture seule (rien n'est supprimé ni marqué comme lu).

Les liens des e-mails contiennent des jetons personnels (otpToken, midToken…) qui
permettraient de se connecter au compte : on ne garde que l'identifiant de l'offre
et on reconstruit un lien propre https://www.linkedin.com/jobs/view/<id>/.
"""
import re

from .. import gmail
from ..models import Offre
from ..texte import contient_une, normaliser
from .carrieres import classer_remote

NOM = "LinkedIn (alerte)"

_LIEN_OFFRE = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)")
_SEPARATEUR = re.compile(r"^-{5,}\s*$")
_MODALITE = re.compile(r"^(.*?)\s*\(([^()]*)\)\s*$")
_BRUIT = (            # débuts de lignes qui ne sont ni l'intitulé, ni l'entreprise, ni le lieu
    "cette entreprise recrute activement", "postulez avec", "candidature simplifiee",
    "easy apply", "actively recruiting", "apply with", "votre alerte emploi",
    "your job alert", "soyez parmi les premiers", "be an early applicant",
)
_BRUIT_EXACT = {"promu", "promoted", "nouveau", "new"}
_REMOTE_TOTAL = ["teletravail", "remote", "a distance"]
_REMOTE_HYBRIDE = ["hybride", "hybrid"]
_FRANCE = ["france", "auvergne rhone alpes", "bourgogne franche comte", "ile de france",
           "provence", "occitanie", "nouvelle aquitaine", "grand est", "hauts de france",
           "bretagne", "normandie", "pays de la loire", "centre val de loire", "paris"]


def lien_propre(identifiant: str) -> str:
    return f"https://www.linkedin.com/jobs/view/{identifiant}/"


def separer_modalite(lieu: str) -> tuple[str, str]:
    """'Lyon (Hybride)' → ('Lyon', 'hybride') ; 'France (Télétravail)' → ('France', 'total')."""
    m = _MODALITE.match(lieu.strip())
    if not m:
        return lieu.strip(), ""
    modalite = normaliser(m.group(2))
    if contient_une(modalite, _REMOTE_TOTAL):
        return m.group(1).strip(), "total"
    if contient_une(modalite, _REMOTE_HYBRIDE):
        return m.group(1).strip(), "hybride"
    if modalite in ("sur site", "on site", "presentiel"):
        return m.group(1).strip(), ""
    return lieu.strip(), ""            # parenthèse qui n'est pas une modalité


def _est_bruit(ligne: str) -> bool:
    n = normaliser(ligne)
    return not n or n in _BRUIT_EXACT or n.startswith(_BRUIT)


def extraire_offres(texte: str) -> list[dict]:
    """Découpe la partie texte d'un e-mail d'alerte en offres {id, titre, entreprise, lieu}."""
    offres, bloc = [], []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if _SEPARATEUR.match(ligne):
            bloc = []
            continue
        m = _LIEN_OFFRE.search(ligne)
        if m:
            utiles = [l for l in bloc if not _est_bruit(l)]
            if len(utiles) >= 2:
                offres.append({"id": m.group(1), "titre": utiles[0], "entreprise": utiles[1],
                               "lieu": utiles[2] if len(utiles) > 2 else ""})
            bloc = []
            continue
        if ligne and "http" not in ligne:
            bloc.append(ligne)
    return offres


def _vers_offre(brut: dict, jour: str, config) -> Offre | None:
    lieu, teletravail = separer_modalite(brut["lieu"])
    villes = [v for l in config["lieux"].values() for v in l.get("villes", [])]
    en_france = contient_une(normaliser(lieu), _FRANCE + villes)
    # Sans « télétravail », une alerte réglée sur la France renvoie des offres en France.
    pays = "FR" if en_france or teletravail != "total" else "ETRANGER"
    offre = Offre(
        id=f"linkedin-{brut['id']}", titre=brut["titre"], entreprise=brut["entreprise"],
        lieu=brut["lieu"], teletravail=teletravail, date=jour, source=NOM,
        url=lien_propre(brut["id"]), pays=pays,
    )
    if pays != "FR":
        verdict = classer_remote(lieu, offre.titre, "", config["sources"]["carrieres"].get("remote", {}))
        if verdict == "exclu":
            return None
        if verdict == "a_verifier":
            offre.remarques.append("remote, pays à vérifier")
    return offre


def collecter(ctx) -> list[Offre]:
    cfg = ctx.config["sources"]["linkedin_alertes"]
    messages = gmail.lire_messages(ctx.cles, cfg["libelle"], ctx.jours, cfg["expediteur"])
    offres: dict[str, Offre] = {}
    for msg, jour in messages:
        bruts = extraire_offres(gmail.partie(msg, "text/plain"))
        if not bruts:          # (pas le sujet : il contient le prénom et le journal est public)
            ctx.noter(f"{NOM} · un e-mail du {jour} sans offre lisible (format à vérifier)")
        for brut in bruts:
            offre = _vers_offre(brut, jour, ctx.config)
            if offre and offre.id not in offres:
                offres[offre.id] = offre
    ctx.noter(f"{NOM} : {len(messages)} e-mail(s) d'alerte depuis {ctx.jours} jour(s), {len(offres)} offre(s)")
    return list(offres.values())
