"""
Correspondance entre l'ordre d'une page dans le texte océrisé et le numéro de
vue Gallica.

``fetch_bulletins.py`` n'a conservé que les vues contenant du texte : l'ordre
d'une page dans le fichier dérive donc de son numéro de vue, et l'écart croît le
long du volume (vérifié sur 1883 : ~1 vue d'écart à l'ordre 44, ~9 à l'ordre
334). Sans nouvelle interrogation de Gallica, trois sources d'ancres sont
exploitables :

0. ``textes/vues/{base}.json`` — vues confirmées par les éditeurs dans le
   lecteur du dépôt ``sat-bulletins`` (« C'est l'image de cette page »), au
   format ``{"ancres": {"ordre": vue, …}}``. Elles sont certaines et priment
   sur les deux autres sources.
1. ``textes/tests/{base}-evaluation.md`` — chaque document d'évaluation tire
   trois vues au hasard et porte, lorsqu'un bénévole l'a remplie, la
   transcription humaine de la vue. Le rapprochement de cette transcription avec
   le texte océrisé donne un couple (ordre, vue) certain.
2. ``textes/pagination/{ark}.json`` — export éventuel du service ``Pagination``
   de Gallica, au format ``{"vues": [{"vue": 45, "numero": 37}, …]}``. Non
   produit pour l'instant ; le module l'exploite dès qu'il est présent.

Entre deux ancres la vue est **interpolée** (drapeau ``vue_exacte`` à faux) ; en
dehors de leur portée elle reste inconnue, plutôt que de proposer aux
utilisateurs un lien Gallica faux.
"""
import json
import os
import re
from collections import Counter

from indexation.normalisation import tokens

_BLOC_TRANSCRIPTION = re.compile(
    r"<!--\s*TRANSCRIPTION:START page=(\d+)\s*-->(.*?)<!--\s*TRANSCRIPTION:END page=\1\s*-->",
    re.DOTALL)
# Marqueur laissé par le générateur tant que la transcription n'a pas été faite.
_A_FAIRE = re.compile(r"^\s*#\s*à faire\s*$", re.MULTILINE | re.IGNORECASE)

# Recouvrement minimal de vocabulaire pour accepter un rapprochement.
_SEUIL_SIMILARITE = 0.35


def _similarite(reference: list[str], candidat: list[str]) -> float:
    """
    Part du vocabulaire de la transcription humaine retrouvée dans la page.

    Le rapport est volontairement asymétrique : rapporter au plus court des deux
    textes ferait remonter les pages de titre de quelques mots, qui obtiendraient
    un score parfait par accident.
    """
    if not reference or not candidat:
        return 0.0
    communs = Counter(reference) & Counter(candidat)
    return sum(communs.values()) / len(reference)


def ancres_depuis_evaluations(chemin_md: str, textes_pages: list[str]) -> list[tuple[int, int]]:
    """Couples (ordre, vue) déduits d'un document d'évaluation rempli."""
    if not os.path.exists(chemin_md):
        return []
    contenu = open(chemin_md, encoding="utf-8").read()
    sacs = [tokens(t) for t in textes_pages]

    ancres = []
    for vue, transcription in _BLOC_TRANSCRIPTION.findall(contenu):
        transcription = _A_FAIRE.sub("", transcription).strip()
        if len(transcription) < 200:      # transcription absente ou trop courte
            continue
        reference = tokens(transcription)
        scores = [(_similarite(reference, sac), i + 1) for i, sac in enumerate(sacs)]
        meilleur, ordre = max(scores)
        if meilleur >= _SEUIL_SIMILARITE:
            ancres.append((ordre, int(vue)))
    return _monotones(ancres)


def _monotones(ancres: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """
    Ne garde que des ancres strictement croissantes en ordre **et** en vue.

    Une vue mal rapprochée casse la monotonie ; comme l'interpolation en dépend,
    mieux vaut écarter l'ancre douteuse que produire des liens Gallica faux.
    """
    retenues: list[tuple[int, int]] = []
    for ordre, vue in sorted(set(ancres)):
        if retenues and (ordre <= retenues[-1][0] or vue <= retenues[-1][1]):
            continue
        if vue < ordre:
            continue        # une vue ne peut pas précéder son propre rang
        retenues.append((ordre, vue))
    return retenues


def ancres_depuis_pagination(chemin_json: str, numeros_imprimes: list[int | None]) -> list[tuple[int, int]]:
    """
    Couples (ordre, vue) déduits d'un export du service ``Pagination`` de Gallica.

    Le rapprochement se fait par le numéro de page imprimé, seule information
    commune aux deux sources.
    """
    if not os.path.exists(chemin_json):
        return []
    donnees = json.load(open(chemin_json, encoding="utf-8"))
    par_numero = {}
    for entree in donnees.get("vues", []):
        numero = entree.get("numero")
        if isinstance(numero, int):
            par_numero.setdefault(numero, entree["vue"])   # 1re occurrence seulement

    ancres = []
    for ordre, numero in enumerate(numeros_imprimes, start=1):
        if numero in par_numero:
            ancres.append((ordre, par_numero[numero]))
    return sorted(set(ancres))


def ancres_confirmees(chemin_json: str) -> list[tuple[int, int]]:
    """Couples (ordre, vue) confirmés par un éditeur dans le lecteur des bulletins."""
    if not os.path.exists(chemin_json):
        return []
    with open(chemin_json, encoding="utf-8") as f:
        donnees = json.load(f)
    ancres = []
    for ordre, vue in (donnees.get("ancres") or {}).items():
        try:
            ancres.append((int(ordre), int(vue)))
        except (TypeError, ValueError):
            continue
    return _monotones(ancres)


def fusionner(sures: list[tuple[int, int]], autres: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """
    Ancres sûres complétées par celles d'une autre source, quand elles s'y accordent.

    Une ancre de l'autre source est écartée si elle porte sur une page déjà
    ancrée ou si elle casse la monotonie avec les ancres retenues.
    """
    retenues = dict(sures)
    for ordre, vue in sorted(autres):
        if ordre in retenues:
            continue
        candidat = sorted({**retenues, ordre: vue}.items())
        if len(_monotones(candidat)) == len(candidat):
            retenues[ordre] = vue
    return sorted(retenues.items())


def interpoler(ancres: list[tuple[int, int]], nb_pages: int) -> list[tuple[int | None, bool]]:
    """
    Vue estimée pour chaque page, sous la forme (vue, exacte).

    Interpolation affine entre deux ancres ; rien en dehors de leur portée.
    """
    resultat = [(None, False)] * nb_pages
    if not ancres:
        return resultat
    exactes = dict(ancres)
    for i in range(len(ancres) - 1):
        (o1, v1), (o2, v2) = ancres[i], ancres[i + 1]
        if o2 == o1:
            continue
        pente = (v2 - v1) / (o2 - o1)
        for ordre in range(max(o1, 1), min(o2, nb_pages) + 1):
            resultat[ordre - 1] = (round(v1 + pente * (ordre - o1)), False)
    for ordre, vue in exactes.items():
        if 1 <= ordre <= nb_pages:
            resultat[ordre - 1] = (vue, True)
    return resultat
