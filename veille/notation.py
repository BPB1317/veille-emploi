"""Note de pertinence sur 100, une par piste (notation.pistes).

Toutes les pondérations sont dans config.yaml (section notation)."""
import re

from .filtres import entreprise_dans
from .texte import contient, contient_une, normaliser


def _intitule_exact(titre_norm: str, config, n: dict) -> str:
    """Le plus long intitulé précis trouvé dans le titre, ou '' : ceux de la piste si elle en a,
    sinon ceux des cibles (hors intitules_larges)."""
    precis = n.get("intitules") or [i for c in config["cibles"].values() for i in c["intitules"]]
    trouves = [i for i in precis if contient(titre_norm, i)]
    return max(trouves, key=len, default="")


def texte_connu(offre) -> str:
    """Tout ce qu'on sait de l'annonce : intitulé, description (souvent tronquée) et résumé."""
    r = offre.resume or {}
    return ". ".join([offre.titre, offre.description or offre.description_courte, r.get("enjeu", ""),
                      *r.get("missions", []), *r.get("profil", []), *r.get("a_savoir", [])])


def alertes(offre, config) -> list[str]:
    """Étiquettes d'avertissement (section alertes de config.yaml)."""
    regles, trouvees = config.get("alertes") or {}, []
    profil = [normaliser(x) for x in (offre.resume or {}).get("profil", [])]
    phrases = [normaliser(x) for x in re.split(r"[.;!?\n•]", texte_connu(offre))]
    for regle in regles.values():
        if regle.get("employeurs"):
            ok = entreprise_dans(offre.entreprise, regle["employeurs"])
        elif regle.get("mots"):
            def convient(p, avec):
                return (contient_une(p, regle["mots"]) and not contient_une(p, regle.get("sauf"))
                        and (not avec or contient_une(p, avec)))
            ok = any(convient(p, regle.get("avec")) for p in phrases)
            if regle.get("profil_suffit"):      # un outil cité au profil du résumé, sans « (atout) », est demandé
                ok = ok or any(convient(p, None) for p in profil)
        else:
            continue                            # republication : voir memoire.marquer_nouveautes
        if ok:
            trouvees.append(regle["texte"])
    return trouvees


def etiqueter(offre, config) -> None:
    """Ajoute les étiquettes d'avertissement aux remarques, sans doublon."""
    offre.remarques = list(dict.fromkeys([*offre.remarques, *alertes(offre, config)]))


def _calculer(offre, config, n: dict) -> tuple[int, list]:
    """(note, détail) selon les réglages `n`."""
    note, detail = n["base"], []

    def ajouter(points, raison):
        nonlocal note
        note += points
        detail.append(f"{points:+d} {raison}")

    titre = normaliser(offre.titre)
    exact = _intitule_exact(titre, config, n)
    if exact:
        ajouter(n["intitule_exact"], f"intitulé « {exact} »")
    if n.get("structure") and entreprise_dans(offre.entreprise, n.get("structures")):
        ajouter(n["structure"], "grande structure")
    if n["entreprise_cible"] and entreprise_dans(offre.entreprise, config.get("entreprises_cibles")):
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
    if 1000 < salaire < n.get("salaire_plancher", 0):   # moins de 1000 : donnée erronée
        ajouter(n["sous_plancher"], f"salaire < {n['salaire_plancher'] // 1000} k€")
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
    texte = normaliser(texte_connu(offre))
    for cle, plafond in (("mots_bonus", n.get("mots_bonus_max", 100)), ("mots_malus", n.get("mots_malus_max", -100))):
        trouves = {str(m): p for m, p in (n.get(cle) or {}).items() if contient(texte, str(m))}
        if trouves:
            total = sum(trouves.values())
            ajouter(min(total, plafond) if plafond > 0 else max(total, plafond), ", ".join(trouves))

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
