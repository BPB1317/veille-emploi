"""Fusion des doublons : même offre trouvée par plusieurs sources (ou plusieurs fois).

Deux offres sont la même si :
  - même entreprise (nom normalisé, sans SAS/SARL/Groupe…),
  - intitulés proches (identiques une fois nettoyés, ou similarité ≥ seuil),
  - même lieu (moins de N km, ou une ville en commun, ou un lieu inconnu).
"""
from difflib import SequenceMatcher

from .filtres import distance_km
from .texte import normaliser

_BRUIT_TITRE = {"h", "f", "hf", "fh", "m", "w", "x", "cdi", "cdd", "homme", "femme", "e"}
_BRUIT_ENTREPRISE = {"sa", "sas", "sasu", "sarl", "eurl", "groupe", "group", "france", "ltd",
                     "limited", "inc", "gmbh", "plc", "the", "et", "and"}
_BRUIT_LIEU = {"arrondissement", "er", "eme", "e", "cedex", "france", "auvergne", "rhone", "alpes",
               "ile", "de", "bourgogne", "franche", "comte"}


def cle_titre(titre: str) -> str:
    return " ".join(m for m in normaliser(titre).split() if m not in _BRUIT_TITRE)


def cle_entreprise(nom: str) -> str:
    return " ".join(m for m in normaliser(nom).split() if m not in _BRUIT_ENTREPRISE)


def _mots_lieu(lieu: str) -> set:
    return {m for m in normaliser(lieu).split() if m not in _BRUIT_LIEU and not m.isdigit() and len(m) > 1}


def meme_lieu(a, b, distance_max: float) -> bool:
    if None not in (a.lat, a.lon, b.lat, b.lon):
        try:
            return distance_km(float(a.lat), float(a.lon), float(b.lat), float(b.lon)) <= distance_max
        except (TypeError, ValueError):
            pass
    ma, mb = _mots_lieu(a.lieu), _mots_lieu(b.lieu)
    return not ma or not mb or bool(ma & mb)


def sont_doublons(a, b, config) -> bool:
    reglages = config.get("doublons", {})
    ea, eb = cle_entreprise(a.entreprise), cle_entreprise(b.entreprise)
    if not ea or not eb:
        return False                      # entreprise inconnue : trop risqué de fusionner
    if ea != eb and SequenceMatcher(None, ea, eb).ratio() < 0.9:
        return False
    ta, tb = cle_titre(a.titre), cle_titre(b.titre)
    if ta != tb and SequenceMatcher(None, ta, tb).ratio() < reglages.get("similarite_titre", 0.85):
        return False
    return meme_lieu(a, b, reglages.get("distance_max_km", 15))


def fusionner(base, autre) -> None:
    """Ajoute à 'base' les informations de 'autre' (sources, id, champs manquants)."""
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
                fusionner(g, o)
                break
        else:
            gardees.append(o)
    return gardees
