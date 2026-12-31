"""

"""

import datetime
import json
import re
import unicodedata
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sat_biblio_server.utils import UserRight, DateHeureUtils

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]


db = SQLAlchemy()


def update_date_derniere_modification(mapper, connection, target):
    if hasattr(target, 'date_derniere_modification'):
        target.date_derniere_modification = datetime.datetime.now()


def extract_year_from_text(value):
    """Renvoie la première année (18xx/19xx/20xx) trouvée dans une chaîne, sinon None.

    Le champ `annee_obtention` est un texte libre (ex. "achat 12.06.2012",
    "don Schweitz") : on en extrait une année pour permettre le filtrage.
    """
    if value is None:
        return None
    m = re.search(r"(?:18|19|20)\d{2}", str(value))
    return int(m.group(0)) if m else None


def text_sort_key(value):
    """Forme d'un texte pour le tri et la recherche : sans accents ni casse.

    SQLite compare les chaînes octet par octet : sans cela « éditions Perrin »
    ou « Œuvre des martyrs » seraient rangés après « Z ». On retire aussi la
    ponctuation de tête (« (Tours) », « . Recueil… »). Les chaînes vides et
    NULL donnent "".
    """
    if value is None:
        return ""
    s = str(value).casefold().replace("œ", "oe").replace("æ", "ae")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"^[^\w]+", "", s).strip()


def compact_key(value):
    """Comme text_sort_key, sans aucune ponctuation ni espace : « C. L. D. » -> « cld »."""
    return re.sub(r"[\W_]", "", text_sort_key(value))


# Mentions d'éditeur inconnu (« s. ed. », « s. n. »…), comparées sans ponctuation ni espaces.
EDITEURS_INCONNUS = {"", "sed", "se", "sn", "sansediteur", "editeurinconnu", "inconnu"}


def est_editeur_inconnu(value) -> bool:
    return compact_key(value) in EDITEURS_INCONNUS


def editeur_normalise_par_defaut(editeur) -> str:
    """Éditeur normalisé proposé à partir de l'éditeur tel qu'imprimé.

    Simple nettoyage des espaces ; une mention d'éditeur inconnu donne "".
    Le regroupement des variantes se fait ensuite à la main (fusion).
    """
    if est_editeur_inconnu(editeur):
        return ""
    return re.sub(r"\s+", " ", str(editeur)).strip()[:200]


def completer_editeur_normalise(mapper, connection, target):
    """Avant écriture d'une référence : un éditeur normalisé vide est déduit de
    l'éditeur tel qu'imprimé. Couvre tous les chemins de création (formulaires,
    imports, scripts) sans avoir à les modifier un par un."""
    if not (target.editeur_normalise or "").strip():
        target.editeur_normalise = editeur_normalise_par_defaut(target.editeur)


@event.listens_for(Engine, "connect")
def register_sqlite_functions(dbapi_connection, connection_record):
    """Enregistre les fonctions SQL personnalisées (disponibles pour SQLite)."""
    if hasattr(dbapi_connection, "create_function"):
        # Import paresseux : évite tout cycle d'import à l'initialisation du paquet.
        from sat_biblio_server.data.gazetteer import normalize_place
        from sat_biblio_server.data.mots_clefs import formes_indexees, mots_indexes
        dbapi_connection.create_function("extract_year", 1, extract_year_from_text)
        dbapi_connection.create_function("normalize_place", 1, normalize_place)
        dbapi_connection.create_function("sort_key", 1, text_sort_key, deterministic=True)
        dbapi_connection.create_function("compact_key", 1, compact_key, deterministic=True)
        dbapi_connection.create_function("keywords_words", 1, mots_indexes, deterministic=True)
        dbapi_connection.create_function("keywords_forms", 1, formes_indexees, deterministic=True)


class JsonEncodedDict(db.TypeDecorator):
    @property
    def python_type(self):
        pass

    impl = db.String

    def process_bind_param(self, value, dialect):
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        return json.loads(value)


def row_to_dict(row):
    result = {}
    for c in row.__table__.columns:
        value = getattr(row, c.name)
        if c.name != "mdp_hash":
            if type(value) == UserRight:
                result[c.name] = value.name
            elif isinstance(value, datetime.datetime):
                dt = DateHeureUtils()
                dt.from_datetime(value)
                result[c.name] = dt.to_json()
            else:
                result[c.name] = value
    return result


def to_date(jour, mois, annee):
    jour_mois_annee = datetime.date(annee, mois, jour)
    return jour_mois_annee
