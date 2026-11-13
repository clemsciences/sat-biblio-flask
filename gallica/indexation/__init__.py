"""
Chaîne d'indexation du corpus océrisé des bulletins et mémoires de la SAT.

Le corpus vit dans ``gallica/textes/`` sous la forme d'un fichier par fascicule,
**une ligne par vue océrisée non vide** (cf. ``fetch_bulletins.py``). Ce paquet
transforme ces fichiers en documents page par page, enrichis des entités nommées
et des périodes historiques, prêts à être poussés dans Meilisearch.

Point d'entrée : ``gallica/build_corpus.py``.
"""

PACKDIR = __path__[0]
