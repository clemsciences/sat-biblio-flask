"""
Fonds privés : import d'un tableau au format T_FONDSPRIVES depuis l'interface.

Réservé aux gestionnaires.

- POST   /fonds-prives/import/          fichier ``file`` ; ``essai=1`` analyse sans rien écrire
- GET    /fonds-prives/imports/         imports de fonds privés déjà faits
- DELETE /fonds-prives/imports/<id>/    annule un import (supprime ce qu'il a créé)

Le fichier téléversé n'est pas conservé sur le serveur.
"""
import datetime

from flask import request
from sqlalchemy import func
from werkzeug.utils import secure_filename

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, FondsPriveDB, ElementFondsPriveDB, ImportDB
from sat_biblio_server.managers import fonds_prives_import as fpi
from sat_biblio_server.routes import validation_droit_et_retour_defaut
from sat_biblio_server.routes.utils import get_current_user_id
from sat_biblio_server.utils import json_result, UserRight

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]


def _stats(compteur):
    return [{"libelle": cle, "valeur": valeur} for cle, valeur in compteur.items()]


@sat_biblio.route("/fonds-prives/import/", methods=["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def importer_fonds_prives():
    fichier = request.files.get("file")
    if not fichier or not fichier.filename:
        return json_result(False, message="Aucun fichier reçu."), 400
    essai = request.form.get("essai", "0") == "1"

    try:
        lignes = fpi.lire_fichier(fichier.filename, fichier.stream)
    except fpi.ErreurImport as e:
        return json_result(False, message=str(e)), 400
    fonds_lus, stats_lecture = fpi.construire(lignes)
    if not fonds_lus:
        return json_result(False, message="Aucun fonds trouvé dans le fichier "
                                          "(la colonne numfond est-elle remplie ?)."), 400

    existants = {code for (code,) in db.session.query(FondsPriveDB.code).all()}
    resume = {"n_lignes": len(lignes), "lecture": _stats(stats_lecture),
              "fonds": fpi.apercu(fonds_lus, existants)}
    if essai:
        return json_result(True, **resume), 200

    id_user = get_current_user_id()
    import_db = ImportDB(filename=secure_filename(fichier.filename)[:50], selected_method=fpi.METHODE,
                         description="Import des fonds privés (format T_FONDSPRIVES)",
                         status="en cours", start_date=datetime.datetime.utcnow(),
                         id_user=id_user if id_user != -1 else None)
    db.session.add(import_db)
    db.session.flush()
    try:
        stats = fpi.ecrire(fonds_lus, import_db.id_)
        import_db.status = "terminé"
        import_db.end_date = datetime.datetime.utcnow()
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return json_result(True, id_import=import_db.id_, ecriture=_stats(stats), **resume), 200


@sat_biblio.route("/fonds-prives/imports/", methods=["GET"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["GET"])
def liste_imports_fonds_prives():
    imports = (ImportDB.query.filter_by(selected_method=fpi.METHODE)
               .order_by(ImportDB.id_.desc()).all())
    origines = [f"import:{i.id_}" for i in imports]
    n_fonds = dict(db.session.query(FondsPriveDB.origin, func.count(FondsPriveDB.id))
                   .filter(FondsPriveDB.origin.in_(origines)).group_by(FondsPriveDB.origin).all())
    n_elements = dict(db.session.query(ElementFondsPriveDB.origin, func.count(ElementFondsPriveDB.id))
                      .filter(ElementFondsPriveDB.origin.in_(origines))
                      .group_by(ElementFondsPriveDB.origin).all())
    return json_result(True, imports=[{
        "id": i.id_,
        "fichier": i.filename,
        "date": i.start_date.isoformat() if i.start_date else None,
        "statut": i.status,
        "utilisateur": f"{i.user.first_name or ''} {i.user.family_name or ''}".strip() if i.user else "",
        "n_fonds": n_fonds.get(f"import:{i.id_}", 0),
        "n_elements": n_elements.get(f"import:{i.id_}", 0),
    } for i in imports]), 200


@sat_biblio.route("/fonds-prives/imports/<int:id_>/", methods=["DELETE"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["DELETE"])
def annuler_import_fonds_prives(id_):
    import_db = db.session.get(ImportDB, id_)
    if not import_db or import_db.selected_method != fpi.METHODE:
        return json_result(False, message="Import introuvable."), 404
    if import_db.status == "annulé":
        return json_result(False, message="Cet import est déjà annulé."), 400
    n_fonds, n_elements = fpi.annuler(id_)
    return json_result(True, n_fonds=n_fonds, n_elements=n_elements), 200
