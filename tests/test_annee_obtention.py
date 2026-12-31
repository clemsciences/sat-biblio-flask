"""
Année d'obtention : modification d'un enregistrement (PUT /book-records/<id>/).
"""
import pytest

from sat_biblio_server.database import db, Enregistrement2023DB


@pytest.mark.parametrize("envoi, attendu", [
    ({"annee_obtention": "achat 12.06.2012"}, "achat 12.06.2012"),
    ({"annee_obtention": ""}, ""),
    ({"annee_obtention": None}, ""),
    ({"provenance": "don"}, "1998"),  # absente : on garde la valeur enregistrée
    ({"annee": ""}, "1998"),          # envoyé, toujours vide, par les pages restées ouvertes sur l'ancienne version
])
def test_modification(app, client, utilisateurs, ouvrages, envoi, attendu):
    with app.app_context():
        db.session.get(Enregistrement2023DB, ouvrages[0]).annee_obtention = "1998"
        db.session.commit()
    url = f"/book-records/{ouvrages[0]}/"
    assert client.put(url, headers=utilisateurs["editeur"], json=envoi).status_code == 200
    assert client.get(url).get_json()["enregistrement"]["annee_obtention"] == attendu
