"""Fermetures et ouvertures exceptionnelles : lecture publique, modification réservée au gestionnaire."""
import datetime

import pytest

from sat_biblio_server.database import db, FermetureDB
from sat_biblio_server.routes import fermeture_routes


@pytest.fixture(autouse=True)
def jour(monkeypatch):
    monkeypatch.setattr(fermeture_routes, "aujourd_hui", lambda: datetime.date(2027, 1, 15))


def annoncer(client, en_tetes, **data):
    return client.post("/closures/", json=data, headers=en_tetes)


def test_ajouter_lire_et_retirer(client, utilisateurs):
    reponse = annoncer(client, utilisateurs["gestionnaire"], date_debut="2027-02-02", date_fin="2027-02-06",
                       motif=" Inventaire ")
    assert reponse.status_code == 201
    id_ = reponse.get_json()["fermeture"]["id"]
    assert client.get("/closures/").get_json()["fermetures"] == [
        {"id": id_, "date_debut": "2027-02-02", "date_fin": "2027-02-06", "motif": "Inventaire"}]
    assert client.delete(f"/closures/{id_}/", headers=utilisateurs["gestionnaire"]).status_code == 200
    assert client.get("/closures/").get_json()["fermetures"] == []
    assert client.delete(f"/closures/{id_}/", headers=utilisateurs["gestionnaire"]).status_code == 404


def test_un_seul_jour(client, utilisateurs):
    fermeture = annoncer(client, utilisateurs["gestionnaire"], date_debut="2027-01-15").get_json()["fermeture"]
    assert fermeture["date_fin"] == "2027-01-15" and fermeture["motif"] == ""


def test_droits(app, client, utilisateurs):
    with app.app_context():
        db.session.add(FermetureDB(date_debut=datetime.date(2027, 1, 20), date_fin=datetime.date(2027, 1, 20), motif=""))
        db.session.commit()
    assert annoncer(client, {}, date_debut="2027-02-02").status_code == 401
    assert annoncer(client, utilisateurs["editeur"], date_debut="2027-02-02").status_code == 403
    assert client.delete("/closures/1/").status_code == 401
    assert client.delete("/closures/1/", headers=utilisateurs["editeur"]).status_code == 403
    assert len(client.get("/closures/").get_json()["fermetures"]) == 1


@pytest.mark.parametrize("data", [
    {}, {"date_debut": "02/02/2027"}, {"date_debut": 5}, {"date_debut": "2027-02-06", "date_fin": "2027-02-02"},
    {"date_debut": "2027-01-10"}, {"date_debut": "2027-02-02", "motif": "x" * 201}])
def test_saisies_refusees(client, utilisateurs, data):
    assert annoncer(client, utilisateurs["gestionnaire"], **data).status_code == 400


def test_les_mois_passes_ne_sont_pas_renvoyes(app, client):
    with app.app_context():
        for debut, fin in (((2026, 12, 20), (2026, 12, 31)), ((2026, 12, 24), (2027, 1, 2)), ((2027, 1, 5), (2027, 1, 5))):
            db.session.add(FermetureDB(date_debut=datetime.date(*debut), date_fin=datetime.date(*fin), motif=""))
        db.session.commit()
    assert [f["date_debut"] for f in client.get("/closures/").get_json()["fermetures"]] == ["2026-12-24", "2027-01-05"]


OUVERTURE = {"date": "2027-01-21", "heure_debut": "14:00", "heure_fin": "17:30"}


def test_ouverture_ajouter_lire_et_retirer(client, utilisateurs):
    gestionnaire = utilisateurs["gestionnaire"]
    reponse = client.post("/openings/", json={**OUVERTURE, "motif": "Atelier"}, headers=gestionnaire)
    assert reponse.status_code == 201
    id_ = reponse.get_json()["ouverture"]["id"]
    assert client.get("/openings/").get_json()["ouvertures"] == [{"id": id_, **OUVERTURE, "motif": "Atelier"}]
    assert client.delete(f"/openings/{id_}/", headers=gestionnaire).status_code == 200
    assert client.get("/openings/").get_json()["ouvertures"] == []
    assert client.delete(f"/openings/{id_}/", headers=gestionnaire).status_code == 404


def test_ouverture_droits(client, utilisateurs):
    for en_tetes, statut in (({}, 401), (utilisateurs["editeur"], 403)):
        assert client.post("/openings/", json=OUVERTURE, headers=en_tetes).status_code == statut
        assert client.delete("/openings/1/", headers=en_tetes).status_code == statut


@pytest.mark.parametrize("data", [
    {"date": None}, {"heure_debut": ""}, {"heure_fin": "25:00"}, {"heure_fin": 17}, {"heure_fin": "14:00"},
    {"date": "2027-01-14"}, {"motif": "x" * 201}])
def test_ouverture_refusee(client, utilisateurs, data):
    assert client.post("/openings/", json={**OUVERTURE, **data},
                       headers=utilisateurs["gestionnaire"]).status_code == 400
