"""
Commandes de gestion des emprunts, lancées par `flask` depuis le serveur.

    flask --app <application> emprunts relancer             # liste les rappels, n'envoie rien
    flask --app <application> emprunts relancer --envoyer

<application> est celle de l'installation (sat_biblio_server.app en développement, wsgi.py en
production). La commande ne garde pas trace des envois : la lancer une fois par semaine (cron), sinon
les emprunteurs reçoivent plusieurs fois le même rappel. Avec un autre rythme, donner à --jours le
nombre de jours entre deux passages : chaque emprunteur est alors prévenu une fois avant l'échéance.
"""
import datetime
import logging

import click
from flask.cli import AppGroup

emprunts_cli = AppGroup("emprunts", help="Gestion des emprunts.")


@emprunts_cli.command("relancer")
@click.option("--envoyer", is_flag=True, help="Envoyer les e-mails (sinon, seulement les lister).")
@click.option("--jours", default=7, show_default=True, type=click.IntRange(min=0),
              help="Prévenir aussi les emprunteurs dont l'échéance tombe dans ce nombre de jours.")
def relancer(envoyer: bool, jours: int):
    """Rappelle aux emprunteurs les livres en retard ou bientôt attendus."""
    from sat_biblio_server.database.books_2023 import EmpruntLivre2023DB, aujourd_hui
    from sat_biblio_server.managers.mail_manager import send_borrowing_soon_finished, send_late_borrowing

    jour = aujourd_hui()
    emprunts = (EmpruntLivre2023DB.query
                .filter(EmpruntLivre2023DB.rendu.isnot(True),
                        EmpruntLivre2023DB.date_retour_prevu <= jour + datetime.timedelta(days=jours))
                .order_by(EmpruntLivre2023DB.date_retour_prevu, EmpruntLivre2023DB.id)
                .all())
    envoyes = echecs = 0
    for emprunt in emprunts:
        # Même règle que dans l'interface : en retard dès le jour de la date prévue.
        en_retard = emprunt.date_retour_prevu <= jour
        etat = "en retard" if en_retard else "bientôt attendu"
        ligne = f"Emprunt {emprunt.id}, {etat} (retour prévu le {emprunt.date_retour_prevu:%d/%m/%Y})"
        if not (emprunt.emprunteur and emprunt.enregistrement and emprunt.enregistrement.reference):
            echecs += 1
            click.echo(f"{ligne} : emprunteur ou ouvrage introuvable, à vérifier.", err=True)
            continue
        if not envoyer:
            click.echo(f"{ligne} : {emprunt.emprunteur.email}")
            continue
        envoi = send_late_borrowing if en_retard else send_borrowing_soon_finished
        try:
            reussi = envoi(emprunt.emprunteur, emprunt.enregistrement.reference, emprunt)
        except Exception:  # un envoi qui échoue ne doit pas empêcher les suivants
            logging.exception("Rappel de l'emprunt %s non envoyé", emprunt.id)
            reussi = False
        envoyes += reussi
        echecs += not reussi
        click.echo(f"{ligne} : {'rappel envoyé' if reussi else 'ÉCHEC'}")

    if envoyer:
        click.echo(f"{envoyes} rappel(s) envoyé(s), {echecs} échec(s).")
    else:
        click.echo("Rien n'a été envoyé : relancer avec --envoyer.")
    if echecs:
        raise SystemExit(1)
