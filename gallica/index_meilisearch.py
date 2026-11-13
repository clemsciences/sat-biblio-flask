"""
Pousse le corpus produit par ``build_corpus.py`` dans Meilisearch.

Deux index sont alimentés :

* ``bulletins_pages`` — une page océrisée par document, avec ses entités et ses
  repères chronologiques ;
* ``bulletins_entites`` — les vedettes repérées et leur fréquence, pour
  l'autocomplétion des facettes.

Le script est idempotent : la clé primaire est ``id``, une réexécution met les
documents à jour au lieu d'en créer de nouveaux.

Utilisation :
    MEILI_URL=http://127.0.0.1:7700 MEILI_MASTER_KEY=… python index_meilisearch.py
    python index_meilisearch.py --purger      # vide les index avant de charger
"""
import argparse
import json
import os
import sys
import time

import requests

RACINE = os.path.dirname(os.path.abspath(__file__))
INDEX_PAGES = "bulletins_pages"
INDEX_ENTITES = "bulletins_entites"
LOT = 2000

REGLAGES_PAGES = {
    "searchableAttributes": ["texte", "titre_fascicule", "personnes", "lieux", "sujets"],
    "filterableAttributes": ["ark", "annee", "type_publication", "personnes", "lieux",
                             "sujets", "siecles", "periodes", "periode_debut",
                             "periode_fin", "annees_citees", "ordre_ocr", "numero_page"],
    "sortableAttributes": ["annee", "ordre_ocr"],
    "displayedAttributes": ["*"],
    "rankingRules": ["words", "typo", "proximity", "attribute", "sort", "exactness"],
    # Le corpus est océrisé : la tolérance aux fautes est ici une fonctionnalité,
    # pas un pis-aller. Elle rattrape « Sainl-Martin » ou « Cæsarodunum ».
    "typoTolerance": {
        "enabled": True,
        "minWordSizeForTypos": {"oneTypo": 4, "twoTypos": 8},
    },
    "faceting": {"maxValuesPerFacet": 300},
    "pagination": {"maxTotalHits": 5000},
    "synonyms": {
        "st": ["saint"], "ste": ["sainte"], "sainl": ["saint"],
        "mgr": ["monseigneur"], "abbe": ["abbé"],
    },
    "stopWords": ["le", "la", "les", "de", "des", "du", "un", "une", "et", "en", "au",
                  "aux", "dans", "par", "pour", "sur", "qui", "que", "est", "il", "elle"],
}

REGLAGES_ENTITES = {
    "searchableAttributes": ["libelle"],
    "filterableAttributes": ["type"],
    "sortableAttributes": ["frequence"],
    "rankingRules": ["words", "typo", "proximity", "attribute", "sort", "exactness"],
}


class Meili:
    """Client HTTP minimal : Meilisearch n'expose ici que quelques routes."""

    def __init__(self, url: str, cle: str):
        self.url = url.rstrip("/")
        self.entetes = {"Authorization": f"Bearer {cle}"} if cle else {}

    def _appel(self, methode: str, chemin: str, **kwargs) -> dict:
        reponse = requests.request(methode, f"{self.url}{chemin}",
                                   headers=self.entetes, timeout=120, **kwargs)
        if reponse.status_code >= 400:
            raise RuntimeError(f"{methode} {chemin} -> {reponse.status_code} {reponse.text[:400]}")
        return reponse.json() if reponse.content else {}

    def creer_index(self, nom: str):
        try:
            self._appel("POST", "/indexes", json={"uid": nom, "primaryKey": "id"})
        except RuntimeError as exc:
            if "index_already_exists" not in str(exc):
                raise

    def purger(self, nom: str):
        self.attendre(self._appel("DELETE", f"/indexes/{nom}/documents"))

    def regler(self, nom: str, reglages: dict):
        self.attendre(self._appel("PATCH", f"/indexes/{nom}/settings", json=reglages))

    def ajouter(self, nom: str, documents: list[dict]) -> int:
        return self._appel("POST", f"/indexes/{nom}/documents", json=documents)["taskUid"]

    def attendre(self, tache, timeout: float = 1800):
        """Bloque jusqu'à la fin d'une tâche ; Meilisearch indexe en asynchrone."""
        uid = tache["taskUid"] if isinstance(tache, dict) else tache
        limite = time.time() + timeout
        while time.time() < limite:
            etat = self._appel("GET", f"/tasks/{uid}")
            if etat["status"] in ("succeeded", "failed", "canceled"):
                if etat["status"] != "succeeded":
                    raise RuntimeError(f"tâche {uid} {etat['status']} : {etat.get('error')}")
                return etat
            time.sleep(0.5)
        raise TimeoutError(f"tâche {uid} toujours en cours après {timeout}s")

    def nb_documents(self, nom: str) -> int:
        return self._appel("GET", f"/indexes/{nom}/stats")["numberOfDocuments"]


def _lots(chemin: str, taille: int):
    lot = []
    with open(chemin, encoding="utf-8") as fichier:
        for ligne in fichier:
            lot.append(json.loads(ligne))
            if len(lot) >= taille:
                yield lot
                lot = []
    if lot:
        yield lot


def main() -> int:
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--url", default=os.environ.get("MEILI_URL", "http://127.0.0.1:7700"))
    parseur.add_argument("--cle", default=os.environ.get("MEILI_MASTER_KEY", ""))
    parseur.add_argument("--index", default=os.path.join(RACINE, "index"))
    parseur.add_argument("--purger", action="store_true",
                         help="vide les index avant de charger")
    args = parseur.parse_args()

    chemin_pages = os.path.join(args.index, "pages.jsonl")
    chemin_entites = os.path.join(args.index, "entites.json")
    if not os.path.exists(chemin_pages):
        print(f"{chemin_pages} absent : lancez d'abord build_corpus.py", file=sys.stderr)
        return 1

    meili = Meili(args.url, args.cle)
    print(f"Meilisearch : {meili._appel('GET', '/health')} sur {args.url}")

    for nom, reglages in ((INDEX_PAGES, REGLAGES_PAGES), (INDEX_ENTITES, REGLAGES_ENTITES)):
        meili.creer_index(nom)
        if args.purger:
            meili.purger(nom)
        meili.regler(nom, reglages)
        print(f"  index {nom} : réglages appliqués")

    depart = time.time()
    taches = []
    for i, lot in enumerate(_lots(chemin_pages, LOT), start=1):
        taches.append(meili.ajouter(INDEX_PAGES, lot))
        print(f"  lot {i} envoyé ({len(lot)} pages)", flush=True)
    with open(chemin_entites, encoding="utf-8") as fichier:
        taches.append(meili.ajouter(INDEX_ENTITES, json.load(fichier)))

    print("Indexation en cours…")
    for tache in taches:
        meili.attendre(tache)

    print(f"\n{meili.nb_documents(INDEX_PAGES)} pages et "
          f"{meili.nb_documents(INDEX_ENTITES)} entités indexées "
          f"en {time.time() - depart:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
