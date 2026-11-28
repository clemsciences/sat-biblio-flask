"""
Éditeurs normalisés : liste, doublons probables et fusion.

Chaque référence bibliographique porte deux éditeurs :
- ``editeur`` : tel qu'imprimé dans le livre, pour citer l'ouvrage ; jamais
  modifié ici ;
- ``editeur_normalise`` : même valeur pour toutes les références d'un même
  éditeur, pour la recherche et le tri.

Fusionner des éditeurs remplace un ou plusieurs éditeurs normalisés par un
autre dans toutes les références concernées (comme la fusion des auteurs).

- GET  /publishers/              éditeurs normalisés et nombre de références (``q``, pagination)
- GET  /publishers/references/   références d'un éditeur normalisé (``nom``)
- GET  /publishers/duplicates/   groupes d'éditeurs probablement identiques
- POST /publishers/merge/        {"garder": "...", "fusionner": ["...", ...]}

Doublons et fusion : droit gestionnaire ; liste et références : tout utilisateur connecté
(autocomplétion des formulaires).
"""
import collections
import json
import re

from flask import request
from sqlalchemy import func

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, ReferenceBibliographiqueLivre2023DB
from sat_biblio_server.database.db_manager import text_sort_key, compact_key
from sat_biblio_server.managers.log_manager import LogEventManager
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.utils import get_pagination, get_current_user_id
from sat_biblio_server.utils import json_result, UserRight

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

Ref = ReferenceBibliographiqueLivre2023DB
TAILLE_MAX = 500
LONGUEUR_MAX = 200

# Mots trop courants pour rapprocher deux éditeurs à eux seuls.
MOTS_VIDES = {"de", "du", "des", "la", "le", "les", "l", "d", "et", "a", "au", "aux", "en", "fils", "cie", "co",
              "impr", "imprimerie", "imprimeur", "libr", "librairie", "libraire", "ed", "eds", "edit", "editions",
              "edition", "editeur", "editeurs", "societe", "ste", "presses", "paris", "tours", "the", "of", "and",
              "verlag", "publishing", "press"}


def _mots_significatifs(nom):
    return {m for m in re.findall(r"\w+", text_sort_key(nom)) if len(m) > 2 and m not in MOTS_VIDES}


def _comptes():
    """{éditeur normalisé: nombre de références}, éditeurs inconnus exclus."""
    return dict(db.session.query(Ref.editeur_normalise, func.count(Ref.id))
                .filter(Ref.editeur_normalise != "")
                .group_by(Ref.editeur_normalise).all())


@sat_biblio.route("/publishers/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def liste_editeurs():
    n_page, taille, tri, decroissant = get_pagination(request)
    taille = max(1, min(taille, TAILLE_MAX))
    cle = text_sort_key(request.args.get("q", ""))

    nombre = func.count(Ref.id).label("n_references")
    graphies = func.count(func.distinct(Ref.editeur)).label("n_graphies")
    requete = (db.session.query(Ref.editeur_normalise, nombre, graphies)
               .filter(Ref.editeur_normalise != "")
               .group_by(Ref.editeur_normalise))
    if cle:
        requete = requete.filter(func.sort_key(Ref.editeur_normalise).like(f"%{cle}%"))
    total = requete.count()

    if tri == "n_references":
        ordre = [nombre.desc() if decroissant else nombre.asc(), func.sort_key(Ref.editeur_normalise)]
    else:
        colonne = func.sort_key(Ref.editeur_normalise)
        ordre = [colonne.desc() if decroissant else colonne.asc()]
    lignes = requete.order_by(*ordre).limit(taille).offset((max(1, n_page) - 1) * taille).all()
    editeurs = [dict(nom=nom, n_references=n, n_graphies=g) for nom, n, g in lignes]
    return json_result(True, editeurs=editeurs, total=total), 200


@sat_biblio.route("/publishers/references/", methods=["GET"])
@validation_connexion_et_retour_defaut("email", ["GET"])
def references_editeur():
    nom = request.args.get("nom", "")
    references = (Ref.query.filter(Ref.editeur_normalise == nom)
                  .order_by(func.sort_key(Ref.titre)).limit(TAILLE_MAX).all())
    total = Ref.query.filter(Ref.editeur_normalise == nom).count()
    graphies = collections.Counter(r.editeur for r in Ref.query.filter(Ref.editeur_normalise == nom)
                                   .with_entities(Ref.editeur))
    return json_result(True, total=total,
                       graphies=[dict(editeur=e, n_references=n) for e, n in graphies.most_common()],
                       references=[dict(id=r.id, titre=r.titre, editeur=r.editeur,
                                        lieu_edition=r.lieu_edition, annee=r.annee)
                                   for r in references]), 200


def doublons_probables(comptes):
    """
    Regroupe les éditeurs normalisés probablement identiques :
    - même forme sans accents, casse ni ponctuation (« Picard » / « Pïcard ») ;
    - tous les mots significatifs de l'un se retrouvent dans l'autre
      (« Mame » / « Alfred Mame et fils », « Perrin » / « Librairie académique Perrin »).
    Les groupes sont construits autour de l'éditeur le plus court ; un même
    éditeur peut apparaître dans plusieurs groupes.
    """
    noms = list(comptes)
    mots = {n: _mots_significatifs(n) for n in noms}
    index = collections.defaultdict(set)
    for n, ms in mots.items():
        for m in ms:
            index[m].add(n)

    groupes = {}
    for n in noms:
        if not mots[n]:
            continue
        candidats = set.intersection(*(index[m] for m in mots[n])) - {n}
        if candidats:
            membres = frozenset(candidats | {n})
            groupes.setdefault(membres, (n, "mots"))

    par_cle = collections.defaultdict(set)
    for n in noms:
        par_cle[compact_key(n)].add(n)
    for cle, membres in par_cle.items():
        if cle and len(membres) > 1:
            groupes[frozenset(membres)] = (sorted(membres, key=lambda x: -comptes[x])[0], "graphie")

    resultat = []
    for membres, (pivot, raison) in groupes.items():
        editeurs = sorted(membres, key=lambda x: (-comptes[x], text_sort_key(x)))
        resultat.append(dict(
            pivot=pivot, raison=raison,
            n_references=sum(comptes[e] for e in membres),
            editeurs=[dict(nom=e, n_references=comptes[e]) for e in editeurs]))
    # Les variantes de graphie d'abord (presque sûres), puis les plus gros groupes.
    resultat.sort(key=lambda g: (g["raison"] != "graphie", -g["n_references"], text_sort_key(g["pivot"])))
    return resultat


@sat_biblio.route("/publishers/duplicates/", methods=["GET"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["GET"])
def doublons_editeurs():
    n_page, taille, _, _ = get_pagination(request)
    taille = max(1, min(taille, TAILLE_MAX))
    cle = text_sort_key(request.args.get("q", ""))
    groupes = doublons_probables(_comptes())
    if cle:
        groupes = [g for g in groupes if any(cle in text_sort_key(e["nom"]) for e in g["editeurs"])]
    debut = (max(1, n_page) - 1) * taille
    return json_result(True, total=len(groupes), groupes=groupes[debut:debut + taille]), 200


@sat_biblio.route("/publishers/merge/", methods=["POST"])
@validation_droit_et_retour_defaut(UserRight.gestionnaire, ["POST"])
def fusionner_editeurs():
    data = request.get_json(silent=True) or {}
    garder = re.sub(r"\s+", " ", str(data.get("garder") or "")).strip()
    fusionner = data.get("fusionner") or []
    if not isinstance(fusionner, list):
        return json_result(False, message="« fusionner » doit être une liste d'éditeurs."), 400
    fusionner = {str(e) for e in fusionner if str(e) != garder}

    if not garder:
        return json_result(False, message="Indiquer l'éditeur normalisé à garder."), 400
    if len(garder) > LONGUEUR_MAX:
        return json_result(False, message=f"L'éditeur normalisé dépasse {LONGUEUR_MAX} caractères."), 400
    if not fusionner:
        return json_result(False, message="Indiquer au moins un éditeur à fusionner, différent de celui à garder."), 400

    references = Ref.query.filter(Ref.editeur_normalise.in_(fusionner)).all()
    if not references:
        return json_result(False, message="Aucune référence ne porte ces éditeurs."), 404

    ids = [r.id for r in references]
    anciens = collections.Counter(r.editeur_normalise for r in references)
    for r in references:
        # Passage par l'ORM (et non un UPDATE en masse) : la date de dernière
        # modification de chaque référence est mise à jour.
        r.editeur_normalise = garder
    db.session.commit()

    LogEventManager(db).add_update_event(0, get_current_user_id(), Ref.__tablename__,
                                         values=json.dumps(dict(action="merge_publishers", garder=garder,
                                                                fusionnes=dict(anciens), references=ids),
                                                           ensure_ascii=False))
    return json_result(True, message=f"{len(ids)} référence(s) rattachée(s) à « {garder} ».",
                       n_references=len(ids)), 200
