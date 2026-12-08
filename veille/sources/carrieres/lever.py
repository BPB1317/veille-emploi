"""Lever : API publique des offres (api.lever.co, ou api.eu.lever.co pour les comptes européens)."""
from datetime import datetime, timezone

URLS = ["https://api.lever.co/v0/postings/{id}", "https://api.eu.lever.co/v0/postings/{id}"]
# Recherche par fragment ("Permanent contract" → CDI), dans cet ordre
CONTRATS = [("intern", "Stage"), ("stage", "Stage"), ("apprentice", "Alternance"), ("alternance", "Alternance"),
            ("fixed", "CDD"), ("cdd", "CDD"), ("temporary", "CDD"), ("permanent", "CDI"), ("cdi", "CDI"),
            ("freelance", "Indépendant")]


def _contrat(engagement: str) -> str:
    bas = engagement.lower()
    return next((valeur for fragment, valeur in CONTRATS if fragment in bas), engagement)
TELETRAVAIL = {"remote": "total", "hybrid": "hybride", "onsite": ""}


def recuperer(identifiant: str, session) -> list[dict]:
    postes = None
    for url in URLS:
        r = session.get(url.format(id=identifiant), params={"mode": "json"}, timeout=30)
        if r.status_code == 200:
            postes = r.json()
            break
    if postes is None:
        raise RuntimeError("compte Lever introuvable (ni US ni UE)")
    resultats = []
    for p in postes:
        cat = p.get("categories") or {}
        engagement = (cat.get("commitment") or "").strip()
        cree = p.get("createdAt")
        resultats.append({
            "id": p["id"],
            "titre": p.get("text", ""),
            "lieu": cat.get("location", ""),
            "pays": p.get("country", ""),
            "teletravail": TELETRAVAIL.get(p.get("workplaceType", ""), ""),
            "date": datetime.fromtimestamp(cree / 1000, timezone.utc).date().isoformat() if cree else "",
            "url": p.get("hostedUrl", ""),
            "description": p.get("descriptionPlain", ""),
            "contrat": _contrat(engagement),
        })
    return resultats
