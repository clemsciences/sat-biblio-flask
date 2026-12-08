"""
Fonds privés : consultation. Modification et notes : voir fonds_prive_edition_routes.

Toutes les routes exigent une connexion, y compris en lecture : la consultation
des fonds privés est réservée aux utilisateurs connectés.

- GET /fonds-prives/                 liste paginée des fonds (filtre ``q``)
- GET /fonds-prives/<id>/            un fonds
- GET /fonds-prives/<id>/arbre/      l'arbre complet de ses éléments (sans textes longs)
- GET /elements-fonds-prive/<id>/    un élément, avec son fil d'Ariane et ses enfants
- GET /elements-fonds-prive/         recherche simple dans les éléments (``q``, ``id_fonds``)
"""
from flask import request
from sqlalchemy import func, or_

from sat_biblio_server import sat_biblio
from sat_biblio_server.data.fonds_prives import fonds_resume, fonds_complet, element_noeud, \
    element_complet, arbre
from sat_biblio_server.database import db, FondsPriveDB, ElementFondsPriveDB, NoteFondsPriveDB
from sat_biblio_server.routes import validation_connexion_et_retour_defaut
from sat_biblio_server.routes.utils import get_pagination
from sat_biblio_server.utils import json_result

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TAILLE_MAX = 200

# Colonnes triables : on ne passe jamais directement le paramètre de requête à order_by.
TRIS_FONDS = {"code": FondsPriveDB.code, "donateur": FondsPriveDB.donateur,
              "date_derniere_modification": FondsPriveDB.date_derniere_modification}


def _taille(taille):
    return max(1, min(taille, TAILLE_MAX))


def _motif_like(texte):
    """Motif LIKE où les jokers saisis par l'utilisateur sont pris littéralement."""
    echappe = texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{echappe}%"


@sat_biblio.route("/fonds-prives/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def liste_fonds_prives():
    n_page, taille, tri, decroissant = get_pagination(request)
    taille = _taille(taille)
    q = request.args.get("q", "").strip()

    requete = FondsPriveDB.query
    if q:
        motif = _motif_like(q)
        requete = requete.filter(or_(FondsPriveDB.code.like(motif, escape="\\"),
                                     FondsPriveDB.donateur.like(motif, escape="\\"),
                                     FondsPriveDB.notice.like(motif, escape="\\")))
    total = requete.count()

    colonne = TRIS_FONDS.get(tri, FondsPriveDB.code)
    requete = requete.order_by(colonne.desc() if decroissant else colonne.asc())
    page = requete.paginate(page=n_page, per_page=taille, error_out=False)

    ids = [f.id for f in page.items]
    comptes = dict(db.session.query(ElementFondsPriveDB.id_fonds, func.count(ElementFondsPriveDB.id))
                   .filter(ElementFondsPriveDB.id_fonds.in_(ids))
                   .group_by(ElementFondsPriveDB.id_fonds).all()) if ids else {}
    fonds = [fonds_resume(f, comptes.get(f.id, 0)) for f in page.items]
    return json_result(True, fonds=fonds, total=total), 200


@sat_biblio.route("/fonds-prives/<int:id_>/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def lire_fonds_prive(id_):
    fonds = db.session.get(FondsPriveDB, id_)
    if not fonds:
        return json_result(False, message="Fonds introuvable."), 404
    resultat = fonds_complet(fonds)
    resultat["n_elements"] = fonds.elements.count()
    return json_result(True, fonds=resultat), 200


@sat_biblio.route("/fonds-prives/<int:id_>/arbre/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def arbre_fonds_prive(id_):
    fonds = db.session.get(FondsPriveDB, id_)
    if not fonds:
        return json_result(False, message="Fonds introuvable."), 404
    # Seules les colonnes courtes sont chargées : les descriptions peuvent être très longues.
    elements = (ElementFondsPriveDB.query
                .options(db.load_only(ElementFondsPriveDB.id, ElementFondsPriveDB.parent_id,
                                      ElementFondsPriveDB.niveau, ElementFondsPriveDB.code,
                                      ElementFondsPriveDB.intitule, ElementFondsPriveDB.ordre))
                .filter_by(id_fonds=id_).all())
    # Nombre de notes par élément, pour les signaler dans l'arbre (une seule requête).
    n_notes = dict(db.session.query(NoteFondsPriveDB.id_element, func.count(NoteFondsPriveDB.id))
                   .filter(NoteFondsPriveDB.id_fonds == id_, NoteFondsPriveDB.id_element.isnot(None))
                   .group_by(NoteFondsPriveDB.id_element).all())
    return json_result(True, fonds=fonds_resume(fonds, len(elements)),
                       arbre=arbre(fonds, elements, n_notes)), 200


@sat_biblio.route("/elements-fonds-prive/<int:id_>/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def lire_element_fonds_prive(id_):
    element = db.session.get(ElementFondsPriveDB, id_)
    if not element:
        return json_result(False, message="Élément introuvable."), 404
    chemin = element.chemin()
    return json_result(True,
                       element=element_complet(element),
                       fonds=fonds_resume(element.fonds),
                       ariane=[element_noeud(n) for n in chemin[:-1]],
                       enfants=[element_noeud(e) for e in element.enfants]), 200


@sat_biblio.route("/elements-fonds-prive/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def liste_elements_fonds_prive():
    """Recherche simple (LIKE) en attendant l'index plein texte."""
    n_page, taille, _, _ = get_pagination(request)
    taille = _taille(taille)
    q = request.args.get("q", "").strip()
    id_fonds = request.args.get("id_fonds", "").strip()

    requete = ElementFondsPriveDB.query
    if id_fonds.isdigit():
        requete = requete.filter_by(id_fonds=int(id_fonds))
    if q:
        motif = _motif_like(q)
        requete = requete.filter(or_(ElementFondsPriveDB.intitule.like(motif, escape="\\"),
                                     ElementFondsPriveDB.description.like(motif, escape="\\")))
    total = requete.count()
    page = (requete.order_by(ElementFondsPriveDB.id_fonds, ElementFondsPriveDB.id)
            .paginate(page=n_page, per_page=taille, error_out=False))
    elements = []
    for e in page.items:
        noeud = element_noeud(e)
        noeud["id_fonds"] = e.id_fonds
        elements.append(noeud)
    return json_result(True, elements=elements, total=total), 200
