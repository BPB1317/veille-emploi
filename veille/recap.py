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


RUBRIQUES = (("Missions", "missions"), ("Profil", "profil"), ("À savoir", "a_savoir"))


def resume_texte(r: dict) -> str:
    if not r:
        return ""
    lignes = [f"  🏢 {r['entreprise']}", f"  🎯 {r['enjeu']}"]
    for titre, cle in RUBRIQUES:
        if r.get(cle):
            lignes.append(f"  {titre} :")
            lignes += [f"   • {x}" for x in r[cle]]
    if r.get("extrait"):
        lignes.append("  (résumé fait à partir d'un extrait de l'annonce)")
    if r.get("lien"):
        lignes.append(f"  Annonce complète : {r['lien']}")
    return "\n".join(lignes) + "\n"


def resume_html(r: dict) -> str:
    if not r:
        return ""
    morceaux = [f'<div style="margin:6px 0 0;color:#444">🏢 {escape(r["entreprise"])}</div>',
                f'<div style="margin:2px 0 4px"><b>🎯 {escape(r["enjeu"])}</b></div>']
    for titre, cle in RUBRIQUES:
        if r.get(cle):
            puces = "".join(f"<li>{escape(x)}</li>" for x in r[cle])
            morceaux.append(f'<div style="font-size:13px;color:#666">{titre}</div>'
                            f'<ul style="margin:2px 0 6px;padding-left:20px">{puces}</ul>')
    if r.get("extrait"):
        morceaux.append('<div style="font-size:12px;color:#888">'
                        "Résumé fait à partir d'un extrait de l'annonce.</div>")
    if r.get("lien"):
        morceaux.append(f'<div style="font-size:13px"><a href="{escape(r["lien"], quote=True)}">'
                        "Annonce complète</a></div>")
    return "".join(morceaux)


def composer(offres, adresse: str, url_page: str, sujet: str | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = sujet or f"Veille emploi : {len(offres)} offre(s) à {min(o.note for o in offres)}/100 ou plus"
    msg["From"] = msg["To"] = adresse
    lignes, cartes = [], []
    for o in offres:
        lieu = " · ".join(x for x in (o.lieu, o.contrat) if x)
        lignes.append(f"[{o.note}/100] {o.titre} — {o.entreprise or '?'}\n  {lieu}\n"
                      f"{resume_texte(o.resume)}  {o.url}\n")
        cartes.append(
            '<div style="margin:0 0 22px;padding-bottom:14px;border-bottom:1px solid #ddd">'
            f'<b>{o.note}/100</b> · '
            f'<a href="{escape(o.url, quote=True)}">{escape(o.titre)}</a><br>'
            f'{escape(o.entreprise or "?")} · {escape(lieu)}{resume_html(o.resume)}</div>')
    msg.set_content("\n".join(lignes) + f"\nToutes les offres : {url_page}\n")
    msg.add_alternative(
        '<div style="font-family:sans-serif;font-size:15px">' + "".join(cartes)
        + f'<p><a href="{escape(url_page, quote=True)}">Voir toutes les offres</a></p></div>',
        subtype="html")
    return msg


def envoyer(offres, cles: dict, url_page: str, sujet: str | None = None) -> None:
    adresse, mdp = cles.get("GMAIL_ADRESSE"), cles.get("GMAIL_MOT_DE_PASSE_APPLI")
    if not (adresse and mdp):
        raise RuntimeError("GMAIL_ADRESSE / GMAIL_MOT_DE_PASSE_APPLI absents")
    with smtplib.SMTP_SSL(SERVEUR_SMTP, 465, context=ssl.create_default_context(), timeout=60) as smtp:
        try:
            smtp.login(adresse, mdp)
        except smtplib.SMTPAuthenticationError:
            raise RuntimeError("connexion Gmail refusée (mot de passe d'application à vérifier)") from None
        smtp.send_message(composer(offres, adresse, url_page, sujet))
