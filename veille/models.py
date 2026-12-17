"""L'objet commun à toutes les sources."""
from dataclasses import dataclass, field


@dataclass
class Offre:
    # --- champs communs demandés ---
    id: str                         # "<source>-<identifiant d'origine>"
    titre: str
    entreprise: str = ""
    lieu: str = ""
    teletravail: str = ""           # "total", "hybride" ou "" (non mentionné)
    contrat: str = ""               # "CDI", "CDD", "Intérim", "Indépendant"…
    salaire_min: float | None = None  # brut annuel en euros
    salaire_max: float | None = None
    date: str = ""                  # AAAA-MM-JJ (publication)
    source: str = ""                # source principale
    url: str = ""
    description_courte: str = ""

    # --- champs internes ---
    description: str = field(default="", repr=False)
    pays: str = "FR"
    lat: float | None = None
    lon: float | None = None
    duree_mois: float | None = None   # durée d'un CDD si connue
    zones_requete: set = field(default_factory=set)  # zones des recherches qui l'ont trouvée
    sources: list = field(default_factory=list)      # [{"source": ..., "url": ...}]
    cibles: list = field(default_factory=list)       # ["A", "B"…]
    zone: str = ""                    # étiquette de lieu pour la page
    note: int = 0                     # la meilleure des notes par piste
    notes: dict = field(default_factory=dict)        # {piste: {"note": 80, "detail": [...]}}
    nouveau: bool = False
    remarques: list = field(default_factory=list)
    sans_limite_date: bool = False                   # échappe au filtre de fraîcheur (pages carrières)
    absente_depuis: str = ""                         # jour où Adzuna l'a retirée (veille/reprise.py)
    ids: list = field(default_factory=list)          # tous les id fusionnés (doublons)
    detail_note: list = field(default_factory=list)  # ex. ["+20 intitulé exact", "-15 senior"]
    resume: dict = field(default_factory=dict)       # résumé Claude (veille/resume.py)

    def __post_init__(self):
        if not self.sources and self.source:
            self.sources = [{"source": self.source, "url": self.url}]
        if not self.ids:
            self.ids = [self.id]

    def vers_dict(self) -> dict:
        """Ce qui est envoyé à la page HTML (pas la description complète)."""
        return {
            "id": self.id, "titre": self.titre, "entreprise": self.entreprise,
            "lieu": self.lieu, "teletravail": self.teletravail, "contrat": self.contrat,
            "salaire_min": self.salaire_min, "salaire_max": self.salaire_max,
            "date": self.date, "source": self.source, "url": self.url,
            "description_courte": self.description_courte, "sources": self.sources,
            "cibles": self.cibles, "zone": self.zone, "note": self.note,
            "notes": self.notes,
            "nouveau": self.nouveau, "remarques": self.remarques,
            "absente_depuis": self.absente_depuis,
            "ids": self.ids, "detail_note": self.detail_note,
            "resume": {k: v for k, v in self.resume.items() if k not in ("fait_le", "envoye")},
        }
