"""Mode manuel des résumés : ajout des résumés rédigés par Claude Code, puis republication.

1. Le passage quotidien écrit data/a_resumer.json (offres sans résumé) et data/page.json
   (les données de la page publiée).
2. Claude Code rédige les résumés dans un fichier {id: résumé} puis lance
   `python main.py --ajouter-resumes fichier.json` : data/resumes.json est complété et les
   offres résumées sortent de data/a_resumer.json.
3. Le push de data/resumes.json déclenche le workflow « Résumés » :
   `python main.py --reconstruire` republie la page avec les résumés, sans refaire la collecte,
   et envoie un e-mail avec les offres nouvellement résumées (une seule fois : marque « envoye »).
"""
import json
from dataclasses import fields
from pathlib import Path

from . import notation, page, recap, resume
from .models import Offre

CHAMPS_OFFRE = {f.name for f in fields(Offre)}


def _lire_json(chemin: Path, defaut):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else defaut


def ajouter_resumes(fichier: Path, f_resumes: Path, f_attente: Path) -> list:
    nouveaux = _lire_json(Path(fichier), {})
    attente = _lire_json(f_attente, [])
    resumes = resume.charger(f_resumes)
    ajoutes = resume.ajouter(nouveaux, attente, resumes)
    resume.sauver(f_resumes, resumes)
    reste = [a for a in attente if a["id"] not in ajoutes]
    f_attente.write_text(json.dumps(reste, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return ajoutes


def reconstruire(f_page: Path, f_resumes: Path, sortie: Path, config: dict, cles: dict) -> tuple:
    """Republie la page avec les résumés connus ; envoie les résumés pas encore envoyés.
    Renvoie (nombre d'offres résumées sur la page, nombre envoyé par e-mail)."""
    donnees = _lire_json(f_page, None)
    if donnees is None:
        raise RuntimeError(f"{f_page.name} absent : lancer d'abord le passage quotidien")
    resumes = resume.charger(f_resumes)
    avec, nouvelles = 0, []
    for d in donnees["offres"]:
        r = next((resumes[i] for i in d.get("ids") or [d["id"]] if i in resumes), None)
        if not r:
            continue
        d["resume"] = {k: v for k, v in r.items() if k not in resume.CHAMPS_INTERNES}
        o = Offre(**{k: v for k, v in d.items() if k in CHAMPS_OFFRE})
        notation.etiqueter(o, config)          # le résumé peut révéler un avertissement
        d["remarques"] = o.remarques
        avec += 1
        if not r.get("envoye"):
            nouvelles.append(d)

    envoyees = 0
    if nouvelles and config.get("recap", {}).get("actif"):
        offres = sorted((Offre(**{k: v for k, v in d.items() if k in CHAMPS_OFFRE}) for d in nouvelles),
                        key=lambda o: -o.note)
        recap.envoyer(offres, cles, config["recap"]["url_page"],
                      sujet=f"Veille emploi : {len(offres)} offre(s) résumée(s)")
        for d in nouvelles:
            for i in d.get("ids") or [d["id"]]:
                if i in resumes:
                    resumes[i]["envoye"] = True
        resume.sauver(f_resumes, resumes)
        envoyees = len(offres)

    page.ecrire(donnees, sortie, cles)
    return avec, envoyees
