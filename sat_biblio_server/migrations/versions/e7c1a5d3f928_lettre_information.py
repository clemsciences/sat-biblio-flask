"""Lettre d'information : destinataires, envois et activation

Revision ID: e7c1a5d3f928
Revises: d5b8e2f4a671
Create Date: 2027-01-01

Personne n'est destinataire au départ, et l'envoi est désactivé. Colonnes ajoutées sans reconstruire la table User.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e7c1a5d3f928'
down_revision = 'd5b8e2f4a671'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('User', sa.Column('lettre_information', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('User', sa.Column('date_desinscription_lettre', sa.Date(), nullable=True))
    op.create_table(
        'EnvoiLettre',
        sa.Column('mois', sa.String(length=7), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=False),
        sa.Column('date_envoi', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('mois', 'id_user')
    )
    op.create_table(
        'ReglagesLettre',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade():
    op.drop_table('ReglagesLettre')
    op.drop_table('EnvoiLettre')
    op.drop_column('User', 'date_desinscription_lettre')
    op.drop_column('User', 'lettre_information')
