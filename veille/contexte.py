"""Contexte d'exécution partagé par les sources : config, clés, erreurs, journal."""
from dataclasses import dataclass, field


@dataclass
class Contexte:
    config: dict
    cles: dict
    jours: int                      # fraîcheur demandée aux API
    erreurs: list = field(default_factory=list)   # [{"source": ..., "message": ...}]
    journal: list = field(default_factory=list)   # lignes de suivi (comptages)

    def masquer(self, texte: str) -> str:
        """Remplace toute valeur de clé par *** (sécurité : jamais de clé dans un message)."""
        texte = str(texte)
        for valeur in self.cles.values():
            if valeur and len(valeur) >= 4:
                texte = texte.replace(valeur, "***")
        return texte

    def erreur(self, source: str, message) -> None:
        if isinstance(message, BaseException):
            message = f"{type(message).__name__} : {message}"
        message = self.masquer(message)[:400]
        self.erreurs.append({"source": source, "message": message})
        print(f"  [ERREUR] {source} : {message}")

    def noter(self, ligne: str) -> None:
        ligne = self.masquer(ligne)
        self.journal.append(ligne)
        print(f"  {ligne}")
