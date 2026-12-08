"""JazzHR (pages applytojob.com) : flux XML public d'export des offres."""
import xml.etree.ElementTree as ET

from ...texte import nettoyer_html

URL = "https://app.jazz.co/feeds/export/jobs/{id}"


def recuperer(identifiant: str, session) -> list[dict]:
    r = session.get(URL.format(id=identifiant), timeout=30)
    r.raise_for_status()
    resultats = []
    for job in ET.fromstring(r.content).iter("job"):
        champ = lambda nom: (job.findtext(nom) or "").strip()
        if champ("status") and champ("status").lower() != "open":
            continue
        ville, pays = champ("city"), champ("country")
        resultats.append({
            "id": champ("id"),
            "titre": champ("title"),
            "lieu": ", ".join(x for x in (ville, pays) if x),
            "pays": pays,
            "teletravail": "",                # déduit du texte
            "date": "",                       # non fourni par le flux
            "url": champ("url"),
            "description": nettoyer_html(champ("description")),
            "contrat": champ("type"),
        })
    return resultats
