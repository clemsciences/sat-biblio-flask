# Projet : consulter les bulletins et mémoires de la SAT à l'aide d'un agent conversationnel
La SAT ou Société archéologique de Touraine est une société savante fondées en 1840. Elle a pour but l'analyse, la conservation et la valorisation du patrimoine et de l'histoire locale en Touraine.
Elle publie chaque année un bulletin qui reprend le contenu des conférences mensuelles et un mémoire qui aborde un thème spécifique.


## Les bulletins et les mémoires de la SAT

## Gallica
Les bulletins de la SAT ont été numérisés jusqu'en 2010 sur Gallica.
### Constitution du  
https://gallica.bnf.fr/ark:/12148/cb34429572f/date.item

###  Océrisation

Gallica a océrisé les textes des documents scannés.
La qualité du texte océrisé est plutôt bon, mais reste insuffisant en comparaison au texte initial.


## Apport des grands modèles de langues

### Correction des erreurs de transcription par l'agent

En appliquant des instructions fournies à un LLM, on obtient texte corrigé.
Cette tâche est assez lourde. Elle se fait à l'échelle du volume traité.

### Recherche d'information dans le corpus

L'idée est de demander en langue naturelle du contenu et de recevoir une réponse dans la même langue avec des citations précises du contenu.

### Reconnaissance des entités-nommées.

La SAT a déjà publié des tables de publication. Elle présente un dictionnaire de noms propres de personnes et de noms de lieux.
Il serait possible de reconstituer une telle table de publication et de comparer le résultat produit.

## Evaluation de la méthode utilisée

On appelle X l'image d'une page récupérée d'une édition de la SAT depuis Gallica.
On appelle A, la texte océrisée par Gallica.
On appelle B, le texte A corrigé par un LLM.
On appelle C, le texte retranscrit par un humain.

On va comparer le texte océrisé provenant de Gallica, le texte corrigé par un LLM et le texte retranscrit par un membre de la SAT.
La transcription ne s'intéresse qu'au texte produit et pas du tout à la structure de la page (transcription ALTO).
L'évaluation se portera sur un échantillon de quelques pages choisies au hasard par édition.


Concernant la recherche d'information par corpus, on peut mesurer la satisfaction des utilisateurs. On peut aussi évaluer objectivement la réponse données par le LLM.
Il faut investiguer pour voir comment on peut évaluer ça objectivement.

Enfin, concernant les entités-nommées, on peut comparer les tables de publication du passé avec ce qu'on obtiendrait en préparer par la même occasion une table de publication. 
Par ailleurs, il y a déjà une table des publications qui a été océrisée et nettoyée. Elle a pour URL https://github.com/clemsciences/sat-biblio-referencement.git#egg=sat-biblio-referencement.

## Analyse des résultats

Il faudra calculer le nombre de mots total dans A, B et C.
Il faudra calculer le nombre de caractères dans A, B et C. 

Il faudra voir les différentes métriques qui peuvent paraître intéressantes ici pour évaluer la réalité et l'utilité de la post-correction par LLM.
