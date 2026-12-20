"""Fichiers joints : formats, droits, stockage local et sur le NAS (SFTP), NAS indisponible."""
import os
import socket

import pytest

from conftest import PDF, PNG, envoyer_fichier
from sat_biblio_server.managers import fichiers_joints
from serveur_sftp import ServeurSFTP


@pytest.fixture
def note(client, utilisateurs):
    thematique = client.post("/thematiques/", json={"titre": "Ponts"}, headers=utilisateurs["contributeur"])
    reponse = client.post(f"/thematiques/{thematique.json['thematique']['id']}/notes/", json={"texte": "Plan"},
                          headers=utilisateurs["contributeur"])
    return reponse.json["note"]


def url_note(note):
    return f"/notes-thematique/{note['id']}/fichiers/"


def test_ajout_et_telechargement(client, utilisateurs, note):
    reponse = envoyer_fichier(client, url_note(note), PNG, "../../plan.png", utilisateurs["contributeur"])
    assert reponse.status_code == 201
    fichier = reponse.json["fichier"]
    assert fichier["nom"] == "plan.png" and fichier["taille"] == len(PNG) and fichier["date_ajout"]
    telechargement = client.get(f"/fichiers-joints/{fichier['id']}/", headers=utilisateurs["contributeur2"])
    assert telechargement.status_code == 200
    assert telechargement.data == PNG and telechargement.mimetype == "image/png"
    assert telechargement.headers["X-Content-Type-Options"] == "nosniff"
    assert "attachment" not in telechargement.headers.get("Content-Disposition", "")


def test_pdf_en_piece_jointe(client, utilisateurs, note):
    fichier = envoyer_fichier(client, url_note(note), PDF, "reponse.pdf", utilisateurs["contributeur"]).json["fichier"]
    reponse = client.get(f"/fichiers-joints/{fichier['id']}/", headers=utilisateurs["contributeur"])
    assert "attachment" in reponse.headers["Content-Disposition"]


@pytest.mark.parametrize("contenu, nom", [
    (b"hello", "x.pdf"),                              # contenu sans rapport avec l'extension
    (b"MZ", "x.exe"),                                 # extension refusée
    (b"%PDF-" + b"0" * (3 * 1024 * 1024), "gros.pdf"),  # plus de 3 Mo
    (b"", "vide.png"),
])
def test_fichiers_refuses(client, utilisateurs, note, contenu, nom):
    assert envoyer_fichier(client, url_note(note), contenu, nom, utilisateurs["contributeur"]).status_code == 400


def test_droits(client, utilisateurs, note):
    fichier = envoyer_fichier(client, url_note(note), PNG, "plan.png", utilisateurs["contributeur"]).json["fichier"]
    url = f"/fichiers-joints/{fichier['id']}/"
    assert client.get(url, headers=utilisateurs["lecteur"]).status_code == 403
    assert envoyer_fichier(client, url_note(note), PNG, "p.png", utilisateurs["lecteur"]).status_code == 403
    assert client.delete(url, headers=utilisateurs["contributeur2"]).status_code == 403
    assert client.delete(url, headers=utilisateurs["gestionnaire"]).status_code == 200


def test_fichier_d_une_demande(client, utilisateurs):
    demande = client.post("/demandes-bibliographiques/", json={"objet": "x"}, headers=utilisateurs["contributeur"])
    reponse = envoyer_fichier(client, f"/demandes-bibliographiques/{demande.json['demande']['id']}/fichiers/", PDF,
                              "reponse.pdf", utilisateurs["contributeur"])
    assert reponse.status_code == 201


def test_suppression_de_la_note_supprime_le_fichier(app, client, utilisateurs, note):
    envoyer_fichier(client, url_note(note), PNG, "plan.png", utilisateurs["contributeur"])
    dossier = app.config["FICHIERS_JOINTS_DIR"]
    assert len(os.listdir(dossier)) == 1
    assert client.delete(f"/notes-thematique/{note['id']}/", headers=utilisateurs["contributeur"]).status_code == 200
    assert os.listdir(dossier) == []


def test_nas_indisponible(app, client, utilisateurs, note):
    fichier = envoyer_fichier(client, url_note(note), PNG, "plan.png", utilisateurs["contributeur"]).json["fichier"]
    app.config.update(FICHIERS_JOINTS_STOCKAGE="sftp", FICHIERS_JOINTS_SFTP_HOTE="127.0.0.1",
                      FICHIERS_JOINTS_SFTP_PORT=port_ferme(), FICHIERS_JOINTS_SFTP_UTILISATEUR="x",
                      FICHIERS_JOINTS_SFTP_CLE="/inexistante", FICHIERS_JOINTS_SFTP_DOSSIER="/API",
                      FICHIERS_JOINTS_SFTP_DELAI=2)
    envoi = envoyer_fichier(client, url_note(note), PNG, "p.png", utilisateurs["contributeur"])
    assert envoi.status_code == 503 and "indisponible" in envoi.json["message"]
    assert client.get(f"/fichiers-joints/{fichier['id']}/", headers=utilisateurs["contributeur"]).status_code == 503
    assert client.delete(f"/fichiers-joints/{fichier['id']}/", headers=utilisateurs["contributeur"]).status_code == 503
    notes = client.get(f"/thematiques/{note['id_thematique']}/notes/", headers=utilisateurs["contributeur"])
    assert len(notes.json["notes"][0]["fichiers"]) == 1


def port_ferme():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


# region SFTP
@pytest.fixture(scope="module")
def nas(tmp_path_factory):
    serveur = ServeurSFTP(str(tmp_path_factory.mktemp("nas")))
    yield serveur
    serveur.arreter()


def test_sftp_aller_retour(app, nas):
    app.config.update(nas.reglages())
    with app.app_context():
        contenu = b"%PDF-1.4 " + os.urandom(500_000)
        nom = fichiers_joints.enregistrer(contenu, "pdf")
        assert os.path.isfile(os.path.join(nas.chemin_local(), nom))  # dossiers créés au premier envoi
        assert fichiers_joints.lire(nom) == contenu
        assert fichiers_joints.lire("absent.pdf") is None
        assert fichiers_joints.lire("../../etc/passwd") is None
        fichiers_joints.supprimer(nom)
        fichiers_joints.supprimer(nom)  # déjà supprimé : sans erreur
        assert os.listdir(nas.chemin_local()) == []
        a, b = fichiers_joints.enregistrer(b"x", "png"), fichiers_joints.enregistrer(b"y", "png")
        fichiers_joints.supprimer_plusieurs([a, b])
        assert os.listdir(nas.chemin_local()) == []


def test_sftp_par_l_api(app, client, utilisateurs, note, nas):
    app.config.update(nas.reglages())
    fichier = envoyer_fichier(client, url_note(note), PNG, "plan.png", utilisateurs["contributeur"]).json["fichier"]
    assert len(os.listdir(nas.chemin_local())) == 1
    assert client.get(f"/fichiers-joints/{fichier['id']}/", headers=utilisateurs["contributeur"]).data == PNG


@pytest.mark.parametrize("reglage", ["empreinte inconnue", "mauvaise clé", "port fermé", "réglages incomplets"])
def test_sftp_connexions_refusees(app, nas, tmp_path, reglage):
    import paramiko
    reglages = nas.reglages()
    if reglage == "empreinte inconnue":
        vide = tmp_path / "known_hosts_vide"
        vide.write_text("")
        reglages["FICHIERS_JOINTS_SFTP_KNOWN_HOSTS"] = str(vide)
    elif reglage == "mauvaise clé":
        autre = tmp_path / "autre_cle"
        paramiko.RSAKey.generate(2048).write_private_key_file(str(autre))
        reglages["FICHIERS_JOINTS_SFTP_CLE"] = str(autre)
    elif reglage == "port fermé":
        reglages["FICHIERS_JOINTS_SFTP_PORT"] = port_ferme()
    else:
        reglages["FICHIERS_JOINTS_SFTP_HOTE"] = ""
    app.config.update(reglages)
    with app.app_context():
        with pytest.raises(fichiers_joints.StockageIndisponible):
            fichiers_joints.lire("x.pdf")


def test_sftp_serveur_muet(app, nas):
    muet = socket.socket()
    muet.bind(("127.0.0.1", 0))
    muet.listen(1)
    app.config.update({**nas.reglages(), "FICHIERS_JOINTS_SFTP_PORT": muet.getsockname()[1],
                       "FICHIERS_JOINTS_SFTP_DELAI": 1})
    with app.app_context():
        with pytest.raises(fichiers_joints.StockageIndisponible):
            fichiers_joints.lire("x.pdf")
    muet.close()


def test_sftp_suppression_par_lot_sans_nas(app, nas):
    app.config.update({**nas.reglages(), "FICHIERS_JOINTS_SFTP_PORT": port_ferme()})
    with app.app_context():
        fichiers_joints.supprimer_plusieurs(["a.png"])  # journalisé, sans exception
# endregion
