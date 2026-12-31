"""
« Auteurs tels qu'ils sont mentionnés dans le livre » (authors_form) : enregistré par toutes les saisies.
"""
import pytest

from sat_biblio_server.database import db, Enregistrement2023DB, ReferenceBibliographiqueLivre2023DB

REFERENCE = dict(auteurs=[{"value": 1}], titre="T", lieu_edition="", editeur="E", annee="", nb_page="", description="")
COMPLET = dict(cote="D 1", publication_annee="", annee_entree="", nb_exemplaire_supp=0, provenance="",
               aide_a_la_recherche="", titre="T", lieu_edition="", editeur="", nb_page="", reference_description="",
               authors=[{"value": 1}])


def mention(app, id_reference):
    with app.app_context():
        return db.session.get(ReferenceBibliographiqueLivre2023DB, id_reference).authors_form


def reference_de(app, id_enregistrement):
    with app.app_context():
        return db.session.get(Enregistrement2023DB, id_enregistrement).id_reference


@pytest.mark.parametrize("envoi, attendu", [({"authors_form": "J. D."}, "J. D."), ({"authors_form": None}, ""), ({}, "")])
def test_creation(app, client, utilisateurs, ouvrages, envoi, attendu):
    en_tetes = utilisateurs["editeur"]
    reponse = client.post("/book-references/", headers=en_tetes, json={**REFERENCE, **envoi})
    assert reponse.status_code == 201
    assert mention(app, reponse.get_json()["id"]) == attendu
    reponse = client.post("/book-records-with-reference/", headers=en_tetes, json={**COMPLET, **envoi})
    assert reponse.status_code == 201
    assert mention(app, reference_de(app, reponse.get_json()["id"])) == attendu


@pytest.mark.parametrize("envoi, attendu", [({"authors_form": "J. D."}, "J. D."), ({"authors_form": ""}, ""),
                                            ({"authors_form": None}, ""), ({}, "Jean Dupont")])
def test_modification(app, client, utilisateurs, ouvrages, envoi, attendu):
    en_tetes = utilisateurs["editeur"]
    references = [reference_de(app, id_) for id_ in ouvrages[:2]]
    reponse = client.put(f"/book-references/{references[0]}/", headers=en_tetes, json={**REFERENCE, **envoi})
    assert reponse.status_code == 200
    reponse = client.put(f"/book-records-with-reference/{ouvrages[1]}/", headers=en_tetes, json={**COMPLET, **envoi})
    assert reponse.status_code == 200
    assert [mention(app, id_) for id_ in references] == [attendu, attendu]
