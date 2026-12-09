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


class _Reponse:
    def __init__(self, donnees, statut=200):
        self._d, self.status_code = donnees, statut

    def json(self):
        return self._d

    def raise_for_status(self):
        pass


class _Session:
    def __init__(self, reponses):
        self.reponses = reponses

    def get(self, url, **kw):
        for debut, donnees in self.reponses.items():
            if url.endswith(debut):
                return _Reponse(donnees)
        return _Reponse({}, 404)


def test_smartrecruiters():
    from veille.sources.carrieres import smartrecruiters
    liste = {"totalFound": 2, "content": [
        {"id": "1", "name": "Pricing Analyst", "releasedDate": "2026-12-01T10:00:00Z",
         "location": {"city": "Vienna", "country": "at", "remote": False},
         "typeOfEmployment": {"label": "Full-time"}},
        {"id": "2", "name": "Trader", "releasedDate": "2026-12-02T10:00:00Z",
         "location": {"city": "", "country": "", "remote": True}}]}
    detail = {"jobAd": {"sections": {"a": {"text": "<p>Open to EMEA</p>"}}}}
    bruts = smartrecruiters.recuperer("x", _Session({"/postings": liste, "/postings/2": detail}))
    assert bruts[0]["teletravail"] == "" and bruts[0]["contrat"] == "CDI" and bruts[0]["description"] == ""
    assert bruts[1]["teletravail"] == "total" and bruts[1]["lieu"].startswith("Remote")
    assert "EMEA" in bruts[1]["description"] and bruts[1]["url"].endswith("/x/2")


def test_ashby_modalite():
    from veille.sources.carrieres import ashby
    donnees = {"jobs": [
        {"id": "a", "title": "Trader", "location": "Sliema, Malta", "isRemote": True,
         "workplaceType": "Hybrid", "jobUrl": "https://jobs.ashbyhq.com/x/a", "publishedAt": "2026-12-01T00:00:00Z"},
        {"id": "b", "title": "Odds Compiler", "location": "Europe", "isRemote": True,
         "workplaceType": "Remote", "jobUrl": "https://jobs.ashbyhq.com/x/b"}]}
    bruts = ashby.recuperer("x", _Session({"/x": donnees}))
    assert bruts[0]["teletravail"] == "hybride"          # isRemote seul ne suffit pas
    assert bruts[1]["teletravail"] == "total" and bruts[1]["lieu"] == "Remote - Europe"
    o = carrieres._vers_offre(bruts[1], {"nom": "LeoVegas", "plateforme": "ashby", "id": "x"}, CONFIG)
    assert o is not None and not o.remarques
