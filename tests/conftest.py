"""
Fixtures communes aux tests de l'API.

Chaque test travaille sur une base SQLite jetable, créée dans un dossier
temporaire : jamais sur sat_biblio_server/data-dev.sqlite3, que la configuration
de développement utilise par défaut.

Lancer les tests depuis la racine du dépôt :

    pip install -e ".[test]"
    pytest
"""
import datetime
import io
import os

import pytest
from flask_jwt_extended import create_access_token
from sqlalchemy import event

from sat_biblio_server import create_app
from sat_biblio_server.config.development import Config
from sat_biblio_server.database import (db, UserDB, Enregistrement2023DB, ReferenceBibliographiqueLivre2023DB,
                                        Author2023DB)
from sat_biblio_server.utils import UserRight

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100
PDF = b"%PDF-1.4 test"


@pytest.fixture(scope="session")
def dossier_de_test(tmp_path_factory):
    return tmp_path_factory.mktemp("sat_biblio")


@pytest.fixture(scope="session")
def app(dossier_de_test):
    base = dossier_de_test / "tests.sqlite3"

    class ConfigDeTest(Config):
        TESTING = True
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{base}"
        SQLALCHEMY_ECHO = False
        RATELIMIT_ENABLED = False
        FICHIERS_JOINTS_STOCKAGE = "local"
        FICHIERS_JOINTS_DIR = str(dossier_de_test / "fichiers_joints")

    # Garde-fou : ne jamais vider une autre base que la base jetable.
    assert str(dossier_de_test) in ConfigDeTest.SQLALCHEMY_DATABASE_URI
    application = create_app(ConfigDeTest)
    with application.app_context():
        # Base jetable : inutile d'attendre que chaque écriture soit sur le disque.
        event.listen(db.engine, "connect", lambda connexion, _: connexion.execute("PRAGMA synchronous=OFF"))
        db.engine.dispose()
        db.create_all()
    return application


@pytest.fixture(autouse=True)
def base_vide(app):
    """Base vide et dossier des fichiers joints vide avant chaque test ; réglages remis à l'identique après."""
    with app.app_context():
        # Vider les tables est bien plus rapide que les recréer.
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.execute(db.text("DELETE FROM sqlite_sequence"))
        db.session.commit()
    dossier = app.config["FICHIERS_JOINTS_DIR"]
    if os.path.isdir(dossier):
        for nom in os.listdir(dossier):
            os.remove(os.path.join(dossier, nom))
    sauvegarde = dict(app.config)
    yield
    app.config.clear()
    app.config.update(sauvegarde)


@pytest.fixture
def client(app):
    return app.test_client()


class Utilisateurs:
    """Comptes de test, un par droit, et leurs en-têtes d'authentification."""

    DROITS = {
        "lecteur": UserRight.lecteur,
        "contributeur": UserRight.contributeur,
        "contributeur2": UserRight.contributeur,
        "editeur": UserRight.editeur,
        "gestionnaire": UserRight.gestionnaire,
    }

    def __init__(self, app):
        self.ids = {}
        self.en_tetes = {}
        with app.app_context():
            for nom, droit in self.DROITS.items():
                utilisateur = UserDB(first_name=nom.capitalize(), family_name="Test", right=droit,
                                     email=f"{nom}@test.local", mdp_hash="x", confirmed=True,
                                     date_inscription=datetime.datetime.utcnow())
                db.session.add(utilisateur)
                db.session.commit()
                self.ids[nom] = utilisateur.id
                jeton = create_access_token(identity=utilisateur.email,
                                            additional_claims={"right": droit.value, "id": utilisateur.id})
                self.en_tetes[nom] = {"Authorization": f"Bearer {jeton}"}

    def __getitem__(self, nom):
        return self.en_tetes[nom]


@pytest.fixture
def utilisateurs(app):
    return Utilisateurs(app)


@pytest.fixture
def ouvrages(app):
    """Trois enregistrements du catalogue, de cotes B 2, A 1 et C 3 (dans cet ordre)."""
    ids = []
    with app.app_context():
        auteur = Author2023DB(first_name="Jean", family_name="Dupont")
        db.session.add(auteur)
        for cote, titre in (("B 2", "Les ponts de Tours"), ("A 1", "Le pont Wilson : histoire / 1765-1978"),
                            ("C 3", "Été à Amboise")):
            reference = ReferenceBibliographiqueLivre2023DB(titre=titre, annee="1900", authors_form="Jean Dupont",
                                                            editeur="Mame", lieu_edition="Tours")
            reference.authors.append(auteur)
            db.session.add(reference)
            db.session.commit()
            enregistrement = Enregistrement2023DB(id_reference=reference.id, cote=cote)
            db.session.add(enregistrement)
            db.session.commit()
            ids.append(enregistrement.id)
    return ids


def envoyer_fichier(client, url, contenu, nom, en_tetes):
    return client.post(url, data={"fichier": (io.BytesIO(contenu), nom)}, headers=en_tetes,
                       content_type="multipart/form-data")
