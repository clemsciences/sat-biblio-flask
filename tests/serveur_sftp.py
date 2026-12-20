"""
Petit serveur SFTP (paramiko) qui sert un dossier local, pour tester le stockage
des fichiers joints sur le NAS sans NAS. Il n'accepte qu'une clé et qu'un
utilisateur, comme le compte du site sur le NAS.
"""
import os
import socket
import threading

import paramiko
from paramiko import (AUTH_FAILED, AUTH_SUCCESSFUL, OPEN_SUCCEEDED, SFTP_OK, ServerInterface, SFTPAttributes,
                      SFTPHandle, SFTPServer, SFTPServerInterface)


class _Poignee(SFTPHandle):
    def stat(self):
        return SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))


def _interface_sftp(racine):
    class InterfaceSFTP(SFTPServerInterface):
        def _chemin(self, chemin):
            return os.path.join(racine, chemin.lstrip("/"))

        def open(self, chemin, drapeaux, attributs):
            try:
                fd = os.open(self._chemin(chemin), drapeaux, 0o600)
            except OSError as e:
                return SFTPServer.convert_errno(e.errno)
            mode = "wb" if drapeaux & os.O_WRONLY else ("r+b" if drapeaux & os.O_RDWR else "rb")
            poignee = _Poignee(drapeaux)
            fichier = os.fdopen(fd, mode)
            poignee.readfile = fichier
            poignee.writefile = fichier
            return poignee

        def remove(self, chemin):
            try:
                os.remove(self._chemin(chemin))
            except OSError as e:
                return SFTPServer.convert_errno(e.errno)
            return SFTP_OK

        def stat(self, chemin):
            try:
                return SFTPAttributes.from_stat(os.stat(self._chemin(chemin)))
            except OSError as e:
                return SFTPServer.convert_errno(e.errno)

        lstat = stat

        def mkdir(self, chemin, attributs):
            try:
                os.mkdir(self._chemin(chemin))
            except OSError as e:
                return SFTPServer.convert_errno(e.errno)
            return SFTP_OK

    return InterfaceSFTP


class ServeurSFTP:
    UTILISATEUR = "satbiblio"

    def __init__(self, dossier):
        self.racine = os.path.join(dossier, "nas")
        os.makedirs(os.path.join(self.racine, "API"))
        self.cle_hote = paramiko.RSAKey.generate(2048)
        self.cle_client = paramiko.RSAKey.generate(2048)
        self.chemin_cle_client = os.path.join(dossier, "cle_client")
        self.cle_client.write_private_key_file(self.chemin_cle_client)
        self._socket = socket.socket()
        self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._socket.bind(("127.0.0.1", 0))
        self._socket.listen(10)
        self.port = self._socket.getsockname()[1]
        self.known_hosts = os.path.join(dossier, "known_hosts")
        with open(self.known_hosts, "w") as f:
            f.write(f"[127.0.0.1]:{self.port} {self.cle_hote.get_name()} {self.cle_hote.get_base64()}\n")
        self._transports = []
        self._fil = threading.Thread(target=self._boucle, daemon=True)
        self._fil.start()

    def arreter(self):
        """Ferme le serveur et les connexions encore ouvertes."""
        try:
            self._socket.shutdown(socket.SHUT_RDWR)  # réveille accept() ; close() seul ne le fait pas
        except OSError:
            pass
        self._socket.close()
        for transport in self._transports:
            transport.close()
        self._fil.join(timeout=5)

    def _boucle(self):
        cle_client = self.cle_client
        utilisateur = self.UTILISATEUR

        class Serveur(ServerInterface):
            def check_auth_publickey(self, nom, cle):
                return AUTH_SUCCESSFUL if nom == utilisateur and cle == cle_client else AUTH_FAILED

            def get_allowed_auths(self, nom):
                return "publickey"

            def check_channel_request(self, type_, identifiant):
                return OPEN_SUCCEEDED

        while True:
            try:
                connexion, _ = self._socket.accept()
            except OSError:
                return
            transport = paramiko.Transport(connexion)
            transport.add_server_key(self.cle_hote)
            transport.set_subsystem_handler("sftp", SFTPServer, _interface_sftp(self.racine))
            self._transports.append(transport)
            try:
                transport.start_server(server=Serveur())
            except (paramiko.SSHException, EOFError, OSError):
                transport.close()  # client parti pendant la négociation

    def reglages(self, dossier="/API/sat-biblio/fichiers-joints"):
        return {
            "FICHIERS_JOINTS_STOCKAGE": "sftp",
            "FICHIERS_JOINTS_SFTP_HOTE": "127.0.0.1",
            "FICHIERS_JOINTS_SFTP_PORT": self.port,
            "FICHIERS_JOINTS_SFTP_UTILISATEUR": self.UTILISATEUR,
            "FICHIERS_JOINTS_SFTP_CLE": self.chemin_cle_client,
            "FICHIERS_JOINTS_SFTP_KNOWN_HOSTS": self.known_hosts,
            "FICHIERS_JOINTS_SFTP_DOSSIER": dossier,
            "FICHIERS_JOINTS_SFTP_DELAI": 3,
        }

    def chemin_local(self, dossier="/API/sat-biblio/fichiers-joints"):
        return os.path.join(self.racine, dossier.lstrip("/"))
