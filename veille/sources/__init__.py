"""Registre des sources. Pour ajouter une source : créer un module avec
NOM (texte) et collecter(ctx) -> list[Offre], puis l'ajouter ici.
L'ordre compte : en cas de doublon, la première source sert de base (lien principal)."""
from . import adzuna, alertes_emploi, carrieres, france_travail, linkedin_alertes

SOURCES = {
    "france_travail": france_travail,
    "carrieres": carrieres,
    "adzuna": adzuna,
    "linkedin_alertes": linkedin_alertes,
    "alertes_emploi": alertes_emploi,
}
