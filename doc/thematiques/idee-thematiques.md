# Thématiques — idée de fonctionnalité

*Statut : idée, non implémentée (noté le 13 décembre 2026).*

## Objectif

Aider à indexer les ouvrages de la Bibliothèque historique de Touraine (BHT) en
ajoutant une notion de **thématique**.

Une thématique regroupe des ouvrages selon la vision proposée par un ou plusieurs
bénévoles. C'est une lecture du fonds par des personnes, pas une classification
imposée.

## Concepts

### Thématique

- Elle est proposée par **un ou plusieurs bénévoles**.
- Elle regroupe **plusieurs enregistrements** (exemplaires physiques de la
  bibliothèque).
- Elle a une **date de création**.
- On peut lui associer **plusieurs notes**.

### Note

- Elle a un **auteur**, qui est un bénévole.
- Elle a un **timestamp**.
- Elle a un **contenu textuel**.
- On peut lui associer des **images et d'autres fichiers multimédias**.

### Fichier joint (image ou autre média)

- Il est rattaché à une note.
- Son ajout est suivi par un **timestamp** et le **bénévole** qui l'a ajouté.

## Schéma des relations

```
Bénévole ──< propose >── Thématique        (plusieurs à plusieurs)
Thématique ──< regroupe >── Enregistrement  (plusieurs à plusieurs)
Thématique 1 ──── * Note
Note * ──── 1 Bénévole (auteur)
Note 1 ──── * Fichier
Fichier * ──── 1 Bénévole (ajouté par)
```

## Questions ouvertes

- La relation se fait-elle avec les enregistrements (exemplaires) seulement, ou
  aussi avec les références bibliographiques ?
  - Seulement avec les enregistrements.
- Un ouvrage peut-il appartenir à plusieurs thématiques ? (On suppose que oui.)
  - Oui
- Qui peut créer une thématique, ajouter une note ou joindre un fichier ? Quel
  niveau de droit (contributeur, éditeur…) ?
  - Un contributeur et au-dessus.
- Les thématiques et les notes sont-elles publiques ou réservées aux personnes
  connectées ?
  - Pour le moment, on limite ça aux contributeurs et au-dessus.
- Une note peut-elle être modifiée ou supprimée ? Faut-il garder un historique ?
- Les fichiers peuvent-ils aussi être joints directement à la thématique, sans
  passer par une note ?
  - Il faut passer une note quand même.
- Quels types de fichiers et quelle taille maximale accepter, et où les stocker ?
  - Fichiers JPG, PNG, PDF, XLSX, DOCX, DOC, XLS. La taille maximale est de 3 Mo.
  - Les fichiers devront être stockés sur le NAS, pas sur le serveur actuel. 
  - On discutera plus tard de la manière de stocker les fichiers sur le NAS et comment y accéder.
- Peut-on réutiliser le mécanisme des notes et des images du module des fonds
  privés ?
  - Oui on peut.

## Voir aussi

- [Demandes bibliographiques](idee-demandes-bibliographiques.md) : une demande
  peut être associée à une thématique pour montrer qu'elle intéresse.
