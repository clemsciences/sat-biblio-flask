"""
Envois de la lettre d'information mensuelle.

Les destinataires sont choisis par l'administrateur (UserDB.lettre_information).
"""
import datetime

from sat_biblio_server.database.db_manager import db


class EnvoiLettreDB(db.Model):
    """La lettre du mois `mois` (« 2026-12 ») a été envoyée à un utilisateur : elle ne l'est qu'une fois."""
    __tablename__ = "EnvoiLettre"
    mois = db.Column(db.String(7), primary_key=True)
    id_user = db.Column(db.Integer, db.ForeignKey("User.id"), primary_key=True)
    date_envoi = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=False)
