"""
Import des fonds privés au format de l'ancienne table Access T_FONDSPRIVES.

Entrée : un tableau (CSV, XLSX, ou le .accdb lui-même si ``access-parser`` est
installé) avec les colonnes :

    numfond, libnumfond, sousnumfond, libsousnumfond,
    soussousnumfond, Libsoussousnumfond, numdetfond, libdetfond

Chaque ligne décrit une pièce et répète les numéros et libellés de ses niveaux
supérieurs. L'import reconstitue l'arbre fonds > sous-fonds > dossier > pièce,
nettoie les textes et trace l'opération dans la table Import : tous les objets
créés portent ``origin = "import:<id>"``, ce qui permet d'annuler l'import.

Utilisé par la page d'import web (routes/fonds_prive_import_routes.py).
"""
import collections
import csv
import datetime
import io
import re

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]

COL_FONDS, COL_FONDS_LIB = "numfond", "libnumfond"
NIVEAUX_INTERMEDIAIRES = [("sous_fonds", "sousnumfond", "libsousnumfond"),
                          ("dossier", "soussousnumfond", "Libsoussousnumfond")]
COL_PIECE, COL_PIECE_LIB = "numdetfond", "libdetfond"
COLONNES = [COL_FONDS, COL_FONDS_LIB] + [c for _, a, b in NIVEAUX_INTERMEDIAIRES for c in (a, b)] + \
           [COL_PIECE, COL_PIECE_LIB]

LONGUEUR_MAX_INTITULE = 200
LONGUEUR_MAX_DONATEUR = 120
METHODE = "fonds-prives-access"
EXTENSIONS = (".csv", ".xlsx", ".accdb", ".mdb")


class ErreurImport(ValueError):
    """Fichier illisible ou sans les colonnes attendues : message destiné à l'utilisateur."""


# region lecture
def _normaliser_lignes(entetes, lignes):
    """Associe les colonnes attendues aux en-têtes du fichier, sans tenir compte de la casse."""
    position = {str(e).strip().lower(): i for i, e in enumerate(entetes) if e is not None}
    manquantes = [c for c in (COL_FONDS, COL_FONDS_LIB) if c.lower() not in position]
    if manquantes:
        raise ErreurImport(f"Colonnes obligatoires absentes : {', '.join(manquantes)}. "
                           f"Colonnes attendues : {', '.join(COLONNES)}.")
    resultat = []
    for ligne in lignes:
        resultat.append({c: (ligne[position[c.lower()]] if c.lower() in position
                             and position[c.lower()] < len(ligne) else None)
                         for c in COLONNES})
    return resultat


def lire_csv(flux):
    contenu = flux.read()
    if isinstance(contenu, bytes):
        for encodage in ("utf-8-sig", "cp1252"):
            try:
                contenu = contenu.decode(encodage)
                break
            except UnicodeDecodeError:
                continue
    try:
        dialecte = csv.Sniffer().sniff(contenu[:4096], delimiters=",;\t")
    except csv.Error:
        dialecte = csv.excel
    lignes = list(csv.reader(io.StringIO(contenu, newline=""), dialect=dialecte))
    if not lignes:
        raise ErreurImport("Le fichier est vide.")
    return _normaliser_lignes(lignes[0], lignes[1:])


def lire_xlsx(flux):
    from openpyxl import load_workbook
    try:
        # openpyxl a besoin d'un fichier où l'on peut se déplacer librement.
        classeur = load_workbook(io.BytesIO(flux.read()), read_only=True, data_only=True)
    except Exception as e:
        raise ErreurImport("Classeur Excel illisible.") from e
    feuille = classeur.active
    lignes = list(feuille.iter_rows(values_only=True))
    classeur.close()
    if not lignes:
        raise ErreurImport("La première feuille du classeur est vide.")
    return _normaliser_lignes(lignes[0], lignes[1:])


def lire_accdb(chemin):
    try:
        from access_parser import AccessParser
    except ImportError:
        raise ErreurImport("Le serveur ne sait pas lire les fichiers Access : exportez la table "
                           "T_FONDSPRIVES en CSV ou en Excel.")
    try:
        table = AccessParser(chemin).parse_table("T_FONDSPRIVES")
    except Exception as e:
        raise ErreurImport("Table T_FONDSPRIVES introuvable dans la base Access.") from e
    n = len(next(iter(table.values())))
    return [{c: table.get(c, [None] * n)[i] for c in COLONNES} for i in range(n)]


def lire_fichier(nom, flux):
    """Lit un fichier téléversé (objet fichier binaire) d'après son extension."""
    nom = nom.lower()
    if nom.endswith(".csv"):
        return lire_csv(flux)
    if nom.endswith(".xlsx"):
        return lire_xlsx(flux)
    if nom.endswith((".accdb", ".mdb")):
        # access-parser a besoin d'un chemin.
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".accdb") as tmp:
            tmp.write(flux.read())
            tmp.flush()
            return lire_accdb(tmp.name)
    raise ErreurImport(f"Format non pris en charge. Formats acceptés : {', '.join(EXTENSIONS)}.")
# endregion


# region nettoyage
# access-parser décode mal certains caractères Unicode des champs « texte long »
# compressés : il rend les deux octets UTF-16 séparément. Ainsi « ’ » (U+2019)
# devient « \x19 » + espace et « œ » (U+0153) devient « S » + « \x01 ».
_OCTET_HAUT_ESPACE = re.compile(r"([\x01-\x08\x0b\x0c\x0e-\x1f]) ")
_OCTET_HAUT_CONTROLE = re.compile(r"(.)([\x01-\x08\x0b\x0c\x0e-\x1f])", re.DOTALL)
_CONTROLES = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def corriger_decodage(texte: str) -> str:
    texte = _OCTET_HAUT_ESPACE.sub(lambda m: chr(0x2000 | ord(m.group(1))), texte)
    texte = _OCTET_HAUT_CONTROLE.sub(lambda m: chr((ord(m.group(2)) << 8) | ord(m.group(1))), texte)
    return _CONTROLES.sub("", texte)


def nettoyer_texte(valeur) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)  # Excel rend « 4 » sous la forme 4.0
    texte = corriger_decodage(str(valeur)).replace("\r\n", "\n").replace("\r", "\n")
    lignes = [ligne.rstrip() for ligne in texte.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lignes)).strip()


def nettoyer_code(valeur) -> str:
    # L'apostrophe initiale est un reste de saisie tableur (« '04 »).
    return re.sub(r"\s+", " ", nettoyer_texte(valeur)).lstrip("'").strip()


def decouper_intitule(texte: str):
    """Première ligne courte = intitulé, le reste = description."""
    if not texte:
        return "", ""
    premiere, _, reste = texte.partition("\n")
    premiere = premiere.strip()
    if reste.strip() and len(premiere) <= LONGUEUR_MAX_INTITULE:
        return premiere.rstrip(" :").strip(), reste.strip()
    if len(texte) <= LONGUEUR_MAX_INTITULE:
        return texte, ""
    return "", texte


_NOTICE = re.compile(r"(notice\s+explicative|nature\s+du\s+document|nature\s+des\s+documents)\s*[:\xa0]*\s*",
                     re.IGNORECASE)


def decouper_libelle_fonds(texte: str):
    """« AUDARD, Notice explicative : il s'agit… » -> (« AUDARD », « Il s'agit… »).

    Quelques fonds écrivent « Nature du document » au lieu de « Notice explicative ».
    Sans cette mention, seule une première ligne courte est prise pour le donateur ;
    un texte plus long va entièrement dans la notice (rien n'est tronqué).
    """
    m = _NOTICE.search(texte)
    if m:
        donateur, notice = texte[:m.start()], texte[m.end():]
    else:
        donateur, _, notice = texte.partition("\n")
    donateur = re.sub(r"\s+", " ", donateur).strip(" ,.;:\xa0–-")
    if len(donateur) > LONGUEUR_MAX_DONATEUR:
        donateur, notice = "", texte
    notice = notice.strip()
    if notice:
        notice = notice[0].upper() + notice[1:]
    return donateur, notice


def cle_naturelle(code: str):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", code)]


def plus_frequent(valeurs):
    valeurs = [v for v in valeurs if v]
    return collections.Counter(valeurs).most_common(1)[0][0] if valeurs else ""
# endregion


# region construction de l'arbre
class Noeud:
    def __init__(self, niveau, code, parent):
        self.niveau, self.code, self.parent = niveau, code, parent
        self.libelles = []       # libellés vus pour ce nœud (niveaux intermédiaires)
        self.textes = []         # textes de détail rattachés à ce nœud
        self.enfants = []


def construire(lignes):
    """Renvoie ({code_fonds: {"libelles": [...], "racines": [Noeud]}}, statistiques)."""
    fonds = collections.OrderedDict()
    index = {}
    stats = collections.Counter()

    def obtenir(cle, niveau, code, parent, racines):
        if cle not in index:
            noeud = Noeud(niveau, code, parent)
            index[cle] = noeud
            (parent.enfants if parent else racines).append(noeud)
        return index[cle]

    for ligne in lignes:
        code_fonds = nettoyer_code(ligne.get(COL_FONDS))
        if not code_fonds:
            if any(nettoyer_texte(v) for v in ligne.values()):
                stats["lignes sans code de fonds (ignorées)"] += 1
            continue
        f = fonds.setdefault(code_fonds, {"libelles": [], "racines": []})
        f["libelles"].append(nettoyer_texte(ligne.get(COL_FONDS_LIB)))

        parent, chemin = None, (code_fonds,)
        for niveau, col_code, col_lib in NIVEAUX_INTERMEDIAIRES:
            code = nettoyer_code(ligne.get(col_code))
            if not code:
                continue
            chemin += (niveau, code)
            parent = obtenir(chemin, niveau, code, parent, f["racines"])
            parent.libelles.append(nettoyer_texte(ligne.get(col_lib)))

        code_piece = nettoyer_code(ligne.get(COL_PIECE))
        texte = nettoyer_texte(ligne.get(COL_PIECE_LIB))
        if code_piece:
            cle = chemin + ("piece", code_piece)
            if cle in index:
                # Même cote complète sur deux lignes : on garde les deux pièces.
                stats["cotes en double (pièces conservées toutes les deux)"] += 1
                cle += (stats["cotes en double (pièces conservées toutes les deux)"],)
            piece = obtenir(cle, "piece", code_piece, parent, f["racines"])
            if texte:
                piece.textes.append(texte)
        elif texte:
            if parent is not None and not parent.textes:
                # Pas de numéro de détail : le texte décrit le dossier ou le sous-fonds lui-même.
                parent.textes.append(texte)
            else:
                stats["pièces sans numéro"] += 1
                cle = chemin + ("piece", "", stats["pièces sans numéro"])
                obtenir(cle, "piece", "", parent, f["racines"]).textes.append(texte)

    for code, f in fonds.items():
        if len({v for v in f["libelles"] if v}) > 1:
            stats["fonds aux libellés divergents (variante la plus fréquente retenue)"] += 1
    return fonds, stats


def compter(noeuds):
    return sum(1 + compter(n.enfants) for n in noeuds)


def apercu(fonds_lus, codes_existants):
    """Résumé par fonds, pour vérifier le fichier avant d'importer."""
    resultat = []
    for code, f in fonds_lus.items():
        donateur, _ = decouper_libelle_fonds(plus_frequent(f["libelles"]))
        resultat.append({"code": code, "donateur": donateur, "n_elements": compter(f["racines"]),
                         "deja_en_base": code in codes_existants})
    return sorted(resultat, key=lambda x: cle_naturelle(x["code"]))
# endregion


# region écriture en base
def ecrire(fonds_lus, id_import):
    """Crée les fonds absents de la base et leurs éléments. Les fonds déjà présents sont ignorés."""
    from sat_biblio_server.database import db, FondsPriveDB, ElementFondsPriveDB, NiveauElementFondsPrive

    origine = f"import:{id_import}"
    maintenant = datetime.datetime.utcnow()
    existants = {code for (code,) in db.session.query(FondsPriveDB.code).all()}
    stats = collections.Counter()

    def creer_elements(noeuds, fonds_db, parent_db):
        noeuds = sorted(noeuds, key=lambda n: cle_naturelle(n.code))
        for ordre, n in enumerate(noeuds):
            libelle = plus_frequent(n.libelles)
            texte = "\n\n".join(n.textes)
            intitule, description = decouper_intitule(libelle)
            if texte:
                if intitule:
                    description = "\n\n".join(t for t in (description, texte) if t)
                else:
                    intitule, description_texte = decouper_intitule(texte)
                    description = "\n\n".join(t for t in (description, description_texte) if t)
            element = ElementFondsPriveDB(
                fonds=fonds_db, parent=parent_db, niveau=NiveauElementFondsPrive(n.niveau),
                code=n.code[:50], intitule=intitule[:500], description=description,
                texte_source="\n\n".join(t for t in (libelle, texte) if t),
                ordre=ordre, valide=False, origin=origine,
                date_creation=maintenant, date_derniere_modification=maintenant)
            db.session.add(element)
            stats[n.niveau] += 1
            creer_elements(n.enfants, fonds_db, element)

    for code, f in fonds_lus.items():
        if code in existants:
            stats["fonds déjà en base (ignorés)"] += 1
            continue
        libelle = plus_frequent(f["libelles"])
        donateur, notice = decouper_libelle_fonds(libelle)
        fonds_db = FondsPriveDB(code=code[:20], donateur=donateur, notice=notice, texte_source=libelle,
                                valide=False, origin=origine,
                                date_creation=maintenant, date_derniere_modification=maintenant)
        db.session.add(fonds_db)
        stats["fonds"] += 1
        creer_elements(f["racines"], fonds_db, None)
    return stats


def annuler(id_import):
    """Supprime tout ce qu'un import a créé. Renvoie (nombre de fonds, nombre d'éléments)."""
    from sat_biblio_server.database import db, FondsPriveDB, ElementFondsPriveDB, ImportDB, NoteFondsPriveDB

    origine = f"import:{id_import}"
    ids_fonds = [i for (i,) in db.session.query(FondsPriveDB.id).filter_by(origin=origine).all()]
    # Les éléments ajoutés depuis à la main dans un fonds importé partent avec lui.
    filtre_elements = db.or_(ElementFondsPriveDB.origin == origine, ElementFondsPriveDB.id_fonds.in_(ids_fonds))
    # Les notes des utilisateurs aussi : suppression en masse, donc sans cascade de l'ORM.
    ids_elements = db.session.query(ElementFondsPriveDB.id).filter(filtre_elements)
    (NoteFondsPriveDB.query
     .filter(db.or_(NoteFondsPriveDB.id_fonds.in_(ids_fonds), NoteFondsPriveDB.id_element.in_(ids_elements)))
     .delete(synchronize_session=False))
    n_elements = ElementFondsPriveDB.query.filter(filtre_elements).delete(synchronize_session=False)
    n_fonds = FondsPriveDB.query.filter_by(origin=origine).delete(synchronize_session=False)
    import_db = db.session.get(ImportDB, id_import)
    if import_db:
        import_db.status = "annulé"
    db.session.commit()
    return n_fonds, n_elements
# endregion
