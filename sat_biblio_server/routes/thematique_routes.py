"""
Thématiques : regroupements d'enregistrements proposés par des bénévoles.

Tout est réservé aux contributeurs et au-delà, lecture comprise.

- GET    /benevoles/                                   bénévoles (contributeurs et au-delà) à proposer
- GET    /thematiques/?q=                              liste
- POST   /thematiques/                                 création (le créateur en devient bénévole)
- GET    /thematiques/<id>/                            détail : enregistrements, demandes liées
- PUT    /thematiques/<id>/                            titre, description, bénévoles
- DELETE /thematiques/<id>/                            gestionnaires seulement
- POST   /thematiques/<id>/enregistrements/            {id_enregistrement}
- DELETE /thematiques/<id>/enregistrements/<id_enr>/
- GET    /thematiques/<id>/notes/                      notes, avec leurs fichiers
- POST   /thematiques/<id>/notes/                      {texte}
- PUT    /notes-thematique/<id>/                       {texte}
- DELETE /notes-thematique/<id>/
- GET    /enregistrements/<id>/thematiques-et-demandes/  ce qui pointe vers un enregistrement

Modifier une thématique (titre, description, bénévoles, enregistrements) : ses
bénévoles et les gestionnaires. Notes : tout contributeur en écrit ; seuls leur
auteur et les gestionnaires les modifient ou les suppriment.
"""
import datetime

from flask import request
from sqlalchemy import func, or_

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, UserDB, Enregistrement2023DB, ThematiqueDB, \
    EnregistrementThematiqueDB, NoteThematiqueDB, EnregistrementDemandeDB
from sat_biblio_server.managers import fichiers_joints
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.espace_utils import id_utilisateur, droit_courant, nom_utilisateur, benevole_json, \
    date_iso, enregistrement_resume, donnees_json, lire_texte, lire_id
from sat_biblio_server.utils import json_result, UserRight

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TOUTES = ["GET", "POST", "PUT", "DELETE"]
TAILLE_MAX_NOTE = 10_000


# region utilitaires
def est_gestionnaire(droit=None):
    return (droit if droit is not None else droit_courant()) >= UserRight.gestionnaire.value


def peut_modifier_thematique(thematique, id_user=None, droit=None):
    id_user = id_user if id_user is not None else id_utilisateur()
    return est_gestionnaire(droit) or any(b.id == id_user for b in thematique.benevoles)


def peut_modifier_auteur(id_auteur, id_user=None, droit=None):
    """L'auteur d'une note (ou d'un fichier) et les gestionnaires."""
    id_user = id_user if id_user is not None else id_utilisateur()
    return (id_user is not None and id_auteur == id_user) or est_gestionnaire(droit)


def fichier_json(fichier, id_user, droit):
    return {
        "id": fichier.id,
        "nom": fichier.nom_original,
        "type_mime": fichier.type_mime,
        "taille": fichier.taille,
        "ajoute_par": nom_utilisateur(fichier.user),
        "date_ajout": date_iso(fichier.date_ajout),
        "peut_supprimer": peut_modifier_auteur(fichier.id_user, id_user, droit),
    }


def note_json(note, id_user, droit):
    return {
        "id": note.id,
        "id_thematique": note.id_thematique,
        "texte": note.texte,
        "auteur": nom_utilisateur(note.user),
        "date_creation": date_iso(note.date_creation),
        "date_derniere_modification": date_iso(note.date_derniere_modification),
        "peut_modifier": peut_modifier_auteur(note.id_user, id_user, droit),
        "fichiers": [fichier_json(f, id_user, droit) for f in note.fichiers],
    }


def thematique_resume(thematique):
    return {
        "id": thematique.id,
        "titre": thematique.titre,
        "description": thematique.description,
        "date_creation": date_iso(thematique.date_creation),
        "benevoles": [benevole_json(b) for b in thematique.benevoles],
        "n_enregistrements": len(thematique.enregistrements),
        "n_notes": len(thematique.notes),
        "n_demandes": len(thematique.demandes),
    }


def thematique_complete(thematique, id_user, droit):
    resultat = thematique_resume(thematique)
    resultat.update({
        "date_derniere_modification": date_iso(thematique.date_derniere_modification),
        "enregistrements": [dict(enregistrement_resume(lien.enregistrement),
                                 date_ajout=date_iso(lien.date_ajout))
                            for lien in thematique.enregistrements if lien.enregistrement is not None],
        "demandes": [{"id": lien.demande.id, "objet": lien.demande.objet,
                      "date_reception": date_iso(lien.demande.date_reception),
                      "date_association": date_iso(lien.date_association)}
                     for lien in sorted(thematique.demandes, key=lambda l: l.date_association, reverse=True)],
        "peut_modifier": peut_modifier_thematique(thematique, id_user, droit),
        "peut_supprimer": est_gestionnaire(droit),
    })
    return resultat


def lire_benevoles(donnees):
    """Liste d'identifiants de bénévoles -> (utilisateurs, erreur). None si le champ est absent."""
    if "benevoles" not in donnees:
        return None, None
    ids = donnees["benevoles"]
    if not isinstance(ids, list):
        return None, "« benevoles » doit être une liste d'identifiants."
    try:
        ids = {int(i) for i in ids}
    except (TypeError, ValueError):
        return None, "« benevoles » doit être une liste d'identifiants."
    users = UserDB.query.filter(UserDB.id.in_(ids)).all() if ids else []
    if len(users) != len(ids):
        return None, "Bénévole inconnu."
    if any(u.right is None or u.right.value < UserRight.contributeur.value for u in users):
        return None, "Un bénévole doit être au moins contributeur."
    return users, None


def lire_champs_thematique(donnees, creation):
    titre, erreur = lire_texte(donnees, "titre", 200, obligatoire=creation)
    if erreur:
        return None, erreur
    if titre is not None and not titre:
        return None, "Le titre est obligatoire."
    description, erreur = lire_texte(donnees, "description")
    if erreur:
        return None, erreur
    return {"titre": titre, "description": description}, None


def supprimer_fichiers_sur_disque(fichiers):
    for fichier in fichiers:
        fichiers_joints.supprimer(fichier.nom_stockage)
# endregion


@sat_biblio.route("/benevoles/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
@validation_droit_et_retour_defaut(UserRight.contributeur, ["GET"])
def liste_benevoles():
    droits = [d for d in UserRight if d.value >= UserRight.contributeur.value]
    users = UserDB.query.filter(UserDB.right.in_(droits)).order_by(UserDB.family_name, UserDB.first_name).all()
    return json_result(True, benevoles=[benevole_json(u) for u in users]), 200


# region thématiques
@sat_biblio.route("/thematiques/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def thematiques():
    if request.method == "POST":
        donnees = donnees_json()
        champs, erreur = lire_champs_thematique(donnees, creation=True)
        if erreur:
            return json_result(False, message=erreur), 400
        benevoles, erreur = lire_benevoles(donnees)
        if erreur:
            return json_result(False, message=erreur), 400
        id_user = id_utilisateur()
        benevoles = list(benevoles or [])
        createur = db.session.get(UserDB, id_user) if id_user is not None else None
        if createur is not None and createur not in benevoles:
            benevoles.append(createur)
        thematique = ThematiqueDB(titre=champs["titre"], description=champs["description"] or "",
                                  id_createur=id_user, benevoles=benevoles,
                                  date_creation=datetime.datetime.utcnow())
        db.session.add(thematique)
        db.session.commit()
        return json_result(True, thematique=thematique_complete(thematique, id_user, droit_courant())), 201

    requete = ThematiqueDB.query
    q = request.args.get("q", "").strip()
    if q:
        motif = f"%{q}%"
        requete = requete.filter(or_(ThematiqueDB.titre.ilike(motif), ThematiqueDB.description.ilike(motif)))
    resultats = requete.order_by(func.lower(ThematiqueDB.titre)).all()
    id_user, droit = id_utilisateur(), droit_courant()
    return json_result(True, thematiques=[dict(thematique_resume(t),
                                               peut_modifier=peut_modifier_thematique(t, id_user, droit))
                                          for t in resultats]), 200


@sat_biblio.route("/thematiques/<int:id_>/", methods=["GET", "PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def thematique(id_):
    thematique = db.session.get(ThematiqueDB, id_)
    if not thematique:
        return json_result(False, message="Thématique introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()

    if request.method == "DELETE":
        if not est_gestionnaire(droit):
            return json_result(False, message="Seuls les gestionnaires peuvent supprimer une thématique."), 403
        fichiers = [f for note in thematique.notes for f in note.fichiers]
        db.session.delete(thematique)
        db.session.commit()
        supprimer_fichiers_sur_disque(fichiers)
        return json_result(True), 200

    if request.method == "PUT":
        if not peut_modifier_thematique(thematique, id_user, droit):
            return json_result(False, message="Seuls les bénévoles de la thématique et les gestionnaires "
                                              "peuvent la modifier."), 403
        donnees = donnees_json()
        champs, erreur = lire_champs_thematique(donnees, creation=False)
        if erreur:
            return json_result(False, message=erreur), 400
        benevoles, erreur = lire_benevoles(donnees)
        if erreur:
            return json_result(False, message=erreur), 400
        if benevoles is not None and not benevoles:
            return json_result(False, message="Une thématique a au moins un bénévole."), 400
        modifie = False
        for champ, valeur in champs.items():
            if valeur is not None and getattr(thematique, champ) != valeur:
                setattr(thematique, champ, valeur)
                modifie = True
        if benevoles is not None and {b.id for b in benevoles} != {b.id for b in thematique.benevoles}:
            thematique.benevoles = benevoles
            modifie = True
        if modifie:
            thematique.date_derniere_modification = datetime.datetime.utcnow()
            db.session.commit()

    return json_result(True, thematique=thematique_complete(thematique, id_user, droit)), 200


@sat_biblio.route("/thematiques/<int:id_>/enregistrements/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def ajouter_enregistrement_thematique(id_):
    thematique = db.session.get(ThematiqueDB, id_)
    if not thematique:
        return json_result(False, message="Thématique introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    if not peut_modifier_thematique(thematique, id_user, droit):
        return json_result(False, message="Seuls les bénévoles de la thématique et les gestionnaires "
                                          "peuvent y ajouter des ouvrages."), 403
    id_enregistrement = lire_id(donnees_json(), "id_enregistrement")
    if id_enregistrement is None or not db.session.get(Enregistrement2023DB, id_enregistrement):
        return json_result(False, message="Enregistrement introuvable."), 404
    if not db.session.get(EnregistrementThematiqueDB, (id_, id_enregistrement)):
        db.session.add(EnregistrementThematiqueDB(id_thematique=id_, id_enregistrement=id_enregistrement,
                                                  id_user=id_user, date_ajout=datetime.datetime.utcnow()))
        db.session.commit()
    return json_result(True, thematique=thematique_complete(thematique, id_user, droit)), 200


@sat_biblio.route("/thematiques/<int:id_>/enregistrements/<int:id_enregistrement>/", methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def retirer_enregistrement_thematique(id_, id_enregistrement):
    thematique = db.session.get(ThematiqueDB, id_)
    if not thematique:
        return json_result(False, message="Thématique introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    if not peut_modifier_thematique(thematique, id_user, droit):
        return json_result(False, message="Seuls les bénévoles de la thématique et les gestionnaires "
                                          "peuvent en retirer des ouvrages."), 403
    lien = db.session.get(EnregistrementThematiqueDB, (id_, id_enregistrement))
    if lien:
        db.session.delete(lien)
        db.session.commit()
    return json_result(True, thematique=thematique_complete(thematique, id_user, droit)), 200


@sat_biblio.route("/enregistrements/<int:id_>/thematiques-et-demandes/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def thematiques_et_demandes_d_un_enregistrement(id_):
    if not db.session.get(Enregistrement2023DB, id_):
        return json_result(False, message="Enregistrement introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    liens_t = EnregistrementThematiqueDB.query.filter_by(id_enregistrement=id_).all()
    liens_d = EnregistrementDemandeDB.query.filter_by(id_enregistrement=id_).all()
    return json_result(True,
                       thematiques=[{"id": l.thematique.id, "titre": l.thematique.titre,
                                     "date_ajout": date_iso(l.date_ajout),
                                     "peut_modifier": peut_modifier_thematique(l.thematique, id_user, droit)}
                                    for l in liens_t],
                       demandes=[{"id": l.demande.id, "objet": l.demande.objet,
                                  "date_reception": date_iso(l.demande.date_reception),
                                  "date_ajout": date_iso(l.date_ajout)}
                                 for l in liens_d]), 200
# endregion


# region notes
def lire_texte_note():
    texte, erreur = lire_texte(donnees_json(), "texte", TAILLE_MAX_NOTE, obligatoire=True)
    if erreur:
        return None, "La note est vide." if "obligatoire" in erreur else erreur
    return texte, None


@sat_biblio.route("/thematiques/<int:id_>/notes/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def notes_thematique(id_):
    thematique = db.session.get(ThematiqueDB, id_)
    if not thematique:
        return json_result(False, message="Thématique introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    if request.method == "POST":
        texte, erreur = lire_texte_note()
        if erreur:
            return json_result(False, message=erreur), 400
        note = NoteThematiqueDB(id_thematique=id_, id_user=id_user, texte=texte,
                                date_creation=datetime.datetime.utcnow())
        db.session.add(note)
        db.session.commit()
        return json_result(True, note=note_json(note, id_user, droit)), 201
    return json_result(True, notes=[note_json(n, id_user, droit) for n in thematique.notes]), 200


@sat_biblio.route("/notes-thematique/<int:id_>/", methods=["PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def note_thematique(id_):
    note = db.session.get(NoteThematiqueDB, id_)
    if not note:
        return json_result(False, message="Note introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    if not peut_modifier_auteur(note.id_user, id_user, droit):
        return json_result(False, message="Seuls l'auteur de la note et les gestionnaires peuvent la modifier."), 403
    if request.method == "DELETE":
        fichiers = list(note.fichiers)
        db.session.delete(note)
        db.session.commit()
        supprimer_fichiers_sur_disque(fichiers)
        return json_result(True), 200
    texte, erreur = lire_texte_note()
    if erreur:
        return json_result(False, message=erreur), 400
    if texte != note.texte:
        note.texte = texte
        note.date_derniere_modification = datetime.datetime.utcnow()
        db.session.commit()
    return json_result(True, note=note_json(note, id_user, droit)), 200
# endregion
