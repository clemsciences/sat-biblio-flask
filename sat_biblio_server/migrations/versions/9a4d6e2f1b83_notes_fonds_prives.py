"""Fonds privés : notes (commentaires) des utilisateurs

Revision ID: 9a4d6e2f1b83
Revises: 3c8f1a2d9e47
Create Date: 2026-12-07 12:00:00

Migration écrite à la main : elle ne crée qu'une nouvelle table.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9a4d6e2f1b83'
down_revision = '3c8f1a2d9e47'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'NoteFondsPrive',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_fonds', sa.Integer(), nullable=False),
        sa.Column('id_element', sa.Integer(), nullable=True),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.Column('texte', sa.Text(), nullable=False),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.Column('date_derniere_modification', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['id_fonds'], ['FondsPrive.id'], ),
        sa.ForeignKeyConstraint(['id_element'], ['ElementFondsPrive.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )
    with op.batch_alter_table('NoteFondsPrive', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_NoteFondsPrive_id_fonds'), ['id_fonds'], unique=False)
        batch_op.create_index(batch_op.f('ix_NoteFondsPrive_id_element'), ['id_element'], unique=False)


def downgrade():
    with op.batch_alter_table('NoteFondsPrive', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_NoteFondsPrive_id_element'))
        batch_op.drop_index(batch_op.f('ix_NoteFondsPrive_id_fonds'))
    op.drop_table('NoteFondsPrive')
