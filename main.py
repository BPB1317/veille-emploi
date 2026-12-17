"""Point d'entrée : collecte → filtres → doublons → note → mémoire → page HTML.

Étapes : collecte, filtres, doublons, note, mémoire, résumés (Claude), e-mail, page.

Usage :  python main.py                      (toutes les sources actives)
         python main.py --ajouter-resumes f.json  (résumés rédigés à la main, voir veille/manuel.py)
         python main.py --reconstruire          (republie la page avec les résumés, sans collecte)
         python main.py --sources adzuna     (une seule source)
         python main.py --memoriser          (enregistre aussi data/seen.json
                                              et envoie l'e-mail récapitulatif)

La mémoire n'est enregistrée automatiquement que sur GitHub Actions, pour que les
essais en local ne modifient pas data/seen.json (et n'entrent pas en conflit avec git).
"""
import argparse
import json
import os

from veille import doublons, filtres, manuel, memoire, notation, page, recap, reprise, resume
from veille.config import RACINE, charger_cles, charger_config
from veille.contexte import Contexte
from veille.sources import SOURCES, carrieres

FICHIER_MEMOIRE = RACINE / "data" / "seen.json"
FICHIER_RESUMES = RACINE / "data" / "resumes.json"
FICHIER_ATTENTE = RACINE / "data" / "a_resumer.json"   # offres sans résumé (mode manuel)
FICHIER_PAGE = RACINE / "data" / "page.json"           # données de la dernière page publiée


def main() -> None:
    parser = argparse.ArgumentParser(description="Veille emploi quotidienne")
    parser.add_argument("--sources", help="liste séparée par des virgules (défaut : toutes)")
    parser.add_argument("--sortie", default=str(RACINE / "site" / "index.html"))
    parser.add_argument("--memoriser", action="store_true", help="enregistrer data/seen.json")
    parser.add_argument("--ajouter-resumes", metavar="FICHIER", help="intégrer des résumés {id: résumé}")
    parser.add_argument("--reconstruire", action="store_true",
                        help="republier la page avec les résumés connus (sans collecte)")
    args = parser.parse_args()

    if args.ajouter_resumes:
        ajoutes = manuel.ajouter_resumes(args.ajouter_resumes, FICHIER_RESUMES, FICHIER_ATTENTE)
        print(f"{len(ajoutes)} résumé(s) ajouté(s) à {FICHIER_RESUMES.name}")
        return
    if args.reconstruire:
        avec, envoyees = manuel.reconstruire(FICHIER_PAGE, FICHIER_RESUMES, args.sortie,
                                             charger_config(), charger_cles())
        print(f"Page republiée : {avec} offre(s) résumée(s) ; e-mail : {envoyees} offre(s)")
        return
    memoriser = args.memoriser or os.getenv("GITHUB_ACTIONS") == "true"

    config = charger_config()
    vues = memoire.charger(FICHIER_MEMOIRE)
    jours = config["fraicheur"]["quotidien" if vues else "premier_lancement"]
    ctx = Contexte(config=config, cles=charger_cles(), jours=jours)
    print(f"Recherche des offres publiées depuis {jours} jour(s)…")

    # 1. Collecte : chaque source est isolée, une panne n'arrête pas les autres
    choisies = args.sources.split(",") if args.sources else list(SOURCES)
    toutes = []
    for nom in choisies:
        module = SOURCES[nom]
        if not config["sources"].get(nom, {}).get("actif", True):
            continue
        print(f"→ {module.NOM}")
        try:
            toutes += module.collecter(ctx)
        except Exception as e:
            ctx.erreur(module.NOM, e)

    # 2. Filtres, 3. doublons, 4. note
    gardees = filtres.appliquer(toutes, config)
    uniques = doublons.dedoublonner(gardees, config)
    for o in uniques:
        o.zone = filtres.etiquette_zone(o, config)   # recalculée après fusion
    if FICHIER_PAGE.exists():                      # bonnes offres retirées d'un coup par Adzuna
        precedentes = json.loads(FICHIER_PAGE.read_text(encoding="utf-8"))["offres"]
        reprises = reprise.reprendre(uniques, precedentes, config)
        ctx.noter(f"Reprises de la page précédente : {len(reprises)} offre(s) retirée(s) d'Adzuna")
        uniques += reprises
    resumes = resume.charger(FICHIER_RESUMES)
    resume.rattacher(uniques, resumes)             # un résumé connu précise la note et les étiquettes
    notation.noter_tout(uniques, config)
    uniques = notation.assez_bien_notees(uniques, config)

    # 5. Mémoire : nouveautés, puis enregistrement (avec purge)
    memoire.marquer_nouveautes(uniques, vues,
                               republication=config.get("alertes", {}).get("republication", {}).get("texte", ""))

    # 5 bis. Résumés des annonces par Claude (une seule fois par offre)
    sans_resume = []
    if config.get("resume", {}).get("actif"):
        try:
            sans_resume = resume.completer(uniques, resumes, ctx, config["resume"])
        except Exception as e:
            ctx.erreur("Résumés", e)
    for o in uniques:
        notation.etiqueter(o, config)

    if memoriser:
        vues = memoire.mettre_a_jour(uniques, vues, config["memoire"]["conservation_jours"])
        # E-mail récapitulatif (seulement quand la mémoire est enregistrée : une offre n'est
        # envoyée qu'une fois, la marque « alerte » étant gardée dans data/seen.json)
        if config.get("recap", {}).get("actif"):
            choisies = recap.a_envoyer(uniques, vues, config["notation"]["seuil_alerte"])
            if choisies:
                try:
                    recap.envoyer(choisies, ctx.cles, config["recap"]["url_page"])
                    recap.marquer_envoyees(choisies, vues)
                    ctx.noter(f"E-mail récapitulatif : {len(choisies)} offre(s) envoyée(s)")
                except Exception as e:
                    ctx.erreur("E-mail récapitulatif", e)
        memoire.sauver(FICHIER_MEMOIRE, vues)
        resume.sauver(FICHIER_RESUMES, resume.purger(resumes, config["memoire"]["conservation_jours"]))
        FICHIER_ATTENTE.write_text(json.dumps(resume.a_resumer(sans_resume), ensure_ascii=False, indent=1)
                                   + "\n", encoding="utf-8")

    # 6. Page
    sortie = page.generer(uniques, ctx.erreurs, config, args.sortie, ctx.journal,
                          sans_flux=carrieres.sans_flux(config), cles=ctx.cles,
                          sauvegarde=FICHIER_PAGE if memoriser else None)
    par_cible = {c: sum(c in o.cibles for o in uniques) for c in config["cibles"]}
    print(f"\n{len(toutes)} offres collectées, {len(gardees)} retenues, {len(uniques)} après doublons "
          f"{par_cible}, {sum(o.nouveau for o in uniques)} nouvelle(s), {len(ctx.erreurs)} erreur(s)."
          f"\nMémoire {'enregistrée' if memoriser else 'non modifiée (essai local)'}.\nPage : {sortie}")


if __name__ == "__main__":
    main()
