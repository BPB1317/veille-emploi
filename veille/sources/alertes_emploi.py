"""Source : mes e-mails d'alerte des sites d'emploi (HelloWork, APEC…), lus dans Gmail.

Aucun accès aux sites eux-mêmes : seulement les e-mails reçus sous le libellé configuré
(lecture seule). Un lecteur par expéditeur ; les e-mails des autres expéditeurs du libellé
(confirmations de candidature, newsletters…) sont ignorés.

Liens : ceux des e-mails passent par des redirections de suivi propres à mon compte. Ils ne
sont jamais repris : la page affiche un lien de recherche public (intitulé + entreprise).
"""
import hashlib
import re
from html import unescape
from html.parser import HTMLParser
from urllib.parse import urlencode

from .. import gmail
from ..models import Offre
from ..normalisation import detecter_teletravail
from ..texte import normaliser

NOM = "Alertes e-mail"
_LIEU = re.compile(r"^(.+?)\s+-\s+(\d{2,3}|2[AB])$")          # "Lyon 7e - 69"
_CONTRATS = {"cdi": "CDI", "cdd": "CDD", "interim": "Intérim", "freelance": "Indépendant",
             "independant": "Indépendant", "stage": "Stage", "alternance": "Alternance",
             "temps partiel": "Temps partiel"}
_SALAIRE_AN = re.compile(r"([\d\s ]+(?:,\d+)?)\s*(?:-\s*([\d\s ]+(?:,\d+)?))?\s*€\s*/\s*an")


class _Jetons(HTMLParser):
    """Découpe un e-mail HTML en jetons (texte, lien) : lien = href si le texte est dans un <a>."""
    BLOCS = {"tr", "td", "p", "div", "br", "li", "h1", "h2", "h3", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.jetons, self._courant, self._lien, self._ignorer = [], [], None, 0

    def _couper(self):
        texte = " ".join(" ".join(self._courant).split())
        if texte:
            self.jetons.append((texte, self._lien))
        self._courant = []

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script", "head"):
            self._ignorer += 1
        elif tag == "a":
            self._couper()
            self._lien = dict(attrs).get("href") or ""
        elif tag in self.BLOCS:
            self._couper()

    def handle_endtag(self, tag):
        if tag in ("style", "script", "head"):
            self._ignorer = max(0, self._ignorer - 1)
        elif tag == "a":
            self._couper()
            self._lien = None
        elif tag in self.BLOCS:
            self._couper()

    def handle_data(self, data):
        if not self._ignorer and data.strip():
            self._courant.append(unescape(data))


def jetons_html(html: str) -> list[tuple[str, str | None]]:
    p = _Jetons()
    p.feed(html)
    p._couper()
    return p.jetons


def _contrat(texte: str) -> str:
    return _CONTRATS.get(normaliser(texte.rstrip("• ").strip()), "")


def _salaire_annuel(texte: str):
    m = _SALAIRE_AN.search(texte)
    if not m:
        return None, None
    def nombre(s):
        return float(s.replace(" ", "").replace(" ", "").replace("\xa0", "").replace(",", ".")) if s else None
    return nombre(m.group(1)), nombre(m.group(2)) or nombre(m.group(1))


# --- HelloWork ----------------------------------------------------------------
_HW_BRUIT = {"super recruteur", "nouveau", "urgent", "top recruteur", "recrutement rapide"}


def lire_hellowork(html: str) -> list[dict]:
    """Bloc : intitulé (lien), entreprise (texte), lieu, contrat, salaire…, puis « Voir l'offre »."""
    jetons, offres, bloc = jetons_html(html), [], []
    for texte, lien in jetons:
        n = normaliser(texte)
        if n.startswith("voir l offre") or n.startswith("voir toutes les offres"):
            if n.startswith("voir l offre"):
                o = _hw_bloc(bloc)
                if o:
                    offres.append(o)
            bloc = []
            continue
        bloc.append((texte, lien))
    return offres


def _hw_bloc(bloc) -> dict | None:
    titre_i = next((i for i, (t, l) in enumerate(bloc) if l), None)       # premier lien avec texte
    # le titre est le DERNIER lien suivi d'un texte simple (l'entreprise)
    for i in range(len(bloc) - 1):
        t, l = bloc[i]
        if l and bloc[i + 1][1] is None and not _LIEU.match(t) and not _contrat(t):
            titre_i = i
    if titre_i is None:
        return None
    o = {"titre": bloc[titre_i][0], "entreprise": "", "lieu": "", "contrat": "", "salaire": (None, None)}
    for t, l in bloc[titre_i + 1:]:
        n = normaliser(t)
        if l is None and not o["entreprise"] and n not in _HW_BRUIT:
            o["entreprise"] = t
        elif _LIEU.match(t) and not o["lieu"]:
            o["lieu"] = t
        elif _contrat(t) and not o["contrat"]:
            o["contrat"] = _contrat(t)
        elif "€" in t:
            o["salaire"] = _salaire_annuel(t)
    return o if o["entreprise"] or o["lieu"] else None


# --- APEC ---------------------------------------------------------------------
def lire_apec(html: str) -> list[dict]:
    """Bloc : intitulé, entreprise, « CDI • », lieu (quatre liens consécutifs)."""
    jetons = [(t, l) for t, l in jetons_html(html)]
    offres = []
    for i, (t, l) in enumerate(jetons):
        if t.endswith("•") and _contrat(t) and i >= 2 and i + 1 < len(jetons):
            lieu = jetons[i + 1][0]
            if not _LIEU.match(lieu):
                continue
            offres.append({"titre": jetons[i - 2][0], "entreprise": jetons[i - 1][0], "lieu": lieu,
                           "contrat": _contrat(t), "salaire": (None, None)})
    return offres


_WTTJ_CONTRAT_LIEU = re.compile(r"^(.+?)\s+-\s+(.+)$")   # "CDI - Montgermont"


def lire_wttj(html: str) -> list[dict]:
    """Alertes « entreprises favorites » de Welcome to the Jungle.
    Bloc : entreprise (lien), intitulé (lien), « CDI - Ville » (texte)."""
    jetons = jetons_html(html)
    offres = []
    for i, (t, l) in enumerate(jetons):
        m = _WTTJ_CONTRAT_LIEU.match(t)
        if l is not None or not m or i < 2 or not _contrat(m.group(1)):
            continue
        (entreprise, l1), (titre, l2) = jetons[i - 2], jetons[i - 1]
        if l1 and l2:
            offres.append({"titre": titre, "entreprise": entreprise, "lieu": m.group(2),
                           "contrat": _contrat(m.group(1)), "salaire": (None, None)})
    return offres


# --- Liens publics (sans suivi) -----------------------------------------------
def lien_hellowork(o: dict) -> str:
    ville = _LIEU.match(o["lieu"]).group(1) if _LIEU.match(o["lieu"]) else ""
    ville = re.sub(r"\s+\d+\s*(er|e|ème)?$", "", ville)   # « Lyon 9e » : HelloWork ne trouve rien
    return "https://www.hellowork.com/fr-fr/emploi/recherche.html?" + urlencode(
        {"k": f'{o["titre"]} {o["entreprise"]}'.strip(), "l": ville})


def lien_apec(o: dict) -> str:
    return "https://www.apec.fr/candidat/recherche-emploi.html/emploi?" + urlencode(
        {"motsCles": f'{o["titre"]} {o["entreprise"]}'.strip()})


def lien_wttj(o: dict) -> str:
    return "https://www.welcometothejungle.com/fr/jobs?" + urlencode(
        {"query": f'{o["titre"]} {o["entreprise"]}'.strip()})


LECTEURS = {   # domaine de l'expéditeur → (nom de la source, lecteur, lien public)
    "hellowork.com": ("HelloWork (alerte)", lire_hellowork, lien_hellowork),
    "apec.fr": ("APEC (alerte)", lire_apec, lien_apec),
    "welcometothejungle.com": ("WTTJ (alerte)", lire_wttj, lien_wttj),
}


def _lecteur(expediteur: str):
    adresse = expediteur.lower()
    for domaine, lecteur in LECTEURS.items():
        if adresse.endswith("@" + domaine) or adresse.endswith("." + domaine):
            return lecteur
    return None


def vers_offre(o: dict, source: str, lien, jour: str) -> Offre:
    empreinte = hashlib.sha1(normaliser(f'{source} {o["titre"]} {o["entreprise"]} {o["lieu"]}').encode()).hexdigest()[:12]
    smin, smax = o.get("salaire", (None, None))
    return Offre(
        id=f"{source.split()[0].lower()}-{empreinte}", titre=o["titre"], entreprise=o["entreprise"],
        lieu=o["lieu"], contrat=o["contrat"], teletravail=detecter_teletravail(o["titre"], o["lieu"]),
        salaire_min=smin, salaire_max=smax, date=jour, source=source, url=lien(o), pays="FR",
    )


def collecter(ctx) -> list[Offre]:
    from email.utils import parseaddr
    cfg = ctx.config["sources"]["alertes_emploi"]
    messages = gmail.lire_messages(ctx.cles, cfg["libelle"], ctx.jours)
    offres: dict[str, Offre] = {}
    lus, ignores = {}, 0
    for msg, jour in messages:
        lecteur = _lecteur(parseaddr(msg.get("From", ""))[1])
        if not lecteur:
            ignores += 1                      # autre site, ou e-mail qui n'est pas une alerte
            continue
        source, lire, lien = lecteur
        bruts = lire(gmail.partie(msg, "text/html"))
        lus[source] = lus.get(source, 0) + 1
        if not bruts:
            ctx.noter(f"{source} · un e-mail du {jour} sans offre lisible (newsletter ou format à vérifier)")
        for b in bruts:
            offre = vers_offre(b, source, lien, jour)
            offres.setdefault(offre.id, offre)
    detail = ", ".join(f"{s} : {n}" for s, n in lus.items()) or "aucun e-mail d'alerte reconnu"
    ctx.noter(f"{NOM} : {detail} ; {ignores} autre(s) e-mail(s) ignoré(s) ; {len(offres)} offre(s)")
    return list(offres.values())
