# Thématiques — idée de fonctionnalité

*Statut : première version développée sur la branche `thematiques` (19 décembre 2026) ; choix validés le 19 décembre 2026.*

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

## Choix faits pendant le développement (validés)

- **Modifier une thématique** (titre, description, bénévoles, ouvrages) : ses
  bénévoles et les gestionnaires. Les autres contributeurs la lisent et y
  écrivent des notes.
- **Supprimer une thématique** : gestionnaires seulement. Ses notes et leurs
  fichiers sont supprimés avec elle.
- **Notes** (question restée ouverte) : tout contributeur en écrit ; seuls leur
  auteur et les gestionnaires les modifient ou les suppriment. La date de
  modification est affichée, mais il n'y a pas d'historique des versions.
- **Fichiers** : tout contributeur peut joindre un fichier à une note ; seuls la
  personne qui l'a ajouté et les gestionnaires peuvent le supprimer. Le format est
  vérifié sur le contenu du fichier, pas seulement sur l'extension.
- **Stockage** : pour l'instant dans un dossier du serveur, réglé par
  `FICHIERS_JOINTS_DIR`. Pour passer au NAS, il suffira de monter le partage et
  d'y faire pointer ce réglage.
- **Ajout d'un ouvrage** : depuis la page de la thématique (recherche par titre ou
  par cote) ou depuis la fiche de l'ouvrage. La date et l'auteur de l'ajout sont
  gardés.
- **Reprise des fonds privés** : la branche `fonds-prives` n'est pas encore
  fusionnée dans `vue3`. J'ai donc repris le fonctionnement des notes sans
  partager le code. Les deux branches ajoutent chacune une migration après
  `7b2e4c91d5a3` : à leur fusion, il faudra lancer `flask db merge`.

## Voir aussi

- [Demandes bibliographiques](idee-demandes-bibliographiques.md) : une demande
  peut être associée à une thématique pour montrer qu'elle intéresse.
