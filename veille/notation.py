"""Note de pertinence sur 100, une par piste (notation.pistes).

Toutes les pondérations sont dans config.yaml (section notation)."""
from .filtres import entreprise_dans
from .texte import contient, normaliser


def _intitule_exact(titre_norm: str, config) -> str:
    """Le plus long intitulé précis (hors intitules_larges) trouvé dans le titre, ou ''."""
    trouves = [i for c in config["cibles"].values() for i in c["intitules"] if contient(titre_norm, i)]
    return max(trouves, key=len, default="")


def _calculer(offre, config, n: dict) -> tuple[int, list]:
    """(note, détail) selon les réglages `n`."""
    note, detail = n["base"], []

    def ajouter(points, raison):
        nonlocal note
        note += points
        detail.append(f"{points:+d} {raison}")

    titre = normaliser(offre.titre)
    exact = _intitule_exact(titre, config)
    if exact:
        ajouter(n["intitule_exact"], f"intitulé « {exact} »")
    if entreprise_dans(offre.entreprise, config.get("entreprises_cibles")):
        ajouter(n["entreprise_cible"], "entreprise ciblée")
    if offre.teletravail == "total":
        ajouter(n["teletravail_total"], "télétravail total")
    elif offre.teletravail == "hybride":
        ajouter(n["teletravail_hybride"], "hybride")
    elif n.get("teletravail_absent"):
        ajouter(n["teletravail_absent"], "télétravail non mentionné")
    salaire = max(offre.salaire_min or 0, offre.salaire_max or 0)
    if n["salaire"] and salaire >= n["salaire_seuil"]:
        ajouter(n["salaire"], f"salaire ≥ {n['salaire_seuil'] // 1000} k€")
    if offre.zone in n.get("lieux_preferes", []):
        ajouter(n["lieu_prefere"], offre.zone)
    if offre.zone in n.get("malus_lieux", {}):
        ajouter(n["malus_lieux"][offre.zone], offre.zone)

    bonus = [(points, code) for code, points in n.get("bonus_cibles", {}).items() if code in offre.cibles]
    if bonus:
        points, code = max(bonus)
        if points:
            ajouter(points, config["cibles"][code]["nom"])
    for contrat, points in n.get("contrats", {}).items():
        if offre.contrat.startswith(contrat):
            ajouter(points, contrat)
    texte = normaliser(offre.description)
    for mot, points in n.get("mots_bonus", {}).items():
        if contient(texte, mot):
            ajouter(points, mot.upper())

    # Séniorité : on retire d'abord l'intitulé ciblé ("revenue manager" n'est pas pénalisé)
    reste = f" {titre} ".replace(f" {normaliser(exact)} ", " ") if exact else titre
    mots = [m for m in n.get("mots_seniorite", []) if contient(reste, m)]
    if mots:
        ajouter(n["seniorite"], mots[0])

    if offre.contrat.startswith("CDD") and offre.duree_mois is not None and offre.duree_mois < n["cdd_court_mois"]:
        ajouter(n["cdd_court"], f"CDD {offre.duree_mois:g} mois")

    return max(0, min(100, note)), detail


def noter(offre, config) -> int:
    """Une note par piste ; offre.note est la meilleure. Sans piste : une seule note."""
    n = config["notation"]
    offre.notes = {}
    for code, piste in (n.get("pistes") or {}).items():
        note, detail = _calculer(offre, config, {**n, **piste})
        offre.notes[code] = {"note": note, "detail": detail}
    if offre.notes:
        meilleure = max(offre.notes.values(), key=lambda x: x["note"])
        offre.note, offre.detail_note = meilleure["note"], meilleure["detail"]
    else:
        offre.note, offre.detail_note = _calculer(offre, config, n)
    return offre.note


def assez_bien_notees(offres, config) -> list:
    """Écarte les offres sous la note minimale de leur lieu (notation.note_min_lieux)."""
    seuils = config["notation"].get("note_min_lieux", {})
    return [o for o in offres if o.note >= seuils.get(o.zone, 0)]


def noter_tout(offres, config) -> None:
    for o in offres:
        noter(o, config)
