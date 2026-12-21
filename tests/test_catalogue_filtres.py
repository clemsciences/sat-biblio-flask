"""
Filtres combinés du catalogue (/book-records-with-reference/).

Le titre et l'auteur portent tous deux sur la référence. Combinés, ils joignaient deux
fois la même table, et SQLite refusait la requête (« ambiguous column name »).
"""
import pytest

from sat_biblio_server.database import db, Author2023DB, ReferenceBibliographiqueLivre2023DB, Enregistrement2023DB


@pytest.fixture
def catalogue(app, ouvrages):
    """Les trois ouvrages de Jean Dupont, plus deux autres.

    - « Le pont de pierre », de Marie Martin : même mot dans le titre, autre auteur ;
    - « Tours et ses ponts », de Martin Durand et Marie Martin : deux auteurs qui
      répondent tous deux à la recherche « Mart ».
    """
    with app.app_context():
        martin = Author2023DB(first_name="Marie", family_name="Martin")
        durand = Author2023DB(first_name="Martin", family_name="Durand")
        for cote, titre, auteurs, editeur in (("D 4", "Le pont de pierre", [martin], "Arrault"),
                                              ("E 5", "Tours et ses ponts", [durand, martin], "Mame")):
            reference = ReferenceBibliographiqueLivre2023DB(titre=titre, annee="1950", editeur=editeur,
                                                            lieu_edition="Tours",
                                                            authors_form=", ".join(a.family_name for a in auteurs))
            reference.authors.extend(auteurs)
            db.session.add(reference)
            db.session.commit()
            db.session.add(Enregistrement2023DB(id_reference=reference.id, cote=cote))
            db.session.commit()


def lister(client, **filtres):
    reponse = client.get("/book-records-with-reference/", query_string={"page": 1, "size": 20, **filtres})
    assert reponse.status_code == 200, reponse.get_data(as_text=True)
    donnees = reponse.get_json()
    return sorted(e["cote"] for e in donnees["enregistrements"]), donnees["filtered_total"]


def compter(client, **filtres):
    reponse = client.get("/book-records-with-reference/count/", query_string=filtres)
    assert reponse.status_code == 200, reponse.get_data(as_text=True)
    return reponse.get_json()["filtered_total"]


def test_titre_et_auteur_combines(client, catalogue):
    assert lister(client, titre="pont", author="Dupont") == (["A 1", "B 2"], 2)
    assert lister(client, titre="pont", author="Martin") == (["D 4", "E 5"], 2)
    assert compter(client, titre="pont", author="Dupont") == 2


def test_titre_et_auteur_sans_resultat(client, catalogue):
    assert lister(client, titre="Amboise", author="Martin") == ([], 0)
    assert compter(client, titre="Amboise", author="Martin") == 0


def test_chaque_filtre_seul_reste_inchange(client, catalogue):
    assert lister(client, titre="pont") == (["A 1", "B 2", "D 4", "E 5"], 4)
    assert lister(client, author="Dupont") == (["A 1", "B 2", "C 3"], 3)


def test_ouvrage_a_plusieurs_auteurs_compte_une_fois(client, catalogue):
    # « Mart » désigne les deux auteurs de « Tours et ses ponts » : l'exemplaire ne doit
    # apparaître et n'être compté qu'une fois.
    assert lister(client, author="Mart") == (["D 4", "E 5"], 2)
    assert compter(client, author="Mart") == 2


def test_titre_auteur_et_autres_filtres_avec_tri(client, catalogue):
    filtres = {"titre": "pont", "author": "Mart", "editeur": "mame", "lieu_publication": "Tours",
               "annee_publication_mode": "after", "annee_publication_year": "1900"}
    assert lister(client, **filtres) == (["E 5"], 1)
    assert lister(client, sortBy="editeur", sortDesc="true", **filtres) == (["E 5"], 1)
    assert compter(client, **filtres) == 1
