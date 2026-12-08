"""
Fonds privés : modification du contenu et notes des utilisateurs.

Modification (éditeurs et au-delà) ; chaque modification est conservée dans la
table Revision (état complet après modification + champs changés) :

- PUT    /fonds-prives/<id>/                 donateur, notice, date_entree, conditions_acces
- PUT    /elements-fonds-prive/<id>/         intitule, description

Notes (tout utilisateur connecté ; pas de modération) :

- GET    /fonds-prives/<id>/notes/           notes sur le fonds lui-même
- POST   /fonds-prives/<id>/notes/
- GET    /elements-fonds-prive/<id>/notes/   notes sur un élément
- POST   /elements-fonds-prive/<id>/notes/
- PUT    /notes-fonds-prive/<id>/            par son auteur ou un gestionnaire
- DELETE /notes-fonds-prive/<id>/            par son auteur ou un gestionnaire
"""
import datetime

from flask import request, session
from flask_jwt_extended import verify_jwt_in_request, get_jwt

from sat_biblio_server import sat_biblio
from sat_biblio_server.data.fonds_prives import fonds_complet, element_complet
from sat_biblio_server.database import db, FondsPriveDB, ElementFondsPriveDB, RevisionDB, NoteFondsPriveDB
from sat_biblio_server.database.fonds_prives import CHAMPS_MODIFIABLES_FONDS, CHAMPS_MODIFIABLES_ELEMENT
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.utils import get_current_user_id
from sat_biblio_server.utils import json_result, UserRight

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TAILLE_MAX_NOTE = 10_000


# region utilitaires
def _id_utilisateur():
    id_user = get_current_user_id()
    return id_user if id_user != -1 else None


def _droit_courant():
    """Droit de l'utilisateur courant (entier), lu comme le fait validation_droit_et_retour_defaut."""
    try:
        verify_jwt_in_request()
        droit = (get_jwt() or {}).get("right")
    except Exception:
        droit = session.get("right")
    return droit if isinstance(droit, int) else 0


def _lire_champs(donnees, champs_autorises):
    """
    Garde les champs modifiables présents dans `donnees`, nettoyés.
    Renvoie (champs, erreur).
    """
    if not isinstance(donnees, dict):
        return None, "Données invalides."
    champs = {}
    for champ, longueur_max in champs_autorises.items():
        if champ not in donnees:
            continue
        valeur = donnees[champ]
        if valeur is None:
            valeur = ""
        if not isinstance(valeur, str):
            return None, f"Le champ « {champ} » doit être un texte."
        valeur = valeur.strip()
        if longueur_max is not None and len(valeur) > longueur_max:
            return None, f"Le champ « {champ} » dépasse {longueur_max} caractères."
        champs[champ] = valeur
    if not champs:
        return None, "Aucun champ modifiable reçu."
    return champs, None


def _appliquer_avec_revision(objet, champs, donnees_completes):
    """
    Applique `champs` à `objet` et ajoute une révision s'il y a eu un changement.
    Renvoie le diff {champ: [avant, après]} (vide si rien n'a changé).
    """
    diff = {c: [getattr(objet, c), v] for c, v in champs.items() if getattr(objet, c) != v}
    if not diff:
        return diff
    for champ, (_, apres) in diff.items():
        setattr(objet, champ, apres)
    table = objet.__tablename__
    derniere = (db.session.query(db.func.max(RevisionDB.version))
                .filter_by(table_name=table, object_id=objet.id).scalar()) or 0
    db.session.add(RevisionDB(table_name=table, object_id=objet.id, version=derniere + 1, action="update",
                              id_user=_id_utilisateur(), donnees=donnees_completes(objet), diff=diff,
                              motif=""))
    return diff


def _note_json(note: NoteFondsPriveDB, id_user, droit):
    auteur = ""
    if note.user is not None:
        auteur = f"{note.user.first_name or ''} {note.user.family_name or ''}".strip() or "Utilisateur"
    return {
        "id": note.id,
        "id_fonds": note.id_fonds,
        "id_element": note.id_element,
        "texte": note.texte,
        "auteur": auteur or "Utilisateur supprimé",
        "date_creation": note.date_creation.isoformat() if note.date_creation else None,
        "date_derniere_modification": (note.date_derniere_modification.isoformat()
                                       if note.date_derniere_modification else None),
        "peut_modifier": _peut_modifier_note(note, id_user, droit),
    }


def _peut_modifier_note(note, id_user, droit):
    return (id_user is not None and note.id_user == id_user) or droit >= UserRight.gestionnaire.value


def _lire_texte_note():
    texte = ((request.get_json(silent=True) or {}).get("texte") or "")
    if not isinstance(texte, str) or not texte.strip():
        return None, "La note est vide."
    texte = texte.strip()
    if len(texte) > TAILLE_MAX_NOTE:
        return None, f"La note dépasse {TAILLE_MAX_NOTE} caractères."
    return texte, None


def _liste_notes(**filtre):
    id_user, droit = _id_utilisateur(), _droit_courant()
    notes = NoteFondsPriveDB.query.filter_by(**filtre).order_by(NoteFondsPriveDB.date_creation,
                                                                NoteFondsPriveDB.id).all()
    return [_note_json(n, id_user, droit) for n in notes]


def _ajouter_note(id_fonds, id_element):
    texte, erreur = _lire_texte_note()
    if erreur:
        return json_result(False, message=erreur), 400
    note = NoteFondsPriveDB(id_fonds=id_fonds, id_element=id_element, id_user=_id_utilisateur(), texte=texte,
                            date_creation=datetime.datetime.utcnow())
    db.session.add(note)
    db.session.commit()
    return json_result(True, note=_note_json(note, note.id_user, _droit_courant())), 201
# endregion


# region modification du contenu
@sat_biblio.route("/fonds-prives/<int:id_>/", methods=["PUT"])
@validation_connexion_et_retour_defaut("email", ["PUT"])
@validation_droit_et_retour_defaut(UserRight.editeur, ["PUT"])
def modifier_fonds_prive(id_):
    fonds = db.session.get(FondsPriveDB, id_)
    if not fonds:
        return json_result(False, message="Fonds introuvable."), 404
    champs, erreur = _lire_champs(request.get_json(silent=True), CHAMPS_MODIFIABLES_FONDS)
    if erreur:
        return json_result(False, message=erreur), 400
    diff = _appliquer_avec_revision(fonds, champs, fonds_complet)
    db.session.commit()
    resultat = fonds_complet(fonds)
    resultat["n_elements"] = fonds.elements.count()
    return json_result(True, fonds=resultat, modifies=sorted(diff)), 200


@sat_biblio.route("/elements-fonds-prive/<int:id_>/", methods=["PUT"])
@validation_connexion_et_retour_defaut("email", ["PUT"])
@validation_droit_et_retour_defaut(UserRight.editeur, ["PUT"])
def modifier_element_fonds_prive(id_):
    element = db.session.get(ElementFondsPriveDB, id_)
    if not element:
        return json_result(False, message="Élément introuvable."), 404
    champs, erreur = _lire_champs(request.get_json(silent=True), CHAMPS_MODIFIABLES_ELEMENT)
    if erreur:
        return json_result(False, message=erreur), 400
    diff = _appliquer_avec_revision(element, champs, element_complet)
    db.session.commit()
    return json_result(True, element=element_complet(element), modifies=sorted(diff)), 200
# endregion


# region notes
@sat_biblio.route("/fonds-prives/<int:id_>/notes/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", ["GET", "POST"])
def notes_fonds_prive(id_):
    fonds = db.session.get(FondsPriveDB, id_)
    if not fonds:
        return json_result(False, message="Fonds introuvable."), 404
    if request.method == "POST":
        return _ajouter_note(fonds.id, None)
    return json_result(True, notes=_liste_notes(id_fonds=id_, id_element=None)), 200


@sat_biblio.route("/elements-fonds-prive/<int:id_>/notes/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", ["GET", "POST"])
def notes_element_fonds_prive(id_):
    element = db.session.get(ElementFondsPriveDB, id_)
    if not element:
        return json_result(False, message="Élément introuvable."), 404
    if request.method == "POST":
        return _ajouter_note(element.id_fonds, element.id)
    return json_result(True, notes=_liste_notes(id_element=id_)), 200


@sat_biblio.route("/notes-fonds-prive/<int:id_>/", methods=["PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", ["PUT", "DELETE"])
def note_fonds_prive(id_):
    note = db.session.get(NoteFondsPriveDB, id_)
    if not note:
        return json_result(False, message="Note introuvable."), 404
    id_user, droit = _id_utilisateur(), _droit_courant()
    if not _peut_modifier_note(note, id_user, droit):
        return json_result(False, message="Seuls l'auteur de la note et les gestionnaires peuvent la modifier."), 403
    if request.method == "DELETE":
        db.session.delete(note)
        db.session.commit()
        return json_result(True), 200
    texte, erreur = _lire_texte_note()
    if erreur:
        return json_result(False, message=erreur), 400
    if texte != note.texte:
        note.texte = texte
        note.date_derniere_modification = datetime.datetime.utcnow()
        db.session.commit()
    return json_result(True, note=_note_json(note, id_user, droit)), 200
# endregion
