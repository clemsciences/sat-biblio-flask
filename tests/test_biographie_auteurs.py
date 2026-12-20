"""
Biographie des auteurs (issue #76) : écriture réservée aux éditeurs, lecture publique,
biographie gardée quand une modification n'en envoie pas, règle de fusion.
"""
import pytest

BIOGRAPHIE = "Archéologue tourangeau (1840-1912).\nMembre de la Société."


def creer(client, en_tetes, **champs):
    corps = {"first_name": "Jean", "family_name": "Dupont", "ark_name": "", **champs}
    reponse = client.post("/authors/", headers=en_tetes, json=corps)
    assert reponse.status_code == 201, reponse.get_json()
    return reponse.get_json()["id"]


def lire(client, id_):
    return client.get(f"/authors/{id_}/").get_json()["author"]


def modifier(client, en_tetes, id_, **champs):
    corps = {"first_name": "Jean", "family_name": "Dupont", **champs}
    return client.put(f"/authors/{id_}/", headers=en_tetes, json=corps)


def test_creation_et_lecture_publique(client, utilisateurs):
    id_ = creer(client, utilisateurs["editeur"], valide=True, biography=f"  {BIOGRAPHIE}  ")
    auteur = lire(client, id_)
    assert auteur["biography"] == BIOGRAPHIE  # espaces autour retirés
    assert auteur["valide"] is True  # la biographie ne dérange pas le champ « valide »


def test_creation_sans_biographie(client, utilisateurs):
    assert lire(client, creer(client, utilisateurs["editeur"]))["biography"] == ""


def test_modification_gardee_ou_videe(client, utilisateurs):
    en_tetes = utilisateurs["editeur"]
    id_ = creer(client, en_tetes, biography=BIOGRAPHIE)

    assert modifier(client, en_tetes, id_, biography="Nouvelle.").status_code == 200
    assert lire(client, id_)["biography"] == "Nouvelle."

    # Sans biographie dans la requête : on garde celle qui est enregistrée.
    assert modifier(client, en_tetes, id_, family_name="Dupond").status_code == 200
    auteur = lire(client, id_)
    assert (auteur["family_name"], auteur["biography"]) == ("Dupond", "Nouvelle.")

    assert modifier(client, en_tetes, id_, biography="").status_code == 200
    assert lire(client, id_)["biography"] == ""


@pytest.mark.parametrize("biographie", ["x" * 10001, 12])
def test_biographie_refusee(client, utilisateurs, biographie):
    en_tetes = utilisateurs["editeur"]
    id_ = creer(client, en_tetes, biography=BIOGRAPHIE)
    assert modifier(client, en_tetes, id_, biography=biographie).status_code == 400
    assert client.post("/authors/", headers=en_tetes,
                       json={"first_name": "Zoé", "family_name": "Z", "biography": biographie}).status_code == 400
    assert lire(client, id_)["biography"] == BIOGRAPHIE


def test_dix_mille_caracteres_acceptes(client, utilisateurs):
    en_tetes = utilisateurs["editeur"]
    id_ = creer(client, en_tetes)
    assert modifier(client, en_tetes, id_, biography="x" * 10000).status_code == 200


@pytest.mark.parametrize("nom, attendu", [("lecteur", 403), ("contributeur", 403), (None, 401)])
def test_ecriture_reservee_aux_editeurs(client, utilisateurs, nom, attendu):
    id_ = creer(client, utilisateurs["editeur"], biography=BIOGRAPHIE)
    en_tetes = utilisateurs[nom] if nom else {}
    assert modifier(client, en_tetes, id_, biography="autre").status_code == attendu
    assert lire(client, id_)["biography"] == BIOGRAPHIE


def test_fusion(client, utilisateurs):
    editeur, gestionnaire = utilisateurs["editeur"], utilisateurs["gestionnaire"]
    garde = creer(client, editeur, first_name="Paul", family_name="Martin")
    fusionne = creer(client, editeur, biography="Bio de Jean")

    # L'auteur gardé n'a pas de biographie : il reprend celle de l'autre.
    assert client.post("/authors/merge/", headers=gestionnaire,
                       json={"id_keep": garde, "id_delete": fusionne}).status_code == 200
    assert lire(client, garde)["biography"] == "Bio de Jean"

    # Il en a une : il la garde.
    autre = creer(client, editeur, first_name="Luc", family_name="L", biography="Bio de Luc")
    client.post("/authors/merge/", headers=gestionnaire, json={"id_keep": garde, "id_delete": autre})
    assert lire(client, garde)["biography"] == "Bio de Jean"
