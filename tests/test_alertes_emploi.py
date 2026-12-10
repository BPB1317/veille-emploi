from veille.sources import alertes_emploi as ae

HELLOWORK = """<html><head><style>.x{}</style></head><body><table>
<tr><td>Hello Kevin !</td></tr><tr><td>2 nouvelles offres</td></tr>
<tr><td><a href="https://emails.hellowork.com/clic/SECRET-UUID/3/abc">Chargé de Pricing H/F</a></td></tr>
<tr><td>Opteven</td></tr><tr><td>Super recruteur</td></tr>
<tr><td><a>Villeurbanne - 69</a></td><td><a>CDI</a></td><td><a>38 000 - 45 000 € / an</a></td></tr>
<tr><td><a href="https://emails.hellowork.com/clic/SECRET-UUID/5/def">Voir l’offre</a></td></tr>
<tr><td><a href="https://emails.hellowork.com/clic/SECRET-UUID/6/ghi">Revenue Manager H/F</a></td></tr>
<tr><td>Hôtel Exemple</td></tr><tr><td><a>Lyon 2e - 69</a></td><td><a>CDD</a></td></tr>
<tr><td><a href="https://emails.hellowork.com/clic/SECRET-UUID/8/jkl">Voir l’offre</a></td></tr>
<tr><td><a href="https://emails.hellowork.com/clic/SECRET-UUID/10/m">Voir toutes les offres</a></td></tr>
</table></body></html>"""

APEC = """<table><tr><td>57 offres correspondent à votre recherche</td></tr>
<tr><td><a href="https://neomarket.diffusion.apec.fr/r/SECRET">Pricing Analyst F/H</a></td></tr>
<tr><td><a href="https://neomarket.diffusion.apec.fr/r/SECRET">SYSCO</a></td></tr>
<tr><td><a href="https://neomarket.diffusion.apec.fr/r/SECRET">CDI • </a><a href="https://neomarket.diffusion.apec.fr/r/SECRET">Lyon 03 - 69</a></td></tr>
</table>"""


def test_hellowork():
    offres = ae.lire_hellowork(HELLOWORK)
    assert [(o["titre"], o["entreprise"], o["lieu"], o["contrat"]) for o in offres] == [
        ("Chargé de Pricing H/F", "Opteven", "Villeurbanne - 69", "CDI"),
        ("Revenue Manager H/F", "Hôtel Exemple", "Lyon 2e - 69", "CDD")]
    assert offres[0]["salaire"] == (38000, 45000)


def test_apec():
    offres = ae.lire_apec(APEC)
    assert offres == [{"titre": "Pricing Analyst F/H", "entreprise": "SYSCO", "lieu": "Lyon 03 - 69",
                       "contrat": "CDI", "salaire": (None, None)}]


def test_liens_publics_sans_suivi():
    for lire, (source, _, lien) in ((ae.lire_hellowork, ae.LECTEURS["hellowork.com"]),
                                    (ae.lire_apec, ae.LECTEURS["apec.fr"])):
        o = ae.vers_offre(lire(HELLOWORK if lire is ae.lire_hellowork else APEC)[0], source, lien, "2026-12-09")
        assert o.url.startswith(("https://www.hellowork.com/", "https://www.apec.fr/"))
        assert "SECRET" not in o.url and "clic" not in o.url and "neomarket" not in o.url
        assert o.id == ae.vers_offre(lire(HELLOWORK if lire is ae.lire_hellowork else APEC)[0],
                                     source, lien, "2026-12-10").id      # id stable d'un jour à l'autre


def test_expediteurs():
    assert ae._lecteur("notification@emails.hellowork.com")[0] == "HelloWork (alerte)"
    assert ae._lecteur("offres@diffusion.apec.fr")[0] == "APEC (alerte)"
    assert ae._lecteur("candidatures@indeed.com") is None


WTTJ = """<html><body>
<p>9 nouveaux jobs pour vos entreprises favorites</p>
<a href="https://t.welcometothejungle.com/c/SECRET1">Sysco France</a>
<a href="https://t.welcometothejungle.com/c/SECRET2">Voir le profil</a>
<p>Un nouveau job</p>
<table><tr><td><a href="https://t.welcometothejungle.com/c/SECRET3">Sysco France</a></td></tr>
<tr><td><a href="https://t.welcometothejungle.com/c/SECRET4">Contrôleur de gestion FP&amp;A H/F</a></td></tr>
<tr><td>CDI - Paris</td></tr></table>
<a href="https://t.welcometothejungle.com/c/SECRET5">Gérer mes notifications</a>
</body></html>"""


def test_lire_wttj():
    from veille.sources.alertes_emploi import lien_wttj, lire_wttj, _lecteur
    offres = lire_wttj(WTTJ)
    assert offres == [{"titre": "Contrôleur de gestion FP&A H/F", "entreprise": "Sysco France",
                       "lieu": "Paris", "contrat": "CDI", "salaire": (None, None)}]
    lien = lien_wttj(offres[0])
    assert lien.startswith("https://www.welcometothejungle.com/fr/jobs?") and "SECRET" not in lien
    assert _lecteur("alerts@welcometothejungle.com")[0] == "WTTJ (alerte)"
