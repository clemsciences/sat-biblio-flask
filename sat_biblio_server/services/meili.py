"""
Accès à Meilisearch, moteur de recherche plein texte des bulletins océrisés.

Le corpus océrisé est réservé aux bénévoles authentifiés (cf.
``gallica/RIGHTS.md``) : le navigateur n'interroge jamais Meilisearch
directement et ne reçoit aucune clé. Toutes les requêtes passent par l'API,
derrière les décorateurs d'authentification habituels.

Le client est volontairement minimal — quelques routes REST — pour éviter une
dépendance supplémentaire : ``requests`` est déjà utilisé par ailleurs.

Configuration (``MEILI_URL`` et ``MEILI_KEY`` dans la configuration Flask) :
en développement, les valeurs par défaut visent le conteneur de
``docker-compose.yml``.
"""
import requests
from flask import current_app

INDEX_PAGES = "bulletins_pages"
INDEX_ENTITES = "bulletins_entites"

_DELAI = 15


class MeiliIndisponible(RuntimeError):
    """Le moteur de recherche ne répond pas : la fonctionnalité est hors service."""


def _base() -> tuple[str, dict]:
    url = current_app.config.get("MEILI_URL", "http://127.0.0.1:7700").rstrip("/")
    cle = current_app.config.get("MEILI_KEY", "")
    return url, ({"Authorization": f"Bearer {cle}"} if cle else {})


def _appel(methode: str, chemin: str, **kwargs) -> dict:
    url, entetes = _base()
    try:
        reponse = requests.request(methode, f"{url}{chemin}", headers=entetes,
                                   timeout=_DELAI, **kwargs)
    except requests.RequestException as exc:
        raise MeiliIndisponible(str(exc)) from exc
    if reponse.status_code == 404:
        return {}
    if reponse.status_code >= 400:
        raise MeiliIndisponible(f"{chemin} -> {reponse.status_code} {reponse.text[:200]}")
    return reponse.json() if reponse.content else {}


def disponible() -> bool:
    """Vrai si le moteur répond ; sert à renvoyer un 503 explicite."""
    try:
        return _appel("GET", "/health").get("status") == "available"
    except MeiliIndisponible:
        return False


def rechercher(index: str, corps: dict) -> dict:
    """Recherche brute dans un index."""
    return _appel("POST", f"/indexes/{index}/search", json=corps)


def document(index: str, identifiant: str) -> dict | None:
    """Un document par son identifiant, ou None s'il n'existe pas."""
    return _appel("GET", f"/indexes/{index}/documents/{identifiant}") or None


def echapper(valeur: str) -> str:
    """Met une valeur entre guillemets pour l'expression de filtre Meilisearch."""
    return '"' + str(valeur).replace("\\", "\\\\").replace('"', '\\"') + '"'
