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


class ReglagesLettreDB(db.Model):
    """Une seule ligne, d'identifiant 1. Sans elle, l'envoi de la lettre est désactivé."""
    __tablename__ = "ReglagesLettre"
    id = db.Column(db.Integer, primary_key=True)
    active = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())


def lettre_active() -> bool:
    reglages = db.session.get(ReglagesLettreDB, 1)
    return reglages is not None and reglages.active


def activer_lettre(active: bool):
    db.session.merge(ReglagesLettreDB(id=1, active=active))
    db.session.commit()
