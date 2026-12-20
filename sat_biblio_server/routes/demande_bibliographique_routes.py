"""
Demandes bibliographiques : trace des demandes d'informations reçues et des
réponses faites. Réservées aux contributeurs et au-delà, lecture comprise.

On n'y garde pas l'identité du demandeur : le but est de savoir qu'une aide a
été apportée, pas à qui.

- GET    /demandes-bibliographiques/?q=&statut=&id_thematique=
- POST   /demandes-bibliographiques/
- GET    /demandes-bibliographiques/<id>/
- PUT    /demandes-bibliographiques/<id>/                    tout contributeur
- DELETE /demandes-bibliographiques/<id>/                    son créateur ou un gestionnaire
- POST   /demandes-bibliographiques/<id>/enregistrements/    {id_enregistrement}
- DELETE /demandes-bibliographiques/<id>/enregistrements/<id_enr>/
- POST   /demandes-bibliographiques/<id>/thematiques/        {id_thematique} ; date d'association gardée
- DELETE /demandes-bibliographiques/<id>/thematiques/<id_t>/
"""
import datetime

from flask import request
from sqlalchemy import or_

from sat_biblio_server import sat_biblio
from sat_biblio_server.database import db, UserDB, Enregistrement2023DB, ThematiqueDB, DemandeBibliographiqueDB, \
    EnregistrementDemandeDB, DemandeThematiqueDB
from sat_biblio_server.routes import validation_connexion_et_retour_defaut, validation_droit_et_retour_defaut
from sat_biblio_server.routes.espace_utils import id_utilisateur, droit_courant, nom_utilisateur, benevole_json, \
    date_iso, enregistrement_resume, donnees_json, lire_texte, lire_date, lire_id
from sat_biblio_server.routes.thematique_routes import est_gestionnaire, fichier_json, supprimer_fichiers_sur_disque
from sat_biblio_server.utils import json_result, UserRight

__author__ = ["Clément Besnier <clem@clementbesnier.fr>", ]

TOUTES = ["GET", "POST", "PUT", "DELETE"]

CANAUX = {"courriel": "Courriel", "telephone": "Téléphone", "sur_place": "Sur place", "courrier": "Courrier",
          "autre": "Autre"}
# Statut facultatif : "" = non suivi.
STATUTS = {"recue": "Reçue", "en_cours": "En cours", "repondue": "Répondue"}


# region utilitaires
def peut_supprimer_demande(demande, id_user, droit):
    return (id_user is not None and demande.id_createur == id_user) or est_gestionnaire(droit)


def demande_resume(demande):
    return {
        "id": demande.id,
        "objet": demande.objet,
        "canal": demande.canal,
        "statut": demande.statut,
        "date_reception": date_iso(demande.date_reception),
        "date_reponse": date_iso(demande.date_reponse),
        "benevole": benevole_json(demande.benevole),
        "thematiques": [{"id": l.thematique.id, "titre": l.thematique.titre} for l in demande.thematiques],
        "n_enregistrements": len(demande.enregistrements),
        "n_fichiers": len(demande.fichiers),
    }


def demande_complete(demande, id_user, droit):
    resultat = demande_resume(demande)
    resultat.update({
        "texte_demande": demande.texte_demande,
        "texte_reponse": demande.texte_reponse,
        "createur": nom_utilisateur(demande.createur) if demande.id_createur else "",
        "date_creation": date_iso(demande.date_creation),
        "date_derniere_modification": date_iso(demande.date_derniere_modification),
        "thematiques": [{"id": l.thematique.id, "titre": l.thematique.titre,
                         "date_association": date_iso(l.date_association),
                         "associee_par": nom_utilisateur(l.user) if l.id_user else ""}
                        for l in demande.thematiques],
        "enregistrements": [dict(enregistrement_resume(l.enregistrement), date_ajout=date_iso(l.date_ajout))
                            for l in demande.enregistrements if l.enregistrement is not None],
        "fichiers": [fichier_json(f, id_user, droit) for f in demande.fichiers],
        "peut_modifier": True,
        "peut_supprimer": peut_supprimer_demande(demande, id_user, droit),
    })
    return resultat


def appliquer_champs(demande, donnees, creation):
    """Applique les champs reçus à `demande`. Renvoie (modifié, erreur)."""
    valeurs = {}
    for champ, longueur, obligatoire in [("objet", 300, creation), ("texte_demande", None, False),
                                         ("texte_reponse", None, False)]:
        valeur, erreur = lire_texte(donnees, champ, longueur, obligatoire)
        if erreur:
            return False, erreur
        if valeur is not None:
            if champ == "objet" and not valeur:
                return False, "L'objet est obligatoire."
            valeurs[champ] = valeur
    for champ, autorises in [("canal", CANAUX), ("statut", STATUTS)]:
        valeur, erreur = lire_texte(donnees, champ, 20)
        if erreur:
            return False, erreur
        if valeur is not None:
            if valeur and valeur not in autorises:
                return False, f"Valeur inconnue pour « {champ} »."
            valeurs[champ] = valeur
    for champ in ("date_reception", "date_reponse"):
        valeur, present, erreur = lire_date(donnees, champ)
        if erreur:
            return False, erreur
        if present:
            valeurs[champ] = valeur
    if "id_benevole" in donnees:
        if donnees["id_benevole"] in (None, ""):
            valeurs["id_benevole"] = None
        else:
            id_benevole = lire_id(donnees, "id_benevole")
            user = db.session.get(UserDB, id_benevole) if id_benevole is not None else None
            if user is None or user.right is None or user.right.value < UserRight.contributeur.value:
                return False, "Bénévole inconnu."
            valeurs["id_benevole"] = user.id
    debut = valeurs.get("date_reception", demande.date_reception)
    fin = valeurs.get("date_reponse", demande.date_reponse)
    if debut and fin and fin < debut:
        return False, "La date de réponse précède la date de réception."
    modifie = False
    for champ, valeur in valeurs.items():
        if getattr(demande, champ) != valeur:
            setattr(demande, champ, valeur)
            modifie = True
    return modifie, None


def charger(id_):
    return db.session.get(DemandeBibliographiqueDB, id_)
# endregion


@sat_biblio.route("/demandes-bibliographiques/", methods=["GET", "POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def demandes_bibliographiques():
    id_user, droit = id_utilisateur(), droit_courant()
    if request.method == "POST":
        demande = DemandeBibliographiqueDB(id_createur=id_user, id_benevole=id_user, texte_demande="",
                                           texte_reponse="", canal="", statut="",
                                           date_creation=datetime.datetime.utcnow())
        _, erreur = appliquer_champs(demande, donnees_json(), creation=True)
        if erreur:
            return json_result(False, message=erreur), 400
        db.session.add(demande)
        db.session.commit()
        return json_result(True, demande=demande_complete(demande, id_user, droit)), 201

    requete = DemandeBibliographiqueDB.query
    q = request.args.get("q", "").strip()
    if q:
        motif = f"%{q}%"
        requete = requete.filter(or_(DemandeBibliographiqueDB.objet.ilike(motif),
                                     DemandeBibliographiqueDB.texte_demande.ilike(motif),
                                     DemandeBibliographiqueDB.texte_reponse.ilike(motif)))
    statut = request.args.get("statut", "").strip()
    if statut:
        requete = requete.filter(DemandeBibliographiqueDB.statut == ("" if statut == "aucun" else statut))
    id_thematique = request.args.get("id_thematique", type=int)
    if id_thematique:
        requete = requete.join(DemandeThematiqueDB).filter(DemandeThematiqueDB.id_thematique == id_thematique)
    resultats = requete.order_by(DemandeBibliographiqueDB.date_reception.desc().nulls_last(),
                                 DemandeBibliographiqueDB.id.desc()).all()
    return json_result(True, demandes=[demande_resume(d) for d in resultats],
                       canaux=CANAUX, statuts=STATUTS), 200


@sat_biblio.route("/demandes-bibliographiques/<int:id_>/", methods=["GET", "PUT", "DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def demande_bibliographique(id_):
    demande = charger(id_)
    if not demande:
        return json_result(False, message="Demande introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    if request.method == "DELETE":
        if not peut_supprimer_demande(demande, id_user, droit):
            return json_result(False, message="Seuls la personne qui a saisi la demande et les gestionnaires "
                                              "peuvent la supprimer."), 403
        fichiers = list(demande.fichiers)
        db.session.delete(demande)
        db.session.commit()
        supprimer_fichiers_sur_disque(fichiers)
        return json_result(True), 200
    if request.method == "PUT":
        modifie, erreur = appliquer_champs(demande, donnees_json(), creation=False)
        if erreur:
            db.session.rollback()
            return json_result(False, message=erreur), 400
        if modifie:
            demande.date_derniere_modification = datetime.datetime.utcnow()
            db.session.commit()
    return json_result(True, demande=demande_complete(demande, id_user, droit), canaux=CANAUX,
                       statuts=STATUTS), 200


@sat_biblio.route("/demandes-bibliographiques/<int:id_>/enregistrements/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def ajouter_enregistrement_demande(id_):
    demande = charger(id_)
    if not demande:
        return json_result(False, message="Demande introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    id_enregistrement = lire_id(donnees_json(), "id_enregistrement")
    if id_enregistrement is None or not db.session.get(Enregistrement2023DB, id_enregistrement):
        return json_result(False, message="Enregistrement introuvable."), 404
    if not db.session.get(EnregistrementDemandeDB, (id_, id_enregistrement)):
        db.session.add(EnregistrementDemandeDB(id_demande=id_, id_enregistrement=id_enregistrement, id_user=id_user,
                                               date_ajout=datetime.datetime.utcnow()))
        db.session.commit()
    return json_result(True, demande=demande_complete(demande, id_user, droit)), 200


@sat_biblio.route("/demandes-bibliographiques/<int:id_>/enregistrements/<int:id_enregistrement>/",
                  methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def retirer_enregistrement_demande(id_, id_enregistrement):
    demande = charger(id_)
    if not demande:
        return json_result(False, message="Demande introuvable."), 404
    lien = db.session.get(EnregistrementDemandeDB, (id_, id_enregistrement))
    if lien:
        db.session.delete(lien)
        db.session.commit()
    return json_result(True, demande=demande_complete(demande, id_utilisateur(), droit_courant())), 200


@sat_biblio.route("/demandes-bibliographiques/<int:id_>/thematiques/", methods=["POST"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def associer_thematique_demande(id_):
    demande = charger(id_)
    if not demande:
        return json_result(False, message="Demande introuvable."), 404
    id_user, droit = id_utilisateur(), droit_courant()
    id_thematique = lire_id(donnees_json(), "id_thematique")
    if id_thematique is None or not db.session.get(ThematiqueDB, id_thematique):
        return json_result(False, message="Thématique introuvable."), 404
    if not db.session.get(DemandeThematiqueDB, (id_, id_thematique)):
        db.session.add(DemandeThematiqueDB(id_demande=id_, id_thematique=id_thematique, id_user=id_user,
                                           date_association=datetime.datetime.utcnow()))
        db.session.commit()
    return json_result(True, demande=demande_complete(demande, id_user, droit)), 200


@sat_biblio.route("/demandes-bibliographiques/<int:id_>/thematiques/<int:id_thematique>/", methods=["DELETE"])
@validation_connexion_et_retour_defaut("email", TOUTES)
@validation_droit_et_retour_defaut(UserRight.contributeur, TOUTES)
def dissocier_thematique_demande(id_, id_thematique):
    demande = charger(id_)
    if not demande:
        return json_result(False, message="Demande introuvable."), 404
    lien = db.session.get(DemandeThematiqueDB, (id_, id_thematique))
    if lien:
        db.session.delete(lien)
        db.session.commit()
    return json_result(True, demande=demande_complete(demande, id_utilisateur(), droit_courant())), 200
