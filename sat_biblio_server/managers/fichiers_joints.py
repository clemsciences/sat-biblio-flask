"""
Stockage des fichiers joints (notes de thématique, demandes bibliographiques).

Les fichiers sont rangés à plat sous un nom aléatoire ; le nom d'origine reste en
base. Deux stockages, choisis par FICHIERS_JOINTS_STOCKAGE :

- « local » : le dossier FICHIERS_JOINTS_DIR du serveur (développement) ;
- « sftp » : un dossier du NAS, joint par SFTP avec une clé SSH (production).
  Réglages FICHIERS_JOINTS_SFTP_* ; l'empreinte du NAS doit être dans le fichier
  known_hosts indiqué, sinon la connexion est refusée.

Si le stockage ne répond pas, StockageIndisponible est levée : seules les
opérations sur les fichiers échouent, le reste du site continue de marcher.

Formats acceptés : JPG, PNG, PDF, DOC, DOCX, XLS, XLSX ; 3 Mo au plus. Le contenu
est vérifié (signature de début de fichier), pas seulement l'extension.
"""
import logging
import os
import secrets
import socket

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


class StockageIndisponible(Exception):
    """Le stockage des fichiers (le NAS en production) ne répond pas."""


MESSAGE_INDISPONIBLE = "Le stockage des fichiers est indisponible pour le moment. Réessayez plus tard."


def _nom_sur(nom_stockage):
    return os.path.basename(nom_stockage)


def _nouveau_nom(extension):
    return f"{secrets.token_hex(16)}.{extension}"


class StockageLocal:
    def __init__(self, config):
        self.dossier = config.get("FICHIERS_JOINTS_DIR") or os.path.join(current_app.root_path, "fichiers_joints")

    def __enter__(self):
        try:
            os.makedirs(self.dossier, exist_ok=True)
        except OSError as e:
            raise StockageIndisponible(str(e)) from e
        return self

    def __exit__(self, *exc):
        return False

    def _chemin(self, nom_stockage):
        return os.path.join(self.dossier, _nom_sur(nom_stockage))

    def ecrire(self, nom_stockage, contenu):
        with open(self._chemin(nom_stockage), "xb") as f:
            f.write(contenu)

    def lire(self, nom_stockage):
        try:
            with open(self._chemin(nom_stockage), "rb") as f:
                return f.read()
        except FileNotFoundError:
            return None

    def supprimer(self, nom_stockage):
        try:
            os.remove(self._chemin(nom_stockage))
        except FileNotFoundError:
            pass


class StockageSFTP:
    """Une connexion par opération (ou par lot de suppressions) : le trafic est faible."""

    def __init__(self, config):
        self.hote = config.get("FICHIERS_JOINTS_SFTP_HOTE")
        self.port = int(config.get("FICHIERS_JOINTS_SFTP_PORT") or 22)
        self.utilisateur = config.get("FICHIERS_JOINTS_SFTP_UTILISATEUR")
        self.cle = os.path.expanduser(config.get("FICHIERS_JOINTS_SFTP_CLE") or "")
        self.known_hosts = os.path.expanduser(config.get("FICHIERS_JOINTS_SFTP_KNOWN_HOSTS")
                                              or "~/.ssh/known_hosts")
        self.dossier = (config.get("FICHIERS_JOINTS_SFTP_DOSSIER") or "").rstrip("/")
        self.delai = float(config.get("FICHIERS_JOINTS_SFTP_DELAI") or 10)
        self._client = None
        self._sftp = None

    def __enter__(self):
        import paramiko  # importé ici : inutile en stockage local
        if not (self.hote and self.utilisateur and self.cle and self.dossier):
            raise StockageIndisponible("Réglages FICHIERS_JOINTS_SFTP_* incomplets.")
        client = paramiko.SSHClient()
        try:
            client.load_host_keys(self.known_hosts)
            # Un serveur dont l'empreinte n'est pas connue est refusé.
            client.set_missing_host_key_policy(paramiko.RejectPolicy())
            client.connect(self.hote, port=self.port, username=self.utilisateur, key_filename=self.cle,
                           timeout=self.delai, banner_timeout=self.delai, auth_timeout=self.delai,
                           channel_timeout=self.delai, allow_agent=False, look_for_keys=False)
            sftp = client.open_sftp()
            sftp.get_channel().settimeout(self.delai)
            self._creer_dossier(sftp)
        except (paramiko.SSHException, OSError, socket.timeout) as e:
            client.close()
            raise StockageIndisponible(f"{type(e).__name__}: {e}") from e
        self._client, self._sftp = client, sftp
        return self

    def _creer_dossier(self, sftp):
        """Crée le dossier et ses parents s'il le faut (le dossier partagé, lui, doit exister)."""
        chemin = ""
        for partie in self.dossier.strip("/").split("/"):
            chemin += "/" + partie
            try:
                sftp.stat(chemin)
            except FileNotFoundError:
                sftp.mkdir(chemin)

    def __exit__(self, *exc):
        try:
            self._sftp.close()
        finally:
            self._client.close()
        return False

    def _chemin(self, nom_stockage):
        return f"{self.dossier}/{_nom_sur(nom_stockage)}"

    def _appel(self, fonction, *args):
        import paramiko
        try:
            return fonction(*args)
        except FileNotFoundError:
            raise
        except (paramiko.SSHException, OSError, socket.timeout, EOFError) as e:
            raise StockageIndisponible(f"{type(e).__name__}: {e}") from e

    def ecrire(self, nom_stockage, contenu):
        def ecrire():
            # « w » pour écrire, « x » pour refuser d'écraser un fichier existant.
            with self._sftp.open(self._chemin(nom_stockage), "wxb") as f:
                f.write(contenu)
        self._appel(ecrire)

    def lire(self, nom_stockage):
        def lire():
            with self._sftp.open(self._chemin(nom_stockage), "rb") as f:
                f.prefetch()
                return f.read()
        try:
            return self._appel(lire)
        except FileNotFoundError:
            return None

    def supprimer(self, nom_stockage):
        try:
            self._appel(self._sftp.remove, self._chemin(nom_stockage))
        except FileNotFoundError:
            pass


STOCKAGES = {"local": StockageLocal, "sftp": StockageSFTP}


def stockage():
    """Le stockage configuré, à utiliser avec « with » ; lève StockageIndisponible."""
    config = current_app.config
    nom = (config.get("FICHIERS_JOINTS_STOCKAGE") or "local").lower()
    if nom not in STOCKAGES:
        raise StockageIndisponible(f"FICHIERS_JOINTS_STOCKAGE inconnu : {nom}")
    return STOCKAGES[nom](config)


def enregistrer(contenu, extension):
    """Écrit le contenu sous un nom aléatoire et renvoie ce nom."""
    nom_stockage = _nouveau_nom(extension)
    with stockage() as s:
        s.ecrire(nom_stockage, contenu)
    return nom_stockage


def lire(nom_stockage):
    """Contenu du fichier, ou None s'il n'existe plus."""
    with stockage() as s:
        return s.lire(nom_stockage)


def supprimer(nom_stockage):
    with stockage() as s:
        s.supprimer(nom_stockage)


def supprimer_plusieurs(noms_stockage):
    """
    Après la suppression en base (note, thématique, demande) : on fait au mieux.
    Ce qui n'a pas pu être supprimé est journalisé pour un nettoyage à la main.
    """
    noms = list(noms_stockage)
    if not noms:
        return
    restants = list(noms)
    try:
        with stockage() as s:
            for nom in noms:
                s.supprimer(nom)
                restants.remove(nom)
    except StockageIndisponible as e:
        logging.getLogger(__name__).warning("Fichiers joints non supprimés du stockage (%s) : %s",
                                            e, ", ".join(restants))
