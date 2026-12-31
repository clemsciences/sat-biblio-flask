"""
Mots-clefs de l'aide à la recherche : découpage, filtre du catalogue, liste et enregistrement.
"""
import pytest

from sat_biblio_server.data.mots_clefs import decouper, nettoyer
from sat_biblio_server.database import db, Enregistrement2023DB

LISTES = ["/book-records/", "/book-records-with-reference/"]


@pytest.fixture
def indexes(app, ouvrages):
    """Mots-clefs de B 2, A 1 et C 3."""
    with app.app_context():
        for id_, texte in zip(ouvrages, ("Touraine  Joué-lès-Tours", "histoire de l'Art,  Médecine", "HISTOIRE MA 100%")):
            db.session.get(Enregistrement2023DB, id_).aide_a_la_recherche = texte
        db.session.commit()
    return ouvrages


def test_nettoyer():
    # une espace sépare, les composés ont des tirets
    assert decouper("Touraine vie-quotidienne  ") == ["Touraine", "vie-quotidienne"]
    assert nettoyer(" Touraine château Touraine ") == "Touraine château"
    # notices pas encore converties : le composé garde son espace, donc le texte garde deux espaces
    assert decouper("Géographie historique  France") == ["Géographie historique", "France"]
    assert nettoyer("Géographie historique,France;France") == "Géographie historique  France"
    # sans composé, le texte passe à une espace
    assert nettoyer(" Touraine ;Amboise,  touraine   vie\u00a0 rurale,") == "Touraine Amboise touraine vie rurale"
    assert nettoyer(None) == ""


@pytest.mark.parametrize("url", LISTES)
@pytest.mark.parametrize("saisie, cotes", [
    ("medecine", ["A 1"]),                    # sans accents ni casse
    ("histoire", ["A 1", "C 3"]),
    ("touraine joue les tours", ["B 2"]),     # une seule espace entre deux mots-clefs
    ("tours, Touraine", ["B 2"]),             # dans n'importe quel ordre
    ("tour", ["B 2"]),                        # début de mot
    ("ouraine", []),
    ('"HISTOIRE"', ["C 3"]),                  # mot-clef entier, sous sa forme exacte
    ('"histoire"', []),
    ('"Joué-lès-Tours" tour', ["B 2"]),
    ('"MA"', ["C 3"]),
    ("%", ["A 1", "B 2", "C 3"]),             # pas de joker : rien à chercher
    ("100%", ["C 3"]),
    ("Touraine Médecine", []),
])
def test_filtre(client, indexes, url, saisie, cotes):
    reponse = client.get(url, query_string={"mot_clef": saisie, "page": 1, "size": 10}).get_json()
    assert [e["cote"] for e in reponse["enregistrements"]] == cotes
    assert reponse["filtered_total"] == len(cotes)


def test_liste_montre_chaque_variante(app, client, ouvrages):
    with app.app_context():
        for id_, texte in zip(ouvrages, ("histoire  histoire de l'Art", "histoire Medecine", "HISTOIRE médecine Médecine")):
            db.session.get(Enregistrement2023DB, id_).aide_a_la_recherche = texte
        db.session.commit()
    mots = {m["text"]: m["count"] for m in client.get("/book-records/keywords/").get_json()["keywords"]}
    assert mots == {"histoire": 2, "HISTOIRE": 1, "histoire de l'Art": 1, "Medecine": 1, "médecine": 1, "Médecine": 1}


def test_enregistrement_nettoye(app, client, utilisateurs, ouvrages):
    reponse = client.put(f"/book-records/{ouvrages[0]}/", headers=utilisateurs["editeur"],
                         json={"aide_a_la_recherche": "Touraine, Amboise;Touraine"})
    assert reponse.status_code == 200
    donnees = dict(cote="B 2", publication_annee="1900", annee_entree="", nb_exemplaire_supp=0, provenance="",
                   aide_a_la_recherche="Loches;Tours", titre="T", lieu_edition="", editeur="", nb_page="",
                   reference_description="", authors=[{"value": 1}])
    reponse = client.put(f"/book-records-with-reference/{ouvrages[1]}/", headers=utilisateurs["editeur"], json=donnees)
    assert reponse.status_code == 200, reponse.get_json()
    with app.app_context():
        assert db.session.get(Enregistrement2023DB, ouvrages[0]).aide_a_la_recherche == "Touraine Amboise"
        assert db.session.get(Enregistrement2023DB, ouvrages[1]).aide_a_la_recherche == "Loches Tours"
