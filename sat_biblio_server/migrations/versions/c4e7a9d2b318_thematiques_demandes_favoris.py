"""Thématiques, demandes bibliographiques, fichiers joints, favoris et recherches enregistrées

Revision ID: c4e7a9d2b318
Revises: 782850bf1513
Create Date: 2026-12-19 12:00:00

Migration écrite à la main : elle ne crée que de nouvelles tables.
Voir doc/thematiques/, doc/favoris/ et doc/recherches-enregistrees/.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c4e7a9d2b318'
down_revision = '782850bf1513'
branch_labels = None
depends_on = None


def upgrade():
    # region thématiques
    op.create_table(
        'Thematique',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('titre', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.Column('date_derniere_modification', sa.DateTime(), nullable=True),
        sa.Column('id_createur', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['id_createur'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )
    op.create_table(
        'BenevoleThematique',
        sa.Column('id_thematique', sa.Integer(), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['id_thematique'], ['Thematique.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id_thematique', 'id_user')
    )
    op.create_table(
        'EnregistrementThematique',
        sa.Column('id_thematique', sa.Integer(), nullable=False),
        sa.Column('id_enregistrement', sa.Integer(), nullable=False),
        sa.Column('date_ajout', sa.DateTime(), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['id_enregistrement'], ['Enregistrement2023.id'], ),
        sa.ForeignKeyConstraint(['id_thematique'], ['Thematique.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id_thematique', 'id_enregistrement')
    )
    op.create_index('ix_EnregistrementThematique_id_enregistrement', 'EnregistrementThematique',
                    ['id_enregistrement'], unique=False)
    op.create_table(
        'NoteThematique',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_thematique', sa.Integer(), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.Column('texte', sa.Text(), nullable=False),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.Column('date_derniere_modification', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['id_thematique'], ['Thematique.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )
    op.create_index('ix_NoteThematique_id_thematique', 'NoteThematique', ['id_thematique'], unique=False)
    # endregion

    # region demandes bibliographiques
    op.create_table(
        'DemandeBibliographique',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('objet', sa.String(length=300), nullable=False),
        sa.Column('texte_demande', sa.Text(), nullable=False),
        sa.Column('texte_reponse', sa.Text(), nullable=False),
        sa.Column('canal', sa.String(length=20), nullable=False),
        sa.Column('statut', sa.String(length=20), nullable=False),
        sa.Column('date_reception', sa.Date(), nullable=True),
        sa.Column('date_reponse', sa.Date(), nullable=True),
        sa.Column('id_benevole', sa.Integer(), nullable=True),
        sa.Column('id_createur', sa.Integer(), nullable=True),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.Column('date_derniere_modification', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['id_benevole'], ['User.id'], ),
        sa.ForeignKeyConstraint(['id_createur'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )
    op.create_table(
        'EnregistrementDemande',
        sa.Column('id_demande', sa.Integer(), nullable=False),
        sa.Column('id_enregistrement', sa.Integer(), nullable=False),
        sa.Column('date_ajout', sa.DateTime(), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['id_demande'], ['DemandeBibliographique.id'], ),
        sa.ForeignKeyConstraint(['id_enregistrement'], ['Enregistrement2023.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id_demande', 'id_enregistrement')
    )
    op.create_index('ix_EnregistrementDemande_id_enregistrement', 'EnregistrementDemande',
                    ['id_enregistrement'], unique=False)
    op.create_table(
        'DemandeThematique',
        sa.Column('id_demande', sa.Integer(), nullable=False),
        sa.Column('id_thematique', sa.Integer(), nullable=False),
        sa.Column('date_association', sa.DateTime(), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['id_demande'], ['DemandeBibliographique.id'], ),
        sa.ForeignKeyConstraint(['id_thematique'], ['Thematique.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id_demande', 'id_thematique')
    )
    op.create_index('ix_DemandeThematique_id_thematique', 'DemandeThematique', ['id_thematique'], unique=False)
    # endregion

    op.create_table(
        'FichierJoint',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_note_thematique', sa.Integer(), nullable=True),
        sa.Column('id_demande', sa.Integer(), nullable=True),
        sa.Column('nom_original', sa.String(length=255), nullable=False),
        sa.Column('nom_stockage', sa.String(length=100), nullable=False),
        sa.Column('type_mime', sa.String(length=100), nullable=False),
        sa.Column('taille', sa.Integer(), nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=True),
        sa.Column('date_ajout', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_demande'], ['DemandeBibliographique.id'], ),
        sa.ForeignKeyConstraint(['id_note_thematique'], ['NoteThematique.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nom_stockage'),
        sqlite_autoincrement=True
    )
    op.create_index('ix_FichierJoint_id_demande', 'FichierJoint', ['id_demande'], unique=False)
    op.create_index('ix_FichierJoint_id_note_thematique', 'FichierJoint', ['id_note_thematique'], unique=False)

    # region espace personnel
    op.create_table(
        'RechercheEnregistree',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=False),
        sa.Column('nom', sa.String(length=200), nullable=False),
        sa.Column('parametres', sa.JSON(), nullable=False),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )
    op.create_index('ix_RechercheEnregistree_id_user', 'RechercheEnregistree', ['id_user'], unique=False)
    op.create_table(
        'Favori',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=False),
        sa.Column('id_enregistrement', sa.Integer(), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('date_ajout', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_enregistrement'], ['Enregistrement2023.id'], ),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id_user', 'id_enregistrement', name='uq_Favori_user_enregistrement'),
        sqlite_autoincrement=True
    )
    op.create_index('ix_Favori_id_user', 'Favori', ['id_user'], unique=False)
    op.create_table(
        'ListeFavoris',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('id_user', sa.Integer(), nullable=False),
        sa.Column('nom', sa.String(length=200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False, server_default=''),
        sa.Column('date_creation', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['id_user'], ['User.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sqlite_autoincrement=True
    )
    op.create_index('ix_ListeFavoris_id_user', 'ListeFavoris', ['id_user'], unique=False)
    op.create_table(
        'FavoriDansListe',
        sa.Column('id_liste', sa.Integer(), nullable=False),
        sa.Column('id_favori', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['id_favori'], ['Favori.id'], ),
        sa.ForeignKeyConstraint(['id_liste'], ['ListeFavoris.id'], ),
        sa.PrimaryKeyConstraint('id_liste', 'id_favori')
    )
    # endregion


def downgrade():
    op.drop_table('FavoriDansListe')
    op.drop_index('ix_ListeFavoris_id_user', table_name='ListeFavoris')
    op.drop_table('ListeFavoris')
    op.drop_index('ix_Favori_id_user', table_name='Favori')
    op.drop_table('Favori')
    op.drop_index('ix_RechercheEnregistree_id_user', table_name='RechercheEnregistree')
    op.drop_table('RechercheEnregistree')
    op.drop_index('ix_FichierJoint_id_note_thematique', table_name='FichierJoint')
    op.drop_index('ix_FichierJoint_id_demande', table_name='FichierJoint')
    op.drop_table('FichierJoint')
    op.drop_index('ix_DemandeThematique_id_thematique', table_name='DemandeThematique')
    op.drop_table('DemandeThematique')
    op.drop_index('ix_EnregistrementDemande_id_enregistrement', table_name='EnregistrementDemande')
    op.drop_table('EnregistrementDemande')
    op.drop_table('DemandeBibliographique')
    op.drop_index('ix_NoteThematique_id_thematique', table_name='NoteThematique')
    op.drop_table('NoteThematique')
    op.drop_index('ix_EnregistrementThematique_id_enregistrement', table_name='EnregistrementThematique')
    op.drop_table('EnregistrementThematique')
    op.drop_table('BenevoleThematique')
    op.drop_table('Thematique')
