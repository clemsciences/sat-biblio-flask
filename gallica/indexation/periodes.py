"""
Repérage des repères chronologiques dans une page : années, siècles et périodes
historiques nommées.

Trois sources d'information, par ordre de fiabilité décroissante :

* les millésimes à quatre chiffres (« en 1560 »), bornés par l'année de
  publication du fascicule — un bulletin de 1883 ne parle pas de 1920 ;
* les siècles en chiffres romains, dont l'océrisation est notoirement
  maltraitée dans ce corpus (``xvne``, ``xvme``, ``xvn°``…) : les confusions
  ``ii``→``n`` et ``iii``→``m`` documentées dans ``gallica/CLAUDE.md`` sont
  défaites avant lecture ;
* les périodes nommées (« époque gallo-romaine », « Moyen Âge »…), converties
  en bornes numériques par la table ``PERIODES_NOMMEES``.
"""
import re
from dataclasses import dataclass, field

from indexation.normalisation import normaliser

_ANNEE = re.compile(r"\b(1\d{3})\b")
_FOURCHETTE = re.compile(r"\b(1\d{3})\s*[-–—]\s*(1\d{3})\b")
# « xviie siècle », y compris les formes océrisées de travers.
_SIECLE = re.compile(
    r"\b(?:([ivxlcdmn]{1,7})[ec°«»*'\"]{0,2}\s*,\s*)?"             # « les xve, xvie et xviie siècles »
    r"(?:([ivxlcdmn]{1,7})[ec°«»*'\"]{0,2}\s+(?:et|,)\s+)?"
    r"([ivxlcdmn]{1,7})[ec°«»*'\"]{0,2}\s+siecles?",
    re.IGNORECASE)
_VALEURS_ROMAINES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}

# Bornes conventionnelles, volontairement larges : elles servent à filtrer, pas
# à trancher un débat de périodisation.
PERIODES_NOMMEES: dict[str, tuple[int, int]] = {
    "néolithique": (-6000, -2200),
    "âge du bronze": (-2200, -800),
    "âge du fer": (-800, -52),
    "gaulois": (-500, -52),
    "gallo-romain": (-52, 486),
    "antiquité": (-800, 476),
    "mérovingien": (481, 751),
    "carolingien": (751, 987),
    "moyen âge": (476, 1492),
    "renaissance": (1450, 1600),
    "guerres de religion": (1562, 1598),
    "ancien régime": (1589, 1789),
    "révolution": (1789, 1799),
    "empire": (1804, 1815),
    "restauration": (1814, 1830),
    "second empire": (1852, 1870),
    "grande guerre": (1914, 1918),
}
_MOTIFS_PERIODES = {nom: re.compile(r"\b" + normaliser(nom).replace(" ", r"\s+") + r"[a-z]{0,3}\b")
                    for nom in PERIODES_NOMMEES}


@dataclass
class Chronologie:
    """Repères chronologiques repérés dans une page."""

    annees: list[int] = field(default_factory=list)
    siecles: list[int] = field(default_factory=list)
    periodes: list[str] = field(default_factory=list)
    debut: int | None = None
    fin: int | None = None


def _lire_romain(chiffres: str) -> int | None:
    """
    Lit un siècle en chiffres romains, y compris océrisé de travers.

    Dans ce corpus les siècles vont de i à xxi : ``m`` et ``d`` n'y apparaissent
    jamais légitimement et trahissent une confusion océrique (``iii`` lu ``m``,
    ``ii`` lu ``n``).
    """
    chiffres = chiffres.lower().replace("m", "iii").replace("n", "ii")
    # Un « c » final est le plus souvent la désinence « e » mal océrisée
    # (« xvnc » pour « xviie ») : on retente sans lui si la lecture échoue.
    for essai in (chiffres, chiffres.rstrip("c")):
        if not essai or any(c not in _VALEURS_ROMAINES for c in essai):
            continue
        valeurs = [_VALEURS_ROMAINES[c] for c in essai]
        total = 0
        for i, valeur in enumerate(valeurs):
            total += -valeur if i + 1 < len(valeurs) and valeur < valeurs[i + 1] else valeur
        if 1 <= total <= 21:
            return total
    return None


def analyser(texte: str, annee_publication: int) -> Chronologie:
    """Repères chronologiques d'une page, bornés par l'année de publication."""
    plat = normaliser(texte)
    chrono = Chronologie()

    annees = {int(a) for a in _ANNEE.findall(plat) if 1000 <= int(a) <= annee_publication}
    chrono.annees = sorted(annees)

    siecles = {(a - 1) // 100 + 1 for a in annees}
    for groupes in _SIECLE.findall(plat):
        for chiffres in groupes:
            siecle = _lire_romain(chiffres) if chiffres else None
            if siecle:
                siecles.add(siecle)
    chrono.siecles = sorted(siecles)

    bornes = [(a, a) for a in annees]
    bornes += [((s - 1) * 100 + 1, s * 100) for s in siecles]
    for debut, fin in _FOURCHETTE.findall(plat):
        if 1000 <= int(debut) <= int(fin) <= annee_publication:
            bornes.append((int(debut), int(fin)))
    for nom, motif in _MOTIFS_PERIODES.items():
        if motif.search(plat):
            chrono.periodes.append(nom)
            bornes.append(PERIODES_NOMMEES[nom])

    if bornes:
        chrono.debut = min(b for b, _ in bornes)
        chrono.fin = max(f for _, f in bornes)
    return chrono
