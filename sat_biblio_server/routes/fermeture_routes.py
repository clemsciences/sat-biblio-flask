"""
Fermetures exceptionnelles de la bibliothèque.

- GET    /closures/        fermetures du mois en cours et à venir (public : page d'accueil)
- POST   /closures/        {"date_debut": "2027-01-05", "date_fin": "2027-01-09", "motif": "..."}
- DELETE /closures/<id>/

Ajout et suppression : droit gestionnaire.
"""
import datetime
import json

from flask import request

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, FermetureDB
from sat_biblio_server.database.books_2023 import aujourd_hui
from sat_biblio_server.managers.log_manager import LogEventManager
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.utils import get_current_user_id
from sat_biblio_server.utils import UserRight, json_result


def _en_json(fermeture: FermetureDB) -> dict:
    return dict(id=fermeture.id, date_debut=fermeture.date_debut.isoformat(),
                date_fin=fermeture.date_fin.isoformat(), motif=fermeture.motif)


def _jour(valeur):
    try:
        return datetime.date.fromisoformat(valeur)
    except (TypeError, ValueError):
        return None


@sat_biblio.route("/closures/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", ["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def fermetures():
    if request.method == "GET":
        a_venir = (FermetureDB.query.filter(FermetureDB.date_fin >= aujourd_hui().replace(day=1))
                   .order_by(FermetureDB.date_debut, FermetureDB.id).all())
        return json_result(True, fermetures=[_en_json(f) for f in a_venir]), 200

    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    debut = _jour(data.get("date_debut"))
    fin = _jour(data.get("date_fin") or data.get("date_debut"))
    motif = data.get("motif") or ""
    if debut is None or fin is None:
        return json_result(False, message="Indiquez une date valable."), 400
    if fin < debut:
        return json_result(False, message="Le dernier jour doit suivre le premier."), 400
    if fin < aujourd_hui():
        return json_result(False, message="Cette fermeture est déjà passée."), 400
    if not isinstance(motif, str) or len(motif.strip()) > 200:
        return json_result(False, message="Le motif ne doit pas dépasser 200 caractères."), 400
    fermeture = FermetureDB(date_debut=debut, date_fin=fin, motif=motif.strip())
    db.session.add(fermeture)
    db.session.commit()
    LogEventManager(db).add_create_event(fermeture.id, get_current_user_id(), FermetureDB.__tablename__,
                                         values=json.dumps(_en_json(fermeture)))
    return json_result(True, message="La fermeture est annoncée.", fermeture=_en_json(fermeture)), 201


@sat_biblio.route("/closures/<int:id_>/", methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", ["DELETE"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["DELETE"])
def supprimer_fermeture(id_):
    fermeture = db.session.get(FermetureDB, id_)
    if fermeture is None:
        return json_result(False, message="Cette fermeture n'existe plus."), 404
    valeurs = json.dumps(_en_json(fermeture))
    db.session.delete(fermeture)
    db.session.commit()
    LogEventManager(db).add_delete_event(id_, get_current_user_id(), FermetureDB.__tablename__, values=valeurs)
    return json_result(True, message="La fermeture est retirée."), 200
