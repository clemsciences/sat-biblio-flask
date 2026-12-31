"""
Masque les noms et adresses des membres dans les listes de membres du corpus.

Les bulletins impriment des listes de membres (liste générale en tête de
volume, « Liste des nouveaux membres admis en … ») avec nom, qualité et
adresse. Ces données personnelles ne doivent être ni montrées ni partagées
(cf. RIGHTS.md). Ce script les remplace, entrée par entrée, par des balises :

    <membre/>    le nom d'un membre (ou d'un groupe de noms : « MM. A, B, C »)
    <adresse/>   son adresse (rue, commune, château, code postal…)

On garde les titres de section (« Bureau », « Membres titulaires »…), les
fonctions (« président », « trésorier »…), les institutions (« Le Maire de
Tours »…) et les noms d'associations.

Seules les listes sont traitées : les noms et adresses cités ailleurs (procès-
verbaux, articles) ne sont pas touchés.

Le dépôt privé sat-bulletins (cloné dans textes/) garde le texte intégral :
build_corpus.py appelle ``masquer_pages`` pour que l'index de recherche ne
contienne jamais ces données. En ligne de commande, le script masque des
fichiers dérivés du corpus avant de les rendre publics.

Une liste commence à un titre « LISTE DES MEMBRES », « LISTE DES NOUVEAUX
MEMBRES »… et se poursuit sur les pages suivantes tant qu'elles ont la
densité d'adresses d'une liste. Chaque ligne d'un fichier est une page.

Le script est idempotent : une page déjà traitée ne change plus.

    python anonymiser_membres.py FICHIER…                 # masque ces fichiers
    python anonymiser_membres.py --essai FICHIER…         # n'écrit rien, affiche le bilan
    python anonymiser_membres.py --essai --rapport f.tsv  # tout le corpus de textes/ : pages concernées
"""
import argparse
import glob
import os
import re
import sys

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]

ICI = os.path.dirname(os.path.abspath(__file__))
MEMBRE = "<membre/>"
ADRESSE = "<adresse/>"

# region détection des listes
# Tolère les erreurs d'OCR courantes sur le titre (« LISTE DBS MEMBRES », « LISTE SES MEMBRES »).
TITRE_LISTE = re.compile(
    r"L[I1l]STE\s+(?:G[ÉE]N[ÉE]RALE\s+)?[DS][EÉB][S5]\s+(?:NOUVEAUX\s+)?M[EÉ]MBRES"
    r"|NOUVEAUX\s+MEMBRES\s+ADMIS|MEMBRES\s+ADMIS\s+EN")
# Composition du bureau, avec les adresses personnelles des membres élus. Ces expressions
# se rencontrent aussi dans le texte courant : elles ne comptent comme titre que si des
# adresses suivent (cf. chercher_titre).
TITRE_BUREAU = re.compile(
    r"Bureau\s+de\s+la\s+Soci[ée]t[ée]\s+Arch[ée]ologique|BUREAU\s+DE\s+LA\s+SOCI[EÉ]T[EÉ]"
    r"|Renouvellement\s+(?:triennal\s+)?du\s+Bureau|COMPOSITION\s+DU\s+BUREAU|[ÉE]LECTIONS\s+DU\s+\d"
    r"|[ÉE]lections\s+du\s+\d{1,2}(?:er)?\s+\w+\s+\d{4}")
# Une ligne de table des matières cite le titre sans être la liste.
TABLE_DES_MATIERES = re.compile(r"TABLE|SOMMAIRE|Table")

VOIE = (r"(?:rue|r\.|bd|boulevard|avenue|av\.|place|pl\.|quai|impasse|allée|chemin|route|square"
        r"|cours|faubourg|parvis|mail|passage|cité|résidence|lotissement|hameau|lieu-dit)")
INDICE_ADRESSE = re.compile(
    r"\b\d+\s*(?:bis|ter)?\s*,?\s*" + VOIE + r"\b|\b" + VOIE + r" [^,.;]{2,40}, \d+\b"
    r"|\b\d{5}\s+[A-ZÉ]|\(\d{4}\)|\bchâteau d[eu']|\bà Tours\b|, Tours\b", re.I)
# Au-delà, une page a la densité d'une liste (indices d'adresse pour 1 000 caractères).
# Les pages ordinaires sont presque toutes sous 3, les listes au-dessus de 10.
SEUIL_CONTINUATION = 8.0


def densite(page: str) -> float:
    return 1000 * len(INDICE_ADRESSE.findall(page)) / max(len(page), 1)


# Signature d'une entrée de membre : « NOM (Prénom), … », « Nom (l'abbé), … ».
SIGNATURE_MEMBRE = re.compile(
    r"\b[A-ZÉÈ][\wÉÈéèêëàâîïôöûüç'’-]+(?:\s+(?:de|du|des|d'|la|le|[A-ZÉ][\w'’-]+)){0,3}\s*"
    r"\((?:l'abbé|le |la |les |Mme|Mlle|Melle|M\.|[A-ZÉ])[^()]{0,60}\)\s*,")
# Titre en casse normale en tête de page (« 5 Liste des membres Membres d'honneur… »).
TITRE_DEBUT_DE_PAGE = re.compile(r"^\W{0,6}[\dIVXLCivxlc]{0,5}\W{0,6}Liste\s+(?:générale\s+)?des\s+(?:nouveaux\s+)?membres")
# Fin de la liste des membres : les sociétés correspondantes (institutions, laissées intactes).
FIN_DE_LISTE = re.compile(r"SOCI[ÉE]T[ÉE]S\s+(?:CORRESPONDANTES|SAVANTES)|Sociétés\s+(?:correspondantes|savantes)"
                          r"|[ÉE]CHANGES\b|Échanges\s+de\s+publications")


ENTREE_DE_TABLE = re.compile(r"\s*(?:de\s+la\s+Société\s*)?\.*\s*\d{1,3}\b")
# « LISTE DES MEMBRES DE LA SOCIÉTÉ POPULAIRE… » : document historique cité dans un
# article, pas une liste de membres de la Société archéologique.
AUTRE_SOCIETE = re.compile(r"\s+(?:DE|DU|DES)\s+(?!LA\s+SOCI[EÉ]T[EÉ]\s+ARCH[EÉ]OLOGIQUE)"
                           r"(?!LA\s+SOCI[EÉ]T[EÉ]\s*[.,]?\s*$)\S")


def chercher_titre(page: str, debut_seulement: bool = False):
    """Titre de liste dans la page (ou None)."""
    m = TITRE_DEBUT_DE_PAGE.match(page)
    if m and ENTREE_DE_TABLE.match(page, m.end()):
        m = None  # « Liste des membres de la Société 8 » : ligne de table des matières
    if m or debut_seulement:
        return m
    m = TITRE_LISTE.search(page)
    if m and not TABLE_DES_MATIERES.search(page[:60]) and not AUTRE_SOCIETE.match(page, m.end()):
        return m
    for m in TITRE_BUREAU.finditer(page):
        # Une vraie composition du bureau : des fonctions et des adresses juste après le titre.
        if (re.search(r"[Pp]r[ée]sident", page[m.end():m.end() + 300])
                and len(INDICE_ADRESSE.findall(page, m.end(), m.end() + 500)) >= 2):
            return m
    return None


# Entrée de bureau : « Vice-Président : M. Pierre BOILLE, 6, rue… », « M. Jean PETIT, 34, rue… ».
SIGNATURE_BUREAU = re.compile(
    r"\b(?:M\.|Mme|Mlle|Melle|Dr|Me)\s+(?:le\s+\w+\s+)?(?:[A-ZÉ][a-zéèëï'-]+\s+){1,2}[A-ZÉ]{2,}[A-ZÉ' -]*,\s*"
    r"(?:\d|[a-zéèê]|[A-ZÉ][a-zé]+\s*[-:,])")


def signatures(page: str) -> int:
    return len(SIGNATURE_MEMBRE.findall(page)) + len(SIGNATURE_BUREAU.findall(page))


def est_page_de_liste(page: str) -> bool:
    """Page entièrement faite d'entrées de membres, même sans titre détecté."""
    return densite(page) >= SEUIL_CONTINUATION and signatures(page) >= 5


def regions_de_liste(pages):
    """[(indice de page, position du titre, ou 0 pour une page de liste sans titre)].

    Une liste commence à un titre (« LISTE DES MEMBRES »…) ou à une page qui a
    la forme d'une liste, et se poursuit sur les pages suivantes tant qu'elles
    ont la densité d'adresses d'une liste et des entrées de membres, jusqu'aux
    sociétés correspondantes."""
    regions = []
    i = 0
    while i < len(pages):
        m = chercher_titre(pages[i])
        if m or est_page_de_liste(pages[i]):
            regions.append((i, m.start() if m else 0))
            j = i + 1
            while (j < len(pages) and not FIN_DE_LISTE.search(pages[j - 1])
                   and not chercher_titre(pages[j])
                   and densite(pages[j]) >= SEUIL_CONTINUATION and signatures(pages[j]) >= 2):
                regions.append((j, 0))
                j += 1
            i = j
        else:
            i += 1
    return regions
# endregion


# region découpage et masquage des entrées
# Fin d'une entrée : point ou point-virgule suivi d'un début d'entrée
# (tiret, numéro d'ordre, civilité ou majuscule).
FRONTIERE = re.compile(
    r"(?<=[.;])(?<!\bM\.)(?<!MM\.)(?<!\bS\.)(?<!\bG\.)(?<!\bSt\.)(?<!Exc\.)(?<!Mgr\.)(?<!\b[A-ZÉ]\.)\s+(?=(?:[-—–]\s*)?(?:\d{1,4}\s*[.,]\s+)?(?:MM\.|MMmes|Mmes?|Mlles?|M[\"'’]e|M\.|Mgr|S\.\s?G\.)?\s*"
    r"[A-ZÉÈÀÂÎÔÛÇ])"
    r"|\s+(?=[-—–]\s+(?:MM?\.|Mmes?|Mlles?|M[\"'’]e)\s)"
    r"|(?<=[.;)\]])\s+(?=(?:Membres?|MEMBRES?|Bureau|BUREAU|Conseil d|CONSEIL D|Comité|COMITÉ|Commission|COMMISSION"
    r"|Présidents? (?:d'honneur|honoraires?)|PRÉSIDENTS? (?:D'HONNEUR|HONORAIRES?)|Secrétaires? (?:généra|honor)"
    r"|Trésoriers? honoraires?|Bibliothécaires? honoraires?)\b)")

# Numéro de page imprimé en tête de page : « — VI — », « - 674 - », « 2 — ».
TETE_DE_PAGE = re.compile(r"^\s*(?:[-—_.]*\s*[\dIVXLCivxlcu.]+\s*[-—]+|[-—]+\s*[\dIVXLCivxlc .]+[-—]+)\s*")

# Mots des titres de section (« Bureau », « MEMBRES TITULAIRES », « Comité de publication »…).
MOTS_DE_SECTION = {
    "bureau", "conseil", "d'administration", "administration", "comite", "commission", "de", "du", "des", "la", "le",
    "les", "et", "a", "au", "aux", "es", "en", "publication", "redaction", "edifices", "departementaux", "membre",
    "membres", "d'honneur", "honneur", "titulaires", "titulaire", "honoraire", "honoraires", "correspondant",
    "correspondants", "associes", "associe", "libres", "perpetuels", "president", "presidents", "presidente",
    "vice-president", "vice-presidents", "secretaire", "secretaires", "general", "generaux", "adjoint", "adjoints",
    "tresorier", "tresoriers", "bibliothecaire", "bibliothecaires", "archiviste", "conservateur", "titre", "titres",
    "personnel", "etranger", "societes", "correspondantes", "abonnements", "liste", "societe", "archeologique",
    "touraine", "elu", "elus", "pour", "trois", "ans", "mm", "mmes", "mlles"}


def _sans_accents(mot: str) -> str:
    import unicodedata
    mot = unicodedata.normalize("NFKD", mot.casefold().replace("’", "'"))
    return "".join(c for c in mot if not unicodedata.combining(c))


MOT = re.compile(r"\s*([\w'’-]+\.?)\s*(:)?")


def titre_de_section(entree: str) -> int:
    """Longueur du titre de section en tête d'entrée (0 s'il n'y en a pas).

    Un mot de section suivi d'une parenthèse ou d'une virgule est un nom de
    personne (« BUREAU (Jean), … ») : il n'est pas pris dans le titre."""
    fin = 0
    pos = 0
    n_mots = 0
    while True:
        m = MOT.match(entree, pos)
        if not m or _sans_accents(m.group(1).rstrip(".")) not in MOTS_DE_SECTION:
            break
        suite = entree[m.end():m.end() + 1]
        if suite in ("(", ","):
            break
        if n_mots and m.group(1) in ("Le", "La", "Les", "L'"):
            break
        pos = m.end()
        n_mots += 1
        fin = pos
    # Un mot isolé comme « de », « la » ou « M. » n'est pas un titre.
    if n_mots == 1 and _sans_accents(entree[:fin].strip().rstrip(".:")) in {"de", "du", "des", "la", "le", "les", "et",
                                                                            "a", "au", "aux", "en", "es", "m", "mm",
                                                                            "mmes", "mlles"}:
        return 0
    return fin


INSTITUTIONS = re.compile(
    r"^(?:[-—–]\s*)?(?:M\.?\s*,?\s*le|S\.\s?G\.|S\.\s?Exc\.|Son Emin|Sa Grandeur|Monseigneur l|Mgr l'Arch|Le |La |Les |L'|"
    r"Bibliothèque|Archives|Musée|Société|Association|Amis\b|Université|Mairie|Commune|Ville|Institut|Académie|"
    r"Centre|Comité|Office|Syndicat|Groupe|Cercle|Fédération|Direction|Service|École|Ecole|Collège|Lycée)\b")

ROLES = re.compile(
    r"\b(?:président(?:e)?(?: d'honneur| honoraire)?|vice-président(?:e)?(?: honoraire)?|secrétaire[- ]général(?:e)?(?: honoraire)?"
    r"|secrétaire(?:[- ]adjoint(?:e)?)?|trésori(?:er|ère)(?:[- ]adjoint(?:e)?| honoraire)?|conservat(?:eur|rice)(?: du musée)?"
    r"|bibliothécaire(?:[- ]archiviste|[- ]adjoint)?|archiviste|membre du conseil|id\.)", re.I)

INDICE_PERSONNE = re.compile(
    r"\([A-ZÉÈ][a-zéèëï]|\b(?!(?:SAT|CNRS|INRAP|DRAC|SADIL|UNESCO|ARCHÉOLOGIQUE|SOCIÉTÉ|TOURAINE|TOURS)\b)"
    r"[A-ZÉÈÀÂÎÔÛÇ]{3,}(?:[- '][A-ZÉÈÀÂÎÔÛÇ]{2,})*\b"
    r"|\d+\s*(?:bis|ter)?\s*,?\s*" + VOIE + r"\b|\b" + VOIE + r" [^,.;]{2,40}, \d+\b|\b\d{5}\b|, \d+, Tours\b"
    r"|\((?:de|d'|du|des|le|la|l'abbé|le comte|la comtesse|le baron|la baronne|le marquis|Mgr|Mme|Mlle)\b"
    r"|\bau château\b|\bchâteau d[eu']|, à [A-ZÉ]")

ASSOCIATION_PRESIDENT = re.compile(r"\s*;\s*(Président(?:e)?\s*:)\s*", re.I)

INDICE_ADRESSE_ENTREE = re.compile(
    r"\d+\s*(?:bis|ter)?\s*,?\s*" + VOIE + r"\b|\b" + VOIE + r"\b|\b\d{5}\b|\bchâteau\b|\bmanoir\b|\bdomaine\b"
    r"|\bà [A-ZÉ]|\bpar [A-ZÉ]|\b(?:Tours|Paris|extra)\b|\([A-Z][^()]{1,25}\)\s*$"
    r"|,\s*[A-ZÉ][\w'’-]+(?:[- ][\w'’-]+){0,4}\s*(?:\(\d{4}\))?\s*[.;]?\s*$", re.I)


def _masquer_personne(texte: str) -> str:
    """« Palustre (Léon) (*), président. » -> « <membre/>, président. »"""
    fin = "." if texte.rstrip().endswith(".") else (";" if texte.rstrip().endswith(";") else "")
    corps = texte.strip().rstrip(".;").strip()
    if not corps or corps in (MEMBRE, ADRESSE):
        return texte
    morceaux = [MEMBRE]
    role = ROLES.search(corps)
    if role and not corps.lower().startswith(role.group(0).lower()):
        morceaux.append(role.group(0))
    if INDICE_ADRESSE_ENTREE.search(corps):
        morceaux.append(ADRESSE)
    return ", ".join(morceaux) + fin


def masquer_entree(entree: str) -> str:
    if not entree.strip() or MEMBRE in entree or ADRESSE in entree:
        return entree  # vide ou déjà traitée (le script peut être relancé sans effet)
    sortie = ""
    m = TETE_DE_PAGE.match(entree)
    if m:
        sortie, entree = m.group(0), entree[m.end():]
    # Titre de section en tête d'entrée (« MEMBRES TITULAIRES MM. … »).
    n = titre_de_section(entree)
    sortie += entree[:n]
    entree = entree[n:]
    civilite = re.match(r"\s*(?:[-—–]\s*)?(?:\d{1,4}\s*[.,]\s+)?", entree)
    sortie += civilite.group(0)
    entree = entree[civilite.end():]
    if not entree.strip():
        return sortie + entree
    if INSTITUTIONS.match(entree):
        # Association avec président nommé : on garde l'association, on masque la personne.
        a = ASSOCIATION_PRESIDENT.search(entree)
        if a and not INDICE_PERSONNE.search(entree[:a.start()]):
            return sortie + entree[:a.start()] + " ; " + a.group(1) + " " + _masquer_personne(entree[a.end():])
        # Institution (« Le Maire de Tours », « M. le Préfet… ») : gardée si rien n'y désigne une personne.
        if not a and len(entree) < 250 and not INDICE_PERSONNE.search(entree):
            return sortie + entree
    # « MM. Brizard, Robin, Lobin. » : un groupe de noms sans adresse.
    return sortie + _masquer_personne(entree)


def masquer_region(texte: str) -> str:
    entrees = FRONTIERE.split(texte)
    return " ".join(masquer_entree(e) for e in entrees)


SUITE_DU_TITRE = re.compile(
    r"(?:\s*(?:DE\s+LA\s+)?SOCI[EÉ]T[EÉ]\s+ARCH[EÉ]OLOGIQUE(?:\s+DE\s+TOURAINE)?)?"
    r"(?:\s*(?:AU|EN|AU\s+\d+\S*)?\s*[^.;:()]{0,25}?\b1[89]\d\d\b|\s*\d{4}\b)?"
    r"\s*[.:]?", re.I)


def traiter_page(page: str, depart) -> str:
    fin = FIN_DE_LISTE.search(page, depart or 0)
    if fin:
        return traiter_page(page[:fin.start()], depart) + page[fin.start():]
    titre = chercher_titre(page) if depart else chercher_titre(page, debut_seulement=True)
    if titre and titre.start() != depart:
        titre = None
    if titre:
        # On garde ce qui précède le titre (en-tête du volume), puis le titre lui-même,
        # complété de « de la Société archéologique de Touraine » et de la date éventuelle.
        coupe = titre.end()
        suite = SUITE_DU_TITRE.match(page, coupe)
        if suite:
            coupe = suite.end()
        return page[:coupe].rstrip() + " " + masquer_region(page[coupe:].lstrip())
    return masquer_region(page)
# endregion


# region documentation des corrections (fixes/*.md, fix_*.py)
# Ces fichiers citent parfois une entrée de liste corrigée (« LAURENT (Louis), …, 2, rue
# Jeanne-d'Arc, Tours »). Seules les lignes qui portent à la fois un nom de membre et une
# adresse sont modifiées ; les guillemets et barres obliques ne sont jamais touchés.
ADRESSE_DOC = re.compile(
    r"\b\d+\s*(?:bis|ter)?\s*,?\s*" + VOIE + r"\b[^,;)(\"'`/|]{0,40}"
    r"|\b" + VOIE + r" [^,;)(\"'`/|]{2,40}, \d+\b|\b\d{5}\s+[A-ZÉ][^,;)(\"'`/|.]{0,30}", re.I)
NOM_DOC = re.compile(
    r"\b[A-ZÉÈ][A-ZÉÈ'’ -]{1,40}\s*\([^()\"'`/|]{1,40}\)"
    r"|\b(?:M\.|Mme|Mlle|MM\.)\s+(?:[A-ZÉ][a-zé'-]+\s+)?[A-ZÉ][A-ZÉ-]{2,}(?:\s*-\s*[A-ZÉ]{2,})*(?:\s+[A-ZÉ]{2,})*")


LIGNE_MASQUEE_MD = "<!-- correction d'une entrée de liste de membres : nom et adresse masqués -->"
CHAINE_PY = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")


def _cite_un_membre(texte: str) -> bool:
    return bool(ADRESSE_DOC.search(texte) and (NOM_DOC.search(texte) or SIGNATURE_MEMBRE.search(texte)))


def masquer_ligne_de_documentation(ligne: str, python: bool = False) -> str:
    """Ligne de documentation citant un membre avec son adresse : masquée en entier
    (Markdown) ou chaîne par chaîne (Python, pour garder un script valide)."""
    if not _cite_un_membre(ligne):
        return ligne
    if not python:
        return LIGNE_MASQUEE_MD
    return CHAINE_PY.sub(lambda m: m.group(0)[0] + MEMBRE + ", " + ADRESSE + m.group(0)[0]
                         if _cite_un_membre(m.group(0)) or ADRESSE_DOC.search(m.group(0)) else m.group(0), ligne)


def traiter_documentation(chemin: str):
    with open(chemin, encoding="utf-8") as f:
        lignes = f.read().split("\n")
    modifiees = []
    for i, ligne in enumerate(lignes):
        nouvelle = masquer_ligne_de_documentation(ligne, python=chemin.endswith(".py"))
        if nouvelle != ligne:
            modifiees.append((i, ligne, nouvelle))
            lignes[i] = nouvelle
    return lignes, modifiees
# endregion


def masquer_pages(pages: list[str]) -> list[str]:
    """Copie des pages d'un fascicule (une ligne = une page), listes de membres masquées."""
    pages = list(pages)
    for i, depart in regions_de_liste(pages):
        pages[i] = traiter_page(pages[i], depart)
    return pages


def traiter_fichier(chemin: str):
    with open(chemin, encoding="utf-8") as f:
        pages = f.read().split("\n")
    modifiees = []
    for i, depart in regions_de_liste(pages):
        nouvelle = traiter_page(pages[i], depart)
        if nouvelle != pages[i]:
            modifiees.append((i, pages[i], nouvelle))
            pages[i] = nouvelle
    return pages, modifiees


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("fichiers", nargs="*",
                        help="par défaut : textes/*.txt, textes/fixes/*.txt et la documentation des corrections"
                             " (seulement avec --essai : le corpus privé garde le texte intégral)")
    parser.add_argument("--essai", action="store_true", help="n'écrit rien")
    parser.add_argument("--rapport", help="fichier TSV listant les pages modifiées (avant/après)")
    args = parser.parse_args()
    if not args.fichiers and not args.essai:
        parser.error("sans fichier, seul --essai est permis : le corpus privé textes/ garde le texte intégral")

    fichiers = args.fichiers or sorted(glob.glob(os.path.join(ICI, "textes", "*.txt"))
                                       + glob.glob(os.path.join(ICI, "textes", "fixes", "*.txt")))
    documentation = [] if args.fichiers else sorted(
        glob.glob(os.path.join(ICI, "textes", "fixes", "*.md")) + glob.glob(os.path.join(ICI, "textes", "*.py"))
        + glob.glob(os.path.join(ICI, "textes", "fixes", "*.py")))
    total_pages = total_membres = total_adresses = 0
    lignes_rapport = []
    for chemin in fichiers + documentation:
        pages, modifiees = (traiter_documentation if chemin in documentation else traiter_fichier)(chemin)
        if not modifiees:
            continue
        for i, avant, apres in modifiees:
            total_pages += 1
            total_membres += apres.count(MEMBRE) - avant.count(MEMBRE)
            total_adresses += apres.count(ADRESSE) - avant.count(ADRESSE)
            lignes_rapport.append("\t".join([os.path.relpath(chemin, ICI), str(i), avant, apres]))
        if not args.essai:
            with open(chemin, "w", encoding="utf-8") as f:
                f.write("\n".join(pages))
    print(f"{total_pages} pages modifiées, {total_membres} balises {MEMBRE}, {total_adresses} balises {ADRESSE}"
          + (" (essai : rien n'est écrit)" if args.essai else ""))
    if args.rapport:
        with open(args.rapport, "w", encoding="utf-8") as f:
            f.write("fichier\tpage\tavant\taprès\n" + "\n".join(lignes_rapport) + "\n")


if __name__ == "__main__":
    sys.exit(main())
