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


def test_fermetures(tmp_path):
    """f2d9b6a4c813 crée exactement les tables des modèles, et s'annule."""
    class ConfigMigration(Config):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'fermetures.sqlite3'}"
        SQLALCHEMY_ECHO = False

    def differences():
        with db.engine.connect() as connexion:
            return [d for d in compare_metadata(MigrationContext.configure(connexion), db.metadata)
                    if "Fermeture" in repr(d) or "Ouverture" in repr(d)]

    assert str(tmp_path) in ConfigMigration.SQLALCHEMY_DATABASE_URI
    app = create_app(ConfigMigration)
    with app.app_context():
        db.create_all()
        db.session.execute(db.text('DROP TABLE "Fermeture"'))
        db.session.execute(db.text('DROP TABLE "Ouverture"'))
        db.session.commit()
        stamp(directory=MIGRATIONS, revision="c4e7a9d2b318")
        upgrade(directory=MIGRATIONS, revision="f2d9b6a4c813")
        assert differences() == []
        downgrade(directory=MIGRATIONS, revision="c4e7a9d2b318")
        assert len(differences()) == 2
