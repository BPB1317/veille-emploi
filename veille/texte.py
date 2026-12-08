"""Outils texte : normalisation (sans accents, minuscules) et recherche de mots entiers."""
import html
import re
import unicodedata

# "(e)", "(ne)", "·e"… des intitulés inclusifs : "Chargé(e) de pricing" → "Chargé de pricing"
_INCLUSIF = re.compile(r"\((e|ne|se|euse|rice|trice)\)|[·.](e|ne)\b", re.IGNORECASE)
_BALISES = re.compile(r"<[^>]+>")


def nettoyer_html(texte: str) -> str:
    """Retire les balises HTML et décode les entités (&amp; → &)."""
    return " ".join(html.unescape(_BALISES.sub(" ", texte or "")).split())


def normaliser(texte: str) -> str:
    """'Chargé(e) de Pricing H/F' → 'charge de pricing h f'."""
    t = _INCLUSIF.sub("", texte or "")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


def contient(texte_normalise: str, phrase: str) -> bool:
    """Vrai si la phrase apparaît en mots entiers dans le texte (déjà normalisé)."""
    p = normaliser(phrase)
    return bool(p) and f" {p} " in f" {texte_normalise} "


def contient_une(texte_normalise: str, phrases) -> bool:
    return any(contient(texte_normalise, p) for p in phrases or [])


def resume(texte: str, longueur: int = 300) -> str:
    """Début du texte, coupé proprement sur un mot."""
    t = nettoyer_html(texte)
    if len(t) <= longueur:
        return t
    return t[:longueur].rsplit(" ", 1)[0] + "…"
