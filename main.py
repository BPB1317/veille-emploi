"""Point d'entrée : collecte → filtres → page HTML.

Usage :  python main.py                      (toutes les sources actives)
         python main.py --sources adzuna     (une seule source)
"""
import argparse
from datetime import date, timedelta

from veille import filtres, page
from veille.config import RACINE, charger_cles, charger_config
from veille.contexte import Contexte
from veille.sources import SOURCES

FICHIER_MEMOIRE = RACINE / "data" / "seen.json"   # créé à l'étape 3


def main() -> None:
    parser = argparse.ArgumentParser(description="Veille emploi quotidienne")
    parser.add_argument("--sources", help="liste séparée par des virgules (défaut : toutes)")
    parser.add_argument("--sortie", default=str(RACINE / "site" / "index.html"))
    args = parser.parse_args()

    config = charger_config()
    premier = not FICHIER_MEMOIRE.exists()
    jours = config["fraicheur"]["premier_lancement" if premier else "quotidien"]
    ctx = Contexte(config=config, cles=charger_cles(), jours=jours)
    print(f"Recherche des offres publiées depuis {jours} jour(s)…")

    choisies = args.sources.split(",") if args.sources else list(SOURCES)
    toutes = []
    for nom in choisies:
        module = SOURCES[nom]
        if not config["sources"].get(nom, {}).get("actif", True):
            continue
        print(f"→ {module.NOM}")
        try:
            lot = module.collecter(ctx)
            toutes += lot
        except Exception as e:      # une source en panne n'arrête pas les autres
            ctx.erreur(module.NOM, e)

    gardees = filtres.appliquer(toutes, config)

    # Provisoire (étape 3 : mémoire, doublons et note) : "nouveau" = publiée hier ou aujourd'hui
    hier = (date.today() - timedelta(days=1)).isoformat()
    for o in gardees:
        o.nouveau = o.date >= hier

    sortie = page.generer(gardees, ctx.erreurs, config, args.sortie, ctx.journal)
    par_cible = {c: sum(c in o.cibles for o in gardees) for c in config["cibles"]}
    print(f"\n{len(toutes)} offres collectées, {len(gardees)} retenues {par_cible}, "
          f"{len(ctx.erreurs)} erreur(s).\nPage : {sortie}")


if __name__ == "__main__":
    main()
