from datetime import date

from veille import doublons, memoire, notation
from veille.config import charger_config
from veille.models import Offre

CONFIG = charger_config()
# Réglages de base seuls, sans les pistes : une seule note
SIMPLE = {**CONFIG, "notation": {k: v for k, v in CONFIG["notation"].items() if k != "pistes"}}


def _offre(**kw):
    base = dict(id="t-1", titre="Pricing Analyst H/F", entreprise="Acme", source="Test",
                url="https://exemple.fr/1", date="2026-12-07")
    base.update(kw)
    return Offre(**base)


# --- Doublons -----------------------------------------------------------------
def test_meme_offre_sur_deux_sources_fusionnee():
    ft = _offre(id="ft-1", titre="Analyste Pricing (H/F)", entreprise="ACME SAS", lieu="Lyon 03",
                source="France Travail", lat=45.76, lon=4.85, salaire_min=40000, salaire_max=45000,
                cibles=["B"])
    az = _offre(id="adzuna-9", titre="Analyste pricing H/F", entreprise="Acme", source="Adzuna",
                lieu="3e Arrondissement, Lyon", lat=45.75, lon=4.86, teletravail="hybride", cibles=["B"],
                date="2026-12-05")
    res = doublons.dedoublonner([ft, az], CONFIG)
    assert len(res) == 1
    o = res[0]
    assert o.ids == ["ft-1", "adzuna-9"]
    assert [s["source"] for s in o.sources] == ["France Travail", "Adzuna"]
    assert o.salaire_min == 40000 and o.teletravail == "hybride"
    assert o.date == "2026-12-05"          # première publication


def test_pas_de_fusion_si_entreprise_ou_ville_differente():
    a = _offre(id="a", lieu="Lyon", lat=45.76, lon=4.84)
    autre_entreprise = _offre(id="b", entreprise="Globex", lieu="Lyon", lat=45.76, lon=4.84)
    autre_ville = _offre(id="c", lieu="Paris", lat=48.85, lon=2.35)
    assert len(doublons.dedoublonner([a, autre_entreprise, autre_ville], CONFIG)) == 3


def test_pas_de_fusion_si_intitules_differents():
    a = _offre(id="a", titre="Revenue Manager")
    b = _offre(id="b", titre="Data Engineer")
    assert len(doublons.dedoublonner([a, b], CONFIG)) == 2


def test_entreprise_inconnue_jamais_fusionnee():
    assert len(doublons.dedoublonner([_offre(id="a", entreprise=""), _offre(id="b", entreprise="")], CONFIG)) == 2


# --- Note -----------------------------------------------------------------------
def test_note_offre_ideale():
    o = _offre(titre="Pricing Analyst", entreprise="Betclic", teletravail="total",
               salaire_max=45000, zone="Télétravail", contrat="CDI")
    assert notation.noter(o, SIMPLE) == 100      # 40+20+15+10+10+10 = 105, borné à 100


def test_note_base_et_seniorite():
    simple = _offre(titre="Chargé de pricing", zone="France (autre)")
    senior = _offre(titre="Senior Chargé de pricing", zone="France (autre)")
    assert notation.noter(simple, SIMPLE) == 40      # 40 + 20 intitulé - 20 hors zones préférées
    assert notation.noter(senior, SIMPLE) == 25
    assert any("senior" in d for d in senior.detail_note)


def test_bonus_cible_paris_sportifs():
    o = _offre(titre="Data Analyst", zone="France (autre)", cibles=["A", "B"])
    assert notation.noter(o, SIMPLE) == 55       # 40 + 35 cible A - 20 hors zones préférées


def test_bonus_cdi_et_rtt():
    o = _offre(titre="Chargé de reporting", zone="Lyon", contrat="CDI", description="Avantages : 12 RTT par an")
    assert notation.noter(o, SIMPLE) == 80       # 40 + 20 intitulé + 10 Lyon + 5 CDI + 5 RTT


def test_revenue_manager_pas_penalise_par_manager():
    o = _offre(titre="Revenue Manager H/F", zone="Lyon")
    assert notation.noter(o, SIMPLE) == 70       # 40 + 20 intitulé + 10 Lyon, sans malus


def test_intitule_large_sans_bonus_et_cdd_court():
    o = _offre(titre="Pricing & Commercial Performance Manager", contrat="CDD", duree_mois=3, zone="Mâcon")
    assert notation.noter(o, SIMPLE) == 20       # 40 + 10 Mâcon - 15 manager - 15 CDD court


def test_une_note_par_piste():
    donnees = _offre(titre="Gestionnaire de base de données", zone="Lyon", teletravail="hybride",
                     cibles=["D", "F", "G"], salaire_max=45000)
    prix = _offre(titre="Chargé de pricing", zone="Lyon", contrat="CDI", cibles=["B"], salaire_max=45000)
    notation.noter_tout([donnees, prix], CONFIG)
    for o in (donnees, prix):
        assert set(o.notes) == {"stabilite", "evolution"}
        assert o.note == max(n["note"] for n in o.notes.values())
    assert donnees.notes["stabilite"]["note"] > prix.notes["stabilite"]["note"]
    assert prix.notes["evolution"]["note"] > donnees.notes["evolution"]["note"]
    assert donnees.vers_dict()["notes"] == donnees.notes


def test_plancher_bonus_et_malus_de_texte():
    base = dict(titre="Gestionnaire de données", zone="Lyon", teletravail="hybride", cibles=["D"])
    notes = {}
    for nom, kw in {"normal": {}, "bas": {"salaire_max": 25000}, "erreur": {"salaire_max": 10},
                    "projet": {"description": "Migration et refonte, astreintes"}}.items():
        o = _offre(**base, **kw)
        notation.noter(o, CONFIG)
        notes[nom] = o.notes["stabilite"]["note"]
    assert notes["bas"] == notes["normal"] - 10 and notes["erreur"] == notes["normal"]
    assert notes["projet"] == notes["normal"] - 20          # plafond des malus


def test_etiquettes():
    def etiquettes(**kw):
        return notation.alertes(_offre(**kw), CONFIG)
    assert "Bookmaker : restriction de jeu probable" in etiquettes(entreprise="Betclic Group")
    assert etiquettes(description="Formation Bac +5 en informatique.") == ["Bac +5 exigé"]
    assert etiquettes(description="Formation Bac +3 à Bac +5. Power BI serait un plus.") == []
    assert etiquettes(resume={"profil": ["Excel", "Power BI (atout)"]}) == []
    assert etiquettes(resume={"profil": ["Maîtrise avancée de Power BI"]}) == ["Power BI exigé"]
    assert etiquettes(description="Expérience en hôtellerie indispensable.") == ["Expérience sectorielle exigée"]


def test_republication():
    vues = {"x-1": {"titre": "Pricing Analyst (H/F)", "entreprise": "ACME", "date": "", "vu_le": "2026-12-01"}}
    o, autre = _offre(id="x-2"), _offre(id="x-3", entreprise="Globex")
    memoire.marquer_nouveautes([o, autre], vues, date(2026, 12, 8), republication="Republication")
    assert o.remarques == ["Republication"] and autre.remarques == []


# --- Mémoire --------------------------------------------------------------------
def test_memoire_nouveautes_et_purge():
    jour = date(2026, 12, 8)
    vues = {"ft-1": {"titre": "x", "entreprise": "y", "date": "", "vu_le": "2026-12-01"},
            "vieux": {"titre": "x", "entreprise": "y", "date": "", "vu_le": "2026-10-01"}}
    deja = _offre(id="adzuna-9", ids=["adzuna-9", "ft-1"])   # fusionnée avec une offre déjà vue
    neuve = _offre(id="adzuna-10")
    memoire.marquer_nouveautes([deja, neuve], vues, jour)
    assert not deja.nouveau and neuve.nouveau

    vues = memoire.mettre_a_jour([deja, neuve], vues, 30, jour)
    assert "vieux" not in vues                               # purgé (> 30 jours)
    assert vues["adzuna-10"]["vu_le"] == "2026-12-08"
    assert set(vues["adzuna-10"]) == {"titre", "entreprise", "date", "vu_le"}   # conservation minimale

    memoire.marquer_nouveautes([neuve], vues, jour)          # relance le même jour
    assert neuve.nouveau


def test_paris_sur_site_et_hybride():
    from veille import filtres
    jour = date.today().isoformat()
    sur_site = Offre(id="p1", titre="Revenue Manager", lieu="Paris 8e", date=jour)
    hybride = Offre(id="p2", titre="Revenue Manager", lieu="Paris (Hybride)", teletravail="hybride", date=jour)
    lyon = Offre(id="p3", titre="Revenue Manager", lieu="Lyon", date=jour)
    toulouse = Offre(id="p4", titre="Pricing Analyst", lieu="Toulouse", date=jour)
    gardees = filtres.appliquer([sur_site, hybride, lyon, toulouse], CONFIG)
    assert [o.zone for o in gardees] == ["Paris", "Paris (hybride)", "Lyon"]
    notation.noter_tout(gardees, CONFIG)
    assert lyon.note >= hybride.note > sur_site.note


def test_paris_seulement_les_meilleures():
    moyenne = _offre(titre="Data Analyst", zone="Paris", contrat="CDI", salaire_max=45000)
    paris_sportifs = _offre(titre="Trader sportif", zone="Paris", cibles=["A"])
    lyon = _offre(titre="Data Analyst senior", zone="Lyon")
    offres = [moyenne, paris_sportifs, lyon]
    notation.noter_tout(offres, CONFIG)
    assert notation.assez_bien_notees(offres, CONFIG) == [paris_sportifs, lyon]


def test_offre_republiee_par_un_site_emploi():
    texte = ("Dans le cadre du renforcement d'une équipe Data, nous recherchons un Data Analyst pour "
             "intervenir sur des projets de pilotage de la performance et de reporting.")
    site = _offre(id="s1", titre="Data Analyst confirmé", entreprise="Direct Emploi",
                  lieu="1er-Arrondissement, Lyon", description="Description du poste : " + texte)
    vrai = _offre(id="s2", titre="Data Analyst confirmé F/H", entreprise="ACT DIGITAL FRANCE",
                  lieu="Rhône, Auvergne-Rhône-Alpes", description=texte)
    autre = _offre(id="s3", titre="Data Analyst confirmé", entreprise="JEMS", lieu="Lyon",
                   description="Nous sommes le premier industriel de la donnée en Europe, notre métier "
                               "est de créer, manager et exploiter le patrimoine data de nos clients.")
    res = doublons.dedoublonner([site, vrai, autre], CONFIG)
    assert len(res) == 2
    assert res[0].entreprise == "ACT DIGITAL FRANCE" and res[0].ids == ["s1", "s2"]
