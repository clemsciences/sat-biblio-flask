"""
Emprunts : création depuis le formulaire (le calendrier envoie une date et heure ISO),
retour d'un ouvrage et nouvel emprunt du même ouvrage.
"""
import datetime

from sat_biblio_server.database import db, EmpruntLivre2023DB
from sat_biblio_server.routes.borrowing_routes import date_du_formulaire


def test_date_du_formulaire():
    assert date_du_formulaire("2027-01-15") == datetime.date(2027, 1, 15)
    # 23 h 30 à Tours le 15 janvier = 22 h 30 UTC ; 0 h 30 le 16 janvier = 23 h 30 UTC le 15.
    assert date_du_formulaire("2027-01-15T22:30:00.000Z") == datetime.date(2027, 1, 15)
    assert date_du_formulaire("2027-01-15T23:30:00.000Z") == datetime.date(2027, 1, 16)
    assert date_du_formulaire("2027-07-15T22:30:00.000Z") == datetime.date(2027, 7, 16)
    assert date_du_formulaire("") is None
    assert date_du_formulaire(None) is None


def emprunter(client, utilisateurs, id_enregistrement, date="2027-01-15T21:33:00.000Z"):
    return client.post("/borrowings/", headers=utilisateurs["gestionnaire"],
                       json={"borrower": utilisateurs.ids["lecteur"], "record": id_enregistrement,
                             "comment": "", "dateComebackExpected": date})


def test_creer_un_emprunt_depuis_le_formulaire(app, client, utilisateurs, ouvrages):
    reponse = emprunter(client, utilisateurs, ouvrages[1])
    assert reponse.status_code == 201, reponse.get_json()
    with app.app_context():
        emprunt = db.session.get(EmpruntLivre2023DB, reponse.get_json()["id"])
        assert emprunt.date_retour_prevu == datetime.date(2027, 1, 15)
        assert emprunt.date_emprunt == datetime.date.today()
        assert emprunt.id_gestionnaire == utilisateurs.ids["gestionnaire"]
        assert emprunt.id_emprunteur == utilisateurs.ids["lecteur"]


def test_date_de_retour_illisible(client, utilisateurs, ouvrages):
    reponse = emprunter(client, utilisateurs, ouvrages[0], date="bientôt")
    assert reponse.status_code == 400


def test_un_ouvrage_emprunte_puis_rendu_peut_etre_emprunte_a_nouveau(app, client, utilisateurs, ouvrages):
    id_emprunt = emprunter(client, utilisateurs, ouvrages[0]).get_json()["id"]
    deja = emprunter(client, utilisateurs, ouvrages[0]).get_json()
    assert not deja["success"]

    aujourd_hui = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    reponse = client.put(f"/borrowings/{id_emprunt}/", headers=utilisateurs["gestionnaire"],
                         json={"borrowing": {"date_retour_prevu": "2027-01-15", "date_retour_reel": aujourd_hui,
                                             "commentaire": ""}})
    assert reponse.status_code == 200, reponse.get_json()
    with app.app_context():
        emprunt = db.session.get(EmpruntLivre2023DB, id_emprunt)
        assert emprunt.rendu is True
        assert emprunt.date_retour_reel is not None

    assert emprunter(client, utilisateurs, ouvrages[0]).status_code == 201


def test_seul_un_gestionnaire_cree_un_emprunt(client, utilisateurs, ouvrages):
    donnees = {"borrower": utilisateurs.ids["lecteur"], "record": ouvrages[0], "comment": "",
               "dateComebackExpected": "2027-01-15"}
    assert client.post("/borrowings/", json=donnees).status_code == 401
    assert client.post("/borrowings/", json=donnees, headers=utilisateurs["editeur"]).status_code == 403
    assert client.post("/borrowings/", json=donnees, headers=utilisateurs["gestionnaire"]).status_code == 201
