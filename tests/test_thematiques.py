"""Thématiques : droits, bénévoles, ouvrages et notes."""
import pytest


@pytest.fixture
def thematique(client, utilisateurs):
    reponse = client.post("/thematiques/", json={"titre": "Ponts de la Loire", "description": "d"},
                          headers=utilisateurs["contributeur"])
    assert reponse.status_code == 201
    return reponse.json["thematique"]


def test_reservees_aux_contributeurs(client, utilisateurs):
    assert client.get("/thematiques/").status_code == 401
    assert client.get("/thematiques/", headers=utilisateurs["lecteur"]).status_code == 403
    assert client.get("/thematiques/", headers=utilisateurs["contributeur"]).status_code == 200


def test_liste_des_benevoles_sans_lecteurs(client, utilisateurs):
    reponse = client.get("/benevoles/", headers=utilisateurs["contributeur"])
    assert reponse.status_code == 200
    ids = {b["id"] for b in reponse.json["benevoles"]}
    assert utilisateurs.ids["lecteur"] not in ids
    assert utilisateurs.ids["contributeur"] in ids
    assert all("email" not in b for b in reponse.json["benevoles"])


def test_creation(thematique, utilisateurs):
    assert [b["id"] for b in thematique["benevoles"]] == [utilisateurs.ids["contributeur"]]
    assert thematique["date_creation"]


def test_titre_obligatoire(client, utilisateurs):
    assert client.post("/thematiques/", json={"titre": " "}, headers=utilisateurs["contributeur"]).status_code == 400


def test_seuls_les_benevoles_modifient(client, utilisateurs, thematique):
    url = f"/thematiques/{thematique['id']}/"
    assert client.put(url, json={"titre": "Autre"}, headers=utilisateurs["contributeur2"]).status_code == 403
    reponse = client.put(url, json={"benevoles": [utilisateurs.ids["contributeur"], utilisateurs.ids["contributeur2"]]},
                         headers=utilisateurs["contributeur"])
    assert reponse.status_code == 200 and len(reponse.json["thematique"]["benevoles"]) == 2
    assert client.put(url, json={"titre": "Ponts"}, headers=utilisateurs["contributeur2"]).status_code == 200
    assert client.put(url, json={"titre": "Ponts 2"}, headers=utilisateurs["gestionnaire"]).status_code == 200


def test_benevoles_valides(client, utilisateurs, thematique):
    url = f"/thematiques/{thematique['id']}/"
    assert client.put(url, json={"benevoles": [utilisateurs.ids["lecteur"]]},
                      headers=utilisateurs["contributeur"]).status_code == 400
    assert client.put(url, json={"benevoles": []}, headers=utilisateurs["contributeur"]).status_code == 400


def test_ouvrages(client, utilisateurs, thematique, ouvrages):
    url = f"/thematiques/{thematique['id']}/enregistrements/"
    reponse = client.post(url, json={"id_enregistrement": ouvrages[0]}, headers=utilisateurs["contributeur"])
    assert reponse.status_code == 200
    assert reponse.json["thematique"]["enregistrements"][0]["cote"] == "B 2"
    client.post(url, json={"id_enregistrement": ouvrages[0]}, headers=utilisateurs["contributeur"])
    detail = client.get(f"/thematiques/{thematique['id']}/", headers=utilisateurs["contributeur"]).json["thematique"]
    assert len(detail["enregistrements"]) == 1
    assert client.post(url, json={"id_enregistrement": 999}, headers=utilisateurs["contributeur"]).status_code == 404
    assert client.post(url, json={"id_enregistrement": ouvrages[1]},
                       headers=utilisateurs["contributeur2"]).status_code == 403
    retrait = client.delete(f"{url}{ouvrages[0]}/", headers=utilisateurs["contributeur"])
    assert retrait.status_code == 200 and retrait.json["thematique"]["enregistrements"] == []


def test_recherche_et_droit_de_modifier(client, utilisateurs, thematique, ouvrages):
    client.post(f"/thematiques/{thematique['id']}/enregistrements/", json={"id_enregistrement": ouvrages[0]},
                headers=utilisateurs["contributeur"])
    liste = client.get("/thematiques/?q=pont", headers=utilisateurs["contributeur"]).json["thematiques"]
    assert len(liste) == 1 and liste[0]["n_enregistrements"] == 1 and liste[0]["peut_modifier"] is True
    liste = client.get("/thematiques/", headers=utilisateurs["contributeur2"]).json["thematiques"]
    assert liste[0]["peut_modifier"] is False
    assert client.get("/thematiques/?q=moulin", headers=utilisateurs["contributeur"]).json["thematiques"] == []


def test_liens_d_un_ouvrage(client, utilisateurs, thematique, ouvrages):
    client.post(f"/thematiques/{thematique['id']}/enregistrements/", json={"id_enregistrement": ouvrages[0]},
                headers=utilisateurs["contributeur"])
    reponse = client.get(f"/enregistrements/{ouvrages[0]}/thematiques-et-demandes/",
                         headers=utilisateurs["contributeur"])
    assert [t["id"] for t in reponse.json["thematiques"]] == [thematique["id"]]
    assert reponse.json["demandes"] == []
    assert client.get(f"/enregistrements/{ouvrages[0]}/thematiques-et-demandes/",
                      headers=utilisateurs["lecteur"]).status_code == 403


def test_notes(client, utilisateurs, thematique):
    reponse = client.post(f"/thematiques/{thematique['id']}/notes/", json={"texte": "Voir aussi le fonds X"},
                          headers=utilisateurs["contributeur2"])
    assert reponse.status_code == 201
    note = reponse.json["note"]
    url = f"/notes-thematique/{note['id']}/"
    assert client.put(url, json={"texte": "z"}, headers=utilisateurs["contributeur"]).status_code == 403
    modifiee = client.put(url, json={"texte": "z"}, headers=utilisateurs["gestionnaire"])
    assert modifiee.status_code == 200 and modifiee.json["note"]["texte"] == "z"
    assert client.post(f"/thematiques/{thematique['id']}/notes/", json={"texte": "  "},
                       headers=utilisateurs["contributeur"]).status_code == 400
    assert client.delete(url, headers=utilisateurs["contributeur2"]).status_code == 200
    assert client.get(f"/thematiques/{thematique['id']}/notes/", headers=utilisateurs["contributeur"]).json["notes"] == []


def test_suppression_reservee_aux_gestionnaires(client, utilisateurs, thematique):
    url = f"/thematiques/{thematique['id']}/"
    assert client.delete(url, headers=utilisateurs["contributeur"]).status_code == 403
    assert client.delete(url, headers=utilisateurs["gestionnaire"]).status_code == 200
    assert client.get(url, headers=utilisateurs["contributeur"]).status_code == 404
