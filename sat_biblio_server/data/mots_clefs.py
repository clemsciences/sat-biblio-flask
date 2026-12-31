"""
Mots-clefs du catalogue : les termes du champ « aide à la recherche » des enregistrements.

Ils sont séparés par deux espaces (c'est la forme des inventaires importés), par une virgule ou par un
point-virgule ; une espace seule ne sépare rien, car elle est aussi dans les termes composés
(« géographie historique »). L'interface suit les mêmes règles (services/motsClefs.js).
"""
import re
from collections import Counter
from typing import Iterable, List

from sqlalchemy import and_, func, true

from sat_biblio_server.database.db_manager import text_sort_key

SEPARATEUR = "  "


def cle(terme) -> str:
    """Forme de comparaison d'un terme : sans accents, ni casse, ni ponctuation."""
    return re.sub(r"[\W_]+", " ", text_sort_key(terme)).strip()


def decouper(texte) -> List[str]:
    """Termes du texte, dans l'ordre et tels que saisis ; seule la répétition d'une même forme est retirée."""
    termes = (re.sub(r"\s+", " ", terme).strip() for terme in re.split(r"\s{2,}|[;,]", texte or ""))
    return list(dict.fromkeys(terme for terme in termes if terme))


def nettoyer(texte) -> str:
    """Le même texte, avec le séparateur habituel et sans répétition."""
    return SEPARATEUR.join(decouper(texte))


def mots_indexes(texte) -> str:
    """Fonction SQLite `keywords_words` : « Touraine  Joué-lès-Tours » -> « touraine joue les tours »,
    précédé d'une espace."""
    return f" {cle(' '.join(decouper(texte)))}"


def formes_indexees(texte) -> str:
    """Fonction SQLite `keywords_forms` : « Touraine  Joué-lès-Tours » -> « |Touraine|Joué-lès-Tours| »."""
    return f"|{'|'.join(decouper((texte or '').replace(chr(34), '')))}|"


def filtre(colonne, saisie):
    """Condition SQL d'une recherche par mots-clefs.

    Chaque mot saisi doit être le début d'un mot de l'aide à la recherche, sans tenir compte des accents ni
    de la casse (« tour amb » trouve « Touraine  Amboise »). Un terme entre guillemets doit être un mot-clef
    entier, sous cette forme exacte (« "histoire" » ne trouve ni « Histoire » ni « histoire Art »).
    """
    exacts = [re.sub(r"\s+", " ", terme).strip() for terme in re.findall(r'"([^"]*)"', saisie)]
    mots = cle(re.sub(r'"[^"]*"', " ", saisie)).split()
    return and_(true(),
                *(func.instr(func.keywords_forms(colonne), f"|{exact}|") > 0 for exact in exacts if exact),
                *(func.instr(func.keywords_words(colonne), f" {mot}") > 0 for mot in mots))


def compter(textes: Iterable) -> List[dict]:
    """Mots-clefs employés et nombre d'enregistrements de chacun, chaque variante d'écriture à part."""
    nombres = Counter(terme for texte in textes for terme in decouper(texte))
    return [{"text": terme, "count": nombre} for terme, nombre in nombres.items()]
