"""
Fermetures et ouvertures exceptionnelles de la bibliothèque.

- GET    /closures/        fermetures du mois en cours et à venir (public : page d'accueil)
- POST   /closures/        {"date_debut": "2027-01-05", "date_fin": "2027-01-09", "motif": "..."}
- DELETE /closures/<id>/
- GET    /openings/        ouvertures en plus des horaires habituels (public)
- POST   /openings/        {"date": "2027-01-07", "heure_debut": "14:00", "heure_fin": "17:00", "motif": "..."}
- DELETE /openings/<id>/

Annuler un horaire habituel revient à noter une fermeture d'un jour.

Ajout et suppression : droit gestionnaire.
"""
import datetime
import json

from flask import request

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, FermetureDB, OuvertureDB
from sat_biblio_server.database.books_2023 import aujourd_hui
from sat_biblio_server.managers.log_manager import LogEventManager
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.utils import get_current_user_id
from sat_biblio_server.utils import UserRight, json_result


def _en_json(fermeture) -> dict:
    if isinstance(fermeture, OuvertureDB):
        return dict(id=fermeture.id, date=fermeture.date.isoformat(), motif=fermeture.motif,
                    heure_debut=fermeture.heure_debut.strftime("%H:%M"), heure_fin=fermeture.heure_fin.strftime("%H:%M"))
    return dict(id=fermeture.id, date_debut=fermeture.date_debut.isoformat(),
                date_fin=fermeture.date_fin.isoformat(), motif=fermeture.motif)


def _jour(valeur):
    try:
        return datetime.date.fromisoformat(valeur)
    except (TypeError, ValueError):
        return None


def _heure(valeur):
    try:
        return datetime.datetime.strptime(valeur, "%H:%M").time()
    except (TypeError, ValueError):
        return None


def _donnees() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _motif(data: dict):
    """Le motif nettoyé, ou None s'il n'est pas acceptable."""
    motif = data.get("motif") or ""
    return motif.strip() if isinstance(motif, str) and len(motif.strip()) <= 200 else None


def _ajouter(objet) -> dict:
    db.session.add(objet)
    db.session.commit()
    valeurs = _en_json(objet)
    LogEventManager(db).add_create_event(objet.id, get_current_user_id(), objet.__tablename__,
                                         values=json.dumps(valeurs))
    return valeurs


def _supprimer(modele, id_: int) -> bool:
    objet = db.session.get(modele, id_)
    if objet is None:
        return False
    valeurs = json.dumps(_en_json(objet))
    db.session.delete(objet)
    db.session.commit()
    LogEventManager(db).add_delete_event(id_, get_current_user_id(), modele.__tablename__, values=valeurs)
    return True


MOTIF_TROP_LONG = "Le motif ne doit pas dépasser 200 caractères."


@sat_biblio.route("/closures/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", ["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def fermetures():
    if request.method == "GET":
        a_venir = (FermetureDB.query.filter(FermetureDB.date_fin >= aujourd_hui().replace(day=1))
                   .order_by(FermetureDB.date_debut, FermetureDB.id).all())
        return json_result(True, fermetures=[_en_json(f) for f in a_venir]), 200

    data = _donnees()
    debut = _jour(data.get("date_debut"))
    fin = _jour(data.get("date_fin") or data.get("date_debut"))
    motif = _motif(data)
    if debut is None or fin is None:
        return json_result(False, message="Indiquez une date valable."), 400
    if fin < debut:
        return json_result(False, message="Le dernier jour doit suivre le premier."), 400
    if fin < aujourd_hui():
        return json_result(False, message="Cette fermeture est déjà passée."), 400
    if motif is None:
        return json_result(False, message=MOTIF_TROP_LONG), 400
    fermeture = _ajouter(FermetureDB(date_debut=debut, date_fin=fin, motif=motif))
    return json_result(True, message="La fermeture est annoncée.", fermeture=fermeture), 201


@sat_biblio.route("/closures/<int:id_>/", methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", ["DELETE"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["DELETE"])
def supprimer_fermeture(id_):
    if not _supprimer(FermetureDB, id_):
        return json_result(False, message="Cette fermeture n'existe plus."), 404
    return json_result(True, message="La fermeture est retirée."), 200


@sat_biblio.route("/openings/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", ["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def ouvertures():
    if request.method == "GET":
        a_venir = (OuvertureDB.query.filter(OuvertureDB.date >= aujourd_hui().replace(day=1))
                   .order_by(OuvertureDB.date, OuvertureDB.heure_debut, OuvertureDB.id).all())
        return json_result(True, ouvertures=[_en_json(o) for o in a_venir]), 200

    data = _donnees()
    jour = _jour(data.get("date"))
    debut, fin = _heure(data.get("heure_debut")), _heure(data.get("heure_fin"))
    motif = _motif(data)
    if jour is None or debut is None or fin is None:
        return json_result(False, message="Indiquez une date, une heure de début et une heure de fin."), 400
    if fin <= debut:
        return json_result(False, message="L'heure de fin doit suivre l'heure de début."), 400
    if jour < aujourd_hui():
        return json_result(False, message="Cette date est déjà passée."), 400
    if motif is None:
        return json_result(False, message=MOTIF_TROP_LONG), 400
    ouverture = _ajouter(OuvertureDB(date=jour, heure_debut=debut, heure_fin=fin, motif=motif))
    return json_result(True, message="L'ouverture est annoncée.", ouverture=ouverture), 201


@sat_biblio.route("/openings/<int:id_>/", methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", ["DELETE"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["DELETE"])
def supprimer_ouverture(id_):
    if not _supprimer(OuvertureDB, id_):
        return json_result(False, message="Cette ouverture n'existe plus."), 404
    return json_result(True, message="L'ouverture est retirée."), 200
