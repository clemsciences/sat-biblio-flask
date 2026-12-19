# Ouvrages favoris — idée de fonctionnalité

*Statut : première version développée sur la branche `thematiques` (19 décembre 2026) ; choix validés le 19 décembre 2026.*

Voir aussi : [Recherches enregistrées](../recherches-enregistrees/idee-recherches-enregistrees.md),
une fonctionnalité du même genre.

## Objectif

De la même manière que pour les recherches enregistrées, permettre à un
**utilisateur connecté** de mettre des ouvrages en **favori**. Sa liste de
favoris lui permet de retrouver facilement les ouvrages qui l'intéressent.

## Concepts

### Favori

- Il relie **un utilisateur connecté** à **un ouvrage**.
- L'utilisateur peut ajouter ou retirer un ouvrage de ses favoris.
- L'utilisateur peut consulter la liste de ses favoris.

## Questions ouvertes

- Le favori porte-t-il sur l'**enregistrement** (l'exemplaire sur l'étagère) ou
  sur la **référence bibliographique** (l'ouvrage, quel que soit l'exemplaire) ?
  - Le favori porte sur l'enregistrement.
- Faut-il garder la **date d'ajout** du favori ?
  - Oui on garde la date d'ajout.
- Faut-il pouvoir ajouter une courte **note personnelle** à un favori ?
  - Oui on peut y associer un champ texte. C'est optionnel.
- Faut-il pouvoir ranger ses favoris dans des **listes** nommées ? Une liste
  partagée ressemblerait alors beaucoup à une
  [thématique](../thematiques/idee-thematiques.md).
  - Oui, cela aide pour les projets que l'on prépare.
- Les favoris restent-ils personnels, ou peut-on les partager ?
  - Pour le moment, c'est personnel;
- Où placer le bouton : dans la liste du catalogue, dans la fiche d'un ouvrage,
  ou dans les deux ?
  - Dans la fiche d'un ouvrage seulement.

## Choix faits pendant le développement (validés)

- **Droits** : tout utilisateur connecté, lecteurs compris.
- **Listes** : un favori peut être dans plusieurs listes. Supprimer une liste ne
  retire pas ses ouvrages des favoris.
- **Fiche de l'ouvrage** : le bouton ajoute ou retire le favori. Cocher une liste
  l'enregistre tout de suite ; la note s'enregistre avec son bouton.
- **Mes favoris** (menu « Mon profil ») : filtre par liste, création, changement
  de nom et suppression des listes, modification de la note.
