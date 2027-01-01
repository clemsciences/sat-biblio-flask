"""
Manages records in the library.

Records are hints to manage books in the library.
"""
import datetime
import json
import logging
import os
import re

from flask import request, session, send_file
from sqlalchemy import or_, and_, func
from sqlalchemy.orm import joinedload

import sat_biblio_server.data.validation as dv
from sat_biblio_server.managers.catalogue_manager import Catalogue2025, Catalogue2025Row
from sat_biblio_server.managers.export_manager import ExportCatalogueManager
from sat_biblio_server import sat_biblio, Author2023DB
from sat_biblio_server.data.models_2023 import Enregistrement2023, ReferenceBibliographiqueLivre2023, Author2023, \
    EnregistrementComplet2023
from sat_biblio_server.database import db, ReferenceBibliographiqueLivre2023DB, \
    Enregistrement2023DB
from sat_biblio_server.database.books_2023 import HelperAuthorBook2023
from sat_biblio_server.managers.log_manager import LogEventManager
from sat_biblio_server.routes.utils import get_current_user_id
from sat_biblio_server.routes import validation_droit_et_retour_defaut, get_pagination, validation_connexion_et_retour_defaut
from sat_biblio_server.utils import json_result, UserRight
from sat_biblio_server.data import mots_clefs
from sat_biblio_server.data.dublin_core import from_data_to_dublin_core, dublin_core_dict_to_xml
from flask import Response
from sat_biblio_server.limiter import limiter, EXPORT_LIMIT

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

def _parse_int(value):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _parse_date(value):
    if not value:
        return None
    try:
        return datetime.datetime.strptime(str(value).strip()[:10], "%Y-%m-%d")
    except (TypeError, ValueError):
        return None


class RecordWithReferenceHelper:

    @staticmethod
    def build_filtered_query(args):
        """Construit la requête des enregistrements en appliquant tous les filtres.

        Utilisé de façon uniforme par la liste paginée, le comptage et l'export.
        """
        cote = args.get("cote", "")
        titre = args.get("titre", "")
        mot_clef = args.get("mot_clef", "")
        author = args.get("author", "")
        lieu_publication = args.get("lieu_publication", "")
        editeur = args.get("editeur", "").strip()

        the_query = Enregistrement2023DB.query
        if cote:
            the_query = the_query.filter(Enregistrement2023DB.cote.ilike(f"%{cote}%"))
        if lieu_publication:
            # On compare les formes normalisées du lieu (mêmes règles que le
            # gazetteer des statistiques) pour un regroupement cohérent : ainsi
            # « Tours » ne capture pas « Chambray-lès-Tours ». .has() génère un
            # EXISTS, comme pour les autres critères sur la référence.
            from sat_biblio_server.data.gazetteer import normalize_place
            normalized_place = normalize_place(lieu_publication)
            the_query = the_query.filter(
                Enregistrement2023DB.reference.has(
                    func.normalize_place(ReferenceBibliographiqueLivre2023DB.lieu_edition)
                    == normalized_place
                )
            )
        if editeur:
            # Comparaison sans accents ni casse (fonction SQLite sort_key), sur
            # l'éditeur normalisé ou sur l'éditeur tel qu'imprimé.
            # .has() (EXISTS) plutôt qu'une jointure, comme pour les autres
            # critères sur la référence.
            # Les formes compactes (sans ponctuation ni espaces) rapprochent en
            # plus « C.L.D. » et « CLD ».
            from sat_biblio_server.database.db_manager import text_sort_key, compact_key
            motif = f"%{text_sort_key(editeur)}%"
            conditions = [
                func.sort_key(ReferenceBibliographiqueLivre2023DB.editeur_normalise).like(motif),
                func.sort_key(ReferenceBibliographiqueLivre2023DB.editeur).like(motif),
            ]
            if compact_key(editeur):
                motif_compact = f"%{compact_key(editeur)}%"
                conditions += [
                    func.compact_key(ReferenceBibliographiqueLivre2023DB.editeur_normalise).like(motif_compact),
                    func.compact_key(ReferenceBibliographiqueLivre2023DB.editeur).like(motif_compact),
                ]
            the_query = the_query.filter(Enregistrement2023DB.reference.has(or_(*conditions)))
        # Titre et auteur ne passent pas par des jointures : deux jointures sur la
        # référence rendaient la requête ambiguë quand les deux filtres étaient
        # combinés, et la jointure sur les auteurs comptait deux fois un ouvrage
        # dont plusieurs auteurs correspondent.
        if titre:
            the_query = the_query.filter(Enregistrement2023DB.reference.has(
                ReferenceBibliographiqueLivre2023DB.titre.ilike(f"%{titre}%")))
        if mot_clef:
            the_query = the_query.filter(mots_clefs.filtre(Enregistrement2023DB.aide_a_la_recherche, mot_clef))
        if author:
            # Sous-requête IN non corrélée, calculée une seule fois : un EXISTS
            # imbriqué (reference.has(authors.any(...))) est évalué pour chaque
            # exemplaire et prend plus de 20 s sur le catalogue complet.
            references_de_l_auteur = (
                db.session.query(HelperAuthorBook2023.c.id_reference_biblio_livre)
                .join(Author2023DB, Author2023DB.id == HelperAuthorBook2023.c.id_author)
                .filter(or_(Author2023DB.first_name.ilike(f"%{author}%"),
                            Author2023DB.family_name.ilike(f"%{author}%")))
            )
            the_query = the_query.filter(Enregistrement2023DB.id_reference.in_(references_de_l_auteur)
            ).options(
                joinedload(Enregistrement2023DB.reference)
                .joinedload(ReferenceBibliographiqueLivre2023DB.authors)
            )

        the_query = RecordWithReferenceHelper._apply_annee_obtention_filter(the_query, args)
        the_query = RecordWithReferenceHelper._apply_annee_publication_filter(the_query, args)
        the_query = RecordWithReferenceHelper._apply_date_modif_filter(the_query, args)
        return the_query

    @staticmethod
    def _apply_annee_obtention_filter(the_query, args):
        mode = args.get("annee_obtention_mode", "").strip()
        field = Enregistrement2023DB.annee_obtention
        if mode == "empty":
            return the_query.filter(or_(field.is_(None), func.trim(field) == ""))
        # extract_year est une fonction SQLite enregistrée dans __init__.py
        year = func.extract_year(field)
        if mode == "before":
            y = _parse_int(args.get("annee_obtention_year"))
            if y is not None:
                return the_query.filter(year < y)
        elif mode == "after":
            y = _parse_int(args.get("annee_obtention_year"))
            if y is not None:
                return the_query.filter(year > y)
        elif mode == "between":
            y_min = _parse_int(args.get("annee_obtention_year_min"))
            y_max = _parse_int(args.get("annee_obtention_year_max"))
            if y_min is not None:
                the_query = the_query.filter(year >= y_min)
            if y_max is not None:
                the_query = the_query.filter(year <= y_max)
        return the_query

    @staticmethod
    def _apply_annee_publication_filter(the_query, args):
        """Filtre sur l'année de publication (champ texte `annee` de la référence).

        Comme `annee` est du texte libre (« s. d. », « 1989 »…), on en extrait
        l'année via la fonction SQLite `extract_year`. Le critère porte sur la
        référence liée et est appliqué via .has() (EXISTS), comme les autres
        critères sur la référence.
        """
        mode = args.get("annee_publication_mode", "").strip()
        if not mode:
            return the_query
        # extract_year est une fonction SQLite enregistrée dans db_manager.py
        year = func.extract_year(ReferenceBibliographiqueLivre2023DB.annee)
        relation = Enregistrement2023DB.reference
        if mode == "empty":
            # « Non renseigné » = aucune année exploitable (couvre « s. d. », vide, NULL).
            return the_query.filter(relation.has(year.is_(None)))
        if mode == "before":
            y = _parse_int(args.get("annee_publication_year"))
            if y is not None:
                return the_query.filter(relation.has(year < y))
        elif mode == "after":
            y = _parse_int(args.get("annee_publication_year"))
            if y is not None:
                return the_query.filter(relation.has(year > y))
        elif mode == "between":
            y_min = _parse_int(args.get("annee_publication_year_min"))
            y_max = _parse_int(args.get("annee_publication_year_max"))
            criteria = []
            if y_min is not None:
                criteria.append(year >= y_min)
            if y_max is not None:
                criteria.append(year <= y_max)
            if criteria:
                return the_query.filter(relation.has(and_(*criteria)))
        return the_query

    @staticmethod
    def _apply_date_modif_filter(the_query, args):
        mode = args.get("date_modif_mode", "").strip()
        field = Enregistrement2023DB.date_derniere_modification
        if mode == "empty":
            return the_query.filter(field.is_(None))
        one_day = datetime.timedelta(days=1)
        if mode == "before":
            d = _parse_date(args.get("date_modif"))
            if d is not None:
                return the_query.filter(field < d)
        elif mode == "after":
            d = _parse_date(args.get("date_modif"))
            if d is not None:
                return the_query.filter(field >= d + one_day)
        elif mode == "between":
            d_min = _parse_date(args.get("date_modif_min"))
            d_max = _parse_date(args.get("date_modif_max"))
            if d_min is not None:
                the_query = the_query.filter(field >= d_min)
            if d_max is not None:
                the_query = the_query.filter(field < d_max + one_day)
        return the_query

    @staticmethod
    def compute_count(args):
        filtered_total = RecordWithReferenceHelper.build_filtered_query(args).count()
        total = Enregistrement2023DB.query.count()
        return total, filtered_total


# region enregistrement
@sat_biblio.route("/book-records-with-reference/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", ["POST", "PUT"])
@validation_droit_et_retour_defaut(UserRight.editeur, ["POST", "PUT"])
def book_records_with_reference():
    if request.method == "POST":
        data = request.get_json()
        if dv.check_enregistrement_complet(data):
            reference_db, enregistrement_db = EnregistrementComplet2023.from_data_to_db(data)

            db.session.add(reference_db)
            db.session.commit()

            enregistrement_db.id_reference = reference_db.id
            db.session.add(enregistrement_db)
            db.session.commit()

            LogEventManager(db).add_create_event(reference_db.id, get_current_user_id(),
                                                 ReferenceBibliographiqueLivre2023DB.__tablename__,
                                                 values = json.dumps(
                                                     ReferenceBibliographiqueLivre2023.from_db_to_data(reference_db)))
            LogEventManager(db).add_create_event(enregistrement_db.id, get_current_user_id(),
                                                 Enregistrement2023DB.__tablename__,
                                                 values=json.dumps(
                                                     Enregistrement2023.from_db_to_data(enregistrement_db)))
            return json_result(True, id=enregistrement_db.id,
                               message="L'enregistrement a correctement été sauvegardé."), 201
        return json_result(False, message="Erreur de la sauvegarde de l'enregistrement."), 400
    elif request.method == "GET":
        n_page, size, sort_by, sort_desc = get_pagination(request)

        # region filtre
        the_query = RecordWithReferenceHelper.build_filtered_query(request.args)
        # endregion

        if sort_by:
            if sort_by == "cote":
                field = Enregistrement2023DB.cote
            elif sort_by == "annee_obtention":
                field = Enregistrement2023DB.annee_obtention
            elif sort_by == "date_derniere_modification":
                field = Enregistrement2023DB.date_derniere_modification
            elif sort_by == "editeur":
                # Sous-requête corrélée plutôt qu'une jointure, pour ne pas
                # multiplier les lignes de la requête filtrée. sort_key ignore
                # accents, casse et ponctuation de tête. Éditeur inconnu ("")
                # -> NULL, pour le placer en fin de liste dans les deux sens.
                field = (db.session.query(func.nullif(func.sort_key(ReferenceBibliographiqueLivre2023DB.editeur_normalise), ""))
                         .filter(ReferenceBibliographiqueLivre2023DB.id == Enregistrement2023DB.id_reference)
                         .correlate(Enregistrement2023DB)
                         .scalar_subquery())
            else:
                field = Enregistrement2023DB.cote

            if sort_desc:
                order = field.desc()
            else:
                order = field.asc()
            if sort_by == "editeur":
                order = order.nulls_last()
            the_query = the_query.order_by(order, Enregistrement2023DB.id.desc() if sort_desc
                                           else Enregistrement2023DB.id.asc())
        elif sort_desc:
            the_query = the_query.order_by(Enregistrement2023DB.cote.desc(), Enregistrement2023DB.id.desc())
        else:
            the_query = the_query.order_by(Enregistrement2023DB.cote.asc(), Enregistrement2023DB.id.asc())

        total, filtered_total = RecordWithReferenceHelper.compute_count(request.args)

        enregistrements = []
        for record_db in the_query.paginate(page=n_page, per_page=size).items:
            record = Enregistrement2023.from_db_to_data(record_db)
            # print(record)
            if record and record['reference']:
                record["authors"] = ", ".join([author["first_name"] + " " + author["family_name"] for author in record["reference"]['authors']])
                record["editeur"] = record["reference"].get("editeur", "")
                record["editeur_normalise"] = record["reference"].get("editeur_normalise", "")
                record["reference"] = record['reference']['titre']
                enregistrements.append(record)
            else:
                logging.error(f"record id = {record_db.id} record found "
                              f"but no bound reference")
        return json_result(True, enregistrements=enregistrements,
                           filtered_total=filtered_total,  total=total), 200

@sat_biblio.route("/book-records-with-reference/export/", methods=["GET"])
@limiter.limit(EXPORT_LIMIT)
def book_records_with_reference_export():
    if request.method == "GET":
        # region filtre
        the_query = RecordWithReferenceHelper.build_filtered_query(request.args)
        the_query = the_query.order_by(Enregistrement2023DB.cote)

        enregistrements = []
        for record_db in the_query.all():
            enregistrements.append(record_db)

        catalogue_to_export = Catalogue2025()
        catalogue_to_export.rows = [Catalogue2025Row(record_db) for record_db in enregistrements]
        complete_path = ExportCatalogueManager.export_2025(os.path.join(os.getcwd(), "export"), catalogue_to_export, "export-recherche-", "Export de la recherche", False)
        # return json_result(True, complete_path=complete_path), 200
        return send_file(complete_path)
    return json_result(False, message="Erreur lors de l'export."), 400


@sat_biblio.route("/book-records-with-reference/<int:id_>/", methods=["GET", "DELETE", "PUT"])
@validation_connexion_et_retour_defaut("email", ["DELETE", "PUT"])
@validation_droit_et_retour_defaut(UserRight.editeur, ["DELETE", "PUT"])
def book_record_with_reference(id_):
    if request.method == "GET":
        # TODO valide?
        record = None
        reference = None
        enregistrement_complet = None
        previous_record_db = Enregistrement2023DB.query.filter_by(id=id_).first()
        if previous_record_db:
            logging.warning(ReferenceBibliographiqueLivre2023.get_references_by_record(id_, 1, 10, ""))
            # logging.warning(Author.get_authors_by_record(id_, 1, 10, ""))
            record = Enregistrement2023.from_db_to_data(previous_record_db)
            reference_db = ReferenceBibliographiqueLivre2023DB.query.filter_by(id=previous_record_db.reference.id).first()
            if reference_db:
                enregistrement_complet = EnregistrementComplet2023.from_db_to_data(reference_db, previous_record_db)
                # enregistrement["reference"] = ReferenceBibliographiqueLivre2023.from_db_to_data(reference_db)
                # enregistrement["reference"]["text"] = enregistrement_db.reference.titre
                # enregistrement["reference"]["value"] = enregistrement_db.id_reference
                reference = ReferenceBibliographiqueLivre2023.from_db_to_data(reference_db)
                authors = [
                    dict(text=f"{author_db.first_name} {author_db.family_name}", value=author_db.id,
                         family_name=author_db.family_name, first_name=author_db.first_name)
                    for author_db in reference_db.authors]
                reference["authors"] = authors
                enregistrement_complet["authors"] = authors
                return json_result(True,
                                   record=record,
                                   reference=reference,
                                   record_with_reference=enregistrement_complet), 200
        return json_result(False), 404
    elif request.method == "DELETE":
        previous_record_db = Enregistrement2023DB.query.filter_by(id=id_).first()
        if previous_record_db:
            record_data = Enregistrement2023.from_db_to_data(previous_record_db)
            db.session.delete(previous_record_db)
            db.session.commit()
            LogEventManager(db).add_delete_event(previous_record_db.id, get_current_user_id(),
                                                 Enregistrement2023DB.__tablename__,
                                                 values=json.dumps(record_data))  # TODO
            return json_result(True), 204
        else:
            return json_result(False), 404
    elif request.method == "PUT":
        data = request.get_json(silent=True)

        if isinstance(data, dict) and dv.check_enregistrement_complet(data):
            previous_record_db = Enregistrement2023DB.query.filter_by(id=id_).first()
            if previous_record_db is None:
                return json_result(False, "Cet enregistrement n'existe pas."), 404
            previous_reference_db = (ReferenceBibliographiqueLivre2023DB
                                     .query
                                     .filter_by(id=previous_record_db.id_reference)
                                     .first())
            if previous_reference_db is None:
                return json_result(False, "La référence de cet enregistrement n'existe pas."), 404
            previous_reference_data = ReferenceBibliographiqueLivre2023.from_db_to_data(previous_reference_db)
            previous_record_data = Enregistrement2023.from_db_to_data(previous_record_db)
            current_reference_db, current_record_db = EnregistrementComplet2023.from_data_to_db(data)

            previous_record_db.observations = current_record_db.observations
            previous_record_db.cote = current_record_db.cote
            previous_record_db.annee_obtention = current_record_db.annee_obtention
            # previous_record_db.nb_exemplaire_supp = current_record_db.nb_exemplaire_supp
            previous_record_db.provenance = current_record_db.provenance
            previous_record_db.aide_a_la_recherche = current_record_db.aide_a_la_recherche

            previous_reference_db.authors = current_reference_db.authors
            if "authors_form" in data:  # absent : on garde la valeur enregistrée
                previous_reference_db.authors_form = current_reference_db.authors_form or ""
            previous_reference_db.titre = current_reference_db.titre
            previous_reference_db.editeur = current_reference_db.editeur
            previous_reference_db.editeur_normalise = current_reference_db.editeur_normalise
            previous_reference_db.lieu_edition = current_reference_db.lieu_edition
            previous_reference_db.annee = current_reference_db.annee
            previous_reference_db.nb_page = current_reference_db.nb_page
            previous_reference_db.date_derniere_modification = current_reference_db.date_derniere_modification
            previous_reference_db.description = current_reference_db.description

            previous_record_db.reference = previous_reference_db


            # if "id_reference" in data:
            #     previous_record_db.id_reference = data["id_reference"]
            # if "description" in data:
            #     previous_record_db.description = data["description"]
            # if "cote" in data:
            #     previous_record_db.cote = data["cote"]
            # if "annnee" in data:
            #     previous_record_db.annee = data["annee"]
            # if "nb_exemplaire_supp" in data:
            #     previous_record_db.nb_exemplaire_supp = data["nb_exemplaire_supp"]
            # if "provenance" in data:
            #     previous_record_db.provenance = data["provenance"]
            # if "aide_a_la_recherche" in data:
            #     previous_record_db.aide_a_la_recherche = data["aide_a_la_recherche"]
            #
            # previous_record_db.
            db.session.commit()



            # L'événement de la référence porte l'identifiant de la référence, et « new » décrit les
            # lignes telles qu'enregistrées (les objets de from_data_to_db sont temporaires, sans id).
            LogEventManager(db).add_update_event(previous_reference_db.id,
                                                 get_current_user_id(),
                                                 ReferenceBibliographiqueLivre2023DB.__tablename__,
                                                 values=json.dumps(dict(previous=previous_reference_data,
                                                                        new=ReferenceBibliographiqueLivre2023.from_db_to_data(previous_reference_db))))
            LogEventManager(db).add_update_event(id_,
                                                 get_current_user_id(),
                                                 Enregistrement2023DB.__tablename__,
                                                 values=json.dumps(dict(previous=previous_record_data,
                                                                        new=Enregistrement2023.from_db_to_data(previous_record_db))))
            return json_result(True, "Enregistrement correctement mis à jour."), 200
        return json_result(False, "Echec de la mise à jour de l'enregistrement : données incomplètes."), 400
    return json_result(False, "Echec de la requête."), 404


@sat_biblio.route("/book-records-with-reference/count/", methods=["GET"])
def book_records_with_reference_count():
    total, filtered_total = RecordWithReferenceHelper.compute_count(request.args)
    logging.debug(filtered_total)
    return json_result(True, total=total, filtered_total=filtered_total), 200
# endregion


# region dublin core download
@sat_biblio.route("/book-records-with-reference/<int:id_>/dublin-core/", methods=["GET"])
def download_book_record_with_reference_dublin_core(id_):
    export_format = request.args.get("format", "json").lower()
    previous_record_db = Enregistrement2023DB.query.filter_by(id=id_).first()
    if previous_record_db:
        reference_db = ReferenceBibliographiqueLivre2023DB.query.filter_by(id=previous_record_db.reference.id).first()
        if reference_db:
            record_data = Enregistrement2023.from_db_to_data(previous_record_db)
            reference_data = ReferenceBibliographiqueLivre2023.from_db_to_data(reference_db)
            authors_data = [
                dict(text=f"{author_db.first_name} {author_db.family_name}", value=author_db.id,
                     family_name=author_db.family_name, first_name=author_db.first_name)
                for author_db in reference_db.authors]
            dublin_core = from_data_to_dublin_core(record_data, reference_data, authors_data)
            if export_format == "xml":
                content = dublin_core_dict_to_xml(dublin_core)
                filename = f"dublin-core-enregistrement-{id_}.xml"
                mimetype = "application/xml; charset=utf-8"
            else:
                content = json.dumps(dublin_core, ensure_ascii=False, indent=2)
                filename = f"dublin-core-enregistrement-{id_}.json"
                mimetype = "application/json; charset=utf-8"
            return Response(content,
                            mimetype=mimetype,
                            headers={"Content-Disposition": f"attachment; filename={filename}"})
    return json_result(False), 404

# region entries
@sat_biblio.route("/book-records-with-reference/<int:id_>/entries/", methods=["GET"])
def get_record_with_reference_entries(id_):
    n_page, size, sort_by, sort_desc = get_pagination(request)
    entry_type = request.args.get("type", "")
    entries = []
    if entry_type == "author":
        authors = Author2023.get_authors_by_record(id_, n_page, size, sort_by)
        entries.extend(authors)
    elif entry_type == "reference":
        references = ReferenceBibliographiqueLivre2023.get_references_by_record(id_, n_page, size, sort_by)
        entries.extend(references)
    return json_result(True, entries=entries), 200


@sat_biblio.route("/book-records-with-reference/<int:id_>/entries/count/", methods=["GET"])
def get_record_with_reference_count_entries(id_):
    entry_type = request.args.get("type", "")
    total = 0
    if entry_type == "author":
        author_count = Author2023.get_authors_by_record_count(id_)
        total += author_count
    elif entry_type == "reference":
        reference_count = ReferenceBibliographiqueLivre2023.get_references_by_record_count(id_)
        total += reference_count
    return json_result(True, total=total), 200
# endregion
