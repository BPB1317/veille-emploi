"""Filtrage : exclusions, attribution des cibles A/B/C, zones géographiques, fraîcheur."""
import math
from datetime import date, timedelta

from .texte import contient, contient_une, normaliser


def distance_km(lat1, lon1, lat2, lon2) -> float:
    """Distance à vol d'oiseau (formule de haversine)."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def est_exclue(offre, config) -> bool:
    texte = normaliser(f"{offre.titre} {offre.contrat}")
    court = config.get("contrat_trop_court") or {}
    if (offre.duree_mois is not None and offre.duree_mois < court.get("mois", 0)
            and offre.contrat.startswith(tuple(court.get("contrats", [])))):
        return True
    return (contient_une(texte, config.get("exclusions", []))
            or contient_une(normaliser(offre.titre), config.get("exclusions_titre", []))
            or contient_une(normaliser(offre.lieu), config.get("exclusions_lieux", []))
            or contient_une(normaliser(offre.description), config.get("exclusions_texte", [])))


def entreprise_dans(entreprise: str, liste) -> bool:
    e = normaliser(entreprise)
    return bool(e) and any(contient(e, nom) for nom in liste or [])


def dans_zone(offre, zone: str, config) -> bool:
    if zone == "france":
        return offre.pays == "FR"
    if zone == "remote_france":
        return offre.pays == "FR" and offre.teletravail == "total"
    if zone == "remote_monde":
        return offre.teletravail == "total" and offre.pays != "FR"   # pages carrières (étape 4)
    if zone.endswith("_hybride"):                                    # ex. paris_hybride
        return offre.teletravail == "hybride" and dans_zone(offre, zone[:-len("_hybride")], config)
    lieu = config["lieux"].get(zone)
    if not lieu:
        return False
    if offre.lat is not None and offre.lon is not None:
        try:
            return distance_km(float(offre.lat), float(offre.lon), lieu["lat"], lieu["lon"]) <= lieu["rayon_km"]
        except (TypeError, ValueError):
            pass
    # Pas de coordonnées : recherche géographique qui l'a trouvée, sinon nom de ville dans le lieu
    # (pas fiable si la recherche couvre plus large que la zone)
    if zone in offre.zones_requete and "rayon_recherche_km" not in lieu:
        return True
    if any(f"{normaliser(offre.lieu)} ".startswith(f"{normaliser(d)} ") for d in lieu.get("departements", [])):
        return offre.pays == "FR"
    return offre.pays == "FR" and contient_une(normaliser(offre.lieu), lieu.get("villes", [lieu["nom"]]))


def cibles_de(offre, config) -> list[str]:
    titre = normaliser(offre.titre)
    texte = normaliser(f"{offre.titre} {offre.entreprise} {offre.description}")
    trouvees = []
    for code, cible in config["cibles"].items():
        if not contient_une(titre, cible["intitules"] + cible.get("intitules_larges", [])):
            continue
        if contient_une(titre, cible.get("sauf", [])):
            continue
        if cible.get("contexte") and not (
            contient_une(texte, cible["contexte"]) or entreprise_dans(offre.entreprise, cible.get("entreprises"))
        ):
            continue
        if not any(dans_zone(offre, z, config) for z in cible["zones"]):
            continue
        trouvees.append(code)
    return trouvees


def etiquette_zone(offre, config) -> str:
    """Étiquette de lieu affichée et filtrable sur la page."""
    for code in ("lyon", "macon", "creusot"):
        if code in config["lieux"] and dans_zone(offre, code, config):
            return config["lieux"][code]["nom"]
    if offre.teletravail == "total":
        return "Télétravail"
    if "paris" in config["lieux"] and dans_zone(offre, "paris", config):
        return "Paris (hybride)" if offre.teletravail == "hybride" else "Paris"
    return "France (autre)" if offre.pays == "FR" else "Étranger"


def appliquer(offres, config, aujourd_hui: date | None = None) -> list:
    aujourd_hui = aujourd_hui or date.today()
    limite = (aujourd_hui - timedelta(days=config["fraicheur"]["affichage"])).isoformat()
    gardees = []
    for o in offres:
        if est_exclue(o, config):
            continue
        if o.date and o.date < limite and not o.sans_limite_date:
            continue
        o.cibles = cibles_de(o, config)
        if not o.cibles:
            continue
        o.zone = etiquette_zone(o, config)
        gardees.append(o)
    return gardees
