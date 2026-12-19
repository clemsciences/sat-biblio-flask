"""
Stockage des fichiers joints (notes de thématique, demandes bibliographiques).

Les fichiers sont rangés à plat dans le dossier FICHIERS_JOINTS_DIR sous un nom
aléatoire ; le nom d'origine reste en base. Pour passer au NAS, il suffit de
monter le partage et d'y faire pointer FICHIERS_JOINTS_DIR.

Formats acceptés : JPG, PNG, PDF, DOC, DOCX, XLS, XLSX ; 3 Mo au plus. Le contenu
est vérifié (signature de début de fichier), pas seulement l'extension.
"""
import os
import secrets

from flask import current_app

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TAILLE_MAX_FICHIER = 3 * 1024 * 1024

_OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # ancien format Office (DOC, XLS)
_ZIP = b"PK\x03\x04"  # format Office récent (DOCX, XLSX)

# extension -> (type MIME, signatures possibles du début du fichier)
FORMATS = {
    "jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
    "png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    "pdf": ("application/pdf", (b"%PDF-",)),
    "doc": ("application/msword", (_OLE,)),
    "xls": ("application/vnd.ms-excel", (_OLE,)),
    "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", (_ZIP,)),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", (_ZIP,)),
}

EXTENSIONS_ACCEPTEES = "JPG, PNG, PDF, DOC, DOCX, XLS, XLSX"


def dossier():
    chemin = current_app.config.get("FICHIERS_JOINTS_DIR") or os.path.join(current_app.root_path, "fichiers_joints")
    os.makedirs(chemin, exist_ok=True)
    return chemin


def nom_propre(nom):
    """Nom d'origine sans chemin ni caractères de contrôle, pour la base et le téléchargement."""
    nom = (nom or "").replace("\\", "/").split("/")[-1]
    nom = "".join(c for c in nom if c.isprintable()).strip()
    return nom[:255] or "fichier"


def verifier(fichier_storage):
    """
    Lit et vérifie un fichier envoyé (werkzeug FileStorage).
    Renvoie (contenu, extension, type MIME, erreur).
    """
    if fichier_storage is None or not fichier_storage.filename:
        return None, None, None, "Aucun fichier reçu."
    nom = nom_propre(fichier_storage.filename)
    extension = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
    if extension not in FORMATS:
        return None, None, None, f"Format refusé. Formats acceptés : {EXTENSIONS_ACCEPTEES}."
    contenu = fichier_storage.read(TAILLE_MAX_FICHIER + 1)
    if len(contenu) > TAILLE_MAX_FICHIER:
        return None, None, None, "Le fichier dépasse 3 Mo."
    if not contenu:
        return None, None, None, "Le fichier est vide."
    type_mime, signatures = FORMATS[extension]
    if not any(contenu.startswith(s) for s in signatures):
        return None, None, None, "Le contenu du fichier ne correspond pas à son extension."
    return contenu, extension, type_mime, None


def enregistrer(contenu, extension):
    """Écrit le contenu sous un nom aléatoire et renvoie ce nom."""
    nom_stockage = f"{secrets.token_hex(16)}.{extension}"
    with open(os.path.join(dossier(), nom_stockage), "xb") as f:
        f.write(contenu)
    return nom_stockage


def chemin(nom_stockage):
    return os.path.join(dossier(), os.path.basename(nom_stockage))


def supprimer(nom_stockage):
    try:
        os.remove(chemin(nom_stockage))
    except FileNotFoundError:
        pass
