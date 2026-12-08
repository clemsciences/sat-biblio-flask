# Recherche plein texte dans les bulletins

Ce document décrit la chaîne qui rend le corpus océrisé de `textes/` consultable
depuis l'interface web de sat-biblio, avec des facettes de toponymes, de
personnes et de périodes historiques, des liens de vérification vers Gallica et
des citations prêtes à l'emploi.

Le service est **réservé aux bénévoles authentifiés** : toutes les routes de
l'API exigent une connexion et Meilisearch n'est joignable que depuis le
serveur. C'est l'un des fondements de l'analyse juridique du projet, voir
[`RIGHTS.md`](RIGHTS.md).

## Vue d'ensemble

```
textes/*.txt ──► build_corpus.py ──► index/pages.jsonl ──► index_meilisearch.py ──► Meilisearch
                                     index/entites.json                                  ▲
                                                                                         │
                       navigateur ──► /bulletins/… (Flask, authentifié) ──────────────────┘
```

Chiffres du corpus au 18 août 2026 : **131 fascicules, 28 138 pages**, 82 Mo de
JSONL, indexation complète en moins d'une minute.

## 1. Construire le corpus

Le texte des bulletins n'est pas dans ce dépôt : il vit dans le dépôt privé
`clemsciences/sat-bulletins`, à cloner dans `gallica/textes/` (ou ailleurs, avec
`SAT_BULLETINS_TEXTES=/chemin` ou `--textes /chemin`). Ce dépôt garde le texte
intégral ; `build_corpus.py` masque au passage les noms et adresses des listes
de membres (`<membre/>`, `<adresse/>`, cf. `anonymiser_membres.py`), si bien que
l'index n'en contient jamais.

```bash
git clone git@github.com:clemsciences/sat-bulletins.git gallica/textes
cd gallica
python build_corpus.py                 # tout le corpus (≈ 70 s)
python build_corpus.py --limite 3      # les trois premiers fascicules
```

Le script produit un document par page dans `index/pages.jsonl` :

| Champ | Contenu |
|---|---|
| `id`, `ark`, `annee` | identité du fascicule et de la page (`{ark}-{ordre:04d}`) |
| `ordre_ocr` | rang de la page **parmi les vues océrisées non vides** |
| `numero_page`, `numero_page_affiche` | numéro imprimé, en chiffres arabes ou romains |
| `numero_page_estime` | vrai si le numéro est déduit des pages voisines |
| `vue_gallica`, `vue_exacte` | numéro de vue Gallica quand il est connu |
| `personnes`, `lieux`, `sujets` | vedettes repérées par le gazetteer |
| `siecles`, `periodes`, `periode_debut`, `periode_fin` | repères chronologiques |

Le gazetteer vient de la **table de publication 2004** de la SAT
(`sat-biblio-referencement`). La base est générée une fois :

```python
from sat_biblio_referencement.scripts.populate_table_publication_2004 import (
    generate_publication_table_2004)
generate_publication_table_2004("sat_biblio_server/static/publication_table_2004.db")
```

Elle est complétée par les communes d'Indre-et-Loire et quelques toponymes
extérieurs (`indexation/data/`).

### Ce que le repérage sait faire — et ne sait pas faire

* Une vedette n'est retenue que si le premier mot porte une majuscule. Un
  patronyme n'est accepté que composé en capitales (« Léon MADAMET ») ou précédé
  d'un titre ou d'une particule (« M. », « l'abbé », « de ») : « la Chambre des
  avoués » ne devient pas une personne.
* Le patronyme seul est étiqueté du seul patronyme : plusieurs Boucher ont écrit
  dans les bulletins, la vedette exacte de la table 2004 ne peut pas leur être
  attribuée sans liage d'entités.
* Les siècles sont lus malgré l'océrisation (`xvnc`, `xvme`, `xvn°` → xviie,
  xviiie), et les millésimes sont bornés par l'année de publication.

## 2. Indexer

```bash
docker compose up -d meilisearch
MEILI_MASTER_KEY=… python index_meilisearch.py           # ≈ 25 s
MEILI_MASTER_KEY=… python index_meilisearch.py --purger  # après un changement de schéma
```

Deux index : `bulletins_pages` (les pages) et `bulletins_entites`
(l'autocomplétion). La tolérance aux coquilles de Meilisearch est ici une
fonctionnalité et non un pis-aller : elle rattrape le bruit océrique résiduel
(`Sainl-Martin` trouve `Saint-Martin`).

## 3. Consulter

| Route de l'API | Rôle |
|---|---|
| `GET /bulletins/recherche/` | recherche, filtres, facettes, extraits surlignés |
| `GET /bulletins/fascicules/` | liste des fascicules indexés |
| `GET /bulletins/<ark>/pages/<ordre>/` | page entière, citation, liens Gallica |
| `GET /bulletins/suggestions/` | autocomplétion des entités |

Côté interface : `/bulletins/recherche` et `/bulletins/:ark/page/:ordre`
(composants dans `sat-biblio-interface/src/components/bulletins/`).

## 4. Limite connue : le numéro de vue Gallica

`fetch_bulletins.py` n'a conservé que les vues porteuses de texte. L'`ordre_ocr`
dérive donc du numéro de vue Gallica, et l'écart croît le long du volume (sur
1883 : 1 vue d'écart à l'ordre 44, 9 à l'ordre 325).

Les ancres disponibles hors ligne sont les vues confirmées par les éditeurs dans
le lecteur des bulletins (`textes/vues/{base}.json`, prioritaires) et les
transcriptions humaines des documents `textes/tests/*-evaluation.md` : entre
deux ancres la vue est
interpolée, ailleurs elle reste inconnue et l'interface propose alors le lien du
fascicule en le signalant, plutôt qu'un lien de vue faux.

Pour obtenir la correspondance exacte partout, il suffirait d'une requête au
service `Pagination` de Gallica par fascicule (131 requêtes) déposée en
`textes/pagination/{ark}.json` au format `{"vues": [{"vue": 45, "numero": 37}, …]}` :
`indexation/vues.py` l'exploite déjà, sans autre modification.

## 5. Déploiement

* **Docker** : service `meilisearch` de `docker-compose.yml`, exposé sur
  `127.0.0.1:7700` seulement.
* **Production** : `ansible-playbook -i inventory.ini deploy-meilisearch.yaml -k -K`
  (binaire + unité systemd + clé maître). La clé de l'application se met dans
  `sat_biblio_server/config/meili_key`, comme les autres secrets.
* `index/` n'est pas versionné : c'est un artefact reconstructible.
