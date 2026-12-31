"""
Construit le corpus indexable des bulletins et mémoires de la SAT.

Lit les textes océrisés du dépôt privé ``sat-bulletins`` (cloné dans
``textes/``, ou dans le dossier donné par ``SAT_BULLETINS_TEXTES`` ou
``--textes``) et écrit un document JSON par page dans
``index/pages.jsonl``, prêt à être poussé dans Meilisearch par
``index_meilisearch.py``. Le fichier ``index/entites.json`` récapitule les
vedettes repérées et leur fréquence : il alimente l'autocomplétion et permet de
contrôler la qualité du repérage.

Les noms et adresses des listes de membres sont masqués au passage
(``anonymiser_membres.py``) : le dépôt privé garde le texte intégral, l'index
ne le contient jamais (cf. RIGHTS.md).

Utilisation :
    python build_corpus.py                 # tout le corpus
    python build_corpus.py --limite 3      # les trois premiers fascicules
"""
import argparse
import collections
import glob
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from indexation.entites import Gazetteer, PERSONNE, LIEU, SUJET
from indexation.metadonnees import lire_metadonnees
from indexation.pages import lire_fascicule
from indexation.periodes import analyser
from indexation.vues import (ancres_confirmees, ancres_depuis_evaluations, ancres_depuis_pagination, fusionner,
                              interpoler)
from anonymiser_membres import masquer_pages

RACINE = os.path.dirname(os.path.abspath(__file__))
TEXTES = os.environ.get("SAT_BULLETINS_TEXTES") or os.path.join(RACINE, "textes")
SORTIE = os.path.join(RACINE, "index")
TABLE_2004 = os.path.join(RACINE, os.pardir, "sat_biblio_server", "static",
                          "publication_table_2004.db")

# Au-delà, la liste des millésimes cités devient du bruit (tables, index).
_ANNEES_MAX = 40


def documents_du_fascicule(chemin: str, gazetteer: Gazetteer, textes: str = TEXTES) -> list[dict]:
    """Documents Meilisearch d'un fascicule, un par page océrisée."""
    base = os.path.basename(chemin)[:-len(".txt")]
    pages = lire_fascicule(chemin, transformer=masquer_pages)
    fascicule = lire_metadonnees(chemin, [p.texte for p in pages[:3]])

    # Vues confirmées par les éditeurs d'abord, puis pagination Gallica, à défaut évaluations.
    autres = ancres_depuis_pagination(
        os.path.join(textes, "pagination", f"{fascicule.ark}.json"),
        [p.numero_imprime for p in pages])
    if not autres:
        autres = ancres_depuis_evaluations(
            os.path.join(textes, "tests", f"{base}-evaluation.md"),
            [p.texte for p in pages])
    ancres = fusionner(ancres_confirmees(os.path.join(textes, "vues", f"{base}.json")), autres)
    vues = interpoler(ancres, len(pages))

    documents = []
    for page, (vue, vue_exacte) in zip(pages, vues):
        entites = gazetteer.reperer(page.texte)
        chrono = analyser(page.texte, fascicule.annee)
        documents.append({
            "id": f"{fascicule.ark}-{page.ordre:04d}",
            "ark": fascicule.ark,
            "annee": fascicule.annee,
            "type_publication": fascicule.type_publication,
            "titre_fascicule": fascicule.titre_fascicule,
            "tome": fascicule.tome,
            "trimestre": fascicule.trimestre,
            "serie": fascicule.serie,
            "ordre_ocr": page.ordre,
            "nb_pages_fascicule": len(pages),
            "numero_page": page.numero_imprime,
            "numero_page_affiche": page.numero_affiche,
            "numero_page_estime": page.numero_estime,
            "vue_gallica": vue,
            "vue_exacte": vue_exacte,
            "texte": page.texte,
            "personnes": entites[PERSONNE],
            "lieux": entites[LIEU],
            "sujets": entites[SUJET],
            "siecles": chrono.siecles,
            "annees_citees": chrono.annees[:_ANNEES_MAX],
            "periodes": chrono.periodes,
            "periode_debut": chrono.debut,
            "periode_fin": chrono.fin,
        })
    return documents


def main() -> int:
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("--limite", type=int, default=0,
                         help="nombre de fascicules à traiter (0 = tous)")
    parseur.add_argument("--textes", default=TEXTES, help="dossier des textes océrisés")
    parseur.add_argument("--sortie", default=SORTIE, help="dossier des fichiers produits")
    parseur.add_argument("--table-2004", default=TABLE_2004,
                         help="base de la table de publication 2004 (gazetteer)")
    args = parseur.parse_args()

    if not os.path.exists(args.table_2004):
        print(f"Gazetteer absent : {args.table_2004}\n"
              f"Générez-le avec sat_biblio_referencement."
              f"scripts.populate_table_publication_2004.generate_publication_table_2004",
              file=sys.stderr)
        return 1

    gazetteer = Gazetteer.charger(args.table_2004)
    print(f"Gazetteer : {len(gazetteer.entrees)} formes")

    chemins = sorted(glob.glob(os.path.join(args.textes, "*.txt")))
    if not chemins:
        print(f"Aucun texte dans {args.textes} : clonez le dépôt privé sat-bulletins "
              f"dans gallica/textes ou indiquez son dossier (SAT_BULLETINS_TEXTES, --textes).",
              file=sys.stderr)
        return 1
    if args.limite:
        chemins = chemins[:args.limite]

    os.makedirs(args.sortie, exist_ok=True)
    chemin_pages = os.path.join(args.sortie, "pages.jsonl")
    frequences = {PERSONNE: collections.Counter(), LIEU: collections.Counter(),
                  SUJET: collections.Counter()}
    nb_pages = nb_vues = 0
    depart = time.time()

    with open(chemin_pages, "w", encoding="utf-8") as sortie:
        for i, chemin in enumerate(chemins, start=1):
            documents = documents_du_fascicule(chemin, gazetteer, args.textes)
            for document in documents:
                sortie.write(json.dumps(document, ensure_ascii=False) + "\n")
                frequences[PERSONNE].update(document["personnes"])
                frequences[LIEU].update(document["lieux"])
                frequences[SUJET].update(document["sujets"])
                nb_vues += document["vue_gallica"] is not None
            nb_pages += len(documents)
            print(f"  [{i}/{len(chemins)}] {os.path.basename(chemin):32s} "
                  f"{len(documents):4d} pages", flush=True)

    entites = [{"id": f"{type_}-{i}", "libelle": libelle, "type": type_, "frequence": n}
               for type_, compteur in frequences.items()
               for i, (libelle, n) in enumerate(compteur.most_common())]
    chemin_entites = os.path.join(args.sortie, "entites.json")
    with open(chemin_entites, "w", encoding="utf-8") as sortie:
        json.dump(entites, sortie, ensure_ascii=False, indent=1)

    print(f"\n{nb_pages} pages écrites dans {chemin_pages} en {time.time() - depart:.0f}s")
    print(f"{nb_vues} pages ({nb_vues / max(1, nb_pages):.0%}) reliées à une vue Gallica")
    print(f"{len(entites)} entités distinctes dans {chemin_entites}")
    for type_, compteur in frequences.items():
        print(f"  {type_:9s} {len(compteur):5d} distinctes — "
              f"top : {', '.join(l for l, _ in compteur.most_common(5))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
