"""
Mots-clefs du catalogue : les termes du champ « aide à la recherche » des enregistrements.

Ils sont séparés par une espace, et les termes composés s'écrivent avec des tirets (« Touraine
vie-quotidienne »). Les notices pas encore converties séparent leurs termes par deux espaces, une virgule
ou un point-virgule ; une espace seule y fait partie d'un terme composé (« Touraine  vie quotidienne »).
L'interface suit les mêmes règles (services/motsClefs.js).
"""
import re
from collections import Counter
from typing import Iterable, List

from sqlalchemy import and_, func, true

from sat_biblio_server.database.db_manager import text_sort_key

ANCIEN_SEPARATEUR = r"\s{2,}|[;,]"


def cle(terme) -> str:
    """Forme de comparaison d'un terme : sans accents, ni casse, ni ponctuation."""
    return re.sub(r"[\W_]+", " ", text_sort_key(terme)).strip()


def decouper(texte) -> List[str]:
    """Termes du texte, dans l'ordre et tels que saisis ; seule la répétition d'une même forme est retirée."""
    texte = (texte or "").strip()
    separateur = ANCIEN_SEPARATEUR if re.search(ANCIEN_SEPARATEUR, texte) else r"\s"
    termes = (re.sub(r"\s+", " ", terme).strip() for terme in re.split(separateur, texte))
    return list(dict.fromkeys(terme for terme in termes if terme))


def joindre(termes) -> str:
    """Texte à enregistrer : une espace entre les termes, ou deux tant qu'un terme contient une espace."""
    termes = list(dict.fromkeys(termes))
    return ("  " if any(" " in terme for terme in termes) else " ").join(termes)


def nettoyer(texte) -> str:
    """Le même texte, avec un séparateur uniforme et sans répétition."""
    return joindre(decouper(texte))


def remplacer(texte, fusionnes, garder) -> str:
    """Le texte où les mots-clefs `fusionnes` (formes exactes) deviennent `garder`, une seule fois."""
    return joindre(garder if terme in fusionnes else terme for terme in decouper(texte))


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
