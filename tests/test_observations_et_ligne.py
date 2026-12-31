"""
Observations et ligne d'un enregistrement : création et modification (/book-records/).
"""
import pytest

CHAMPS = {"observations": "Reliure abîmée.", "row": "D 1;Les ponts de Tours"}


def lire(client, id_):
    enregistrement = client.get(f"/book-records/{id_}/").get_json()["enregistrement"]
    return {champ: enregistrement[champ] for champ in CHAMPS}


def test_creation(client, utilisateurs, ouvrages):
    donnees = dict(id_reference=1, cote="D 1", annee="", nb_exemplaire_supp=0, provenance="", aide_a_la_recherche="")
    reponse = client.post("/book-records/", headers=utilisateurs["editeur"], json={**donnees, **CHAMPS})
    assert reponse.status_code == 201
    assert lire(client, reponse.get_json()["id"]) == CHAMPS


@pytest.mark.parametrize("envoi, attendu", [
    ({"observations": "Restauré."}, {**CHAMPS, "observations": "Restauré."}),  # champ absent : valeur gardée
    ({"row": "D 2"}, {**CHAMPS, "row": "D 2"}),
    ({"observations": "", "row": None}, {"observations": "", "row": ""}),
])
def test_modification(client, utilisateurs, ouvrages, envoi, attendu):
    url = f"/book-records/{ouvrages[0]}/"
    for json in (CHAMPS, envoi):
        assert client.put(url, headers=utilisateurs["editeur"], json=json).status_code == 200
    assert lire(client, ouvrages[0]) == attendu
