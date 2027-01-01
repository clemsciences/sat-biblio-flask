"""
Emprunts : création depuis le formulaire (le calendrier envoie une date et heure ISO),
retour d'un ouvrage et nouvel emprunt du même ouvrage.
"""
import datetime

import pytest

from sat_biblio_server import mail
from sat_biblio_server.commandes_emprunts import rappel_a_envoyer
from sat_biblio_server.database import books_2023, db, EmpruntLivre2023DB
from sat_biblio_server.database.books_2023 import aujourd_hui
from sat_biblio_server.routes.borrowing_routes import date_du_formulaire

# Relative à aujourd'hui : une date fixe finirait par tomber avant la date d'emprunt.
ECHEANCE = aujourd_hui() + datetime.timedelta(days=30)


def test_date_du_formulaire():
    assert date_du_formulaire("2027-01-15") == datetime.date(2027, 1, 15)
    # 23 h 30 à Tours le 15 janvier = 22 h 30 UTC ; 0 h 30 le 16 janvier = 23 h 30 UTC le 15.
    assert date_du_formulaire("2027-01-15T22:30:00.000Z") == datetime.date(2027, 1, 15)
    assert date_du_formulaire("2027-01-15T23:30:00.000Z") == datetime.date(2027, 1, 16)
    assert date_du_formulaire("2027-07-15T22:30:00.000Z") == datetime.date(2027, 7, 16)
    assert date_du_formulaire("") is None
    assert date_du_formulaire(None) is None


def test_aujourd_hui_est_le_jour_de_tours(monkeypatch):
    """0 h 30 à Tours le 1er janvier : un serveur à l'heure UTC est encore au 31 décembre."""
    class Horloge(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.datetime(2026, 12, 31, 23, 30, tzinfo=datetime.timezone.utc).astimezone(tz)

    monkeypatch.setattr(books_2023.datetime, "datetime", Horloge)
    assert aujourd_hui() == datetime.date(2027, 1, 1)


def emprunter(client, utilisateurs, id_enregistrement, date=f"{ECHEANCE}T12:00:00.000Z"):
    return client.post("/borrowings/", headers=utilisateurs["gestionnaire"],
                       json={"borrower": utilisateurs.ids["lecteur"], "record": id_enregistrement,
                             "comment": "", "dateComebackExpected": date})


def test_creer_un_emprunt_depuis_le_formulaire(app, client, utilisateurs, ouvrages):
    reponse = emprunter(client, utilisateurs, ouvrages[1])
    assert reponse.status_code == 201, reponse.get_json()
    with app.app_context():
        emprunt = db.session.get(EmpruntLivre2023DB, reponse.get_json()["id"])
        assert emprunt.date_retour_prevu == ECHEANCE
        assert emprunt.date_emprunt == aujourd_hui()
        assert emprunt.id_gestionnaire == utilisateurs.ids["gestionnaire"]
        assert emprunt.id_emprunteur == utilisateurs.ids["lecteur"]


def test_l_email_d_emprunt_annonce_les_rappels(app, client, utilisateurs, ouvrages):
    with app.app_context(), mail.record_messages() as messages:
        assert emprunter(client, utilisateurs, ouvrages[0]).status_code == 201
    assert len(messages) == 1
    assert "email de rappel" in messages[0].html


def test_date_de_retour_illisible(client, utilisateurs, ouvrages):
    reponse = emprunter(client, utilisateurs, ouvrages[0], date="bientôt")
    assert reponse.status_code == 400


def test_un_ouvrage_emprunte_puis_rendu_peut_etre_emprunte_a_nouveau(app, client, utilisateurs, ouvrages):
    id_emprunt = emprunter(client, utilisateurs, ouvrages[0]).get_json()["id"]
    deja = emprunter(client, utilisateurs, ouvrages[0]).get_json()
    assert not deja["success"]

    maintenant = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    reponse = client.put(f"/borrowings/{id_emprunt}/", headers=utilisateurs["gestionnaire"],
                         json={"borrowing": {"date_retour_prevu": str(ECHEANCE), "date_retour_reel": maintenant,
                                             "commentaire": ""}})
    assert reponse.status_code == 200, reponse.get_json()
    with app.app_context():
        emprunt = db.session.get(EmpruntLivre2023DB, id_emprunt)
        assert emprunt.rendu is True
        assert emprunt.date_retour_reel is not None

    assert emprunter(client, utilisateurs, ouvrages[0]).status_code == 201


def test_seul_un_gestionnaire_cree_un_emprunt(client, utilisateurs, ouvrages):
    donnees = {"borrower": utilisateurs.ids["lecteur"], "record": ouvrages[0], "comment": "",
               "dateComebackExpected": str(ECHEANCE)}
    assert client.post("/borrowings/", json=donnees).status_code == 401
    assert client.post("/borrowings/", json=donnees, headers=utilisateurs["editeur"]).status_code == 403
    assert client.post("/borrowings/", json=donnees, headers=utilisateurs["gestionnaire"]).status_code == 201


# Consultation, modification et suppression : les emprunts donnent le nom et l'e-mail
# de l'emprunteur, ils sont réservés aux gestionnaires.

NON_GESTIONNAIRES = ["lecteur", "contributeur", "editeur"]


def urls_de_lecture(id_emprunt, id_enregistrement):
    return ["/borrowings/", f"/borrowings/{id_emprunt}/", "/borrowings/count/",
            f"/book-references/{id_enregistrement}/borrowings/"]


def test_consulter_les_emprunts_demande_le_droit_gestionnaire(client, utilisateurs, ouvrages):
    id_emprunt = emprunter(client, utilisateurs, ouvrages[0]).get_json()["id"]
    for url in urls_de_lecture(id_emprunt, ouvrages[0]):
        anonyme = client.get(url)
        assert anonyme.status_code == 401, url
        assert "lecteur@test.local" not in anonyme.get_data(as_text=True)
        for nom in NON_GESTIONNAIRES:
            reponse = client.get(url, headers=utilisateurs[nom])
            assert reponse.status_code == 403, (url, nom)
            assert "lecteur@test.local" not in reponse.get_data(as_text=True)
        assert client.get(url, headers=utilisateurs["gestionnaire"]).status_code == 200, url


def test_le_gestionnaire_voit_l_emprunteur(client, utilisateurs, ouvrages):
    id_emprunt = emprunter(client, utilisateurs, ouvrages[0]).get_json()["id"]
    reponse = client.get(f"/borrowings/{id_emprunt}/", headers=utilisateurs["gestionnaire"])
    assert "lecteur@test.local" in reponse.get_data(as_text=True)
    liste = client.get("/borrowings/", headers=utilisateurs["gestionnaire"]).get_json()
    assert [e["id"] for e in liste["borrowings"]] == [id_emprunt]


def test_l_etat_courant_d_un_ouvrage_reste_public(client, utilisateurs, ouvrages):
    emprunter(client, utilisateurs, ouvrages[0])
    reponse = client.get(f"/book-references/{ouvrages[0]}/borrowings/current/")
    assert reponse.status_code == 200
    assert set(reponse.get_json()) == {"success", "message", "is_being_borrowed"}


def test_seul_un_gestionnaire_modifie_ou_supprime_un_emprunt(app, client, utilisateurs, ouvrages):
    id_emprunt = emprunter(client, utilisateurs, ouvrages[0]).get_json()["id"]
    url = f"/borrowings/{id_emprunt}/"
    modification = {"borrowing": {"date_retour_prevu": "2030-01-01", "date_retour_reel": "",
                                  "commentaire": "modifié"}}
    assert client.put(url, json=modification).status_code == 401
    assert client.delete(url).status_code == 401
    for nom in NON_GESTIONNAIRES:
        assert client.put(url, json=modification, headers=utilisateurs[nom]).status_code == 403, nom
        assert client.delete(url, headers=utilisateurs[nom]).status_code == 403, nom
    with app.app_context():
        emprunt = db.session.get(EmpruntLivre2023DB, id_emprunt)
        assert emprunt is not None
        assert emprunt.date_retour_prevu == ECHEANCE

    assert client.put(url, json=modification, headers=utilisateurs["gestionnaire"]).status_code == 200
    assert client.delete(url, headers=utilisateurs["gestionnaire"]).status_code == 204
    with app.app_context():
        assert db.session.get(EmpruntLivre2023DB, id_emprunt) is None


# Retards, retours annulés et rappels

def ajouter_emprunt(utilisateurs, id_enregistrement, jours, rendu=False):
    """Emprunt dont l'échéance est dans `jours` jours (négatif : passée). À appeler dans app_context."""
    jour = aujourd_hui()
    emprunt = EmpruntLivre2023DB(id_emprunteur=utilisateurs.ids["lecteur"], id_enregistrement=id_enregistrement,
                                 id_gestionnaire=utilisateurs.ids["gestionnaire"], commentaire="", emprunte=True,
                                 date_emprunt=jour - datetime.timedelta(days=60),
                                 date_retour_prevu=jour + datetime.timedelta(days=jours),
                                 date_retour_reel=jour if rendu else None, rendu=rendu)
    db.session.add(emprunt)
    db.session.commit()
    return emprunt.id


def test_le_filtre_en_retard_ignore_les_emprunts_rendus(app, client, utilisateurs, ouvrages):
    with app.app_context():
        en_retard = ajouter_emprunt(utilisateurs, ouvrages[0], -5)
        rendu = ajouter_emprunt(utilisateurs, ouvrages[1], -5, rendu=True)
        a_venir = ajouter_emprunt(utilisateurs, ouvrages[2], 20)
    for filtre, attendus in (("late", {en_retard}), ("on_time", {rendu, a_venir}), ("all", {en_retard, rendu, a_venir})):
        reponse = client.get(f"/borrowings/?{filtre}=true", headers=utilisateurs["gestionnaire"]).get_json()
        assert {e["id"] for e in reponse["borrowings"]} == attendus, filtre
        assert reponse["filtered_total"] == len(attendus), filtre
        compte = client.get(f"/borrowings/count/?{filtre}=true", headers=utilisateurs["gestionnaire"]).get_json()
        assert compte["filtered_total"] == len(attendus), filtre


def annuler_le_retour(client, utilisateurs, id_emprunt):
    return client.put(f"/borrowings/{id_emprunt}/", headers=utilisateurs["gestionnaire"],
                      json={"borrowing": {"date_retour_prevu": str(ECHEANCE), "date_retour_reel": "",
                                          "commentaire": "annulé"}})


def test_annuler_un_retour(app, client, utilisateurs, ouvrages):
    with app.app_context():
        id_emprunt = ajouter_emprunt(utilisateurs, ouvrages[0], -5, rendu=True)
    assert annuler_le_retour(client, utilisateurs, id_emprunt).status_code == 200
    with app.app_context():
        assert db.session.get(EmpruntLivre2023DB, id_emprunt).rendu is False
    # Modifier un emprunt resté en cours n'est pas une annulation.
    assert annuler_le_retour(client, utilisateurs, id_emprunt).status_code == 200


def test_annuler_un_retour_refuse_si_l_ouvrage_est_reparti(app, client, utilisateurs, ouvrages):
    with app.app_context():
        ancien = ajouter_emprunt(utilisateurs, ouvrages[0], -5, rendu=True)
        ajouter_emprunt(utilisateurs, ouvrages[0], 20)
    reponse = annuler_le_retour(client, utilisateurs, ancien)
    assert reponse.status_code == 409
    assert "emprunté à nouveau" in reponse.get_json()["message"]
    with app.app_context():
        emprunt = db.session.get(EmpruntLivre2023DB, ancien)
        assert (emprunt.rendu, emprunt.commentaire) == (True, "")
        assert emprunt.date_retour_reel == aujourd_hui()


def relancer(app, *options):
    with app.app_context(), mail.record_messages() as messages:
        resultat = app.test_cli_runner().invoke(args=["emprunts", "relancer", *options])
    return resultat, messages


def test_relancer_sans_envoyer_ne_fait_que_lister(app, utilisateurs, ouvrages):
    with app.app_context():
        ajouter_emprunt(utilisateurs, ouvrages[0], -5)
    resultat, messages = relancer(app)
    assert resultat.exit_code == 0, resultat.output
    assert "lecteur@test.local" in resultat.output and "Rien n'a été envoyé" in resultat.output
    assert messages == []


def test_relancer(app, utilisateurs, ouvrages):
    with app.app_context():
        ajouter_emprunt(utilisateurs, ouvrages[0], -5)
        ajouter_emprunt(utilisateurs, ouvrages[1], 7)
        ajouter_emprunt(utilisateurs, ouvrages[2], 8)
        ajouter_emprunt(utilisateurs, ouvrages[2], -5, rendu=True)
    resultat, messages = relancer(app, "--envoyer")
    assert resultat.exit_code == 0, resultat.output
    assert [m.subject for m in messages] == ['Livre à rendre à la BHT : "Les ponts de Tours"',
                                             'Retour prochain d\'un livre à la BHT : "Le pont Wilson : histoire / 1765-1978"']
    for message, jours in zip(messages, (-5, 7)):
        assert message.recipients == [("Lecteur Test", "lecteur@test.local")]
        assert f"{aujourd_hui() + datetime.timedelta(days=jours):%d/%m/%Y}" in message.html
        assert "Bonjour Lecteur Test," in message.html


def test_relancer_continue_apres_un_echec(app, utilisateurs, ouvrages, monkeypatch):
    with app.app_context():
        ajouter_emprunt(utilisateurs, ouvrages[0], -5)
        ajouter_emprunt(utilisateurs, ouvrages[1], -4)
    envois = []

    def envoyer(message):
        envois.append(message)
        if len(envois) == 1:
            raise ConnectionRefusedError

    monkeypatch.setattr(mail, "send", envoyer)
    resultat, _ = relancer(app, "--envoyer")
    assert len(envois) == 2
    assert resultat.exit_code == 1
    assert "1 rappel(s) envoyé(s), 1 échec(s)" in resultat.output


@pytest.mark.parametrize("jours_restants, dernier_rappel, attendu", [
    (8, None, None),          # trop tôt
    (7, None, "bientôt"),
    (0, None, "bientôt"),     # le jour même n'est pas encore un retard
    (3, 4, None),             # déjà prévenu pour cette échéance
    (3, 30, "bientôt"),       # prévenu avant une prolongation
    (-1, None, "retard"),
    (-1, 5, "retard"),        # prévenu avant l'échéance, pas encore du retard
    (-4, 3, None),            # relancé il y a trois jours
    (-9, 7, "retard"),
    (-60, None, "retard"),
])
def test_rappel_a_envoyer(jours_restants, dernier_rappel, attendu):
    """`dernier_rappel` : nombre de jours depuis le dernier rappel."""
    jour = datetime.date(2027, 3, 1)
    emprunt = EmpruntLivre2023DB(
        date_retour_prevu=jour + datetime.timedelta(days=jours_restants),
        date_dernier_rappel=None if dernier_rappel is None else jour - datetime.timedelta(days=dernier_rappel))
    assert rappel_a_envoyer(emprunt, jour, avance=7, intervalle=7) == attendu


def test_relancer_deux_fois_n_envoie_qu_un_rappel(app, utilisateurs, ouvrages):
    with app.app_context():
        id_emprunt = ajouter_emprunt(utilisateurs, ouvrages[0], -5)
    assert len(relancer(app)[1]) == 0
    assert len(relancer(app, "--envoyer")[1]) == 1
    with app.app_context():
        assert db.session.get(EmpruntLivre2023DB, id_emprunt).date_dernier_rappel == aujourd_hui()
    resultat, messages = relancer(app, "--envoyer")
    assert messages == [] and resultat.exit_code == 0


def test_un_rappel_non_parti_est_retente(app, utilisateurs, ouvrages, monkeypatch):
    with app.app_context():
        id_emprunt = ajouter_emprunt(utilisateurs, ouvrages[0], -5)
    with monkeypatch.context() as m:
        m.setattr("sat_biblio_server.managers.mail_manager.send_email", lambda *a: False)
        assert relancer(app, "--envoyer")[0].exit_code == 1
    with app.app_context():
        assert db.session.get(EmpruntLivre2023DB, id_emprunt).date_dernier_rappel is None
    assert len(relancer(app, "--envoyer")[1]) == 1
