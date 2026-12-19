# Recherches enregistrées — idée de fonctionnalité

*Statut : première version développée sur la branche `thematiques` (19 décembre 2026) ; choix validés le 19 décembre 2026.*

## Objectif

Permettre à un **utilisateur connecté** d'enregistrer une recherche faite dans le
catalogue. Sa liste de recherches enregistrées lui permet de retrouver
facilement ce qui l'intéresse.

## Concepts

### Recherche enregistrée

- Elle appartient à **un utilisateur connecté**.
- Elle garde **les critères d'une recherche faite dans le catalogue**.
- On peut la relancer depuis la liste des recherches de l'utilisateur.

## Ce qui existe déjà

La page du catalogue (`/catalogue`,
`sat-biblio-interface/src/components/enregistrement_complet/ListeEnregistrementComplet.vue`)
écrit déjà tous ses critères dans les paramètres de l'URL : cote, titre,
auteur, mots-clefs, lieu de publication, éditeur, filtres sur les années,
page et tri. Elle les relit au chargement.

Enregistrer une recherche pourrait donc revenir à garder ces paramètres. La
relancer reviendrait à ouvrir `/catalogue` avec ces mêmes paramètres.

## Questions ouvertes

- Faut-il donner un **nom** à la recherche, et garder sa **date de création** ?
  - On peut, c'est optionnel;
- Faut-il garder la page et le tri, ou seulement les critères de recherche ?
  - Oui, il faut garder les trois.
- Une recherche est-elle personnelle, ou peut-on la partager avec d'autres
  bénévoles ?
  - Pour le moment, c'est personnel.
- Que faire des filtres réservés aux administrateurs (date de dernière
  modification) si la recherche est partagée ou si l'utilisateur perd ce droit ?
  - On cache le champ s'il n'y a plus le droit de l'utiliser.
- Faut-il signaler les nouveaux résultats depuis la dernière fois que la
  recherche a été lancée ?
  - Non, on ne signale rien spécifiquement.
- Une recherche enregistrée pourrait-elle servir de point de départ à une
  [thématique](../thematiques/idee-thematiques.md) ?
  - Pour le moment, non.

## Choix faits pendant le développement (validés)

- **Droits** : tout utilisateur connecté, lecteurs compris.
- **Enregistrement** : bouton « Enregistrer cette recherche » dans le catalogue,
  avec un nom facultatif. On garde les critères, la page et le tri.
- **Relancer** : la page « Mes recherches » (menu « Mon profil ») rouvre le
  catalogue avec les mêmes réglages. Le filtre réservé aux administrateurs est
  retiré si l'utilisateur ne l'est plus.
- Les recherches se renomment et se suppriment depuis « Mes recherches ».

## Voir aussi

- [Ouvrages favoris](../favoris/idee-favoris.md) : une fonctionnalité du même
  genre, pour garder des ouvrages plutôt que des recherches.
