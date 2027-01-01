"""
Lettre d'information mensuelle : destinataires, aperçu, envoi et désinscription.

L'administrateur choisit les destinataires ; un gestionnaire relit la lettre et l'envoie. Rien ne part tant
qu'un gestionnaire ou l'administrateur n'a pas activé l'envoi.
"""
from flask import render_template, request

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, EnvoiLettreDB, UserDB
from sat_biblio_server.database.books_2023 import aujourd_hui
from sat_biblio_server.database.lettre_information import activer_lettre, lettre_active
from sat_biblio_server.managers import lettre_information as li
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.utils import UserRight, json_result


@sat_biblio.route("/newsletter/active/", methods=["GET", "PUT"])
@validation_connexion_et_retour_defaut("email", ["GET", "PUT"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["GET", "PUT"])
def activation_lettre():
    if request.method == "PUT":
        data = request.get_json(silent=True)
        active = data.get("active") if isinstance(data, dict) else None
        if not isinstance(active, bool):
            return json_result(False, message="Choix incorrect."), 400
        activer_lettre(active)
    return json_result(True, active=lettre_active()), 200


def _destinataire(user: UserDB) -> dict:
    desinscription = user.date_desinscription_lettre
    return dict(id=user.id, first_name=user.first_name, family_name=user.family_name, email=user.email,
                confirmed=bool(user.confirmed), destinataire=bool(user.lettre_information),
                date_desinscription=desinscription.isoformat() if desinscription else None)


@sat_biblio.route("/newsletter/recipients/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["GET"])
def destinataires_lettre():
    utilisateurs = UserDB.query.order_by(UserDB.family_name, UserDB.first_name).all()
    return json_result(True, destinataires=[_destinataire(user) for user in utilisateurs]), 200


@sat_biblio.route("/newsletter/recipients/<int:id_>/", methods=["PUT"])
@validation_connexion_et_retour_defaut("email", ["PUT"])
@validation_droit_et_retour_defaut(UserRight.administrateur, ["PUT"])
def modifier_destinataire_lettre(id_):
    user = db.session.get(UserDB, id_)
    if user is None:
        return json_result(False, message="Utilisateur introuvable."), 404
    choix = (request.get_json(silent=True) or {}).get("destinataire")
    if not isinstance(choix, bool):
        return json_result(False, message="Choix incorrect."), 400
    user.lettre_information = choix
    if choix:
        user.date_desinscription_lettre = None
    db.session.commit()
    return json_result(True, destinataire=_destinataire(user)), 200


def _lettre_demandee():
    data = request.get_json(silent=True) or {}
    introduction, versions = data.get("introduction") or "", data.get("versions") or ""
    if li.bornes_du_mois(data.get("mois")) is None or not isinstance(introduction, str) \
            or not isinstance(versions, str):
        return None
    return li.Lettre(data["mois"], introduction, versions)


@sat_biblio.route("/newsletter/preview/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", ["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def apercu_lettre():
    lettre = _lettre_demandee()
    if lettre is None:
        return json_result(False, message="Choisissez un mois terminé."), 400
    restants = [user for user in li.destinataires_restants(lettre.mois)
                if not lettre.est_vide(li.est_contributeur(user))]
    return json_result(True, titre=lettre.titre,
                       html_lecteur=lettre.html(False, "#"), html_contributeur=lettre.html(True, "#"),
                       vide_lecteur=lettre.est_vide(False), vide_contributeur=lettre.est_vide(True),
                       a_envoyer=len(restants),
                       deja_envoyes=EnvoiLettreDB.query.filter_by(mois=lettre.mois).count()), 200


@sat_biblio.route("/newsletter/send/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", ["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def envoyer_lettre_information():
    lettre = _lettre_demandee()
    if lettre is None:
        return json_result(False, message="Choisissez un mois terminé."), 400
    if not lettre_active():
        return json_result(False, message="L'envoi de la lettre est désactivé : rien n'est parti."), 409
    envoyes, echecs = li.envoyer(lettre)
    message = f"Lettre envoyée à {envoyes} destinataire(s)."
    if echecs:
        message += f" {echecs} envoi(s) en échec : envoyez de nouveau pour ne reprendre que ceux-là."
    return json_result(echecs == 0, message=message, envoyes=envoyes, echecs=echecs), 200


@sat_biblio.route("/newsletter/unsubscribe/<jeton>/", methods=["GET", "POST"])
def desinscription_lettre(jeton):
    """
    Page ouverte depuis la lettre, sans connexion. Un GET ne désinscrit pas : les messageries ouvrent
    d'elles-mêmes les liens pour les vérifier.
    """
    user = li.utilisateur_du_jeton(jeton)
    if user is not None and request.method == "POST" and user.lettre_information:
        user.lettre_information = False
        user.date_desinscription_lettre = aujourd_hui()
        db.session.commit()
    return render_template("desinscription_lettre.html", valide=user is not None,
                           desinscrit=user is not None and not user.lettre_information), 200 if user else 404
