"""
Commandes de gestion des emprunts, lancées par `flask` depuis le serveur.

    flask --app app_server emprunts relancer             # liste les rappels, n'envoie rien
    flask --app app_server emprunts relancer --envoyer

(En développement : --app sat_biblio_server.app.)

La date du dernier rappel est gardée sur l'emprunt : la commande peut passer tous les jours sans
envoyer de doublon, et un passage manqué est rattrapé au suivant. Le cron de production est installé
par playbooks/loan-reminders-cron.yaml.
"""
import datetime
import logging

import click
from flask.cli import AppGroup

emprunts_cli = AppGroup("emprunts", help="Gestion des emprunts.")


def rappel_a_envoyer(emprunt, jour: datetime.date, avance: int, intervalle: int):
    """
    "bientôt" : une seule fois, dans les `avance` jours qui précèdent l'échéance (jour compris).
    "retard" : dès le lendemain de l'échéance, puis tous les `intervalle` jours.
    None : rien à envoyer aujourd'hui.
    """
    echeance, dernier = emprunt.date_retour_prevu, emprunt.date_dernier_rappel
    if jour > echeance:
        premier_du_retard = dernier is None or dernier <= echeance
        return "retard" if premier_du_retard or (jour - dernier).days >= intervalle else None
    debut = echeance - datetime.timedelta(days=avance)
    if jour >= debut and (dernier is None or dernier < debut):
        return "bientôt"
    return None


@emprunts_cli.command("relancer")
@click.option("--envoyer", is_flag=True, help="Envoyer les e-mails (sinon, seulement les lister).")
@click.option("--avance", default=7, show_default=True, type=click.IntRange(min=0),
              help="Nombre de jours avant l'échéance où prévenir l'emprunteur.")
@click.option("--intervalle", default=7, show_default=True, type=click.IntRange(min=1),
              help="Nombre de jours entre deux rappels d'un livre en retard.")
def relancer(envoyer: bool, avance: int, intervalle: int):
    """Rappelle aux emprunteurs les livres en retard ou bientôt attendus."""
    from sat_biblio_server.database import db
    from sat_biblio_server.database.books_2023 import EmpruntLivre2023DB, aujourd_hui
    from sat_biblio_server.managers.mail_manager import send_borrowing_soon_finished, send_late_borrowing

    jour = aujourd_hui()
    emprunts = (EmpruntLivre2023DB.query
                .filter(EmpruntLivre2023DB.rendu.isnot(True),
                        EmpruntLivre2023DB.date_retour_prevu <= jour + datetime.timedelta(days=avance))
                .order_by(EmpruntLivre2023DB.date_retour_prevu, EmpruntLivre2023DB.id)
                .all())
    envoyes = echecs = 0
    for emprunt in emprunts:
        rappel = rappel_a_envoyer(emprunt, jour, avance, intervalle)
        if rappel is None:
            continue
        etat = "en retard" if rappel == "retard" else "bientôt attendu"
        ligne = f"Emprunt {emprunt.id}, {etat} (retour prévu le {emprunt.date_retour_prevu:%d/%m/%Y})"
        if not (emprunt.emprunteur and emprunt.enregistrement and emprunt.enregistrement.reference):
            echecs += 1
            click.echo(f"{ligne} : emprunteur ou ouvrage introuvable, à vérifier.", err=True)
            continue
        if not envoyer:
            click.echo(f"{ligne} : {emprunt.emprunteur.email}")
            continue

        # La date est écrite avant l'envoi : si la base refuse l'écriture, la commande s'arrête sans rien
        # envoyer, au lieu de renvoyer le même e-mail tous les jours.
        precedent, emprunt.date_dernier_rappel = emprunt.date_dernier_rappel, jour
        db.session.commit()
        envoi = send_late_borrowing if rappel == "retard" else send_borrowing_soon_finished
        try:
            reussi = envoi(emprunt.emprunteur, emprunt.enregistrement.reference, emprunt)
        except Exception:  # un envoi qui échoue ne doit pas empêcher les suivants
            logging.exception("Rappel de l'emprunt %s non envoyé", emprunt.id)
            reussi = False
        if not reussi:
            emprunt.date_dernier_rappel = precedent
            db.session.commit()
        envoyes += reussi
        echecs += not reussi
        click.echo(f"{ligne} : {'rappel envoyé' if reussi else 'ÉCHEC'}")

    if envoyer:
        click.echo(f"{envoyes} rappel(s) envoyé(s), {echecs} échec(s).")
    else:
        click.echo("Rien n'a été envoyé : relancer avec --envoyer.")
    if echecs:
        raise SystemExit(1)
