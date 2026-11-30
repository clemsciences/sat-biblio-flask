"""
Découpage d'un fichier de texte océrisé en pages et récupération du numéro de
page imprimé.

Rappel du format produit par ``fetch_bulletins.py`` : une ligne = une vue
océrisée non vide. L'indice de ligne n'est donc **pas** le numéro de vue Gallica
(les vues sans texte ont été écartées) ; il sert d'identifiant stable interne
sous le nom ``ordre``.

Le numéro imprimé, lui, se lit dans le texte : l'entête de page est océrisée en
tête (parfois en pied) de ligne, sous des formes variables selon les époques
(« — 38 — » avant-guerre, « 45 » seul dans les volumes récents). Comme ces
motifs attrapent aussi des nombres parasites (dates, cotes, prix), un candidat
n'est retenu que si ses voisins immédiats confirment le même écart
``numero - ordre`` ; les pages restantes sont déduites par continuité.
"""
import re
from collections import Counter
from dataclasses import dataclass

_MOTIFS_TETE = (
    re.compile(r"^[\W_]{0,6}(\d{1,4})\s*[—–\-]"),   # « — 38 — texte »
    re.compile(r"^(\d{1,4})\s+\D"),                  # « 45 texte »
)
_MOTIFS_PIED = (
    re.compile(r"[—–\-]\s*(\d{1,4})[\W_]{0,6}$"),   # « texte — 38 — »
    re.compile(r"\s(\d{1,4})$"),                     # « texte 45 »
)
# Pagination liminaire en chiffres romains : « - lx - », « — XI — ».
_MOTIF_ROMAIN = re.compile(
    r"^[\W_]{0,4}(m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3}))\s*[—–\-]",
    re.IGNORECASE)
_VALEURS_ROMAINES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100, "d": 500, "m": 1000}

# Nombre de pages voisines examinées pour confirmer un candidat.
_FENETRE = 12
# Nombre minimum de voisins partageant le même écart pour valider un candidat.
_SOUTIEN_MIN = 2


@dataclass
class Page:
    """Une vue océrisée d'un fascicule."""

    ordre: int                  # 1 = première vue non vide du fichier
    texte: str
    numero_imprime: int | None  # numéro de page tel qu'imprimé dans le volume
    numero_estime: bool         # True si déduit par continuité, non lu sur la page
    romain: bool = False        # pagination liminaire en chiffres romains

    @property
    def numero_affiche(self) -> str:
        """Numéro tel qu'il doit apparaître dans une citation (« 38 », « xii »)."""
        if self.numero_imprime is None:
            return ""
        return entier_vers_romain(self.numero_imprime) if self.romain else str(self.numero_imprime)


def romain_vers_entier(chiffres: str) -> int:
    """« xlii » -> 42. La chaîne est supposée déjà validée par _MOTIF_ROMAIN."""
    valeurs = [_VALEURS_ROMAINES[c] for c in chiffres.lower()]
    total = 0
    for i, valeur in enumerate(valeurs):
        total += -valeur if i + 1 < len(valeurs) and valeur < valeurs[i + 1] else valeur
    return total


def entier_vers_romain(valeur: int) -> str:
    """42 -> « xlii », pour restituer la pagination liminaire dans les citations."""
    table = ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"),
             (50, "l"), (40, "xl"), (10, "x"), (9, "ix"), (5, "v"), (4, "iv"), (1, "i"))
    sortie = []
    for seuil, chiffres in table:
        while valeur >= seuil:
            sortie.append(chiffres)
            valeur -= seuil
    return "".join(sortie)


def _candidats_romains(ligne: str) -> set[int]:
    """Numéros de page en chiffres romains lisibles en tête de ligne."""
    m = _MOTIF_ROMAIN.match(ligne[:16])
    if m and m.group(1):
        valeur = romain_vers_entier(m.group(1))
        if 0 < valeur < 500:
            return {valeur}
    return set()


def _candidats(ligne: str) -> set[int]:
    """Numéros de page plausibles lisibles en tête ou en pied de la ligne."""
    trouves = set()
    for motifs, extrait in ((_MOTIFS_TETE, ligne[:24]), (_MOTIFS_PIED, ligne[-24:])):
        for motif in motifs:
            m = motif.search(extrait)
            if m:
                valeur = int(m.group(1))
                if 0 < valeur < 2000:
                    trouves.add(valeur)
    return trouves


def _ecarts_confirmes(candidats: dict[int, set[int]]) -> dict[int, int]:
    """
    Écart ``numero - ordre`` retenu pour chaque page où un candidat est confirmé.

    Sur une suite de pages sans vue manquante, cet écart est constant ; il ne
    change qu'aux endroits où une vue sans texte a été écartée à la récupération
    (couverture, planche hors-texte). On choisit donc, pour chaque page, l'écart
    le plus soutenu par les pages voisines.
    """
    ordres = sorted(candidats)
    confirmes = {}
    for i, ordre in enumerate(ordres):
        soutiens = Counter()
        for j in range(max(0, i - 8), min(len(ordres), i + 9)):
            voisin = ordres[j]
            if voisin == ordre or abs(voisin - ordre) > _FENETRE:
                continue
            soutiens.update({v - voisin for v in candidats[voisin]}
                            & {v - ordre for v in candidats[ordre]})
        if soutiens:
            ecart, soutien = soutiens.most_common(1)[0]
            if soutien >= _SOUTIEN_MIN:
                confirmes[ordre] = ecart
    return confirmes


def numeroter(textes: list[str]) -> list[Page]:
    """Construit les pages d'un fascicule à partir de ses lignes de texte."""
    candidats, romains = {}, {}
    for i, ligne in enumerate(textes, start=1):
        trouves = _candidats(ligne)
        en_romain = _candidats_romains(ligne)
        if en_romain:
            romains[i] = en_romain
            trouves |= en_romain
        if trouves:
            candidats[i] = trouves

    confirmes = _ecarts_confirmes(candidats)
    ancres = sorted(confirmes)

    pages = []
    for ordre, texte in enumerate(textes, start=1):
        if ordre in confirmes:
            numero = ordre + confirmes[ordre]
            pages.append(Page(ordre, texte, numero, False, numero in romains.get(ordre, ())))
            continue
        # Écart de l'ancre confirmée la plus proche (en priorité celle qui précède).
        precedentes = [a for a in ancres if a < ordre]
        suivantes = [a for a in ancres if a > ordre]
        if precedentes:
            ecart = confirmes[precedentes[-1]]
        elif suivantes:
            ecart = confirmes[suivantes[0]]
        else:
            ecart = None
        numero = ordre + ecart if ecart is not None else None
        if numero is not None and numero <= 0:
            numero = None  # pages liminaires non paginées
        # Le style de numérotation (arabe/romain) est celui de l'ancre voisine.
        voisine = precedentes[-1] if precedentes else (suivantes[0] if suivantes else None)
        en_romain = bool(voisine and (voisine + confirmes[voisine]) in romains.get(voisine, ()))
        pages.append(Page(ordre, texte, numero, numero is not None, en_romain))
    return pages


def lire_fascicule(chemin, transformer=None) -> list[Page]:
    """Lit un fichier ``textes/{annee}_{ark}.txt`` et renvoie ses pages.

    ``transformer`` reçoit la liste des lignes brutes (une par page) et renvoie
    la liste à utiliser, par exemple pour masquer les listes de membres.
    """
    with open(chemin, encoding="utf-8") as f:
        lignes = f.read().split("\n")
    if transformer is not None:
        lignes = transformer(lignes)
    lignes = [l.strip() for l in lignes]
    return numeroter([l for l in lignes if l])
