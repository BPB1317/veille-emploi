from datetime import date

from veille import filtres
from veille.config import charger_config
from veille.models import Offre
from veille.normalisation import (detecter_teletravail, duree_en_mois, normaliser_contrat_adzuna,
                                  normaliser_contrat_ft, parser_salaire_ft)
from veille.texte import contient, normaliser

CONFIG = charger_config()


def test_normaliser_accents_et_inclusif():
    assert normaliser("Chargé(e) de Pricing H/F") == "charge de pricing h f"
    assert contient(normaliser("Analyste Pricing (H/F)"), "analyste pricing")
    assert not contient(normaliser("International sales"), "intern")   # mot entier


def test_salaire_ft():
    assert parser_salaire_ft("Annuel de 38000.00 Euros à 45000.00 Euros sur 12 mois") == (38000, 45000)
    assert parser_salaire_ft("Mensuel de 3000.00 Euros sur 13 mois") == (39000, 39000)
    assert parser_salaire_ft("Selon profil") == (None, None)
    assert parser_salaire_ft("") == (None, None)


def test_contrat_et_duree():
    assert normaliser_contrat_ft("MIS", "Mission intérimaire") == "Intérim"
    assert normaliser_contrat_ft("CDI", "") == "CDI"
    assert duree_en_mois("CDD - 6 Mois") == 6
    assert duree_en_mois("15 Jour(s)") == 0.5
    assert normaliser_contrat_adzuna("permanent", "full_time") == "CDI"


def test_url_adzuna_sans_app_id():
    from veille.sources.adzuna import nettoyer_url
    url = "https://www.adzuna.fr/details/599?utm_medium=api&utm_source=abc123&se=x"
    assert nettoyer_url(url) == "https://www.adzuna.fr/details/599?se=x"


def test_page_efface_toute_cle(tmp_path):
    from veille import page
    o = Offre(id="t", titre="Pricing", source="Test", url="https://x.fr/?id=SECRET42")
    sortie = page.generer([o], [], CONFIG, tmp_path / "index.html", cles={"ADZUNA_APP_ID": "SECRET42"})
    assert "SECRET42" not in sortie.read_text(encoding="utf-8")


def test_teletravail():
    assert detecter_teletravail("Pricing analyst", "Poste en full remote") == "total"
    assert detecter_teletravail("", "2 jours de télétravail par semaine") == "hybride"
    assert detecter_teletravail("", "Pas de télétravail possible") == ""
    assert detecter_teletravail("Analyste", "Bureaux à Lyon") == ""


def _offre(**kw):
    base = dict(id="t-1", titre="Pricing Analyst H/F", source="Test", date=date.today().isoformat(),
                lat=45.75, lon=4.85)
    base.update(kw)
    return Offre(**base)


def test_cible_b_a_lyon():
    o = _offre()
    assert "B" in filtres.cibles_de(o, CONFIG)
    assert filtres.etiquette_zone(o, CONFIG) == "Lyon"


def test_zones_b_c_d():
    marseille = dict(lat=43.30, lon=5.37)
    for titre, cible in (("Pricing Analyst", "B"), ("Revenue Manager", "C"), ("Data steward", "D")):
        assert filtres.cibles_de(_offre(titre=titre), CONFIG) == [cible]     # Lyon
        o = _offre(titre=titre, **marseille)
        assert filtres.cibles_de(o, CONFIG) == []                            # trop loin…
        o.teletravail = "total"
        assert filtres.cibles_de(o, CONFIG) == [cible]                       # … sauf en télétravail total


def test_data_analyst_paris_sportifs_dans_la_cible_a():
    o = _offre(titre="Data Analyst Power BI – Paris sportifs en ligne", lat=48.85, lon=2.35)
    assert "A" in filtres.cibles_de(o, CONFIG)


def test_cible_a_exige_le_contexte_paris_sportifs():
    finance = _offre(titre="Trader actions", description="Banque d'investissement", lat=48.85, lon=2.35)
    assert filtres.cibles_de(finance, CONFIG) == []
    sport = _offre(titre="Trader football", description="Sportsbook leader", lat=48.85, lon=2.35)
    assert filtres.cibles_de(sport, CONFIG) == ["A"]
    winamax = _offre(titre="Trader", entreprise="Winamax", lat=48.85, lon=2.35)
    assert filtres.cibles_de(winamax, CONFIG) == ["A"]


def test_cible_e_autour_de_macon():
    macon, lyon = dict(lat=46.31, lon=4.83), dict(lat=45.76, lon=4.84)
    assert filtres.cibles_de(_offre(titre="Responsable performance", **macon), CONFIG) == ["E", "F"]
    assert filtres.cibles_de(_offre(titre="Contrôleur de gestion", **macon), CONFIG) == ["E"]
    assert filtres.cibles_de(_offre(titre="Contrôleur de gestion", **lyon), CONFIG) == []
    assert filtres.cibles_de(_offre(titre="Analyste de laboratoire", **macon), CONFIG) == []


def test_cible_f_bureau():
    assert filtres.cibles_de(_offre(titre="Chargé(e) de pilotage partenaires & performance client F/H"), CONFIG) == ["F"]
    assert filtres.cibles_de(_offre(titre="Ingénieur performance énergétique"), CONFIG) == []
    assert filtres.cibles_de(_offre(titre="Gestionnaire sinistres et performance"), CONFIG) == []


def test_cible_g_administratif_hybride():
    assert filtres.cibles_de(_offre(titre="Assistant RH", teletravail="hybride"), CONFIG) == ["G"]
    assert filtres.cibles_de(_offre(titre="Assistant RH"), CONFIG) == []                       # sur site
    assert filtres.cibles_de(_offre(titre="Assistant Back-Office H/F"), CONFIG) == ["D"]       # gardé sur site
    assert filtres.cibles_de(_offre(titre="Gestionnaire production IARD", teletravail="hybride"), CONFIG) == ["G"]
    assert filtres.cibles_de(_offre(titre="Gestionnaire de paie", teletravail="hybride"), CONFIG) == []


def test_stage_cache_dans_le_texte():
    assert filtres.est_exclue(_offre(description="Vous recherchez un stage en analyse des données ?"), CONFIG)


def test_lieux_macon_creusot():
    def zone(**kw):
        return filtres.etiquette_zone(_offre(titre="Data analyst", **kw), CONFIG)
    assert zone(lat=46.781, lon=4.853) == "Le Creusot"          # Chalon-sur-Saône
    assert zone(lat=46.205, lon=5.225) == "Mâcon"               # Bourg-en-Bresse
    assert zone(lieu="Rhône, Auvergne-Rhône-Alpes", lat=None, lon=None) == "Lyon"
    assert zone(lat=46.036, lon=4.068) == "France (autre)"      # Roanne


def test_exclusions_metiers_villes_durees():
    for titre in ("Gestionnaire de paie", "Data Engineer", "Chargé d'études actuarielles", "Technico-commercial"):
        assert filtres.est_exclue(_offre(titre=titre), CONFIG), titre
    assert filtres.est_exclue(_offre(titre="Data analyst", lieu="Blagnac, Toulouse"), CONFIG)
    assert filtres.est_exclue(_offre(titre="Data analyst", contrat="CDD", duree_mois=2), CONFIG)
    assert not filtres.est_exclue(_offre(titre="Data analyst", contrat="CDD", duree_mois=6), CONFIG)
    assert not filtres.est_exclue(_offre(titre="Data analyst", contrat="Intérim"), CONFIG)


def test_exclusions():
    assert filtres.est_exclue(_offre(titre="Stage - Pricing analyst"), CONFIG)
    assert filtres.est_exclue(_offre(titre="Revenue manager en alternance"), CONFIG)
    assert not filtres.est_exclue(_offre(titre="International pricing analyst"), CONFIG)


def test_fraicheur():
    vieille = _offre(date="2020-01-01")
    assert filtres.appliquer([vieille], CONFIG) == []


def test_contrat_corrige_par_le_texte():
    from veille.normalisation import corriger_contrat
    assert corriger_contrat("CDI", "Assistant", "Dans le cadre d'un CDD de remplacement d'1 mois, nous…") == ("CDD", 1)
    assert corriger_contrat("CDI", "Assistant pricing - CDD - H/F", "") == ("CDD", None)
    assert corriger_contrat("CDI", "Assistant", "CDD de 6 mois puis CDI") == ("CDI", None)
    assert corriger_contrat("CDI", "Assistant", "Poste stable") == ("CDI", None)


def test_teletravail_refuse():
    from veille.normalisation import detecter_teletravail, teletravail_refuse
    texte = "Temps plein Télétravail possible : Non Permis de conduire obligatoire : Non"
    assert teletravail_refuse(texte) and detecter_teletravail(texte) == ""
    assert not teletravail_refuse("Télétravail : Oui")
