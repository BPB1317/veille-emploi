"""Offres retirées d'un coup par Adzuna : gardées quelques jours."""
from datetime import date

from veille import reprise
from veille.config import charger_config
from veille.models import Offre

CONFIG = charger_config()
JOUR = date(2026, 12, 17)


def _d(id_="adzuna-1", titre="Analyste Pricing", **kw):
    d = Offre(id=id_, titre=titre, entreprise="Acme", date="2026-12-16", note=90).vers_dict()
    return {**d, **kw}


def test_reprise_avec_etiquette():
    o, = reprise.reprendre([], [_d()], CONFIG, JOUR)
    assert o.absente_depuis == "2026-12-17" and CONFIG["reprise"]["texte"] in o.remarques
    encore, = reprise.reprendre([], [o.vers_dict()], CONFIG, date(2026, 12, 20))
    assert encore.absente_depuis == "2026-12-17" and len(encore.remarques) == 1
    assert reprise.reprendre([], [o.vers_dict()], CONFIG, date(2026, 12, 30)) == []


def test_pas_de_reprise():
    presente = Offre(id="adzuna-9", titre="Analyste pricing", entreprise="ACME")
    assert reprise.reprendre([presente], [_d()], CONFIG, JOUR) == []        # republiée
    assert reprise.reprendre([], [_d(note=60)], CONFIG, JOUR) == []
    assert reprise.reprendre([], [_d("hellowork-1")], CONFIG, JOUR) == []
    assert reprise.reprendre([], [_d(titre="Comptable")], CONFIG, JOUR) == []
