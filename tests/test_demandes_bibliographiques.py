"""Demandes bibliographiques : champs, liens avec les thématiques et les ouvrages, droits."""
import pytest


@pytest.fixture
def demande(client, utilisateurs):
    reponse = client.post("/demandes-bibliographiques/",
                          json={"objet": "Moulins du Cher", "canal": "courriel", "date_reception": "2026-12-01"},
                          headers=utilisateurs["contributeur"])
    assert reponse.status_code == 201
    return reponse.json["demande"]


def test_reservees_aux_contributeurs(client, utilisateurs):
    assert client.get("/demandes-bibliographiques/").status_code == 401
    assert client.get("/demandes-bibliographiques/", headers=utilisateurs["lecteur"]).status_code == 403


def test_creation(demande, utilisateurs):
    assert demande["benevole"]["id"] == utilisateurs.ids["contributeur"]
    assert demande["date_reception"] == "2026-12-01"
    assert demande["statut"] == ""


def test_validation(client, utilisateurs, demande):
    en_tetes = utilisateurs["contributeur"]
    assert client.post("/demandes-bibliographiques/", json={"objet": "x", "canal": "pigeon"},
                       headers=en_tetes).status_code == 400
    assert client.post("/demandes-bibliographiques/", json={"objet": ""}, headers=en_tetes).status_code == 400
    assert client.put(f"/demandes-bibliographiques/{demande['id']}/", json={"statut": "perdue"},
                      headers=en_tetes).status_code == 400
    assert client.put(f"/demandes-bibliographiques/{demande['id']}/", json={"date_reponse": "2026-11-01"},
                      headers=en_tetes).status_code == 400
    assert client.put(f"/demandes-bibliographiques/{demande['id']}/", json={"id_benevole": utilisateurs.ids["lecteur"]},
                      headers=en_tetes).status_code == 400


def test_tout_contributeur_modifie(client, utilisateurs, demande):
    reponse = client.put(f"/demandes-bibliographiques/{demande['id']}/",
                         json={"statut": "repondue", "date_reponse": "2026-12-03", "texte_reponse": "Voir A 1",
                               "id_benevole": utilisateurs.ids["contributeur2"]},
                         headers=utilisateurs["contributeur2"])
    assert reponse.status_code == 200
    assert reponse.json["demande"]["statut"] == "repondue"
    assert reponse.json["demande"]["benevole"]["id"] == utilisateurs.ids["contributeur2"]


def test_liens(client, utilisateurs, demande, ouvrages):
    en_tetes = utilisateurs["contributeur"]
    thematique = client.post("/thematiques/", json={"titre": "Moulins"}, headers=en_tetes).json["thematique"]
    reponse = client.post(f"/demandes-bibliographiques/{demande['id']}/thematiques/",
                          json={"id_thematique": thematique["id"]}, headers=en_tetes)
    assert reponse.status_code == 200
    lien = reponse.json["demande"]["thematiques"][0]
    assert lien["id"] == thematique["id"] and lien["date_association"]
    client.post(f"/demandes-bibliographiques/{demande['id']}/enregistrements/",
                json={"id_enregistrement": ouvrages[1]}, headers=en_tetes)
    detail = client.get(f"/thematiques/{thematique['id']}/", headers=en_tetes).json["thematique"]
    assert [d["id"] for d in detail["demandes"]] == [demande["id"]]
    liens = client.get(f"/enregistrements/{ouvrages[1]}/thematiques-et-demandes/", headers=en_tetes).json
    assert [d["id"] for d in liens["demandes"]] == [demande["id"]]
    assert client.delete(f"/demandes-bibliographiques/{demande['id']}/thematiques/{thematique['id']}/",
                         headers=en_tetes).json["demande"]["thematiques"] == []
    assert client.delete(f"/demandes-bibliographiques/{demande['id']}/enregistrements/{ouvrages[1]}/",
                         headers=en_tetes).json["demande"]["enregistrements"] == []


def test_filtres(client, utilisateurs, demande):
    en_tetes = utilisateurs["contributeur"]
    thematique = client.post("/thematiques/", json={"titre": "Moulins"}, headers=en_tetes).json["thematique"]
    client.post(f"/demandes-bibliographiques/{demande['id']}/thematiques/", json={"id_thematique": thematique["id"]},
                headers=en_tetes)
    client.post("/demandes-bibliographiques/", json={"objet": "Ponts", "statut": "en_cours"}, headers=en_tetes)

    def objets(requete):
        return [d["objet"] for d in client.get(f"/demandes-bibliographiques/{requete}", headers=en_tetes).json["demandes"]]

    assert sorted(objets("")) == ["Moulins du Cher", "Ponts"]
    assert objets("?q=moulins") == ["Moulins du Cher"]
    assert objets("?statut=en_cours") == ["Ponts"]
    assert objets("?statut=aucun") == ["Moulins du Cher"]
    assert objets(f"?id_thematique={thematique['id']}") == ["Moulins du Cher"]


def test_suppression(client, utilisateurs, demande):
    url = f"/demandes-bibliographiques/{demande['id']}/"
    assert client.delete(url, headers=utilisateurs["contributeur2"]).status_code == 403
    assert client.delete(url, headers=utilisateurs["contributeur"]).status_code == 200
    autre = client.post("/demandes-bibliographiques/", json={"objet": "x"}, headers=utilisateurs["contributeur"])
    assert client.delete(f"/demandes-bibliographiques/{autre.json['demande']['id']}/",
                         headers=utilisateurs["gestionnaire"]).status_code == 200
