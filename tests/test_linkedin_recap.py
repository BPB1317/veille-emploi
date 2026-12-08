from veille.config import charger_config
from veille.models import Offre
from veille import recap
from veille.sources import linkedin_alertes as li

CONFIG = charger_config()

EXTRAIT = """Votre alerte Emploi pour pricing (Lyon et périphérie)
Pricing Analyst H/F
Société Exemple
Lyon (Hybride)

Cette entreprise recrute activement
Voir l’offre d’emploi : https://www.linkedin.com/comm/jobs/view/111/?trackingId=abc&otpToken=SECRET123&midToken=XYZ

---------------------------------------------------------

Sports Trader
Betclic
Union européenne (Télétravail)
Postulez avec un CV et un profil
View job: https://www.linkedin.com/comm/jobs/view/222/?otpToken=SECRET456

---------------------------------------------------------

Trader
Bet Exemple
Malte (Télétravail)
Voir l’offre d’emploi : https://www.linkedin.com/comm/jobs/view/333/?otpToken=SECRET789

---------------------------------------------------------
Voir toutes les offres d’emploi sur LinkedIn : https://www.linkedin.com/comm/jobs/search?otpToken=X
"""


def test_extraire_offres():
    offres = li.extraire_offres(EXTRAIT)
    assert [o["id"] for o in offres] == ["111", "222", "333"]
    assert offres[0] == {"id": "111", "titre": "Pricing Analyst H/F",
                         "entreprise": "Société Exemple", "lieu": "Lyon (Hybride)"}


def test_lien_sans_jeton():
    o = li._vers_offre(li.extraire_offres(EXTRAIT)[0], "2026-12-08", CONFIG)
    assert o.url == "https://www.linkedin.com/jobs/view/111/"
    assert "otp" not in o.url.lower() and "token" not in o.url.lower()


def test_modalite_et_pays():
    assert li.separer_modalite("Lyon (Hybride)") == ("Lyon", "hybride")
    assert li.separer_modalite("France (Télétravail)") == ("France", "total")
    assert li.separer_modalite("Paris (On-site)") == ("Paris", "")
    bruts = li.extraire_offres(EXTRAIT)
    lyon = li._vers_offre(bruts[0], "2026-12-08", CONFIG)
    assert lyon.pays == "FR" and lyon.teletravail == "hybride"
    europe = li._vers_offre(bruts[1], "2026-12-08", CONFIG)
    assert europe.pays == "ETRANGER" and europe.teletravail == "total" and not europe.remarques
    assert li._vers_offre(bruts[2], "2026-12-08", CONFIG) is None      # remote réservé à Malte


def test_ligne_parasite_ne_coupe_pas_un_intitule():
    texte = ("Relation client et pricing\nChicago Trading\nLyon\n"
             "Voir l’offre : https://www.linkedin.com/comm/jobs/view/9/\n")
    assert li.extraire_offres(texte)[0]["titre"] == "Relation client et pricing"


def _offre(id_, note):
    o = Offre(id=id_, titre="Trader", entreprise="X", url="https://exemple.com/" + id_)
    o.note = note
    return o


def test_recap_une_seule_fois():
    offres = [_offre("a", 85), _offre("b", 60), _offre("c", 92)]
    vues = {i: {"vu_le": "2026-12-08"} for i in "abc"}
    choisies = recap.a_envoyer(offres, vues, 80)
    assert [o.id for o in choisies] == ["c", "a"]
    recap.marquer_envoyees(choisies, vues)
    assert recap.a_envoyer(offres, vues, 80) == []


def test_recap_composition():
    msg = recap.composer([_offre("a", 85)], "moi@exemple.com", "https://page")
    assert "1 offre(s)" in msg["Subject"]
    assert "https://exemple.com/a" in msg.get_body(("plain",)).get_content()
