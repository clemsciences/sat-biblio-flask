"""
Contenu et envoi de la lettre d'information mensuelle.

Les nouveaux ouvrages viennent du journal (LogEvent) : les fiches n'ont pas de date de création. Les
imports en masse n'y sont pas inscrits et n'apparaissent donc pas dans la lettre.

Les thématiques et les demandes bibliographiques ne sont accessibles qu'aux contributeurs : les autres
destinataires reçoivent la lettre sans elles.
"""
import datetime
import logging
import re

from flask import current_app, render_template, url_for
from itsdangerous import BadSignature, URLSafeSerializer
from markupsafe import Markup, escape
from sqlalchemy.exc import IntegrityError

from sat_biblio_server.database import (db, DemandeBibliographiqueDB, EnvoiLettreDB, Enregistrement2023DB, EventEnum,
                                        LogEventDB, ThematiqueDB, UserDB)
from sat_biblio_server.database.books_2023 import aujourd_hui
from sat_biblio_server.managers.mail_manager import envoyer_lettre
from sat_biblio_server.utils import UserRight

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
# Au-delà, la lettre donne seulement le nombre d'ouvrages restants.
MAX_OUVRAGES = 50


def bornes_du_mois(mois):
    """(premier jour, premier jour du mois suivant), ou None si `mois` n'est pas un mois déjà terminé."""
    if not isinstance(mois, str) or not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", mois):
        return None
    debut = datetime.date(int(mois[:4]), int(mois[5:]), 1)
    fin = (debut + datetime.timedelta(days=32)).replace(day=1)
    return (debut, fin) if fin <= aujourd_hui() else None


def texte_en_html(texte: str) -> Markup:
    """Le texte saisi, échappé, avec ses retours à la ligne, ses retraits et ses liens."""
    lignes = []
    for ligne in (texte or "").strip().splitlines():
        retrait = len(ligne) - len(ligne.lstrip())
        contenu = re.sub(r"(https?://[^\s<>&]+(?:&amp;[^\s<>&]+)*[^\s<>&.,;:!?)])", r'<a href="\1">\1</a>',
                         str(escape(ligne.strip())))
        lignes.append("&nbsp;" * retrait + contenu)
    return Markup("<br>\n".join(lignes))


class Lettre:
    def __init__(self, mois: str, introduction: str = "", versions: str = ""):
        debut, fin = bornes_du_mois(mois)
        self.mois = mois
        self.introduction = (introduction or "").strip()
        self.versions = (versions or "").strip()
        nom = MOIS[debut.month - 1]
        self.titre = f"SAT-Biblio : les nouveautés {'d’' if nom[0] in 'ao' else 'de '}{nom} {debut.year}"

        def du_mois(colonne):
            return colonne >= datetime.datetime.combine(debut, datetime.time()), \
                colonne < datetime.datetime.combine(fin, datetime.time())

        crees = db.session.query(LogEventDB.object_id).filter(
            LogEventDB.event_type == EventEnum.create,
            LogEventDB.table_name == Enregistrement2023DB.__tablename__,
            *du_mois(LogEventDB.event_datetime))
        enregistrements = (Enregistrement2023DB.query
                           .filter(Enregistrement2023DB.id.in_(crees), Enregistrement2023DB.reference.has())
                           .order_by(Enregistrement2023DB.id))
        self.nombre_ouvrages = enregistrements.count()
        self.ouvrages = enregistrements.limit(MAX_OUVRAGES).all()
        self.thematiques = ThematiqueDB.query.filter(*du_mois(ThematiqueDB.date_creation)).order_by(
            ThematiqueDB.date_creation).all()
        self.demandes = DemandeBibliographiqueDB.query.filter(*du_mois(DemandeBibliographiqueDB.date_creation)).order_by(
            DemandeBibliographiqueDB.date_creation).all()

    def est_vide(self, contributeur: bool) -> bool:
        return not (self.introduction or self.versions or self.ouvrages
                    or (contributeur and (self.thematiques or self.demandes)))

    def html(self, contributeur: bool, lien_desinscription: str) -> str:
        return render_template("mails/lettre_information.html", lettre=self, contributeur=contributeur,
                               introduction=texte_en_html(self.introduction), versions=texte_en_html(self.versions),
                               site=f"https://{current_app.config.get('VUE_SERVER_NAME') or 'bht.societearcheotouraine.fr'}",
                               lien_desinscription=lien_desinscription)


# region désinscription
def _signature():
    return URLSafeSerializer(current_app.config["SECRET_KEY"], salt="desinscription-lettre-information")


def lien_de_desinscription(user: UserDB) -> str:
    return url_for("sat_biblio.desinscription_lettre", jeton=_signature().dumps(user.id), _external=True)


def utilisateur_du_jeton(jeton: str):
    try:
        return db.session.get(UserDB, _signature().loads(jeton))
    except BadSignature:
        return None
# endregion


def est_contributeur(user: UserDB) -> bool:
    return user.right is not None and user.right >= UserRight.contributeur


def destinataires_restants(mois: str):
    """Destinataires à l'adresse confirmée qui n'ont pas encore reçu la lettre de ce mois."""
    deja = db.session.query(EnvoiLettreDB.id_user).filter_by(mois=mois)
    return UserDB.query.filter(UserDB.lettre_information.is_(True), UserDB.confirmed.is_(True),
                               UserDB.id.notin_(deja)).order_by(UserDB.id).all()


def destinataires_de(lettre: Lettre):
    """Ceux à qui il reste à envoyer cette lettre, et pour qui elle n'est pas vide."""
    return [user for user in destinataires_restants(lettre.mois) if not lettre.est_vide(est_contributeur(user))]


def envoyer(lettre: Lettre):
    """Renvoie (nombre d'envois, nombre d'échecs). Un nouvel appel ne reprend que ce qui n'est pas parti."""
    envoyes = echecs = 0
    for id_user in [user.id for user in destinataires_restants(lettre.mois)]:
        user = db.session.get(UserDB, id_user)
        if user is None or lettre.est_vide(est_contributeur(user)):
            continue
        # Inscrit avant l'envoi : un double clic ou une coupure ne fait pas partir la lettre deux fois.
        db.session.add(EnvoiLettreDB(mois=lettre.mois, id_user=id_user))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            continue
        try:
            lien = lien_de_desinscription(user)
            reussi = envoyer_lettre(user, lettre.titre, lettre.html(est_contributeur(user), lien), lien)
        except Exception:  # un envoi qui échoue ne doit pas empêcher les suivants
            logging.exception("Lettre %s non envoyée à l'utilisateur %s", lettre.mois, id_user)
            reussi = False
        if not reussi:
            EnvoiLettreDB.query.filter_by(mois=lettre.mois, id_user=id_user).delete()
            db.session.commit()
        envoyes += reussi
        echecs += not reussi
    return envoyes, echecs
