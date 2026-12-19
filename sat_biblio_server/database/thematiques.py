"""
Thématiques et demandes bibliographiques (réservées aux contributeurs et au-delà).

Une thématique regroupe des enregistrements (exemplaires) selon la vision d'un ou
de plusieurs bénévoles. On y associe des notes ; chaque note peut porter des
fichiers joints (images, PDF, documents bureautiques).

Une demande bibliographique garde la trace d'une demande d'informations reçue et
de la réponse faite. On y associe les enregistrements utilisés pour répondre, des
fichiers joints, et les thématiques qu'elle concerne (avec la date du lien), pour
montrer qu'elles intéressent. On n'y garde pas l'identité du demandeur.

Les bénévoles sont des utilisateurs (table User).

Voir doc/thematiques/.
"""
import datetime

from sat_biblio_server.database.db_manager import db

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]


def _maintenant():
    return datetime.datetime.utcnow()


# Bénévoles qui proposent une thématique.
BenevoleThematique = db.Table(
    "BenevoleThematique",
    db.Column("id_thematique", db.Integer, db.ForeignKey("Thematique.id"), primary_key=True),
    db.Column("id_user", db.Integer, db.ForeignKey("User.id"), primary_key=True),
)


class ThematiqueDB(db.Model):
    __tablename__ = "Thematique"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    titre = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="", nullable=False)
    date_creation = db.Column(db.DateTime, default=_maintenant, nullable=False)
    date_derniere_modification = db.Column(db.DateTime, nullable=True)
    id_createur = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)

    benevoles = db.relationship("UserDB", secondary=BenevoleThematique, order_by="UserDB.family_name")
    enregistrements = db.relationship("EnregistrementThematiqueDB", back_populates="thematique",
                                      cascade="all, delete-orphan",
                                      order_by="EnregistrementThematiqueDB.date_ajout")
    notes = db.relationship("NoteThematiqueDB", back_populates="thematique", cascade="all, delete-orphan",
                            order_by="NoteThematiqueDB.date_creation")
    demandes = db.relationship("DemandeThematiqueDB", back_populates="thematique", cascade="all, delete-orphan")

    def __str__(self):
        return self.titre


class EnregistrementThematiqueDB(db.Model):
    """Un enregistrement rangé dans une thématique, avec la date et l'auteur de l'ajout."""
    __tablename__ = "EnregistrementThematique"
    id_thematique = db.Column(db.Integer, db.ForeignKey("Thematique.id"), primary_key=True)
    id_enregistrement = db.Column(db.Integer, db.ForeignKey("Enregistrement2023.id"), primary_key=True,
                                  index=True)
    date_ajout = db.Column(db.DateTime, default=_maintenant, nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)

    thematique = db.relationship(ThematiqueDB, back_populates="enregistrements")
    enregistrement = db.relationship("Enregistrement2023DB")


class NoteThematiqueDB(db.Model):
    """Une note d'un bénévole sur une thématique. Les fichiers passent toujours par une note."""
    __tablename__ = "NoteThematique"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_thematique = db.Column(db.Integer, db.ForeignKey("Thematique.id"), nullable=False, index=True)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)
    texte = db.Column(db.Text, nullable=False)
    date_creation = db.Column(db.DateTime, default=_maintenant, nullable=False)
    date_derniere_modification = db.Column(db.DateTime, nullable=True)

    thematique = db.relationship(ThematiqueDB, back_populates="notes")
    user = db.relationship("UserDB")
    fichiers = db.relationship("FichierJointDB", back_populates="note", cascade="all, delete-orphan",
                               order_by="FichierJointDB.date_ajout")


class DemandeBibliographiqueDB(db.Model):
    """
    Une demande d'informations reçue et la réponse faite.

    `id_benevole` : le bénévole qui a répondu ; `id_createur` : celui qui a saisi
    la demande. Le statut est facultatif (vide = non suivi).
    """
    __tablename__ = "DemandeBibliographique"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    objet = db.Column(db.String(300), nullable=False)
    texte_demande = db.Column(db.Text, default="", nullable=False)
    texte_reponse = db.Column(db.Text, default="", nullable=False)
    canal = db.Column(db.String(20), default="", nullable=False)
    statut = db.Column(db.String(20), default="", nullable=False)
    date_reception = db.Column(db.Date, nullable=True)
    date_reponse = db.Column(db.Date, nullable=True)
    id_benevole = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)
    id_createur = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)
    date_creation = db.Column(db.DateTime, default=_maintenant, nullable=False)
    date_derniere_modification = db.Column(db.DateTime, nullable=True)

    benevole = db.relationship("UserDB", foreign_keys=[id_benevole])
    createur = db.relationship("UserDB", foreign_keys=[id_createur])
    enregistrements = db.relationship("EnregistrementDemandeDB", back_populates="demande",
                                      cascade="all, delete-orphan",
                                      order_by="EnregistrementDemandeDB.date_ajout")
    thematiques = db.relationship("DemandeThematiqueDB", back_populates="demande", cascade="all, delete-orphan",
                                  order_by="DemandeThematiqueDB.date_association")
    fichiers = db.relationship("FichierJointDB", back_populates="demande", cascade="all, delete-orphan",
                               order_by="FichierJointDB.date_ajout")


class EnregistrementDemandeDB(db.Model):
    """Un enregistrement utilisé pour répondre à une demande."""
    __tablename__ = "EnregistrementDemande"
    id_demande = db.Column(db.Integer, db.ForeignKey("DemandeBibliographique.id"), primary_key=True)
    id_enregistrement = db.Column(db.Integer, db.ForeignKey("Enregistrement2023.id"), primary_key=True,
                                  index=True)
    date_ajout = db.Column(db.DateTime, default=_maintenant, nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)

    demande = db.relationship(DemandeBibliographiqueDB, back_populates="enregistrements")
    enregistrement = db.relationship("Enregistrement2023DB")


class DemandeThematiqueDB(db.Model):
    """Lien entre une demande et une thématique qu'elle concerne, avec sa date et son auteur."""
    __tablename__ = "DemandeThematique"
    id_demande = db.Column(db.Integer, db.ForeignKey("DemandeBibliographique.id"), primary_key=True)
    id_thematique = db.Column(db.Integer, db.ForeignKey("Thematique.id"), primary_key=True, index=True)
    date_association = db.Column(db.DateTime, default=_maintenant, nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)

    demande = db.relationship(DemandeBibliographiqueDB, back_populates="thematiques")
    thematique = db.relationship(ThematiqueDB, back_populates="demandes")
    user = db.relationship("UserDB")


class FichierJointDB(db.Model):
    """
    Un fichier joint à une note de thématique ou à une demande (exactement l'un des deux).

    Le contenu n'est pas en base : il est rangé dans le dossier FICHIERS_JOINTS_DIR
    sous le nom `nom_stockage` (aléatoire). `nom_original` sert au téléchargement.
    """
    __tablename__ = "FichierJoint"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_note_thematique = db.Column(db.Integer, db.ForeignKey("NoteThematique.id"), nullable=True, index=True)
    id_demande = db.Column(db.Integer, db.ForeignKey("DemandeBibliographique.id"), nullable=True, index=True)
    nom_original = db.Column(db.String(255), nullable=False)
    nom_stockage = db.Column(db.String(100), nullable=False, unique=True)
    type_mime = db.Column(db.String(100), nullable=False)
    taille = db.Column(db.Integer, nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)
    date_ajout = db.Column(db.DateTime, default=_maintenant, nullable=False)

    note = db.relationship(NoteThematiqueDB, back_populates="fichiers")
    demande = db.relationship(DemandeBibliographiqueDB, back_populates="fichiers")
    user = db.relationship("UserDB")
