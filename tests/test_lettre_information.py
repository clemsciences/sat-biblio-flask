"""Lettre d'information mensuelle : destinataires, contenu selon le droit, envoi et désinscription."""
import datetime
import re

import pytest
import requests
from flask_jwt_extended import create_access_token

from sat_biblio_server import mail
from sat_biblio_server.database import (db, DemandeBibliographiqueDB, EventEnum, LogEventDB, ThematiqueDB, UserDB)
from sat_biblio_server.database.lettre_information import activer_lettre
from sat_biblio_server.managers import lettre_information as li, notes_de_version
from sat_biblio_server.managers.notes_de_version import notes_du_mois
from sat_biblio_server.utils import UserRight

MOIS = "2026-11"
DATE = datetime.datetime(2026, 11, 15, 12)


@pytest.fixture(autouse=True)
def jour(monkeypatch):
    monkeypatch.setattr(li, "aujourd_hui", lambda: datetime.date(2026, 12, 1))


@pytest.fixture
def admin(app, utilisateurs):
    with app.app_context():
        jeton = create_access_token(identity="admin@test.local",
                                    additional_claims={"right": UserRight.administrateur.value, "id": 999})
    return {"Authorization": f"Bearer {jeton}"}


@pytest.fixture
def nouveautes(app, ouvrages):
    with app.app_context():
        for id_, date in ((ouvrages[0], DATE), (ouvrages[1], DATE - datetime.timedelta(days=30)), (9999, DATE)):
            db.session.add(LogEventDB(event_type=EventEnum.create, object_id=id_, event_datetime=date,
                                      table_name="Enregistrement2023"))
        db.session.add(ThematiqueDB(titre="Les moulins", date_creation=DATE))
        db.session.add(DemandeBibliographiqueDB(objet="Plan de 1750", texte_demande="Texte privé", date_creation=DATE))
        db.session.commit()
    return ouvrages


def cocher(app, utilisateurs, *noms):
    with app.app_context():
        for nom in noms:
            db.session.get(UserDB, utilisateurs.ids[nom]).lettre_information = True
        db.session.commit()


def envoyer(app, client, en_tetes, active=True, **data):
    with app.app_context(), mail.record_messages() as messages:
        activer_lettre(active)
        reponse = client.post("/newsletter/send/", json={"mois": MOIS, **data}, headers=en_tetes)
    return reponse, messages


def test_droits(client, utilisateurs, admin):
    url = f"/newsletter/recipients/{utilisateurs.ids['lecteur']}/"
    assert client.get("/newsletter/recipients/").status_code == 401
    assert client.get("/newsletter/recipients/", headers=utilisateurs["editeur"]).status_code == 403
    assert client.put(url, json={"destinataire": True}, headers=utilisateurs["gestionnaire"]).status_code == 403
    for action in ("preview", "send"):
        assert client.post(f"/newsletter/{action}/", json={"mois": MOIS},
                           headers=utilisateurs["editeur"]).status_code == 403
    assert client.put(url, json={"destinataire": "oui"}, headers=admin).status_code == 400
    assert client.put("/newsletter/recipients/9999/", json={"destinataire": True}, headers=admin).status_code == 404


def test_l_administrateur_coche_et_decoche(client, utilisateurs, admin):
    url = f"/newsletter/recipients/{utilisateurs.ids['lecteur']}/"

    def coches():
        liste = client.get("/newsletter/recipients/", headers=utilisateurs["gestionnaire"]).get_json()["destinataires"]
        return [d["first_name"] for d in liste if d["destinataire"]]

    assert coches() == []
    assert client.put(url, json={"destinataire": True}, headers=admin).status_code == 200
    assert coches() == ["Lecteur"]
    client.put(url, json={"destinataire": False}, headers=admin)
    assert coches() == []


@pytest.mark.parametrize("mois", [None, "", "2026-13", "2026-12", "2027-01", 202611])
def test_seulement_un_mois_termine(client, utilisateurs, mois):
    for action in ("preview", "send"):
        assert client.post(f"/newsletter/{action}/", json={"mois": mois},
                           headers=utilisateurs["gestionnaire"]).status_code == 400


def test_contenu_selon_le_droit(app, client, utilisateurs, nouveautes):
    cocher(app, utilisateurs, "lecteur", "contributeur")
    reponse, messages = envoyer(app, client, utilisateurs["gestionnaire"], versions="<b>Version</b> 2.1")
    assert reponse.get_json()["envoyes"] == 2
    par_adresse = {re.search(r"[\w.]+@test.local", str(m.recipients)).group(): m for m in messages}
    lecteur, contributeur = par_adresse["lecteur@test.local"].html, par_adresse["contributeur@test.local"].html
    for html in (lecteur, contributeur):
        assert "Les ponts de Tours" in html and f"/catalogue/lire/{nouveautes[0]}" in html
        assert "Le pont Wilson" not in html      # ajouté le mois précédent
        assert "&lt;b&gt;Version" in html
        assert "Texte privé" not in html
    assert "Les moulins" in contributeur and "Plan de 1750" in contributeur
    assert "Les moulins" not in lecteur and "Plan de 1750" not in lecteur
    assert par_adresse["lecteur@test.local"].subject == "SAT-Biblio : les nouveautés de novembre 2026"


def test_une_seule_lettre_par_mois(app, client, utilisateurs, nouveautes):
    cocher(app, utilisateurs, "lecteur")
    assert len(envoyer(app, client, utilisateurs["gestionnaire"])[1]) == 1
    assert len(envoyer(app, client, utilisateurs["gestionnaire"])[1]) == 0
    cocher(app, utilisateurs, "editeur")         # coché après coup : lui seul la reçoit
    assert len(envoyer(app, client, utilisateurs["gestionnaire"])[1]) == 1


def test_activation(client, utilisateurs, admin):
    url = "/newsletter/active/"
    assert client.get(url).status_code == 401
    assert client.put(url, json={"active": True}).status_code == 401
    for nom in ("lecteur", "contributeur", "editeur"):
        assert client.get(url, headers=utilisateurs[nom]).status_code == 403
        assert client.put(url, json={"active": True}, headers=utilisateurs[nom]).status_code == 403
    assert client.get(url, headers=admin).get_json()["active"] is False      # désactivé au départ
    for en_tetes in (utilisateurs["gestionnaire"], admin):
        for active in (True, False):
            assert client.put(url, json={"active": active}, headers=en_tetes).status_code == 200
            assert client.get(url, headers=en_tetes).get_json()["active"] is active
    for data in ({}, {"active": "non"}, {"active": 1}, [True]):
        assert client.put(url, json=data, headers=admin).status_code == 400


def test_rien_ne_part_si_l_envoi_est_desactive(app, client, utilisateurs, nouveautes):
    cocher(app, utilisateurs, "lecteur")
    reponse, messages = envoyer(app, client, utilisateurs["gestionnaire"], active=False)
    assert reponse.status_code == 409 and messages == []
    assert len(envoyer(app, client, utilisateurs["gestionnaire"])[1]) == 1


def test_un_echec_est_repris_sans_doublon(app, client, utilisateurs, nouveautes, monkeypatch):
    cocher(app, utilisateurs, "lecteur", "editeur")
    with monkeypatch.context() as m:
        m.setattr(li, "envoyer_lettre", lambda user, *a: user.email.startswith("lecteur"))
        resultat = envoyer(app, client, utilisateurs["gestionnaire"])[0].get_json()
    assert (resultat["success"], resultat["envoyes"], resultat["echecs"]) == (False, 1, 1)
    messages = envoyer(app, client, utilisateurs["gestionnaire"])[1]
    assert len(messages) == 1 and "editeur@test.local" in str(messages[0].recipients)


def test_rien_a_annoncer_ou_adresse_non_confirmee(app, client, utilisateurs):
    cocher(app, utilisateurs, "lecteur")
    assert envoyer(app, client, utilisateurs["gestionnaire"])[1] == []
    with app.app_context():
        db.session.get(UserDB, utilisateurs.ids["lecteur"]).confirmed = False
        db.session.commit()
    assert envoyer(app, client, utilisateurs["gestionnaire"], introduction="Bonjour")[1] == []


def test_apercu(app, client, utilisateurs, nouveautes):
    cocher(app, utilisateurs, "lecteur")
    with app.app_context(), mail.record_messages() as messages:
        apercu = client.post("/newsletter/preview/", json={"mois": MOIS}, headers=utilisateurs["gestionnaire"]).get_json()
    assert messages == []
    assert (apercu["a_envoyer"], apercu["deja_envoyes"], apercu["vide_lecteur"]) == (1, 0, False)
    assert "Les moulins" in apercu["html_contributeur"] and "Les moulins" not in apercu["html_lecteur"]


def test_desinscription(app, client, utilisateurs, nouveautes):
    cocher(app, utilisateurs, "lecteur")
    html = envoyer(app, client, utilisateurs["gestionnaire"])[1][0].html
    lien = re.search(r'href="([^"]*/newsletter/unsubscribe/[^"]*)"', html).group(1)

    def inscrit():
        with app.app_context():
            return db.session.get(UserDB, utilisateurs.ids["lecteur"]).lettre_information

    assert client.get(lien).status_code == 200 and inscrit()      # ouvrir le lien ne suffit pas
    assert "C'est fait" in client.post(lien).get_data(as_text=True) and not inscrit()
    assert client.post("/newsletter/unsubscribe/faux/").status_code == 404
    liste = client.get("/newsletter/recipients/", headers=utilisateurs["gestionnaire"]).get_json()["destinataires"]
    assert [d["first_name"] for d in liste if d["date_desinscription"]] == ["Lecteur"]


def test_texte_en_html():
    html = str(li.texte_en_html("Voir https://a.fr/x?a=1&b=2.\n  • <script>"))
    assert '<a href="https://a.fr/x?a=1&amp;b=2">' in html
    assert "<br>\n&nbsp;&nbsp;• &lt;script&gt;" in html


VERSIONS = [
    {"tag_name": "b", "published_at": "2026-11-20T10:00:00Z", "body": "# Titre\r\n- **gras** `code`\r\n"
                                                                     "    - [lien](https://a.fr)"},
    {"tag_name": "a", "name": "v1", "published_at": "2026-10-31T23:30:00Z", "body": "1"},   # le 1er à Tours
    {"tag_name": "c", "published_at": "2026-11-30T23:30:00Z", "body": "trop tard"},
    {"tag_name": "d", "published_at": "2026-11-21T10:00:00Z", "body": "brouillon", "draft": True}]


def test_notes_du_mois():
    assert notes_du_mois(VERSIONS, MOIS) == "v1\n1\n\nb\nTitre\n• gras code\n    • lien (https://a.fr)"
    assert notes_du_mois(VERSIONS, "2025-01") == ""


@pytest.fixture
def commande(app, monkeypatch):
    """Lance `flask lettre envoyer` comme le cron : hors de toute requête, sans accès à GitHub."""
    monkeypatch.setattr(notes_de_version, "telecharger_versions", lambda: VERSIONS)
    app.config.update(SERVER_NAME="api.test.local", PREFERRED_URL_SCHEME="https")

    def lancer(*options, active=True):
        with app.app_context(), mail.record_messages() as messages:
            activer_lettre(active)
            resultat = app.test_cli_runner().invoke(args=["lettre", "envoyer", *options])
        return resultat, messages
    return lancer


def test_commande(app, utilisateurs, nouveautes, commande):
    cocher(app, utilisateurs, "lecteur")
    resultat, messages = commande()
    assert resultat.exit_code == 0 and messages == []
    assert "lecteur@test.local" in resultat.output and "relancer avec --envoyer" in resultat.output
    resultat, messages = commande("--envoyer", active=False)
    assert resultat.exit_code == 0 and messages == [] and "désactivé" in resultat.output
    resultat, messages = commande("--envoyer")
    assert resultat.exit_code == 0, resultat.output
    assert [m.subject for m in messages] == ["SAT-Biblio : les nouveautés de novembre 2026"]
    assert "Les ponts de Tours" in messages[0].html and "gras code" in messages[0].html
    assert "https://api.test.local/newsletter/unsubscribe/" in messages[0].html
    assert commande("--envoyer")[1] == []


def test_commande_sans_github(app, utilisateurs, nouveautes, commande, monkeypatch):
    def panne():
        raise requests.ConnectionError
    cocher(app, utilisateurs, "lecteur")
    with monkeypatch.context() as m:
        m.setattr(notes_de_version, "telecharger_versions", panne)
        resultat, messages = commande("--envoyer")
    assert resultat.exit_code == 1 and messages == []
    assert len(commande("--envoyer")[1]) == 1       # repris le lendemain
