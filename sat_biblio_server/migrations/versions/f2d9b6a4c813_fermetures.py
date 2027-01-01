"""Fermetures exceptionnelles de la bibliothèque

Revision ID: f2d9b6a4c813
Revises: c4e7a9d2b318
Create Date: 2027-01-01

Ne crée qu'une nouvelle table.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f2d9b6a4c813'
down_revision = 'c4e7a9d2b318'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'Fermeture',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('date_debut', sa.Date(), nullable=False),
        sa.Column('date_fin', sa.Date(), nullable=False),
        sa.Column('motif', sa.String(length=200), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )


def downgrade():
    op.drop_table('Fermeture')
