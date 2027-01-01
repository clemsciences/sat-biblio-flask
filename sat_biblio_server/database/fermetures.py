"""
Fermetures exceptionnelles de la bibliothèque, affichées sur la page d'accueil.

Les horaires habituels sont dans l'interface (services/horaires.js).
"""
from sat_biblio_server.database.db_manager import db


class FermetureDB(db.Model):
    """La bibliothèque est fermée de `date_debut` à `date_fin`, jours compris. Le motif est public."""
    __tablename__ = "Fermeture"
    __table_args__ = {'sqlite_autoincrement': True}
    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    date_debut = db.Column(db.Date, nullable=False)
    date_fin = db.Column(db.Date, nullable=False)
    motif = db.Column(db.String(200), nullable=False, default="")
