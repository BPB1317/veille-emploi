"""Greenhouse : API publique des job boards (boards-api.greenhouse.io)."""
import html

from ...texte import nettoyer_html

URL = "https://boards-api.greenhouse.io/v1/boards/{id}/jobs"


def recuperer(identifiant: str, session) -> list[dict]:
    r = session.get(URL.format(id=identifiant), params={"content": "true"}, timeout=30)
    r.raise_for_status()
    resultats = []
    for j in r.json().get("jobs", []):
        lieu = (j.get("location") or {}).get("name", "")
        resultats.append({
            "id": j["id"],
            "titre": j.get("title", ""),
            "lieu": lieu,
            "pays": "",                                   # déduit du lieu
            "teletravail": "total" if "remote" in lieu.lower() else "",
            "date": (j.get("first_published") or j.get("updated_at") or "")[:10],
            "url": j.get("absolute_url", ""),
            "description": nettoyer_html(html.unescape(j.get("content", ""))),  # HTML échappé
            "contrat": "",
        })
    return resultats
