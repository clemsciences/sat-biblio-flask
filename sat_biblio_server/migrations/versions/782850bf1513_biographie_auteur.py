"""Biographie des auteurs (issue #76)

Revision ID: 782850bf1513
Revises: 7b2e4c91d5a3
Create Date: 2026-12-20

Reprend l'ancienne migration be0c3e2d2faf (branche bnf-url-finder, jamais
publiée), qui partait de f5f226876a68. Une base passée par celle-ci a déjà la
colonne : on ne l'ajoute alors pas une deuxième fois, on remplace seulement
les NULL par "".
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '782850bf1513'
down_revision = '7b2e4c91d5a3'
branch_labels = None
depends_on = None


def _colonnes():
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns("Author2023")}


def upgrade():
    if "biography" not in _colonnes():
        with op.batch_alter_table('Author2023', schema=None) as batch_op:
            batch_op.add_column(sa.Column('biography', sa.Text(), nullable=False, server_default=''))
    else:
        op.execute('UPDATE "Author2023" SET biography = \'\' WHERE biography IS NULL')
        with op.batch_alter_table('Author2023', schema=None) as batch_op:
            batch_op.alter_column('biography', existing_type=sa.Text(), nullable=False, server_default='')


def downgrade():
    with op.batch_alter_table('Author2023', schema=None) as batch_op:
        batch_op.drop_column('biography')
