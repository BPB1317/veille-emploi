"""Mode manuel : ajout des résumés rédigés à la main, republication et e-mail unique."""
import json

import pytest

from veille import manuel, recap, resume
from veille.models import Offre

R = {"entreprise": "Bookmaker.", "enjeu": "Fixer les cotes.", "missions": ["Coter"],
     "profil": ["3 ans"], "a_savoir": []}


def test_a_resumer_puis_ajouter(tmp_path):
    o = Offre(id="a-1", titre="Trader", note=90, description="court")
    o.ids = ["a-1", "b-2"]
    attente = resume.a_resumer([o])
    assert attente[0]["ids"] == ["a-1", "b-2"] and attente[0]["extrait"] is True
    f_att, f_res, f_new = tmp_path / "att.json", tmp_path / "res.json", tmp_path / "new.json"
    f_att.write_text(json.dumps(attente), encoding="utf-8")
    f_new.write_text(json.dumps({"a-1": {**R, "fait_le": "triche", "envoye": True}}), encoding="utf-8")
    assert manuel.ajouter_resumes(f_new, f_res, f_att) == ["a-1"]
    res = json.loads(f_res.read_text(encoding="utf-8"))
    assert set(res) == {"a-1", "b-2"} and res["b-2"]["extrait"] is True
    assert "envoye" not in res["a-1"] and res["a-1"]["fait_le"] != "triche"
    assert json.loads(f_att.read_text(encoding="utf-8")) == []


def test_ajouter_refuse_un_resume_incomplet():
    with pytest.raises(ValueError):
        resume.ajouter({"x": {"enjeu": "?"}}, [], {})


def test_reconstruire_republie_et_envoie_une_fois(tmp_path, monkeypatch):
    envois = []
    monkeypatch.setattr(recap, "envoyer", lambda offres, cles, url, sujet=None: envois.append((offres, sujet)))
    o = Offre(id="b-2", titre="Trader", note=90)
    o.ids = ["a-1", "b-2"]
    f_page, f_res, sortie = tmp_path / "page.json", tmp_path / "res.json", tmp_path / "site" / "index.html"
    f_page.write_text(json.dumps({"offres": [o.vers_dict()], "cibles": {}, "erreurs": [], "journal": []}),
                      encoding="utf-8")
    f_res.write_text(json.dumps({"a-1": {**R, "fait_le": "2026-12-09"}}), encoding="utf-8")
    config = {"recap": {"actif": True, "url_page": "https://page"}}
    assert manuel.reconstruire(f_page, f_res, sortie, config, {}) == (1, 1)
    assert "Fixer les cotes." in sortie.read_text(encoding="utf-8")
    assert envois[0][0][0].resume["enjeu"] == "Fixer les cotes." and "résumée" in envois[0][1]
    # Deuxième fois : page republiée, mais pas de second e-mail
    assert manuel.reconstruire(f_page, f_res, sortie, config, {}) == (1, 0)
    assert len(envois) == 1


def test_lien_annonce_garde_seulement_si_page_publique_hellowork():
    res = {}
    resume.ajouter({"a": {**R, "lien": "https://www.hellowork.com/fr-fr/emplois/1.html"},
                    "b": {**R, "lien": "https://suivi.exemple/clic?token=SECRET"}}, [], res)
    assert res["a"]["lien"].endswith("/1.html") and "lien" not in res["b"]


def test_lien_hellowork_sans_arrondissement():
    from veille.sources.alertes_emploi import lien_hellowork
    assert lien_hellowork({"titre": "T", "entreprise": "E", "lieu": "Lyon 9e - 69"}).endswith("&l=Lyon")
