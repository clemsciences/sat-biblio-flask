"""
Envoi automatique de la lettre d'information du mois précédent, lancé par `flask` depuis le serveur.

    flask --app app_server lettre envoyer             # liste les destinataires, n'envoie rien
    flask --app app_server lettre envoyer --envoyer

(En développement : --app sat_biblio_server.app.)

Rien ne part tant que l'envoi n'est pas activé sur la page « Lettre d'information ». Chacun ne reçoit la
lettre d'un mois qu'une fois : la commande peut passer plusieurs jours de suite, et ne reprend que ce qui
n'est pas parti. Le cron de production est installé par playbooks/newsletter-cron.yaml.
"""
import datetime
import logging

import click
import requests
from flask.cli import AppGroup

lettre_cli = AppGroup("lettre", help="Lettre d'information mensuelle.")


@lettre_cli.command("envoyer")
@click.option("--envoyer", "confirme", is_flag=True,
              help="Envoyer les e-mails (sinon, seulement lister les destinataires).")
def envoyer(confirme: bool):
    """Envoie la lettre du mois précédent, sans mot d'introduction."""
    from sat_biblio_server.database.lettre_information import lettre_active
    from sat_biblio_server.managers import lettre_information as li
    from sat_biblio_server.managers.notes_de_version import notes_du_mois, telecharger_versions

    active = lettre_active()
    if confirme and not active:
        click.echo("Envoi de la lettre désactivé dans SAT-Biblio : rien n'a été envoyé.")
        return

    mois = f"{li.aujourd_hui().replace(day=1) - datetime.timedelta(days=1):%Y-%m}"
    try:
        versions = notes_du_mois(telecharger_versions(), mois)
    except (requests.RequestException, ValueError):
        # Une lettre partie sans les notes ne pourrait plus être complétée : mieux vaut réessayer demain.
        logging.exception("Notes de version non chargées")
        click.echo("Notes de version introuvables sur GitHub : rien n'a été envoyé.", err=True)
        raise SystemExit(1)
    lettre = li.Lettre(mois, versions=versions)

    if confirme:
        envoyes, echecs = li.envoyer(lettre)
        click.echo(f"{lettre.titre} : {envoyes} lettre(s) envoyée(s), {echecs} échec(s).")
        if echecs:
            raise SystemExit(1)
        return

    destinataires = li.destinataires_de(lettre)
    click.echo(f"{lettre.titre} : {len(destinataires)} lettre(s) à envoyer.")
    for user in destinataires:
        click.echo(f"  {user.email}")
    click.echo("Rien n'a été envoyé : relancer avec --envoyer.")
    if not active:
        click.echo("L'envoi est désactivé dans SAT-Biblio : --envoyer n'enverra rien non plus.")
