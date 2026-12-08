"""Teamtailor : flux RSS public (https://<id>.teamtailor.com/jobs.rss)."""
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from ...texte import nettoyer_html

URL = "https://{id}.teamtailor.com/jobs.rss"
TELETRAVAIL = {"fully": "total", "hybrid": "hybride", "temporary": "hybride", "none": ""}


def _texte(element, nom_local: str) -> str:
    """Texte du premier descendant portant ce nom, quel que soit son espace de noms (tt:city…)."""
    for e in element.iter():
        if e.tag.split("}")[-1] == nom_local:
            return (e.text or "").strip()
    return ""


def recuperer(identifiant: str, session) -> list[dict]:
    r = session.get(URL.format(id=identifiant), timeout=30, allow_redirects=False)
    r.raise_for_status()
    resultats = []
    for item in ET.fromstring(r.content).iter("item"):
        date = _texte(item, "pubDate")
        try:
            date = parsedate_to_datetime(date).date().isoformat() if date else ""
        except (TypeError, ValueError):
            date = ""
        ville, pays = _texte(item, "city"), _texte(item, "country")
        resultats.append({
            "id": _texte(item, "guid") or _texte(item, "link"),
            "titre": _texte(item, "title"),
            "lieu": ", ".join(x for x in (ville, pays) if x),
            "pays": pays,
            "teletravail": TELETRAVAIL.get(_texte(item, "remoteStatus").lower(), ""),
            "date": date,
            "url": _texte(item, "link"),
            "description": nettoyer_html(_texte(item, "description")),
            "contrat": "",
        })
    return resultats
