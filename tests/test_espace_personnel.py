"""Recherches enregistrées, favoris et listes de favoris : propres à chaque utilisateur."""
import io

import openpyxl
import pytest


# region recherches enregistrées
def test_recherches_reservees_aux_connectes(client):
    assert client.get("/recherches-enregistrees/").status_code == 401


def test_recherches(client, utilisateurs):
    reponse = client.post("/recherches-enregistrees/",
                          json={"nom": "Tours", "parametres": {"title": "Tours", "page": 2, "sortBy": "cote",
                                                               "sortDesc": "false"}},
                          headers=utilisateurs["lecteur"])
    assert reponse.status_code == 201
    recherche = reponse.json["recherche"]
    assert recherche["parametres"]["page"] == "2" and recherche["date_creation"]
    url = f"/recherches-enregistrees/{recherche['id']}/"
    assert client.put(url, json={"nom": "Tours 2"}, headers=utilisateurs["lecteur"]).json["recherche"]["nom"] == "Tours 2"
    assert client.delete(url, headers=utilisateurs["lecteur"]).status_code == 200
    assert client.get("/recherches-enregistrees/", headers=utilisateurs["lecteur"]).json["recherches"] == []


def test_recherche_sans_nom(client, utilisateurs):
    reponse = client.post("/recherches-enregistrees/", json={"parametres": {"author": "Dupont"}},
                          headers=utilisateurs["lecteur"])
    assert reponse.status_code == 201 and reponse.json["recherche"]["nom"] == ""


@pytest.mark.parametrize("parametres", ["x", {f"k{i}": "v" for i in range(41)}, {"title": "x" * 501}])
def test_recherche_parametres_refuses(client, utilisateurs, parametres):
    assert client.post("/recherches-enregistrees/", json={"parametres": parametres},
                       headers=utilisateurs["lecteur"]).status_code == 400


def test_recherches_personnelles(client, utilisateurs):
    recherche = client.post("/recherches-enregistrees/", json={"parametres": {"title": "x"}},
                            headers=utilisateurs["lecteur"]).json["recherche"]
    assert client.get("/recherches-enregistrees/", headers=utilisateurs["contributeur"]).json["recherches"] == []
    assert client.delete(f"/recherches-enregistrees/{recherche['id']}/",
                         headers=utilisateurs["contributeur"]).status_code == 404
# endregion


# region favoris
def ajouter_favori(client, en_tetes, id_enregistrement, **champs):
    return client.post("/favoris/", json={"id_enregistrement": id_enregistrement, **champs}, headers=en_tetes)


def test_favoris(client, utilisateurs, ouvrages):
    en_tetes = utilisateurs["lecteur"]
    reponse = ajouter_favori(client, en_tetes, ouvrages[0], note="pour l'expo")
    assert reponse.status_code == 201
    favori = reponse.json["favori"]
    assert favori["date_ajout"] and favori["note"] == "pour l'expo" and favori["enregistrement"]["cote"] == "B 2"
    assert ajouter_favori(client, en_tetes, ouvrages[0]).status_code == 200  # déjà en favori
    assert client.get(f"/favoris/enregistrement/{ouvrages[0]}/", headers=en_tetes).json["favori"]["id"] == favori["id"]
    assert client.get(f"/favoris/enregistrement/{ouvrages[1]}/", headers=en_tetes).json["favori"] is None
    assert ajouter_favori(client, en_tetes, 999).status_code == 404
    assert client.put(f"/favoris/{favori['id']}/", json={"note": "x"}, headers=en_tetes).json["favori"]["note"] == "x"
    assert client.delete(f"/favoris/{favori['id']}/", headers=en_tetes).status_code == 200
    assert client.get("/favoris/", headers=en_tetes).json["favoris"] == []


def test_favoris_personnels(client, utilisateurs, ouvrages):
    favori = ajouter_favori(client, utilisateurs["lecteur"], ouvrages[0]).json["favori"]
    assert client.get(f"/favoris/enregistrement/{ouvrages[0]}/", headers=utilisateurs["contributeur"]).json["favori"] is None
    assert client.put(f"/favoris/{favori['id']}/", json={"note": "x"},
                      headers=utilisateurs["contributeur"]).status_code == 404
    assert client.delete(f"/favoris/{favori['id']}/", headers=utilisateurs["contributeur"]).status_code == 404
# endregion


# region listes de favoris
@pytest.fixture
def liste(client, utilisateurs):
    reponse = client.post("/listes-favoris/", json={"nom": "Exposition [ponts]: 2027?",
                                                    "description": "Ponts de la Loire"},
                          headers=utilisateurs["lecteur"])
    assert reponse.status_code == 201
    return reponse.json["liste"]


@pytest.fixture
def favoris(client, utilisateurs, ouvrages):
    return [ajouter_favori(client, utilisateurs["lecteur"], e, note=f"note {i}").json["favori"]["id"]
            for i, e in enumerate(ouvrages)]


def test_liste_creee(liste):
    assert liste["description"] == "Ponts de la Loire" and liste["n_favoris"] == 0 and liste["date_creation"]


def test_un_favori_dans_plusieurs_listes(client, utilisateurs, liste, favoris):
    autre = client.post("/listes-favoris/", json={"nom": "Article"}, headers=utilisateurs["lecteur"]).json["liste"]
    reponse = client.put(f"/favoris/{favoris[0]}/", json={"listes": [liste["id"], autre["id"]]},
                         headers=utilisateurs["lecteur"])
    assert {l["id"] for l in reponse.json["favori"]["listes"]} == {liste["id"], autre["id"]}


def test_ajout_et_retrait(client, utilisateurs, liste, favoris):
    url = f"/listes-favoris/{liste['id']}/"
    for f in favoris[:2]:
        assert client.post(f"{url}favoris/", json={"id_favori": f}, headers=utilisateurs["lecteur"]).status_code == 200
    doublon = client.post(f"{url}favoris/", json={"id_favori": favoris[0]}, headers=utilisateurs["lecteur"])
    assert doublon.json["liste"]["n_favoris"] == 2
    retrait = client.delete(f"{url}favoris/{favoris[0]}/", headers=utilisateurs["lecteur"])
    assert retrait.json["liste"]["n_favoris"] == 1
    assert len(client.get("/favoris/", headers=utilisateurs["lecteur"]).json["favoris"]) == 3  # le favori reste


def test_tri(client, utilisateurs, liste, favoris):
    url = f"/listes-favoris/{liste['id']}/"
    for f in favoris:
        client.post(f"{url}favoris/", json={"id_favori": f}, headers=utilisateurs["lecteur"])
    par_cote = client.get(url, headers=utilisateurs["lecteur"]).json["favoris"]
    assert [f["enregistrement"]["cote"] for f in par_cote] == ["A 1", "B 2", "C 3"]
    par_date = client.get(f"{url}?tri=date", headers=utilisateurs["lecteur"]).json["favoris"]
    assert [f["id"] for f in par_date] == list(reversed(favoris))


def test_modification(client, utilisateurs, liste):
    url = f"/listes-favoris/{liste['id']}/"
    reponse = client.put(url, json={"description": "Nouvelle"}, headers=utilisateurs["lecteur"])
    assert reponse.json["liste"]["nom"] == liste["nom"] and reponse.json["liste"]["description"] == "Nouvelle"
    assert client.put(url, json={"nom": "Expo"}, headers=utilisateurs["lecteur"]).json["liste"]["nom"] == "Expo"
    assert client.put(url, json={"nom": ""}, headers=utilisateurs["lecteur"]).status_code == 400


def test_suppression_garde_les_favoris(client, utilisateurs, liste, favoris):
    client.post(f"/listes-favoris/{liste['id']}/favoris/", json={"id_favori": favoris[0]}, headers=utilisateurs["lecteur"])
    assert client.delete(f"/listes-favoris/{liste['id']}/", headers=utilisateurs["lecteur"]).status_code == 200
    assert len(client.get("/favoris/", headers=utilisateurs["lecteur"]).json["favoris"]) == 3


def test_listes_personnelles(client, utilisateurs, liste, favoris):
    url = f"/listes-favoris/{liste['id']}/"
    autre = utilisateurs["contributeur"]
    assert client.get(url, headers=autre).status_code == 404
    assert client.put(url, json={"nom": "x"}, headers=autre).status_code == 404
    assert client.delete(url, headers=autre).status_code == 404
    assert client.post(f"{url}favoris/", json={"id_favori": favoris[0]}, headers=autre).status_code == 404
    assert client.get(f"{url}export/?format=pdf", headers=autre).status_code == 404
    # le favori d'un autre ne peut pas entrer dans ma liste
    favori_autre = ajouter_favori(client, autre, 1).json["favori"]["id"]
    assert client.post(f"{url}favoris/", json={"id_favori": favori_autre},
                       headers=utilisateurs["lecteur"]).status_code == 404
    # ni ma liste être donnée à un favori d'un autre
    assert client.put(f"/favoris/{favori_autre}/", json={"listes": [liste["id"]]}, headers=autre).status_code == 400


def test_export_excel(client, utilisateurs, liste, favoris):
    url = f"/listes-favoris/{liste['id']}/"
    for f in favoris[:2]:
        client.post(f"{url}favoris/", json={"id_favori": f}, headers=utilisateurs["lecteur"])
    reponse = client.get(f"{url}export/?format=xlsx", headers=utilisateurs["lecteur"])
    assert reponse.status_code == 200 and "attachment" in reponse.headers["Content-Disposition"]
    feuille = openpyxl.load_workbook(io.BytesIO(reponse.data)).active
    assert feuille.cell(row=2, column=1).value == "Cote"
    assert [feuille.cell(row=i, column=1).value for i in (3, 4)] == ["A 1", "B 2"]


@pytest.mark.parametrize("notes", ["0", "1"])
def test_export_pdf(client, utilisateurs, liste, favoris, notes):
    url = f"/listes-favoris/{liste['id']}/"
    client.post(f"{url}favoris/", json={"id_favori": favoris[0]}, headers=utilisateurs["lecteur"])
    reponse = client.get(f"{url}export/?format=pdf&notes={notes}", headers=utilisateurs["lecteur"])
    assert reponse.status_code == 200 and reponse.data[:5] == b"%PDF-"
    assert reponse.mimetype == "application/pdf"


def test_export_refuse(client, utilisateurs, liste):
    url = f"/listes-favoris/{liste['id']}/export/"
    assert client.get(f"{url}?format=doc", headers=utilisateurs["lecteur"]).status_code == 400
    assert client.get(f"{url}?format=pdf").status_code == 401
# endregion
