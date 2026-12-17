"""Génère la page HTML statique à partir du modèle templates/index.html."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import RACINE

MODELE = RACINE / "templates" / "index.html"
MARQUE = "__DONNEES__"


def noms_pistes(config) -> dict:
    return {code: p["nom"] for code, p in (config["notation"].get("pistes") or {}).items()}


def generer(offres, erreurs, config, sortie: Path, journal=None, sans_flux=None, cles=None,
            sauvegarde: Path | None = None) -> Path:
    """Page à partir des offres. `sauvegarde` : garde aussi les données de la page (pour la
    republier plus tard avec de nouveaux résumés, sans refaire la collecte)."""
    donnees = {
        "sans_flux": sans_flux or [],
        "genere_le": datetime.now(ZoneInfo("Europe/Paris")).strftime("%d/%m/%Y à %H:%M"),
        "cibles": {code: c["nom"] for code, c in config["cibles"].items()},
        "pistes": noms_pistes(config),
        "piste_aussi": config["notation"].get("piste_aussi", 101),
        "sites_emploi": config.get("doublons", {}).get("sites_emploi", []),
        "offres": [o.vers_dict() for o in offres],
        "erreurs": erreurs,
        "journal": journal or [],
    }
    return ecrire(donnees, sortie, cles, sauvegarde)


def ecrire(donnees: dict, sortie: Path, cles=None, sauvegarde: Path | None = None) -> Path:
    # Le JSON est placé dans un <script type="application/json"> : on neutralise "<"
    # pour qu'aucun texte d'offre ne puisse fermer la balise.
    json_sur = json.dumps(donnees, ensure_ascii=False).replace("<", "\\u003c")
    # Garde-fou : aucune valeur de clé ne doit jamais apparaître dans la page publiée
    for nom, valeur in (cles or {}).items():
        if valeur and len(valeur) >= 4 and valeur in json_sur:
            json_sur = json_sur.replace(valeur, "")
            print(f"  [SÉCURITÉ] {nom} trouvée dans les données de la page : effacée")
    if sauvegarde:   # même texte que la page (clés effacées), JSON valide
        Path(sauvegarde).write_text(json_sur + "\n", encoding="utf-8")
    html = MODELE.read_text(encoding="utf-8").replace(MARQUE, json_sur)
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(html, encoding="utf-8")
    return sortie
