"""Lecture de config.yaml et des clés (fichier .env en local, Secrets GitHub en ligne)."""
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
NOMS_CLES = ["FT_CLIENT_ID", "FT_CLIENT_SECRET", "FT_SCOPE", "ADZUNA_APP_ID", "ADZUNA_APP_KEY",
             "GMAIL_ADRESSE", "GMAIL_MOT_DE_PASSE_APPLI",
             "ANTHROPIC_API_KEY"]


def charger_config(chemin: Path | str = RACINE / "config.yaml") -> dict:
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f)


def charger_cles() -> dict:
    """Lit les clés. Le .env local n'écrase pas des variables déjà définies (GitHub Actions)."""
    load_dotenv(RACINE / ".env", override=False)
    cles = {nom: os.getenv(nom, "").strip() for nom in NOMS_CLES}
    # Google affiche le mot de passe d'application en 4 groupes : les espaces ne comptent pas
    cles["GMAIL_MOT_DE_PASSE_APPLI"] = cles["GMAIL_MOT_DE_PASSE_APPLI"].replace(" ", "")
    return cles
