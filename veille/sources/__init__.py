"""Registre des sources. Pour ajouter une source : créer un module avec
NOM (texte) et collecter(ctx) -> list[Offre], puis l'ajouter ici."""
from . import adzuna, france_travail

SOURCES = {
    "france_travail": france_travail,
    "adzuna": adzuna,
}
