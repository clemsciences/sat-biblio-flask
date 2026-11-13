"""
Normalisation de texte partagée par les différents modules d'indexation.
"""
import re
import unicodedata

_NON_MOT = re.compile(r"[^0-9a-z]+")


def sans_accents(texte: str) -> str:
    """Supprime les diacritiques (« Vouvray » et « Vouvrây » deviennent identiques)."""
    decompose = unicodedata.normalize("NFD", texte)
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def normaliser(texte: str) -> str:
    """Forme de comparaison : minuscules, sans accents, ligatures développées."""
    texte = texte.replace("Œ", "OE").replace("œ", "oe").replace("Æ", "AE").replace("æ", "ae")
    return sans_accents(texte).lower()


def tokens(texte: str) -> list[str]:
    """Tokens alphanumériques de la forme normalisée, pour les comparaisons floues."""
    return [t for t in _NON_MOT.split(normaliser(texte)) if t]
