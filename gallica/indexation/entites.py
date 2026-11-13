"""
Repérage des personnes, lieux et sujets d'une page à l'aide d'un gazetteer.

Deux sources, toutes deux hors ligne :

* **La table de publication 2004 de la SAT** (paquet ``sat-biblio-referencement``,
  base ``publication_table_2004.db``) : plus d'une dizaine de milliers de
  vedettes déjà validées par la Société, qui suivent une convention typographique
  exploitable — les personnes sont en capitales (``ACHON (François d')``), les
  lieux et les matières en bas de casse (``Abilly``, ``Abris de vigne``).
* **La liste des communes d'Indre-et-Loire** (``data/communes_37.txt``, INSEE via
  geo.api.gouv.fr), qui fiabilise la distinction entre toponyme et matière.

Le repérage se fait par recherche de n-grammes normalisés : c'est plus lent
qu'un automate d'Aho-Corasick mais sans dépendance supplémentaire, et les
frontières de mots sont exactes par construction. Une occurrence n'est retenue
que si le premier mot porte une majuscule dans le texte d'origine, ce qui écarte
l'essentiel des homonymies avec le vocabulaire courant (``abreuvoir``, ``bois``).
"""
import os
import re
import sqlite3
from dataclasses import dataclass

from indexation import PACKDIR
from indexation.normalisation import normaliser

PERSONNE, LIEU, SUJET = "personne", "lieu", "sujet"

_MOT = re.compile(r"[0-9A-Za-zÀ-ÖØ-öø-ÿ'’\-]+")
_CAPITALES = re.compile(r"^[A-ZÀ-ÖØ-Þ][A-ZÀ-ÖØ-Þ'’\-\s]{2,}$")
_PRENOM = re.compile(r"\(([^)]+)\)")
# Résidus de renvois bibliographiques dans les vedettes : « - B.1998, 509 ».
_RENVOI = re.compile(r"[-–—]?\s*[BM]\.?\s*\d{4}.*$")
_LONGUEUR_MIN = 4
_NGRAMME_MAX = 4

# Titres, civilités et particules qui précèdent un patronyme dans les bulletins.
# Ils servent à confirmer une vedette de personne dont le patronyme est aussi un
# nom commun (« la Chambre des avoués » ne cite pas Crespin Chambre).
_MARQUEURS_PERSONNE = {
    "m", "mm", "mme", "mmes", "mlle", "mgr", "monsieur", "madame", "mademoiselle",
    "abbe", "pere", "frere", "soeur", "saint", "sainte", "dom", "cardinal", "eveque",
    "archeveque", "chanoine", "cure", "dr", "docteur", "maitre", "me", "feu",
    "comte", "comtesse", "baron", "baronne", "marquis", "marquise", "duc", "duchesse",
    "roi", "reine", "prince", "princesse", "sieur", "general", "colonel", "commandant",
    "capitaine", "lieutenant", "president", "professeur", "notaire", "avocat",
    "de", "d", "du", "des", "par", "chez",
}
_PARTICULES = {"de", "d", "du", "des", "la", "le", "les", "von", "van"}
_ARTICLES = {"la", "le", "les", "l", "un", "une", "du", "des"}
_ARTICLE_INITIAL = re.compile(r"^(?:le|la|les|l['’])\s*", re.IGNORECASE)
# Renvois de la table de publication (« Briche (la) - Voir Hommes ») : ce ne
# sont pas des vedettes mais des indications de navigation.
_RENVOI_VOIR = re.compile(r"\bvoir\b", re.IGNORECASE)
# Vedette suivie d'un prénom entre parenthèses : c'est une personne, même
# lorsque la table ne l'a pas composée en capitales (« Benoît (Anne-Marie) »).
_VEDETTE_PERSONNE = re.compile(r"^[^()]{2,40}\(\s*[A-ZÀ-Þ][^)]*\)\s*$")

COMMUNES_37 = os.path.join(PACKDIR, "data", "communes_37.txt")
LIEUX_HORS_37 = os.path.join(PACKDIR, "data", "lieux_hors_37.txt")
_ROMAIN = re.compile(r"^[IVXLCDM]{1,7}$")


@dataclass(frozen=True)
class Entree:
    """Une vedette du gazetteer."""

    libelle: str
    type_: str
    article_initial: bool = False   # « Le Grand-Pressigny », « La Riche »


def _nettoyer(vedette: str) -> str:
    return _RENVOI.sub("", vedette).strip(" .,;-—–")


def _abreger(vedette: str) -> str:
    """
    Réduit une vedette à sa forme courte, utilisable comme étiquette de facette.

    La table de publication accroche aux vedettes des qualificatifs parfois très
    longs (« Binet (Anne), fille de Jean et épouse de Victor Barguin ») : on garde
    le nom et le prénom entre parenthèses, sans la suite.
    """
    court = re.match(r"^([^()]{1,60}\([^)]{0,40}\))", vedette)
    if court:
        return court.group(1).strip()
    return vedette.split(",")[0].strip()[:60]


def _joli_libelle(vedette: str) -> str:
    """
    « ACHON (François d') » -> « Achon (François d') ».

    Les vedettes de la table de publication sont composées en capitales ; on les
    rend lisibles pour l'affichage des facettes sans toucher à leur structure.
    """
    def mot(m: str) -> str:
        if not m.isupper() or len(m) < 2 or _ROMAIN.match(m):
            return m        # « CHARLES VII » garde son chiffre romain
        minuscule = m.lower()
        if minuscule.strip("'’") in _PARTICULES:
            return minuscule
        return "-".join(part.capitalize() for part in minuscule.split("-"))

    return re.sub(r"[^\s(),]+", lambda m: mot(m.group(0)), vedette)


def _formes(vedette: str, type_: str) -> list[tuple[str, str]]:
    """
    Formes de surface sous lesquelles une vedette peut apparaître dans le texte,
    avec le libellé à afficher pour chacune.

    « ACHON (François d') » se rencontre dans les bulletins sous « d'Achon » ou
    « François d'Achon » : on indexe donc le patronyme seul et la forme
    développée, jamais la vedette telle quelle (qui n'apparaît nulle part).
    Le patronyme seul ne désigne pas forcément la personne inscrite à la table de
    publication — plusieurs Boucher ont écrit dans les bulletins — il est donc
    étiqueté du seul patronyme, sans le prénom de la vedette.
    """
    base = _nettoyer(vedette)
    if not base:
        return []
    tete = re.split(r"[(,]", base)[0].strip()
    formes = {tete: _joli_libelle(tete) if type_ == PERSONNE else _joli_libelle(_abreger(base))}
    if type_ == PERSONNE:
        prenom = _PRENOM.search(base)
        if prenom:
            formes[f"{prenom.group(1).strip()} {tete}"] = _joli_libelle(_abreger(base))
    if type_ == LIEU:
        # « Le Grand-Pressigny » s'écrit « le Grand-Pressigny » en cours de phrase :
        # l'article y est en bas de casse et ne peut pas amorcer un repérage.
        sans_article = _ARTICLE_INITIAL.sub("", tete)
        if sans_article != tete and len(sans_article) >= _LONGUEUR_MIN:
            formes[sans_article] = _joli_libelle(base)
    return [(normaliser(f), libelle) for f, libelle in formes.items()
            if len(f) >= _LONGUEUR_MIN and not f.strip().isdigit()]


class Gazetteer:
    """Index des vedettes, interrogeable page par page."""

    def __init__(self, entrees: dict[str, Entree]):
        self.entrees = entrees

    @classmethod
    def charger(cls, chemin_table_2004: str, chemin_communes: str = COMMUNES_37,
                chemin_lieux: str = LIEUX_HORS_37) -> "Gazetteer":
        communes = set()
        for chemin in (chemin_communes, chemin_lieux):
            if not os.path.exists(chemin):
                continue
            for ligne in open(chemin, encoding="utf-8"):
                ligne = ligne.strip()
                if ligne and not ligne.startswith("#"):
                    communes.add(ligne)

        entrees: dict[str, Entree] = {}

        def ajouter(vedette: str, type_: str):
            nettoyee = _nettoyer(vedette)
            avec_article = bool(_ARTICLE_INITIAL.match(nettoyee))
            for forme, libelle in _formes(vedette, type_):
                # Les listes de toponymes sont chargées en premier et font foi :
                # une vedette de la table 2004 ne peut que promouvoir un sujet en
                # lieu, jamais renommer un lieu déjà connu (« Blois » ne devient
                # pas « Blois (Robert II de) »).
                connue = entrees.get(forme)
                if connue is None or (type_ == LIEU and connue.type_ != LIEU):
                    entrees[forme] = Entree(libelle, type_, avec_article)

        for commune in communes:
            ajouter(commune, LIEU)

        if os.path.exists(chemin_table_2004):
            connexion = sqlite3.connect(f"file:{chemin_table_2004}?mode=ro", uri=True)
            try:
                vedettes = [r[0] for r in connexion.execute("SELECT name FROM named_entities")]
            finally:
                connexion.close()
            normalisees_communes = {normaliser(c) for c in communes}
            for vedette in vedettes:
                nettoyee = _nettoyer(vedette)
                if len(nettoyee) < _LONGUEUR_MIN or _RENVOI_VOIR.search(nettoyee):
                    continue
                tete = re.split(r"[(,]", nettoyee)[0].strip()
                if len(tete) < _LONGUEUR_MIN or any(c.isdigit() for c in tete):
                    continue      # résidus de renvois bibliographiques mal découpés
                if normaliser(tete) in normalisees_communes:
                    type_ = LIEU
                elif _CAPITALES.match(tete) or _VEDETTE_PERSONNE.match(nettoyee):
                    type_ = PERSONNE
                else:
                    type_ = SUJET
                ajouter(vedette, type_)

        return cls(entrees)

    def reperer(self, texte: str) -> dict[str, list[str]]:
        """Vedettes reconnues dans une page, regroupées par type."""
        mots = list(_MOT.finditer(texte))
        formes = [normaliser(m.group(0)) for m in mots]
        trouvees: dict[str, set[str]] = {PERSONNE: set(), LIEU: set(), SUJET: set()}

        for i, mot in enumerate(mots):
            if not mot.group(0)[:1].isupper():
                continue          # une vedette commence toujours par une majuscule
            for taille in range(min(_NGRAMME_MAX, len(mots) - i), 0, -1):
                entree = self.entrees.get(" ".join(formes[i:i + taille]))
                if not entree:
                    continue
                if entree.type_ == PERSONNE and not self._personne_confirmee(mots, formes, i, taille):
                    break
                if entree.type_ == LIEU and not entree.article_initial \
                        and i > 0 and formes[i - 1].strip("'’") in _ARTICLES:
                    break         # « la Monnaie de Tours » n'est pas la commune de Monnaie
                trouvees[entree.type_].add(entree.libelle)
                break             # on retient la plus longue vedette à cette position
        return {type_: sorted(valeurs) for type_, valeurs in trouvees.items()}

    @staticmethod
    def _personne_confirmee(mots, formes, i: int, taille: int) -> bool:
        """
        Un patronyme n'est retenu que si la page en fait bien un nom de personne.

        Deux indices suffisent, et ce sont ceux qu'emploient les bulletins :
        la composition en capitales (« Léon MADAMET », « M. DE GRANDMAISON »)
        ou un titre / une particule juste avant (« M. », « l'abbé », « de »).
        """
        if any(len(mots[j].group(0)) > 2 and mots[j].group(0).isupper()
               for j in range(i, i + taille)):
            return True
        return i > 0 and formes[i - 1].strip("'’") in _MARQUEURS_PERSONNE
