"""
Fonds privés : archives données à la SAT par des chercheurs.

Un fonds (« FP 013 ») regroupe tout ce qu'a donné un même chercheur. Il se
décompose en éléments de fonds privé organisés en arbre :

    fonds  >  sous-fonds  >  dossier  >  pièce

Les trois niveaux sous le fonds sont stockés dans une seule table
(`ElementFondsPrive`) reliée à elle-même par `parent_id`. Un niveau peut manquer
(une pièce directement sous un sous-fonds, ou sous le fonds) : le parent est
alors le plus proche ancêtre présent.

La cote d'un élément n'est pas stockée : elle se déduit du chemin
(« FP 013 02 05 01 »).

Correspondance avec l'ancienne base Access (table T_FONDSPRIVES), utilisée
uniquement par le script d'import :

    numfond / libnumfond              -> FondsPriveDB.code / donateur + notice
    sousnumfond / libsousnumfond      -> élément de niveau « sous_fonds »
    soussousnumfond / Libsoussousnumfond -> élément de niveau « dossier »
    numdetfond / libdetfond           -> élément de niveau « piece »
"""
import datetime
import enum

from sat_biblio_server.database.db_manager import db

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]


class NiveauElementFondsPrive(enum.Enum):
    sous_fonds = "sous_fonds"
    dossier = "dossier"
    piece = "piece"


LIBELLES_NIVEAUX = {
    NiveauElementFondsPrive.sous_fonds: "Sous-fonds",
    NiveauElementFondsPrive.dossier: "Dossier",
    NiveauElementFondsPrive.piece: "Pièce",
}


class FondsPriveDB(db.Model):
    """Un fonds privé : l'ensemble des documents donnés par un chercheur."""
    __tablename__ = "FondsPrive"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    code = db.Column(db.String(20), nullable=False, unique=True, index=True)
    donateur = db.Column(db.String(300), default="", nullable=False)
    notice = db.Column(db.Text, default="", nullable=False)
    date_entree = db.Column(db.String(50), default="", nullable=False)
    # Restrictions posées par le donateur ; prévu pour une future ouverture au public.
    conditions_acces = db.Column(db.Text, default="", nullable=False)
    # Texte d'origine (avant découpage donateur / notice), pour pouvoir corriger un import.
    texte_source = db.Column(db.Text, default="", nullable=False)
    # region meta
    valide = db.Column(db.Boolean, default=False)
    origin = db.Column(db.String(50), default="")  # « manual » ou « import:<id> »
    date_creation = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    date_derniere_modification = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=True)
    ark_name = db.Column(db.String(128), default="")
    # endregion

    elements = db.relationship("ElementFondsPriveDB", back_populates="fonds", lazy="dynamic",
                               cascade="all, delete-orphan")

    def __str__(self):
        return f"{self.code} {self.donateur}"


# Champs modifiables depuis l'interface, avec leur longueur maximale (None : texte libre).
CHAMPS_MODIFIABLES_FONDS = {"donateur": 300, "notice": None, "date_entree": 50, "conditions_acces": None}
CHAMPS_MODIFIABLES_ELEMENT = {"intitule": 500, "description": None}


class ElementFondsPriveDB(db.Model):
    """Un sous-fonds, un dossier ou une pièce d'un fonds privé."""
    __tablename__ = "ElementFondsPrive"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_fonds = db.Column(db.Integer, db.ForeignKey("FondsPrive.id"), nullable=False, index=True)
    fonds = db.relationship(FondsPriveDB, back_populates="elements")
    parent_id = db.Column(db.Integer, db.ForeignKey("ElementFondsPrive.id"), nullable=True, index=True)
    parent = db.relationship("ElementFondsPriveDB", remote_side=[id], back_populates="enfants")
    enfants = db.relationship("ElementFondsPriveDB", back_populates="parent",
                              order_by="ElementFondsPriveDB.ordre", cascade="all, delete-orphan")

    niveau = db.Column(db.Enum(NiveauElementFondsPrive), nullable=False)
    code = db.Column(db.String(50), default="", nullable=False)
    intitule = db.Column(db.String(500), default="", nullable=False)
    description = db.Column(db.Text, default="", nullable=False)
    texte_source = db.Column(db.Text, default="", nullable=False)
    ordre = db.Column(db.Integer, default=0, nullable=False)
    # region meta
    valide = db.Column(db.Boolean, default=False)
    origin = db.Column(db.String(50), default="")
    date_creation = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    date_derniere_modification = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=True)
    ark_name = db.Column(db.String(128), default="")
    # endregion

    def chemin(self):
        """Ancêtres du plus haut au plus bas, élément compris."""
        noeuds = []
        noeud = self
        while noeud is not None:
            noeuds.append(noeud)
            noeud = noeud.parent
        return list(reversed(noeuds))

    @property
    def cote(self):
        return " ".join([self.fonds.code] + [n.code for n in self.chemin() if n.code])

    def __str__(self):
        return f"{self.cote} {self.intitule}"


class RevisionDB(db.Model):
    """
    Une version d'un objet (fonds ou élément de fonds privé).

    `donnees` contient l'état complet après la modification, `diff` les champs
    modifiés sous la forme {champ: [avant, après]}. Alimentée automatiquement à
    l'étape « historique » ; seule la table existe pour l'instant.
    """
    __tablename__ = "Revision"
    __table_args__ = (db.Index("ix_Revision_objet", "table_name", "object_id"),
                      {'sqlite_autoincrement': True})
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    table_name = db.Column(db.String(50), nullable=False)
    object_id = db.Column(db.Integer, nullable=False)
    version = db.Column(db.Integer, nullable=False)
    # « create », « update » ou « delete » (texte simple : indépendant de EventEnum,
    # qui sert aussi à d'autres événements du journal).
    action = db.Column(db.String(10), nullable=False)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)
    date = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=False)
    donnees = db.Column(db.JSON, nullable=True)
    diff = db.Column(db.JSON, nullable=True)
    motif = db.Column(db.String(500), default="")

    def __repr__(self):
        return f"{self.table_name}({self.object_id}) v{self.version} {self.action}"


class NoteFondsPriveDB(db.Model):
    """
    Un commentaire d'un utilisateur connecté sur un fonds ou sur l'un de ses éléments.

    Pas de modération : une note est visible par tous les utilisateurs connectés.
    `id_element` vide = note sur le fonds lui-même. `id_fonds` est toujours rempli,
    pour retrouver (et supprimer) d'un coup toutes les notes d'un fonds.
    """
    __tablename__ = "NoteFondsPrive"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_fonds = db.Column(db.Integer, db.ForeignKey("FondsPrive.id"), nullable=False, index=True)
    id_element = db.Column(db.Integer, db.ForeignKey("ElementFondsPrive.id"), nullable=True, index=True)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=True)
    user = db.relationship("UserDB")
    texte = db.Column(db.Text, nullable=False)
    date_creation = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=False)
    date_derniere_modification = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f"Note({self.id}) sur {self.id_element or 'fonds ' + str(self.id_fonds)}"
