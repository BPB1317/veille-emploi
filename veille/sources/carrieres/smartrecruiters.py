"""SmartRecruiters : API publique des offres (api.smartrecruiters.com/v1/companies/{id}/postings).

La liste ne contient pas la description : elle n'est demandée (un appel par offre) que pour
les offres en France ou en télétravail, les seules qui peuvent être retenues.
"""
from ...texte import nettoyer_html

URL = "https://api.smartrecruiters.com/v1/companies/{id}/postings"
CONTRATS = {"full-time": "CDI", "permanent": "CDI", "temporary": "CDD", "contract": "CDD",
            "part-time": "Temps partiel", "intern": "Stage", "internship": "Stage"}


def _description(session, identifiant: str, offre_id: str) -> str:
    r = session.get(f"{URL.format(id=identifiant)}/{offre_id}", timeout=30)
    if r.status_code != 200:
        return ""
    sections = ((r.json().get("jobAd") or {}).get("sections") or {}).values()
    return nettoyer_html(" ".join(s.get("text", "") for s in sections if isinstance(s, dict)))


def recuperer(identifiant: str, session) -> list[dict]:
    resultats, decalage = [], 0
    while True:
        r = session.get(URL.format(id=identifiant), params={"limit": 100, "offset": decalage}, timeout=30)
        r.raise_for_status()
        donnees = r.json()
        for p in donnees.get("content", []):
            lieu = p.get("location") or {}
            pays = (lieu.get("country") or "").lower()
            remote = bool(lieu.get("remote"))
            texte_lieu = lieu.get("fullLocation") or ", ".join(
                x for x in (lieu.get("city"), lieu.get("region"), pays.upper()) if x)
            contrat = (p.get("typeOfEmployment") or {}).get("label", "")
            resultats.append({
                "id": p["id"],
                "titre": p.get("name", ""),
                "lieu": ("Remote - " if remote else "") + texte_lieu,
                "pays": "France" if pays == "fr" else (pays or ""),
                "teletravail": "total" if remote else "",
                "date": (p.get("releasedDate") or "")[:10],
                "url": f"https://jobs.smartrecruiters.com/{identifiant}/{p['id']}",
                "description": _description(session, identifiant, p["id"]) if (remote or pays == "fr") else "",
                "contrat": CONTRATS.get(contrat.lower(), contrat),
            })
        decalage += 100
        if decalage >= donnees.get("totalFound", 0) or not donnees.get("content"):
            break
    return resultats
