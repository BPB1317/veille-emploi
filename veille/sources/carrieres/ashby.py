"""Ashby : API publique des job boards (api.ashbyhq.com/posting-api/job-board/{id})."""
URL = "https://api.ashbyhq.com/posting-api/job-board/{id}"
MODALITES = {"remote": "total", "hybrid": "hybride", "onsite": ""}
CONTRATS = {"fulltime": "CDI", "parttime": "Temps partiel", "contract": "CDD",
            "temporary": "CDD", "intern": "Stage"}


def recuperer(identifiant: str, session) -> list[dict]:
    r = session.get(URL.format(id=identifiant), timeout=30)
    r.raise_for_status()
    resultats = []
    for j in r.json().get("jobs", []):
        if j.get("isListed") is False:
            continue
        adresse = ((j.get("address") or {}).get("postalAddress") or {})
        modalite = (j.get("workplaceType") or "").lower()
        teletravail = MODALITES.get(modalite, "total" if j.get("isRemote") else "")
        lieu = j.get("location") or ""
        resultats.append({
            "id": j.get("id") or j.get("jobUrl"),
            "titre": j.get("title", ""),
            "lieu": ("Remote - " if teletravail == "total" and "remote" not in lieu.lower() else "") + lieu,
            "pays": adresse.get("addressCountry", ""),
            "teletravail": teletravail,
            "date": (j.get("publishedAt") or "")[:10],
            "url": j.get("jobUrl", ""),
            "description": j.get("descriptionPlain") or "",
            "contrat": CONTRATS.get((j.get("employmentType") or "").lower(), ""),
        })
    return resultats
