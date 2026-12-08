from veille.config import charger_config
from veille.sources import carrieres
from veille.sources.carrieres import teamtailor

CONFIG = charger_config()
REGLAGES = CONFIG["sources"]["carrieres"]["remote"]
GENIUS = {"nom": "Genius Sports", "plateforme": "greenhouse", "id": "geniussports"}


def _brut(**kw):
    base = dict(id="1", titre="Trading Analyst", lieu="", pays="", teletravail="", date="2026-12-07",
                url="https://exemple.com/1", description="", contrat="")
    base.update(kw)
    return base


def test_classer_remote():
    assert carrieres.classer_remote("Remote - Europe", "Trader", "", REGLAGES) == "ok"
    assert carrieres.classer_remote("Remote", "Odds Compiler (EMEA)", "", REGLAGES) == "ok"
    assert carrieres.classer_remote("Remote - Malta (Legend)", "Trader", "", REGLAGES) == "exclu"
    assert carrieres.classer_remote("Remote - US or Canada", "Trader", "", REGLAGES) == "exclu"
    assert carrieres.classer_remote("Remote", "Trader", "Applicants must be based in the UK.", REGLAGES) == "exclu"
    assert carrieres.classer_remote("Remote", "Trader", "Join our team.", REGLAGES) == "a_verifier"


def test_etranger_sur_site_ecarte():
    assert carrieres._vers_offre(_brut(lieu="London, England, United Kingdom"), GENIUS, CONFIG) is None


def test_etranger_remote_pays_a_verifier():
    o = carrieres._vers_offre(_brut(lieu="Remote", teletravail="total"), GENIUS, CONFIG)
    assert o.pays == "ETRANGER" and o.remarques == ["remote, pays à vérifier"]
    assert o.source == "Carrières Genius Sports"


def test_etranger_remote_reserve_a_un_pays_ecarte():
    assert carrieres._vers_offre(_brut(lieu="Remote - Norway", teletravail="total"), GENIUS, CONFIG) is None


def test_offre_en_france_gardee_meme_sur_site():
    o = carrieres._vers_offre(_brut(lieu="Paris", pays="FR"), GENIUS, CONFIG)
    assert o.pays == "FR" and not o.remarques


def test_offre_carriere_ancienne_gardee():
    from veille import filtres
    o = carrieres._vers_offre(_brut(titre="Trader paris sportifs", lieu="Paris", pays="FR", date="2025-08-06"),
                              GENIUS, CONFIG)
    assert [x.id for x in filtres.appliquer([o], CONFIG)] == [o.id]


class _FausseSession:
    def __init__(self, contenu):
        self.contenu = contenu

    def get(self, *a, **kw):
        session = self

        class R:
            status_code = 200
            content = session.contenu

            def raise_for_status(self):
                pass
        return R()


def test_teamtailor_rss():
    rss = b"""<?xml version="1.0"?><rss xmlns:tt="https://teamtailor.com/locations"><channel><item>
      <title>Trader H/F</title><description>&lt;p&gt;Paris sportifs&lt;/p&gt;</description>
      <pubDate>Thu, 03 Dec 2026 11:33:26 +0100</pubDate><link>https://pmu.teamtailor.com/jobs/1</link>
      <remoteStatus>hybrid</remoteStatus><guid>abc</guid>
      <tt:locations><tt:location><tt:city>Paris</tt:city><tt:country>France</tt:country></tt:location></tt:locations>
    </item></channel></rss>"""
    [b] = teamtailor.recuperer("pmu", _FausseSession(rss))
    assert b["titre"] == "Trader H/F" and b["date"] == "2026-12-03"
    assert b["lieu"] == "Paris, France" and b["teletravail"] == "hybride"
    assert b["description"] == "Paris sportifs"
