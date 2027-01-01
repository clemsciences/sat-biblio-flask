"""
La migration c4e7a9d2b318 crée exactement les tables des modèles, et s'annule proprement.

Elle part d'une base au niveau de la révision précédente (6905629ffda0), simulée
en créant toutes les tables puis en retirant celles de la migration.
"""
import os

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, stamp, upgrade

import sat_biblio_server
from sat_biblio_server import create_app
from sat_biblio_server.config.development import Config
from sat_biblio_server.database import db

NOUVELLES_TABLES = ["FavoriDansListe", "ListeFavoris", "Favori", "RechercheEnregistree", "FichierJoint",
                    "DemandeThematique", "EnregistrementDemande", "DemandeBibliographique", "NoteThematique",
                    "EnregistrementThematique", "BenevoleThematique", "Thematique"]
MIGRATIONS = os.path.join(os.path.dirname(sat_biblio_server.__file__), "migrations")


def test_aller_retour(tmp_path):
    class ConfigMigration(Config):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'migration.sqlite3'}"
        SQLALCHEMY_ECHO = False

    assert str(tmp_path) in ConfigMigration.SQLALCHEMY_DATABASE_URI
    app = create_app(ConfigMigration)
    with app.app_context():
        db.create_all()
        for table in NOUVELLES_TABLES:
            db.session.execute(db.text(f'DROP TABLE "{table}"'))
        db.session.commit()
        stamp(directory=MIGRATIONS, revision="6905629ffda0")

        upgrade(directory=MIGRATIONS, revision="c4e7a9d2b318")
        downgrade(directory=MIGRATIONS, revision="6905629ffda0")
        with db.engine.connect() as connexion:
            tables = set(db.inspect(connexion).get_table_names())
        assert not tables & set(NOUVELLES_TABLES)

        upgrade(directory=MIGRATIONS, revision="c4e7a9d2b318")
        with db.engine.connect() as connexion:
            differences = compare_metadata(MigrationContext.configure(connexion), db.metadata)
        concernees = [d for d in differences if any(t in repr(d) for t in NOUVELLES_TABLES)]
        assert concernees == []


def test_date_dernier_rappel(tmp_path):
    """d5b8e2f4a671 ajoute la colonne sans toucher aux emprunts ni à AUTOINCREMENT, et s'annule."""
    class ConfigMigration(Config):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'rappel.sqlite3'}"
        SQLALCHEMY_ECHO = False

    def colonnes():
        with db.engine.connect() as connexion:
            return {c["name"] for c in db.inspect(connexion).get_columns("EmpruntLivre2023")}

    assert str(tmp_path) in ConfigMigration.SQLALCHEMY_DATABASE_URI
    app = create_app(ConfigMigration)
    with app.app_context():
        db.create_all()
        db.session.execute(db.text('ALTER TABLE "EmpruntLivre2023" DROP COLUMN date_dernier_rappel'))
        db.session.execute(db.text('INSERT INTO "EmpruntLivre2023" (commentaire, rendu) VALUES (\'gardé\', 0)'))
        db.session.commit()
        stamp(directory=MIGRATIONS, revision="c4e7a9d2b318")

        for etape, presente in ((upgrade, True), (downgrade, False), (upgrade, True)):
            etape(directory=MIGRATIONS, revision="d5b8e2f4a671" if presente else "c4e7a9d2b318")
            assert ("date_dernier_rappel" in colonnes()) is presente
        ligne = db.session.execute(db.text('SELECT commentaire, date_dernier_rappel FROM "EmpruntLivre2023"')).one()
        assert tuple(ligne) == ("gardé", None)
        schema = db.session.execute(db.text("SELECT sql FROM sqlite_master WHERE name = 'EmpruntLivre2023'")).scalar()
        assert "AUTOINCREMENT" in schema


def test_lettre_information(tmp_path):
    """e7c1a5d3f928 : les comptes existants ne sont pas destinataires, et la migration s'annule."""
    class ConfigMigration(Config):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'lettre.sqlite3'}"
        SQLALCHEMY_ECHO = False

    def differences():
        with db.engine.connect() as connexion:
            return [d for d in compare_metadata(MigrationContext.configure(connexion), db.metadata)
                    if "lettre" in repr(d).lower()]

    assert str(tmp_path) in ConfigMigration.SQLALCHEMY_DATABASE_URI
    app = create_app(ConfigMigration)
    with app.app_context():
        db.create_all()
        for requete in ('DROP TABLE "EnvoiLettre"', 'DROP TABLE "ReglagesLettre"',
                        'ALTER TABLE "User" DROP COLUMN lettre_information',
                        'ALTER TABLE "User" DROP COLUMN date_desinscription_lettre',
                        "INSERT INTO \"User\" (date_inscription, email, mdp_hash) "
                        "VALUES ('2026-01-01 00:00:00', 'a@test.local', 'x')"):
            db.session.execute(db.text(requete))
        db.session.commit()
        stamp(directory=MIGRATIONS, revision="d5b8e2f4a671")
        upgrade(directory=MIGRATIONS, revision="e7c1a5d3f928")
        assert differences() == []
        downgrade(directory=MIGRATIONS, revision="d5b8e2f4a671")
        assert len(differences()) == 4
        upgrade(directory=MIGRATIONS, revision="e7c1a5d3f928")
        assert db.session.execute(db.text('SELECT lettre_information FROM "User"')).scalar() == 0
