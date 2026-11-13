"""
Métadonnées d'un fascicule : année, ARK, tome, trimestre, type de publication.

L'année et l'identifiant Gallica se lisent dans le nom du fichier
(``{annee}_{ark}.txt``, cf. ``fetch_bulletins.py``). Le tome et le trimestre ne
sont disponibles que dans la page de titre, dont la mise en page a changé au fil
d'un siècle et demi de publication ; les motifs ci-dessous couvrent les formes
rencontrées dans le corpus (« T. XXIV. — 1928-1930 », « TOME LI 2005 »,
« 3e et 4e TRIMESTRES 1930 »).
"""
import os
import re
from dataclasses import dataclass, asdict

from indexation.normalisation import sans_accents

_NOM_FICHIER = re.compile(r"^(\d{4})_([A-Za-z0-9]+)\.txt$")
_TOME = re.compile(r"\bT(?:\.|OME)\s*([IVXLCDM]{1,8})\b")
_TRIMESTRE = re.compile(r"(\d)(?:ER|E)S?\s+(?:ET\s+\d(?:ER|E)S?\s+)?TRIMESTRES?", re.IGNORECASE)
_SERIE = re.compile(r"(\d)(?:E|ER)\s+SERIE,?\s*T\.?\s*([IVXLCDM]{1,8})", re.IGNORECASE)

TITRE_PERIODIQUE = "Bulletin de la Société archéologique de Touraine"
TITRE_MEMOIRES = "Mémoires de la Société archéologique de Touraine"


@dataclass
class Fascicule:
    """Identité bibliographique d'un fascicule."""

    ark: str
    annee: int
    type_publication: str        # « bulletin » ou « mémoire »
    tome: str = ""               # chiffres romains tels qu'imprimés, ex. « XXIV »
    trimestre: str = ""          # ex. « 3e et 4e »
    serie: str = ""              # ex. « 2e série, t. VIII »
    titre_fascicule: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def _titre(f: "Fascicule") -> str:
    base = TITRE_MEMOIRES if f.type_publication == "mémoire" else TITRE_PERIODIQUE
    morceaux = [base]
    if f.tome:
        morceaux.append(f"t. {f.tome}")
    if f.trimestre:
        morceaux.append(f"{f.trimestre} trimestre" + ("s" if " et " in f.trimestre else ""))
    morceaux.append(str(f.annee))
    return ", ".join(morceaux)


def lire_metadonnees(nom_fichier: str, premieres_pages: list[str]) -> Fascicule:
    """
    Construit les métadonnées à partir du nom de fichier et des pages liminaires.

    ``premieres_pages`` : le texte des toutes premières vues (3 suffisent) ; la
    page de titre n'est pas toujours la première vue (couverture, faux-titre).
    """
    m = _NOM_FICHIER.match(os.path.basename(nom_fichier))
    if not m:
        raise ValueError(f"Nom de fichier inattendu : {nom_fichier}")
    annee, ark = int(m.group(1)), m.group(2)

    entete = sans_accents(" ".join(premieres_pages[:3])).upper()
    type_publication = "mémoire" if re.search(r"\bMEMOIRES?\b", entete[:400]) else "bulletin"

    tome = _TOME.search(entete)
    trimestre = _TRIMESTRE.search(entete)
    serie = _SERIE.search(entete)

    fascicule = Fascicule(
        ark=ark,
        annee=annee,
        type_publication=type_publication,
        tome=tome.group(1) if tome else "",
        trimestre=trimestre.group(0).lower().replace("trimestres", "").replace("trimestre", "").strip()
        if trimestre else "",
        serie=f"{serie.group(1)}e série, t. {serie.group(2)}" if serie else "",
    )
    fascicule.titre_fascicule = _titre(fascicule)
    return fascicule
