"""E-mail récapitulatif : les offres dont la note atteint le seuil (notation.seuil_alerte).

Envoyé depuis et vers GMAIL_ADRESSE (SMTP Gmail, mot de passe d'application).
Chaque offre n'est envoyée qu'une fois : la mémoire (data/seen.json) garde la marque
« alerte » sur ses id.
"""
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

SERVEUR_SMTP = "smtp.gmail.com"


def a_envoyer(offres, vues: dict, seuil: int) -> list:
    """Offres au-dessus du seuil dont aucun id n'a déjà fait l'objet d'une alerte."""
    choisies = [o for o in offres
                if o.note >= seuil and not any(vues.get(i, {}).get("alerte") for i in o.ids)]
    return sorted(choisies, key=lambda o: -o.note)


def marquer_envoyees(offres, vues: dict) -> None:
    for o in offres:
        for i in o.ids:
            if i in vues:
                vues[i]["alerte"] = True


def composer(offres, adresse: str, url_page: str) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = f"Veille emploi : {len(offres)} offre(s) à {min(o.note for o in offres)}/100 ou plus"
    msg["From"] = msg["To"] = adresse
    lignes, cartes = [], []
    for o in offres:
        lieu = " · ".join(x for x in (o.lieu, o.contrat) if x)
        lignes.append(f"[{o.note}/100] {o.titre} — {o.entreprise or '?'}\n  {lieu}\n  {o.url}\n")
        cartes.append(
            f'<p style="margin:0 0 14px"><b>{o.note}/100</b> · '
            f'<a href="{escape(o.url, quote=True)}">{escape(o.titre)}</a><br>'
            f'{escape(o.entreprise or "?")} · {escape(lieu)}</p>')
    msg.set_content("\n".join(lignes) + f"\nToutes les offres : {url_page}\n")
    msg.add_alternative(
        '<div style="font-family:sans-serif;font-size:15px">' + "".join(cartes)
        + f'<p><a href="{escape(url_page, quote=True)}">Voir toutes les offres</a></p></div>',
        subtype="html")
    return msg


def envoyer(offres, cles: dict, url_page: str) -> None:
    adresse, mdp = cles.get("GMAIL_ADRESSE"), cles.get("GMAIL_MOT_DE_PASSE_APPLI")
    if not (adresse and mdp):
        raise RuntimeError("GMAIL_ADRESSE / GMAIL_MOT_DE_PASSE_APPLI absents")
    with smtplib.SMTP_SSL(SERVEUR_SMTP, 465, context=ssl.create_default_context(), timeout=60) as smtp:
        try:
            smtp.login(adresse, mdp)
        except smtplib.SMTPAuthenticationError:
            raise RuntimeError("connexion Gmail refusée (mot de passe d'application à vérifier)") from None
        smtp.send_message(composer(offres, adresse, url_page))
