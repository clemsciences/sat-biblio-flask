"""Date du dernier rappel envoyé pour un emprunt (issue #117)

Revision ID: d5b8e2f4a671
Revises: c4e7a9d2b318
Create Date: 2027-01-01

Colonne facultative, ajoutée sans reconstruire la table : AUTOINCREMENT est conservé.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd5b8e2f4a671'
down_revision = 'c4e7a9d2b318'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('EmpruntLivre2023', sa.Column('date_dernier_rappel', sa.Date(), nullable=True))


def downgrade():
    op.drop_column('EmpruntLivre2023', 'date_dernier_rappel')
