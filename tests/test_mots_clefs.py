"""
Mots-clefs de l'aide à la recherche : découpage, filtre du catalogue, liste et enregistrement.
"""
import json

import pytest

from sat_biblio_server.data.mots_clefs import decouper, nettoyer
from sat_biblio_server.database import db, Enregistrement2023DB, LogEventDB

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


def fusionner(client, en_tetes, garder, fusionnes):
    return client.post("/book-records/keywords/merge/", headers=en_tetes, json=dict(garder=garder, fusionner=fusionnes))


def textes(app, ids):
    with app.app_context():
        return [db.session.get(Enregistrement2023DB, id_).aide_a_la_recherche for id_ in ids]


def test_fusion(app, client, utilisateurs, ouvrages):
    avant = ["HISTOIRE  Touraine  histoire", "Histoire;histoire de l'Art", "Histoires,Tours"]
    with app.app_context():
        for id_, texte in zip(ouvrages, avant):
            db.session.get(Enregistrement2023DB, id_).aide_a_la_recherche = texte
        db.session.commit()
    reponse = fusionner(client, utilisateurs["gestionnaire"], "histoire", ["HISTOIRE", "Histoire", "histoire"])
    assert reponse.status_code == 200
    assert reponse.get_json()["n_enregistrements"] == 2
    # seules les formes demandées changent, sans doublon ; la troisième notice n'est pas touchée
    assert textes(app, ouvrages) == ["histoire Touraine", "histoire  histoire de l'Art", "Histoires,Tours"]
    with app.app_context():
        evenement = LogEventDB.query.one()
        assert evenement.event_owner_id == utilisateurs.ids["gestionnaire"]
        assert json.loads(evenement.values) == dict(
            action="merge_keywords", garder="histoire", fusionnes=["HISTOIRE", "Histoire"],
            anciens={str(ouvrages[0]): avant[0], str(ouvrages[1]): avant[1]})


def test_fusion_convertit_un_compose(app, client, utilisateurs, ouvrages):
    with app.app_context():
        for id_, texte in zip(ouvrages, ("Touraine  vie rurale", "vie rurale  langue populaire", "vie rurale")):
            db.session.get(Enregistrement2023DB, id_).aide_a_la_recherche = texte
        db.session.commit()
    assert fusionner(client, utilisateurs["gestionnaire"], "vie-rurale", ["vie rurale"]).status_code == 200
    # une espace dès qu'il ne reste plus de composé sans tiret ; « vie rurale » seul est lu comme deux mots-clefs
    assert textes(app, ouvrages) == ["Touraine vie-rurale", "vie-rurale  langue populaire", "vie rurale"]


@pytest.mark.parametrize("garder, fusionnes, statut", [
    ("", ["Médecine"], 400),
    ("vie, mort", ["Médecine"], 400),
    ("vie mort", ["Médecine"], 400),
    ("Médecine", ["Médecine"], 400),
    ("Médecine", [], 400),
    ("Médecine", "HISTOIRE", 400),
    ("Médecine", ["médecine"], 404),        # forme exacte : « médecine » n'est pas employé
])
def test_fusion_refusee(app, client, utilisateurs, indexes, garder, fusionnes, statut):
    avant = textes(app, indexes)
    assert fusionner(client, utilisateurs["gestionnaire"], garder, fusionnes).status_code == statut
    assert textes(app, indexes) == avant


def test_fusion_reservee_aux_gestionnaires(app, client, utilisateurs, indexes):
    avant = textes(app, indexes)
    for en_tetes in (utilisateurs["editeur"], {}):
        assert fusionner(client, en_tetes, "Tours", ["Touraine"]).status_code == 403
    assert textes(app, indexes) == avant
