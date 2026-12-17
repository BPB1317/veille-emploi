"""Garde quelques jours les bonnes offres qu'Adzuna retire d'un coup.

Adzuna supprime parfois tout un lot d'annonces alors qu'elles sont encore ouvertes ailleurs.
On reprend alors l'offre de la dernière page publiée (data/page.json), avec une étiquette.
Réglages : section « reprise » de config.yaml.
"""
from dataclasses import fields
from datetime import date, timedelta

from .filtres import est_exclue
from .models import Offre
from .texte import normaliser

_CHAMPS = {f.name for f in fields(Offre)}


def _cle(titre: str, entreprise: str) -> tuple:
    return normaliser(titre), normaliser(entreprise)


def reprendre(offres, precedentes: list[dict], config, aujourd_hui: date | None = None) -> list[Offre]:
    """Offres Adzuna de la page précédente, absentes aujourd'hui, encore assez récentes et bien notées."""
    cfg = config.get("reprise") or {}
    if not cfg.get("actif"):
        return []
    jour = aujourd_hui or date.today()
    presents = {i for o in offres for i in o.ids}
    cles = {_cle(o.titre, o.entreprise) for o in offres}
    reprises = []
    for d in precedentes:
        ids = d.get("ids") or [d["id"]]
        depuis = d.get("absente_depuis") or jour.isoformat()
        if (presents & set(ids) or _cle(d["titre"], d["entreprise"]) in cles
                or not all(i.startswith("adzuna-") for i in ids)
                or d["note"] < cfg["note_min"]
                or depuis < (jour - timedelta(days=cfg["jours"])).isoformat()
                or (d.get("date") or "") < (jour - timedelta(days=cfg["age_max"])).isoformat()):
            continue
        o = Offre(**{k: v for k, v in d.items() if k in _CHAMPS})
        if est_exclue(o, config):
            continue
        o.absente_depuis = depuis
        if cfg["texte"] not in o.remarques:
            o.remarques.append(cfg["texte"])
        reprises.append(o)
    return reprises
