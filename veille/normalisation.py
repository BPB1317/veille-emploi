"""Fonctions de normalisation partagées par les sources : télétravail, salaire, contrat."""
import re

from .texte import normaliser, contient_une

# --- Télétravail -------------------------------------------------------
_TT_NEGATIF = ["pas de teletravail", "teletravail non", "sans teletravail",
               "teletravail impossible", "teletravail non compatible",
               "non compatible avec le teletravail", "teletravail possible non",
               "teletravail aucun", "pas de possibilite de teletravail", "no remote", "non remote", "pas de remote"]
_TT_TOTAL = ["full remote", "fully remote", "100 remote", "100 teletravail", "teletravail 100",
             "teletravail total", "teletravail complet", "teletravail integral",
             "full teletravail", "entierement a distance", "totalement a distance",
             "entierement en teletravail", "remote first", "remote only", "poste en remote",
             "en remote total", "100 a distance"]
_TT_PARTIEL = ["teletravail", "hybride", "hybrid", "remote", "travail a distance"]


def teletravail_refuse(*textes: str) -> bool:
    """Vrai si l'annonce dit clairement qu'il n'y a pas de télétravail."""
    return contient_une(normaliser(" ".join(x or "" for x in textes)), _TT_NEGATIF)


def detecter_teletravail(*textes: str) -> str:
    """Renvoie 'total', 'hybride' ou '' à partir du titre / de la description."""
    t = normaliser(" ".join(x or "" for x in textes))
    if contient_une(t, _TT_NEGATIF):
        return ""
    if contient_une(t, _TT_TOTAL):
        return "total"
    if contient_une(t, _TT_PARTIEL):
        return "hybride"
    return ""


# --- Salaire (format France Travail) ----------------------------------
_NOMBRE_EUROS = re.compile(r"(\d+(?:[.,]\d+)?)\s*euros", re.IGNORECASE)
_MOIS = re.compile(r"sur\s+(\d+(?:[.,]\d+)?)\s*mois", re.IGNORECASE)


def _nombre(s: str) -> float:
    return float(s.replace(",", "."))


def parser_salaire_ft(libelle: str) -> tuple[float | None, float | None]:
    """'Annuel de 38000.00 Euros à 45000.00 Euros sur 12 mois' → (38000, 45000).
    Mensuel et horaire sont convertis en annuel brut."""
    if not libelle:
        return None, None
    montants = [_nombre(m) for m in _NOMBRE_EUROS.findall(libelle)]
    if not montants:
        return None, None
    l = libelle.lower()
    m = _MOIS.search(libelle)
    nb_mois = _nombre(m.group(1)) if m else 12
    if l.startswith("mensuel"):
        montants = [x * nb_mois for x in montants]
    elif l.startswith("horaire"):
        montants = [x * 151.67 * nb_mois for x in montants]
    montants = [round(x) for x in montants]
    return min(montants), max(montants)


# --- Contrat ------------------------------------------------------------
_CODES_FT = {"CDI": "CDI", "CDD": "CDD", "MIS": "Intérim", "SAI": "Saisonnier",
             "LIB": "Indépendant", "FRA": "Franchise", "DDI": "CDD", "DIN": "CDI"}
_DUREE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mois|jour|jours|an|ans|semaine|semaines)", re.IGNORECASE)


def duree_en_mois(libelle: str) -> float | None:
    """'CDD - 6 Mois' → 6.0 ; '15 Jour(s)' → 0.5."""
    m = _DUREE.search(libelle or "")
    if not m:
        return None
    n, unite = _nombre(m.group(1)), m.group(2).lower()
    if unite.startswith("jour"):
        return round(n / 30, 1)
    if unite.startswith("semaine"):
        return round(n / 4.33, 1)
    if unite.startswith("an"):
        return n * 12
    return n


def normaliser_contrat_ft(code: str, libelle: str) -> str:
    return _CODES_FT.get((code or "").upper(), (libelle or code or "").strip())


_CDD_TEXTE = re.compile(r"\bcdd\b(?:(?!\bcdi\b)[^.;]){0,40}?\b(\d+)\s*(mois|semaines?|jours?)\b", re.IGNORECASE)


def corriger_contrat(contrat: str, titre: str, description: str) -> tuple[str, float | None]:
    """Adzuna annonce parfois « CDI » pour un CDD : l'intitulé ou le texte fait foi s'il parle
    de CDD et jamais de CDI. Renvoie (contrat, durée en mois si elle est écrite)."""
    texte = f"{titre} . {description}"
    mots = normaliser(texte)
    if not contient_une(mots, ["cdd"]) or contient_une(mots, ["cdi"]):
        return contrat, None
    m = _CDD_TEXTE.search(texte)
    temps = " temps partiel" if "temps partiel" in contrat else ""
    return "CDD" + temps, duree_en_mois(f"{m.group(1)} {m.group(2)}") if m else None


def normaliser_contrat_adzuna(contract_type: str, contract_time: str) -> str:
    base = {"permanent": "CDI", "contract": "CDD"}.get((contract_type or "").lower(), "")
    if (contract_time or "").lower() == "part_time":
        base = (base + " temps partiel").strip()
    return base
