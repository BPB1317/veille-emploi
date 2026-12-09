"""Lecture de mes e-mails d'alerte dans Gmail (IMAP), en lecture seule.

La boîte est ouverte avec readonly=True et les messages lus avec BODY.PEEK :
rien n'est supprimé, déplacé ni marqué comme lu.
"""
import email
import imaplib
from datetime import date, timedelta
from email.utils import parsedate_to_datetime

SERVEUR_IMAP = "imap.gmail.com"


def lire_messages(cles: dict, libelle: str, jours: int, expediteur: str | None = None) -> list:
    """Renvoie [(message, 'AAAA-MM-JJ')] des e-mails du libellé reçus depuis `jours` jours."""
    adresse, mdp = cles.get("GMAIL_ADRESSE"), cles.get("GMAIL_MOT_DE_PASSE_APPLI")
    if not (adresse and mdp):
        raise RuntimeError("GMAIL_ADRESSE / GMAIL_MOT_DE_PASSE_APPLI absents")
    critere = ["SINCE", (date.today() - timedelta(days=jours)).strftime("%d-%b-%Y")]
    if expediteur:
        critere += ["FROM", f'"{expediteur}"']
    messages = []
    imap = imaplib.IMAP4_SSL(SERVEUR_IMAP, 993, timeout=60)
    try:
        try:
            imap.login(adresse, mdp)
        except imaplib.IMAP4.error:
            raise RuntimeError("connexion Gmail refusée (mot de passe d'application à vérifier)") from None
        typ, _ = imap.select(f'"{libelle}"', readonly=True)
        if typ != "OK":
            raise RuntimeError(f"libellé Gmail « {libelle} » introuvable")
        typ, donnees = imap.search(None, *critere)
        for numero in (donnees[0].split() if typ == "OK" else []):
            typ, d = imap.fetch(numero, "(BODY.PEEK[])")
            if typ != "OK" or not d or not isinstance(d[0], tuple):
                continue
            msg = email.message_from_bytes(d[0][1])
            try:
                jour = parsedate_to_datetime(msg["Date"]).date().isoformat()
            except (TypeError, ValueError):
                jour = date.today().isoformat()
            messages.append((msg, jour))
    finally:
        try:
            imap.logout()
        except Exception:
            pass
    return messages


def partie(msg, type_mime: str) -> str:
    """Contenu décodé de la première partie du type demandé (text/plain, text/html), ou ''."""
    for p in msg.walk():
        if p.get_content_type() == type_mime:
            brut = p.get_payload(decode=True) or b""
            return brut.decode(p.get_content_charset() or "utf-8", "replace")
    return ""
