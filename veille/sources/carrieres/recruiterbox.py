"""Trakstar Hire / Recruiterbox : API publique du widget d'offres (jsapi.recruiterbox.com)."""
from ...texte import nettoyer_html

URL = "https://jsapi.recruiterbox.com/v1/openings"
TAILLE = 20


def recuperer(identifiant: str, session) -> list[dict]:
    resultats, debut = [], 0
    while True:
        r = session.get(URL, params={"client_name": identifiant, "limit": TAILLE, "offset": debut}, timeout=30)
        r.raise_for_status()
        donnees = r.json()
        for o in donnees.get("objects", []):
            lieu = o.get("location") or {}
            resultats.append({
                "id": o["id"],
                "titre": o.get("title", ""),
                "lieu": ", ".join(x for x in (lieu.get("city"), lieu.get("country")) if x),
                "pays": lieu.get("country") or "",
                "teletravail": "total" if o.get("allows_remote") else "",
                "date": "",                   # non fourni par l'API
                "url": o.get("hosted_url", ""),
                "description": nettoyer_html(o.get("description", "")),
                "contrat": "",
            })
        debut += TAILLE
        if debut >= donnees.get("meta", {}).get("total", 0) or debut >= 200:
            break
    return resultats
