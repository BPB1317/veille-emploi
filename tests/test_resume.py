"""Résumés Claude : mémoire, appel (client factice), e-mail."""
import json
from datetime import date
from types import SimpleNamespace

from veille import recap, resume
from veille.contexte import Contexte
from veille.models import Offre

REPONSE = {"entreprise": "Opérateur de paris sportifs en ligne.", "enjeu": "Fixer les cotes football.",
           "missions": ["Construire les cotes avant-match"], "profil": ["3 ans en trading sportif"],
           "a_savoir": []}


class ClientFactice:
    def __init__(self, erreur=None):
        self.appels = []
        self.erreur = erreur
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.appels.append(kw)
        if self.erreur:
            raise self.erreur
        return SimpleNamespace(stop_reason="end_turn",
                               content=[SimpleNamespace(type="text", text=json.dumps(REPONSE))])


def _ctx():
    return Contexte(config={}, cles={"ANTHROPIC_API_KEY": "sk-SECRET-123"}, jours=1)


CFG = {"modele": "claude-opus-5-5", "effort": "low", "max_par_jour": 1}


def test_resume_fait_une_seule_fois_et_partage_entre_ids():
    o = Offre(id="a-1", titre="Trader", description="x" * 800, note=90)
    o.ids = ["a-1", "b-2"]
    resumes, client = {}, ClientFactice()
    resume.completer([o], resumes, _ctx(), CFG, client=client, aujourd_hui=date(2026, 12, 9))
    assert o.resume["enjeu"] == REPONSE["enjeu"] and o.resume["extrait"] is False
    assert set(resumes) == {"a-1", "b-2"} and resumes["a-1"]["fait_le"] == "2026-12-09"
    # Deuxième passage : rien n'est redemandé
    o2 = Offre(id="b-2", titre="Trader")
    resume.completer([o2], resumes, _ctx(), CFG, client=client)
    assert len(client.appels) == 1 and o2.resume["enjeu"] == REPONSE["enjeu"]


def test_plafond_mieux_notees_dabord_et_extrait():
    faible, forte = Offre(id="f", titre="A", note=50), Offre(id="g", titre="B", note=95, description="court")
    client = ClientFactice()
    resume.completer([faible, forte], {}, _ctx(), CFG, client=client)
    assert len(client.appels) == 1 and forte.resume["extrait"] is True and not faible.resume
    assert "extrait seulement" in client.appels[0]["messages"][0]["content"]


def test_sans_cle_et_erreur_ne_cassent_rien():
    ctx = Contexte(config={}, cles={}, jours=1)
    o = Offre(id="a", titre="T")
    resume.completer([o], {}, ctx, CFG)
    assert not o.resume and not ctx.erreurs
    ctx = _ctx()
    resume.completer([o], {}, ctx, CFG, client=ClientFactice(erreur=RuntimeError("panne sk-SECRET-123")))
    assert not o.resume and ctx.erreurs and "SECRET" not in ctx.erreurs[0]["message"]


def test_purge_et_page_sans_date():
    r = {"a": {"fait_le": "2026-10-01"}, "b": {"fait_le": "2026-12-01"}}
    assert set(resume.purger(r, 30, date(2026, 12, 9))) == {"b"}
    o = Offre(id="a", titre="T", resume={**REPONSE, "fait_le": "2026-12-09"})
    assert "fait_le" not in o.vers_dict()["resume"]


def test_email_contient_le_resume_echappe():
    o = Offre(id="a", titre="Trader", entreprise="X", url="https://x.fr", note=90,
              resume={**REPONSE, "missions": ["<b>cotes</b>"]})
    msg = recap.composer([o], "moi@exemple.fr", "https://page")
    html = msg.get_body(("html",)).get_content()
    texte = msg.get_body(("plain",)).get_content()
    assert "Fixer les cotes football." in html and "&lt;b&gt;cotes&lt;/b&gt;" in html
    assert "• <b>cotes</b>" in texte and "Missions" in texte
