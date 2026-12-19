"""
Espace personnel d'un utilisateur connecté (tout droit) : recherches enregistrées
et favoris. Chacun ne voit et ne modifie que les siens.

Recherches enregistrées :
- GET    /recherches-enregistrees/
- POST   /recherches-enregistrees/          {nom (facultatif), parametres: {clé: valeur}}
- PUT    /recherches-enregistrees/<id>/     {nom}
- DELETE /recherches-enregistrees/<id>/

Favoris (sur un enregistrement) :
- GET    /favoris/?liste=<id>
- POST   /favoris/                          {id_enregistrement, note (facultative), listes: [ids]}
- GET    /favoris/enregistrement/<id>/      le favori de l'utilisateur sur cet enregistrement, ou null
- PUT    /favoris/<id>/                     {note, listes}
- DELETE /favoris/<id>/

Listes de favoris (un favori peut être dans plusieurs listes) :
- GET    /listes-favoris/
- POST   /listes-favoris/                   {nom, description (facultative)}
- GET    /listes-favoris/<id>/?tri=cote|date   la liste et ses favoris
- PUT    /listes-favoris/<id>/              {nom, description}, chacun facultatif
- DELETE /listes-favoris/<id>/              (les favoris restent)
- POST   /listes-favoris/<id>/favoris/      {id_favori}
- DELETE /listes-favoris/<id>/favoris/<id_favori>/   retire de la liste, le favori reste
- GET    /listes-favoris/<id>/export/?format=xlsx|pdf&notes=1&tri=cote|date
"""
import datetime
import io

from flask import request, send_file
from sqlalchemy import func

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, Enregistrement2023DB, RechercheEnregistreeDB, FavoriDB, ListeFavorisDB
from sat_biblio_server.limiter import limiter, EXPORT_LIMIT
from sat_biblio_server.managers import export_liste_favoris
from sat_biblio_server.routes import validation_connexion_et_retour_defaut
from sat_biblio_server.routes.espace_utils import id_utilisateur, date_iso, enregistrement_resume, donnees_json, \
    lire_texte, lire_id
from sat_biblio_server.utils import json_result

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TOUTES = ["GET", "POST", "PUT", "DELETE"]
TAILLE_MAX_NOTE = 10_000
MAX_PARAMETRES = 40
TAILLE_MAX_PARAMETRE = 500


def _utilisateur_ou_erreur():
    id_user = id_utilisateur()
    if id_user is None:
        return None, (json_result(False, message="Utilisateur inconnu."), 401)
    return id_user, None


# region recherches enregistrées
def recherche_json(recherche):
    return {"id": recherche.id, "nom": recherche.nom, "parametres": recherche.parametres,
            "date_creation": date_iso(recherche.date_creation)}


def lire_parametres(donnees):
    """Paramètres de l'URL du catalogue : un objet {texte: texte} de taille raisonnable."""
    parametres = donnees.get("parametres")
    if not isinstance(parametres, dict):
        return None, "« parametres » doit être un objet."
    if len(parametres) > MAX_PARAMETRES:
        return None, "Trop de paramètres."
    propres = {}
    for cle, valeur in parametres.items():
        if isinstance(valeur, bool):
            valeur = "true" if valeur else "false"
        if isinstance(valeur, (int, float)):
            valeur = str(valeur)
        if not isinstance(cle, str) or not isinstance(valeur, str):
            return None, "Les paramètres doivent être des textes."
        if len(cle) > 100 or len(valeur) > TAILLE_MAX_PARAMETRE:
            return None, "Paramètre trop long."
        propres[cle] = valeur
    return propres, None


@sat_biblio.route("/recherches-enregistrees/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def recherches_enregistrees():
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return erreur
    if request.method == "POST":
        donnees = donnees_json()
        nom, erreur = lire_texte(donnees, "nom", 200)
        if erreur:
            return json_result(False, message=erreur), 400
        parametres, erreur = lire_parametres(donnees)
        if erreur:
            return json_result(False, message=erreur), 400
        recherche = RechercheEnregistreeDB(id_user=id_user, nom=nom or "", parametres=parametres,
                                           date_creation=datetime.datetime.utcnow())
        db.session.add(recherche)
        db.session.commit()
        return json_result(True, recherche=recherche_json(recherche)), 201
    recherches = (RechercheEnregistreeDB.query.filter_by(id_user=id_user)
                  .order_by(RechercheEnregistreeDB.date_creation.desc(), RechercheEnregistreeDB.id.desc()).all())
    return json_result(True, recherches=[recherche_json(r) for r in recherches]), 200


@sat_biblio.route("/recherches-enregistrees/<int:id_>/", methods=["PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def recherche_enregistree(id_):
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return erreur
    recherche = RechercheEnregistreeDB.query.filter_by(id=id_, id_user=id_user).first()
    if not recherche:
        return json_result(False, message="Recherche introuvable."), 404
    if request.method == "DELETE":
        db.session.delete(recherche)
        db.session.commit()
        return json_result(True), 200
    nom, erreur = lire_texte(donnees_json(), "nom", 200)
    if erreur:
        return json_result(False, message=erreur), 400
    if nom is not None:
        recherche.nom = nom
        db.session.commit()
    return json_result(True, recherche=recherche_json(recherche)), 200
# endregion


# region favoris
def favori_json(favori):
    return {
        "id": favori.id,
        "id_enregistrement": favori.id_enregistrement,
        "enregistrement": enregistrement_resume(favori.enregistrement),
        "note": favori.note,
        "date_ajout": date_iso(favori.date_ajout),
        "listes": [{"id": l.id, "nom": l.nom} for l in favori.listes],
    }


TAILLE_MAX_DESCRIPTION = 5_000


def liste_json(liste):
    return {"id": liste.id, "nom": liste.nom, "description": liste.description or "",
            "date_creation": date_iso(liste.date_creation), "n_favoris": len(liste.favoris)}


def favoris_tries(liste, tri):
    """Favoris de la liste dont l'enregistrement existe encore, par cote ou du plus récent au plus ancien."""
    favoris = [f for f in liste.favoris if f.enregistrement is not None]
    if tri == "date":
        return sorted(favoris, key=lambda f: (f.date_ajout, f.id), reverse=True)
    return sorted(favoris, key=lambda f: ((f.enregistrement.cote or "").lower(), f.id))


def _liste_de_l_utilisateur(id_):
    """(liste, id_user, erreur)."""
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return None, None, erreur
    liste = ListeFavorisDB.query.filter_by(id=id_, id_user=id_user).first()
    if not liste:
        return None, id_user, (json_result(False, message="Liste introuvable."), 404)
    return liste, id_user, None


def lire_listes(donnees, id_user):
    """Identifiants de listes de l'utilisateur -> (listes, erreur). None si le champ est absent."""
    if "listes" not in donnees:
        return None, None
    ids = donnees["listes"]
    if not isinstance(ids, list):
        return None, "« listes » doit être une liste d'identifiants."
    try:
        ids = {int(i) for i in ids}
    except (TypeError, ValueError):
        return None, "« listes » doit être une liste d'identifiants."
    listes = ListeFavorisDB.query.filter(ListeFavorisDB.id.in_(ids), ListeFavorisDB.id_user == id_user).all() \
        if ids else []
    if len(listes) != len(ids):
        return None, "Liste de favoris introuvable."
    return listes, None


@sat_biblio.route("/favoris/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def favoris():
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return erreur
    if request.method == "POST":
        donnees = donnees_json()
        id_enregistrement = lire_id(donnees, "id_enregistrement")
        if id_enregistrement is None or not db.session.get(Enregistrement2023DB, id_enregistrement):
            return json_result(False, message="Enregistrement introuvable."), 404
        note, erreur = lire_texte(donnees, "note", TAILLE_MAX_NOTE)
        if erreur:
            return json_result(False, message=erreur), 400
        listes, erreur = lire_listes(donnees, id_user)
        if erreur:
            return json_result(False, message=erreur), 400
        favori = FavoriDB.query.filter_by(id_user=id_user, id_enregistrement=id_enregistrement).first()
        statut = 200
        if favori is None:
            favori = FavoriDB(id_user=id_user, id_enregistrement=id_enregistrement, note="",
                              date_ajout=datetime.datetime.utcnow())
            db.session.add(favori)
            statut = 201
        if note is not None:
            favori.note = note
        if listes is not None:
            favori.listes = listes
        db.session.commit()
        return json_result(True, favori=favori_json(favori)), statut

    requete = FavoriDB.query.filter_by(id_user=id_user)
    id_liste = request.args.get("liste", type=int)
    if id_liste:
        requete = requete.filter(FavoriDB.listes.any(ListeFavorisDB.id == id_liste))
    resultats = requete.order_by(FavoriDB.date_ajout.desc(), FavoriDB.id.desc()).all()
    return json_result(True, favoris=[favori_json(f) for f in resultats if f.enregistrement is not None]), 200


@sat_biblio.route("/favoris/enregistrement/<int:id_enregistrement>/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def favori_d_un_enregistrement(id_enregistrement):
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return erreur
    favori = FavoriDB.query.filter_by(id_user=id_user, id_enregistrement=id_enregistrement).first()
    return json_result(True, favori=favori_json(favori) if favori else None), 200


@sat_biblio.route("/favoris/<int:id_>/", methods=["PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def favori(id_):
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return erreur
    favori = FavoriDB.query.filter_by(id=id_, id_user=id_user).first()
    if not favori:
        return json_result(False, message="Favori introuvable."), 404
    if request.method == "DELETE":
        db.session.delete(favori)
        db.session.commit()
        return json_result(True), 200
    donnees = donnees_json()
    note, erreur = lire_texte(donnees, "note", TAILLE_MAX_NOTE)
    if erreur:
        return json_result(False, message=erreur), 400
    listes, erreur = lire_listes(donnees, id_user)
    if erreur:
        return json_result(False, message=erreur), 400
    if note is not None:
        favori.note = note
    if listes is not None:
        favori.listes = listes
    db.session.commit()
    return json_result(True, favori=favori_json(favori)), 200


@sat_biblio.route("/listes-favoris/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def listes_favoris():
    id_user, erreur = _utilisateur_ou_erreur()
    if erreur:
        return erreur
    if request.method == "POST":
        donnees = donnees_json()
        nom, erreur = lire_texte(donnees, "nom", 200, obligatoire=True)
        if erreur:
            return json_result(False, message=erreur), 400
        description, erreur = lire_texte(donnees, "description", TAILLE_MAX_DESCRIPTION)
        if erreur:
            return json_result(False, message=erreur), 400
        liste = ListeFavorisDB(id_user=id_user, nom=nom, description=description or "",
                               date_creation=datetime.datetime.utcnow())
        db.session.add(liste)
        db.session.commit()
        return json_result(True, liste=liste_json(liste)), 201
    listes = ListeFavorisDB.query.filter_by(id_user=id_user).order_by(func.lower(ListeFavorisDB.nom)).all()
    return json_result(True, listes=[liste_json(l) for l in listes]), 200


@sat_biblio.route("/listes-favoris/<int:id_>/", methods=["GET", "PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def liste_favoris(id_):
    liste, _, erreur = _liste_de_l_utilisateur(id_)
    if erreur:
        return erreur
    if request.method == "GET":
        tri = request.args.get("tri", "cote")
        return json_result(True, liste=liste_json(liste),
                           favoris=[favori_json(f) for f in favoris_tries(liste, tri)]), 200
    if request.method == "DELETE":
        db.session.delete(liste)
        db.session.commit()
        return json_result(True), 200
    donnees = donnees_json()
    nom, erreur = lire_texte(donnees, "nom", 200)
    if erreur:
        return json_result(False, message=erreur), 400
    if nom is not None and not nom:
        return json_result(False, message="Le nom de la liste est obligatoire."), 400
    description, erreur = lire_texte(donnees, "description", TAILLE_MAX_DESCRIPTION)
    if erreur:
        return json_result(False, message=erreur), 400
    if nom is not None:
        liste.nom = nom
    if description is not None:
        liste.description = description
    db.session.commit()
    return json_result(True, liste=liste_json(liste)), 200


@sat_biblio.route("/listes-favoris/<int:id_>/favoris/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def ajouter_a_la_liste(id_):
    liste, id_user, erreur = _liste_de_l_utilisateur(id_)
    if erreur:
        return erreur
    id_favori = lire_id(donnees_json(), "id_favori")
    favori = FavoriDB.query.filter_by(id=id_favori, id_user=id_user).first() if id_favori else None
    if not favori:
        return json_result(False, message="Favori introuvable."), 404
    if favori not in liste.favoris:
        liste.favoris.append(favori)
        db.session.commit()
    return json_result(True, liste=liste_json(liste), favori=favori_json(favori)), 200


@sat_biblio.route("/listes-favoris/<int:id_>/favoris/<int:id_favori>/", methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
def retirer_de_la_liste(id_, id_favori):
    liste, _, erreur = _liste_de_l_utilisateur(id_)
    if erreur:
        return erreur
    favori = next((f for f in liste.favoris if f.id == id_favori), None)
    if favori is not None:
        liste.favoris.remove(favori)
        db.session.commit()
    return json_result(True, liste=liste_json(liste)), 200


@sat_biblio.route("/listes-favoris/<int:id_>/export/", methods=["GET"])
@limiter.limit(EXPORT_LIMIT)
@validation_connexion_et_retour_defaut("email", TOUTES)
def exporter_liste(id_):
    liste, _, erreur = _liste_de_l_utilisateur(id_)
    if erreur:
        return erreur
    format_ = request.args.get("format", "xlsx")
    favoris_ = favoris_tries(liste, request.args.get("tri", "cote"))
    if format_ == "xlsx":
        contenu = export_liste_favoris.excel(liste, favoris_)
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif format_ == "pdf":
        contenu = export_liste_favoris.pdf(liste, favoris_, request.args.get("notes") == "1")
        mimetype = "application/pdf"
    else:
        return json_result(False, message="Format inconnu : xlsx ou pdf."), 400
    reponse = send_file(io.BytesIO(contenu), mimetype=mimetype, as_attachment=True,
                        download_name=export_liste_favoris.nom_de_fichier(liste.nom, format_), max_age=0)
    reponse.headers["Cache-Control"] = "private, no-store"
    return reponse
# endregion
