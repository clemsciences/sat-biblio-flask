"""
Fichiers joints aux notes de thématique et aux demandes bibliographiques.
Réservés aux contributeurs et au-delà.

- POST   /notes-thematique/<id>/fichiers/              multipart, champ « fichier »
- POST   /demandes-bibliographiques/<id>/fichiers/     multipart, champ « fichier »
- GET    /fichiers-joints/<id>/                        contenu du fichier
- DELETE /fichiers-joints/<id>/                        par la personne qui l'a ajouté ou un gestionnaire

Formats, taille et stockage : voir managers/fichiers_joints.py. Si le stockage
(le NAS en production) ne répond pas, ces routes renvoient 503.
"""
import datetime
import io
import logging

from flask import request, send_file

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, NoteThematiqueDB, DemandeBibliographiqueDB, FichierJointDB
from sat_biblio_server.managers import fichiers_joints
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.espace_utils import id_utilisateur, droit_courant
from sat_biblio_server.routes.thematique_routes import fichier_json, peut_modifier_auteur
from sat_biblio_server.utils import json_result, UserRight

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TOUTES = ["GET", "POST", "PUT", "DELETE"]


def _indisponible(erreur):
    logging.getLogger(__name__).warning("Stockage des fichiers joints indisponible : %s", erreur)
    return json_result(False, message=fichiers_joints.MESSAGE_INDISPONIBLE), 503


def _ajouter(**cible):
    contenu, extension, type_mime, erreur = fichiers_joints.verifier(request.files.get("fichier"))
    if erreur:
        return json_result(False, message=erreur), 400
    try:
        nom_stockage = fichiers_joints.enregistrer(contenu, extension)
    except fichiers_joints.StockageIndisponible as e:
        return _indisponible(e)
    id_user = id_utilisateur()
    fichier = FichierJointDB(nom_original=fichiers_joints.nom_propre(request.files["fichier"].filename),
                             nom_stockage=nom_stockage, type_mime=type_mime, taille=len(contenu),
                             id_user=id_user, date_ajout=datetime.datetime.utcnow(), **cible)
    db.session.add(fichier)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        fichiers_joints.supprimer_plusieurs([nom_stockage])
        raise
    return json_result(True, fichier=fichier_json(fichier, id_user, droit_courant())), 201


@sat_biblio.route("/notes-thematique/<int:id_>/fichiers/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def ajouter_fichier_note_thematique(id_):
    if not db.session.get(NoteThematiqueDB, id_):
        return json_result(False, message="Note introuvable."), 404
    return _ajouter(id_note_thematique=id_)


@sat_biblio.route("/demandes-bibliographiques/<int:id_>/fichiers/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def ajouter_fichier_demande(id_):
    if not db.session.get(DemandeBibliographiqueDB, id_):
        return json_result(False, message="Demande introuvable."), 404
    return _ajouter(id_demande=id_)


@sat_biblio.route("/fichiers-joints/<int:id_>/", methods=["GET", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def fichier_joint(id_):
    fichier = db.session.get(FichierJointDB, id_)
    if not fichier:
        return json_result(False, message="Fichier introuvable."), 404
    if request.method == "DELETE":
        if not peut_modifier_auteur(fichier.id_user):
            return json_result(False, message="Seuls la personne qui a ajouté le fichier et les gestionnaires "
                                              "peuvent le supprimer."), 403
        # D'abord le stockage : si le NAS ne répond pas, rien n'est supprimé.
        try:
            fichiers_joints.supprimer(fichier.nom_stockage)
        except fichiers_joints.StockageIndisponible as e:
            return _indisponible(e)
        db.session.delete(fichier)
        db.session.commit()
        return json_result(True), 200
    try:
        contenu = fichiers_joints.lire(fichier.nom_stockage)
    except fichiers_joints.StockageIndisponible as e:
        return _indisponible(e)
    if contenu is None:
        return json_result(False, message="Le fichier n'est plus disponible sur le serveur."), 404
    # Les images s'affichent dans la page ; le reste se télécharge.
    reponse = send_file(io.BytesIO(contenu), mimetype=fichier.type_mime, download_name=fichier.nom_original,
                        as_attachment=not fichier.type_mime.startswith("image/"), max_age=0)
    reponse.headers["X-Content-Type-Options"] = "nosniff"
    reponse.headers["Cache-Control"] = "private, no-store"
    return reponse
