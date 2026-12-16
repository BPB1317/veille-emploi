"""Mémoire des offres déjà vues : data/seen.json.

Conservation minimale : pour chaque id, seulement l'intitulé, l'entreprise, la date de
publication et la date de première vue. Purge automatique au-delà de N jours.
"""
import json
from datetime import date, timedelta
from pathlib import Path

from .texte import normaliser


def charger(chemin: Path) -> dict:
    if not chemin.exists():
        return {}
    with open(chemin, encoding="utf-8") as f:
        return json.load(f)


def marquer_nouveautes(offres, vues: dict, aujourd_hui: date | None = None, republication: str = "") -> None:
    """Une offre est « nouvelle » si aucun de ses id n'avait été vu avant aujourd'hui.
    (Relancer plusieurs fois le même jour garde donc les offres du jour comme nouvelles.)"""
    jour = (aujourd_hui or date.today()).isoformat()
    anciennes = {(normaliser(v["titre"]), normaliser(v["entreprise"]))
                 for v in vues.values() if v["vu_le"] < jour and v["entreprise"]}
    for o in offres:
        premieres_vues = [vues[i]["vu_le"] for i in o.ids if i in vues]
        o.nouveau = not premieres_vues or min(premieres_vues) >= jour
        if (republication and o.nouveau and republication not in o.remarques
                and (normaliser(o.titre), normaliser(o.entreprise)) in anciennes):
            o.remarques.append(republication)   # même entreprise et même intitulé, autre identifiant


def mettre_a_jour(offres, vues: dict, conservation_jours: int, aujourd_hui: date | None = None) -> dict:
    jour = aujourd_hui or date.today()
    for o in offres:
        for i in o.ids:
            vues.setdefault(i, {"titre": o.titre, "entreprise": o.entreprise,
                                "date": o.date, "vu_le": jour.isoformat()})
    limite = (jour - timedelta(days=conservation_jours)).isoformat()
    return {i: v for i, v in vues.items() if v["vu_le"] >= limite}


def sauver(chemin: Path, vues: dict) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(dict(sorted(vues.items())), f, ensure_ascii=False, indent=1)
        f.write("\n")
