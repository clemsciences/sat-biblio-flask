"""Éditeur normalisé sur les références bibliographiques

Revision ID: 7b2e4c91d5a3
Revises: f5f226876a68
Create Date: 2026-11-29 12:00:00

Ajoute ReferenceBibliographiqueLivre2023.editeur_normalise et le remplit :

- à partir de l'éditeur tel qu'imprimé (champ `editeur`, inchangé), espaces nettoyés ;
- mention d'éditeur inconnu (« s. ed. », « s. n. »…) -> "" ;
- les graphies qui ne diffèrent que par les accents, la casse ou la ponctuation
  de tête (« université François-Rabelais » / « Université François-Rabelais »)
  reçoivent toutes la graphie la plus fréquente.

Les autres regroupements (« Mame » / « impr. Mame »…) se font à la main avec
l'écran de fusion des éditeurs.

Pas de batch_alter_table : sur SQLite il recrée la table via une table
temporaire, et certaines bases contiennent encore un reste
« _alembic_tmp_ReferenceBibliographiqueLivre2023 » qui le ferait échouer.
ADD COLUMN et DROP COLUMN (SQLite >= 3.35) suffisent ici.
"""
import collections
import re
import unicodedata

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7b2e4c91d5a3'
down_revision = 'f5f226876a68'
branch_labels = None
depends_on = None

TABLE = 'ReferenceBibliographiqueLivre2023'
INDEX = 'ix_ReferenceBibliographiqueLivre2023_editeur_normalise'

# Copies figées de database/db_manager.py : une migration ne doit pas dépendre
# du code applicatif, qui évoluera.
EDITEURS_INCONNUS = {"", "sed", "se", "sn", "sansediteur", "editeurinconnu", "inconnu"}


def _cle(valeur):
    if valeur is None:
        return ""
    s = str(valeur).casefold().replace("œ", "oe").replace("æ", "ae")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"^[^\w]+", "", s).strip()


def _nettoyer(valeur):
    return re.sub(r"\s+", " ", str(valeur or "")).strip()[:200]


def upgrade():
    op.add_column(TABLE, sa.Column('editeur_normalise', sa.String(length=200), nullable=False,
                                   server_default=''))
    op.create_index(INDEX, TABLE, ['editeur_normalise'], unique=False)

    connexion = op.get_bind()
    lignes = connexion.execute(sa.text(f'SELECT id, editeur FROM "{TABLE}"')).fetchall()

    # Regroupement par forme sans accents ni casse ; graphie retenue = la plus
    # fréquente (à égalité : ordre alphabétique, pour un résultat reproductible).
    groupes = collections.defaultdict(collections.Counter)
    for _, editeur in lignes:
        cle = _cle(editeur)
        if re.sub(r"[\W_]", "", cle) not in EDITEURS_INCONNUS:
            groupes[cle][_nettoyer(editeur)] += 1
    retenue = {cle: sorted(compte.items(), key=lambda x: (-x[1], x[0]))[0][0]
               for cle, compte in groupes.items()}

    valeurs = [{"id": id_, "n": retenue.get(_cle(editeur), "")} for id_, editeur in lignes]
    if valeurs:
        connexion.execute(sa.text(f'UPDATE "{TABLE}" SET editeur_normalise = :n WHERE id = :id'), valeurs)


def downgrade():
    op.drop_index(INDEX, table_name=TABLE)
    op.drop_column(TABLE, 'editeur_normalise')
