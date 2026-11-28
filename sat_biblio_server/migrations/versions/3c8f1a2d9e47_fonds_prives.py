"""Fonds privés : tables FondsPrive, ElementFondsPrive et Revision

Revision ID: 3c8f1a2d9e47
Revises: f5f226876a68
Create Date: 2026-11-28 12:00:00

Migration écrite à la main : elle ne crée que les nouvelles tables, sans
toucher aux tables existantes.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '3c8f1a2d9e47'
down_revision = 'f5f226876a68'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'FondsPrive',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('code', sa.String(length=20), nullable=False),
        sa.Column('donateur', sa.String(length=300), nullable=False),
        sa.Column('notice', sa.Text(), nullable=False),
        sa.Column('date_entree', sa.String(length=50), nullable=False),
        sa.Column('conditions_acces', sa.Text(), nullable=False),
        sa.Column('texte_source', sa.Text(), nullable=False),
        sa.Column('valide', sa.Boolean(), nullable=True),
        sa.Column('origin', sa.String(length=50), nullable=True),
        sa.Column('date_creation', sa.DateTime(), nullable=True),
        sa.Column('date_derniere_modification', sa.DateTime(), nullable=True),
        sa.Column('ark_name', sa.String(length=128), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True,
    )
    with op.batch_alter_table('FondsPrive', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_FondsPrive_code'), ['code'], unique=True)

    op.create_table(
        'ElementFondsPrive',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_fonds', sa.Integer(), nullable=False),
        sa.Column('parent_id', sa.Integer(), nullable=True),
        sa.Column('niveau', sa.Enum('sous_fonds', 'dossier', 'piece', name='niveauelementfondsprive'),
                  nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('intitule', sa.String(length=500), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('texte_source', sa.Text(), nullable=False),
        sa.Column('ordre', sa.Integer(), nullable=False),
        sa.Column('valide', sa.Boolean(), nullable=True),
        sa.Column('origin', sa.String(length=50), nullable=True),
        sa.Column('date_creation', sa.DateTime(), nullable=True),
        sa.Column('date_derniere_modification', sa.DateTime(), nullable=True),
        sa.Column('ark_name', sa.String(length=128), nullable=True),
        sa.ForeignKeyConstraint(['id_fonds'], ['FondsPrive.id'], ),
        sa.ForeignKeyConstraint(['parent_id'], ['ElementFondsPrive.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True,
    )
    with op.batch_alter_table('ElementFondsPrive', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_ElementFondsPrive_id_fonds'), ['id_fonds'], unique=False)
        batch_op.create_index(batch_op.f('ix_ElementFondsPrive_parent_id'), ['parent_id'], unique=False)

    op.create_table(
        'Revision',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('table_name', sa.String(length=50), nullable=False),
        sa.Column('object_id', sa.Integer(), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('action', sa.String(length=10), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.Column('date', sa.DateTime(), nullable=False),
        sa.Column('donnees', sa.JSON(), nullable=True),
        sa.Column('diff', sa.JSON(), nullable=True),
        sa.Column('motif', sa.String(length=500), nullable=True),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True,
    )
    with op.batch_alter_table('Revision', schema=None) as batch_op:
        batch_op.create_index('ix_Revision_objet', ['table_name', 'object_id'], unique=False)


def downgrade():
    with op.batch_alter_table('Revision', schema=None) as batch_op:
        batch_op.drop_index('ix_Revision_objet')
    op.drop_table('Revision')

    with op.batch_alter_table('ElementFondsPrive', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ElementFondsPrive_parent_id'))
        batch_op.drop_index(batch_op.f('ix_ElementFondsPrive_id_fonds'))
    op.drop_table('ElementFondsPrive')

    with op.batch_alter_table('FondsPrive', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_FondsPrive_code'))
    op.drop_table('FondsPrive')
