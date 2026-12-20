"""
Utilitaires communs aux thématiques, demandes bibliographiques, favoris et
recherches enregistrées.
"""
import datetime

from flask import request, session
from flask_jwt_extended import verify_jwt_in_request, get_jwt

from sat_biblio_server.routes.utils import get_current_user_id

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]


def id_utilisateur():
    """Identifiant de l'utilisateur courant, ou None."""
    id_user = get_current_user_id()
    return id_user if id_user != -1 else None


def droit_courant():
    """Droit de l'utilisateur courant (entier), lu comme le fait validation_droit_et_retour_defaut."""
    try:
        verify_jwt_in_request()
        droit = (get_jwt() or {}).get("right")
    except Exception:
        droit = session.get("right")
    return droit if isinstance(droit, int) else 0


def nom_utilisateur(user):
    if user is None:
        return "Utilisateur supprimé"
    return f"{user.first_name or ''} {user.family_name or ''}".strip() or "Utilisateur"


def benevole_json(user):
    return {"id": user.id, "nom": nom_utilisateur(user)} if user is not None else None


def date_iso(valeur):
    return valeur.isoformat() if valeur else None


def enregistrement_resume(enregistrement):
    """Ce qu'il faut pour afficher un enregistrement dans une liste et y renvoyer."""
    if enregistrement is None:
        return None
    reference = enregistrement.reference
    auteurs = ""
    if reference is not None:
        auteurs = reference.authors_form or ", ".join(
            f"{a.first_name or ''} {a.family_name or ''}".strip() for a in reference.authors)
    return {
        "id": enregistrement.id,
        "cote": enregistrement.cote or "",
        "titre": reference.titre if reference is not None else "",
        "auteurs": auteurs,
        "annee": reference.annee if reference is not None else "",
    }


def donnees_json():
    donnees = request.get_json(silent=True)
    return donnees if isinstance(donnees, dict) else {}


def lire_texte(donnees, champ, longueur_max=None, obligatoire=False):
    """
    Lit un champ texte. Renvoie (valeur, erreur) ; valeur None si le champ est absent
    et facultatif.
    """
    if champ not in donnees:
        if obligatoire:
            return None, f"Le champ « {champ} » est obligatoire."
        return None, None
    valeur = donnees[champ]
    if valeur is None:
        valeur = ""
    if not isinstance(valeur, str):
        return None, f"Le champ « {champ} » doit être un texte."
    valeur = valeur.strip()
    if obligatoire and not valeur:
        return None, f"Le champ « {champ} » est obligatoire."
    if longueur_max is not None and len(valeur) > longueur_max:
        return None, f"Le champ « {champ} » dépasse {longueur_max} caractères."
    return valeur, None


def lire_date(donnees, champ):
    """Lit une date AAAA-MM-JJ. Renvoie (date ou None, présent, erreur)."""
    if champ not in donnees:
        return None, False, None
    valeur = donnees[champ]
    if valeur in (None, ""):
        return None, True, None
    try:
        return datetime.date.fromisoformat(str(valeur)[:10]), True, None
    except ValueError:
        return None, True, f"Le champ « {champ} » doit être une date (AAAA-MM-JJ)."


def lire_id(donnees, champ):
    valeur = donnees.get(champ)
    if isinstance(valeur, bool):
        return None
    try:
        return int(valeur)
    except (TypeError, ValueError):
        return None
