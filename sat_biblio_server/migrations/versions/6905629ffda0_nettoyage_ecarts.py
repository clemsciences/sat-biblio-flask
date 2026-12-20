"""Nettoyage des écarts entre les modèles et les bases existantes

Revision ID: 6905629ffda0
Revises: 782850bf1513
Create Date: 2026-12-20

Écarts relevés sur la base de développement (et sans doute en production),
laissés par d'anciennes migrations :

- une table temporaire vide, _alembic_tmp_ReferenceBibliographiqueLivre2023,
  restée d'une migration interrompue : supprimée si elle existe ;
- LogEvent.event_type en VARCHAR(6), trop court pour « login_failure » :
  élargi au type du modèle (SQLite ne vérifiait pas la longueur, rien n'est perdu) ;
- ReferenceBibliographiqueLivre2023.authors_form nullable alors que le modèle
  l'interdit : les NULL deviennent "" (la valeur par défaut du modèle), puis
  la colonne passe en NOT NULL ;
- AUTOINCREMENT absent de tables où le modèle le demande (User, et Author2023
  quand la migration de la biographie l'a reconstruite) : sans lui, SQLite peut
  réattribuer l'identifiant de la dernière ligne supprimée. Les tables concernées
  sont reconstruites avec AUTOINCREMENT ; données et identifiants sont conservés.

Chaque étape ne fait rien si la base est déjà en ordre.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '6905629ffda0'
down_revision = '782850bf1513'
branch_labels = None
depends_on = None

TABLE_TEMPORAIRE = "_alembic_tmp_ReferenceBibliographiqueLivre2023"
TYPES_EVENEMENT = ("create", "delete", "update", "login_failure")
# Tables déclarées avec sqlite_autoincrement dans les modèles
TABLES_AUTOINCREMENT = ("Author", "Author2023", "EmpruntLivre", "EmpruntLivre2023", "Enregistrement",
                        "Enregistrement2023", "Import", "ImportedItems", "ReferenceBibliographiqueLivre",
                        "ReferenceBibliographiqueLivre2023", "User")


def _colonne(table, nom):
    for colonne in sa.inspect(op.get_bind()).get_columns(table):
        if colonne["name"] == nom:
            return colonne
    return None


def _a_autoincrement(table):
    sql = op.get_bind().execute(sa.text("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = :nom"),
                                {"nom": table}).scalar()
    return sql is None or "AUTOINCREMENT" in sql.upper()


def upgrade():
    inspecteur = sa.inspect(op.get_bind())
    if TABLE_TEMPORAIRE in inspecteur.get_table_names():
        op.drop_table(TABLE_TEMPORAIRE)

    event_type = _colonne("LogEvent", "event_type")
    if event_type is not None and getattr(event_type["type"], "length", None) not in (None, 13):
        with op.batch_alter_table("LogEvent", schema=None) as batch_op:
            batch_op.alter_column("event_type",
                                  existing_type=sa.VARCHAR(length=event_type["type"].length),
                                  type_=sa.Enum(*TYPES_EVENEMENT, name="eventenum"),
                                  existing_nullable=True)

    authors_form = _colonne("ReferenceBibliographiqueLivre2023", "authors_form")
    if authors_form is not None and authors_form["nullable"]:
        op.execute('UPDATE "ReferenceBibliographiqueLivre2023" SET authors_form = \'\' WHERE authors_form IS NULL')
        # La reconstruction de la table perdrait AUTOINCREMENT (demandé par le modèle) :
        # sans lui, SQLite pourrait réattribuer l'identifiant d'une référence supprimée.
        with op.batch_alter_table("ReferenceBibliographiqueLivre2023", schema=None,
                                  table_kwargs={"sqlite_autoincrement": True}) as batch_op:
            batch_op.alter_column("authors_form", existing_type=sa.VARCHAR(length=1024), nullable=False)

    for table in TABLES_AUTOINCREMENT:
        if not _a_autoincrement(table):
            with op.batch_alter_table(table, schema=None, recreate="always",
                                      table_kwargs={"sqlite_autoincrement": True}):
                pass


def downgrade():
    # Rien à défaire : remettre ces écarts n'aurait pas de sens. Les NULL d'authors_form
    # remplacés par "" ne sont pas restaurés.
    pass
