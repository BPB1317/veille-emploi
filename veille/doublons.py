"""Fusion des doublons : même offre trouvée par plusieurs sources (ou plusieurs fois).

Deux offres sont la même si :
  - intitulés proches (identiques une fois nettoyés, ou similarité ≥ seuil),
  - même lieu (moins de N km, ou une ville en commun, ou un lieu vague : inconnu, département…),
  - et même entreprise (nom normalisé, sans SAS/SARL/Groupe…) OU descriptions quasi identiques
    (cas des sites d'emploi qui republient une offre sous leur propre nom).
"""
from difflib import SequenceMatcher

from .filtres import distance_km
from .texte import normaliser

_BRUIT_TITRE = {"h", "f", "hf", "fh", "m", "w", "x", "cdi", "cdd", "homme", "femme", "e"}
_BRUIT_ENTREPRISE = {"sa", "sas", "sasu", "sarl", "eurl", "groupe", "group", "france", "ltd",
                     "limited", "inc", "gmbh", "plc", "the", "et", "and"}
_BRUIT_LIEU = {"arrondissement", "er", "eme", "e", "cedex", "france", "auvergne", "rhone", "alpes",
               "ile", "de", "bourgogne", "franche", "comte", "saint", "sainte", "sur", "sous",
               "le", "la", "les", "en", "du", "des", "aux", "mont", "ville", "region", "metropole"}


def cle_titre(titre: str) -> str:
    return " ".join(m for m in normaliser(titre).split() if m not in _BRUIT_TITRE)


def cle_entreprise(nom: str) -> str:
    return " ".join(m for m in normaliser(nom).split() if m not in _BRUIT_ENTREPRISE)


def _mots_lieu(lieu: str) -> set:
    return {m for m in normaliser(lieu).split() if m not in _BRUIT_LIEU and not any(c.isdigit() for c in m) and len(m) > 1}


def meme_lieu(a, b, distance_max: float) -> bool:
    ma, mb = _mots_lieu(a.lieu), _mots_lieu(b.lieu)
    if not ma or not mb or ma & mb:
        return True                       # lieu vague ("Rhône, Auvergne-Rhône-Alpes") ou ville en commun
    if None not in (a.lat, a.lon, b.lat, b.lon):
        try:
            return distance_km(float(a.lat), float(a.lon), float(b.lat), float(b.lon)) <= distance_max
        except (TypeError, ValueError):
            pass
    return False


_DEBUTS_DESCRIPTION = ("description du poste", "description de l offre", "entreprise", "poste")


def descriptions_proches(a, b, seuil: float = 0.8) -> bool:
    def cle(o):
        t = normaliser(o.description or o.description_courte)
        for debut in _DEBUTS_DESCRIPTION:
            if t.startswith(debut):
                t = t[len(debut):].strip()
        return t[:300]
    da, db = cle(a), cle(b)
    if len(da) < 80 or len(db) < 80:
        return False
    return SequenceMatcher(None, da, db).ratio() >= seuil


def sont_doublons(a, b, config) -> bool:
    reglages = config.get("doublons", {})
    ta, tb = cle_titre(a.titre), cle_titre(b.titre)
    if ta != tb and SequenceMatcher(None, ta, tb).ratio() < reglages.get("similarite_titre", 0.85):
        return False
    if not meme_lieu(a, b, reglages.get("distance_max_km", 15)):
        return False
    ea, eb = cle_entreprise(a.entreprise), cle_entreprise(b.entreprise)
    if ea and eb and (ea == eb or SequenceMatcher(None, ea, eb).ratio() >= 0.9):
        return True
    # Entreprises différentes ou inconnues : seulement si le texte de l'offre est le même
    return descriptions_proches(a, b)


def fusionner(base, autre, sites_emploi=()) -> None:
    """Ajoute à 'base' les informations de 'autre' (sources, id, champs manquants)."""
    noms_sites = {cle_entreprise(s) for s in sites_emploi}
    if cle_entreprise(base.entreprise) in noms_sites and cle_entreprise(autre.entreprise) not in noms_sites:
        base.entreprise = autre.entreprise        # le vrai recruteur plutôt que le site d'emploi
    for s in autre.sources:
        if s not in base.sources:
            base.sources.append(s)
    for i in autre.ids:
        if i not in base.ids:
            base.ids.append(i)
    base.cibles = sorted(set(base.cibles) | set(autre.cibles))
    base.zones_requete |= autre.zones_requete
    for champ in ("entreprise", "lieu", "contrat", "url", "description_courte", "description"):
        if not getattr(base, champ) and getattr(autre, champ):
            setattr(base, champ, getattr(autre, champ))
    if base.salaire_min is None and base.salaire_max is None:
        base.salaire_min, base.salaire_max = autre.salaire_min, autre.salaire_max
    if base.lat is None and autre.lat is not None:
        base.lat, base.lon = autre.lat, autre.lon
    rang = {"": 0, "hybride": 1, "total": 2}
    if rang.get(autre.teletravail, 0) > rang.get(base.teletravail, 0):
        base.teletravail = autre.teletravail
    if autre.date and (not base.date or autre.date < base.date):
        base.date = autre.date                    # date de première publication
    base.sans_limite_date = base.sans_limite_date or autre.sans_limite_date
    if base.duree_mois is None:
        base.duree_mois = autre.duree_mois


def dedoublonner(offres, config) -> list:
    """Les offres arrivent dans l'ordre des sources (la première sert de base)."""
    gardees = []
    for o in offres:
        for g in gardees:
            if sont_doublons(g, o, config):
                fusionner(g, o, config.get("doublons", {}).get("sites_emploi", []))
                break
        else:
            gardees.append(o)
    return gardees
