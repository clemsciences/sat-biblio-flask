"""
Espace personnel d'un utilisateur connecté : recherches enregistrées et favoris.

Tout ici est personnel : seul son propriétaire voit et modifie une recherche, un
favori ou une liste de favoris.

Voir doc/recherches-enregistrees/ et doc/favoris/.
"""
import datetime

from sat_biblio_server.database.db_manager import db

__author__ = ["Clément Besnier <clem@clementbesnier.fr>"]


def _maintenant():
    return datetime.datetime.utcnow()


class RechercheEnregistreeDB(db.Model):
    """
    Une recherche du catalogue : les paramètres de l'URL de /catalogue
    (critères, page et tri), tels quels.
    """
    __tablename__ = "RechercheEnregistree"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=False, index=True)
    nom = db.Column(db.String(200), default="", nullable=False)
    parametres = db.Column(db.JSON, nullable=False)
    date_creation = db.Column(db.DateTime, default=_maintenant, nullable=False)


# Une liste de favoris contient des favoris ; un favori peut être dans plusieurs listes.
FavoriDansListe = db.Table(
    "FavoriDansListe",
    db.Column("id_liste", db.Integer, db.ForeignKey("ListeFavoris.id"), primary_key=True),
    db.Column("id_favori", db.Integer, db.ForeignKey("Favori.id"), primary_key=True),
)


class FavoriDB(db.Model):
    """Un enregistrement mis en favori par un utilisateur, avec une note facultative."""
    __tablename__ = "Favori"
    __table_args__ = (db.UniqueConstraint("id_user", "id_enregistrement", name="uq_Favori_user_enregistrement"),
                      {'sqlite_autoincrement': True})
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=False, index=True)
    id_enregistrement = db.Column(db.Integer, db.ForeignKey("Enregistrement2023.id"), nullable=False)
    note = db.Column(db.Text, default="", nullable=False)
    date_ajout = db.Column(db.DateTime, default=_maintenant, nullable=False)

    enregistrement = db.relationship("Enregistrement2023DB")
    listes = db.relationship("ListeFavorisDB", secondary=FavoriDansListe, back_populates="favoris",
                             order_by="ListeFavorisDB.nom")


class ListeFavorisDB(db.Model):
    """Une liste nommée de favoris (par exemple pour un projet en préparation)."""
    __tablename__ = "ListeFavoris"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), nullable=False, index=True)
    nom = db.Column(db.String(200), nullable=False)
    # À quoi sert la liste (exposition, article en préparation…), reprise dans l'export PDF.
    description = db.Column(db.Text, nullable=False, default="")
    date_creation = db.Column(db.DateTime, default=_maintenant, nullable=False)

    favoris = db.relationship(FavoriDB, secondary=FavoriDansListe, back_populates="listes")
