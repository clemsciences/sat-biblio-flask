# Demandes bibliographiques — idée de fonctionnalité

*Statut : première version développée sur la branche `thematiques` (19 décembre 2026) ; choix validés le 19 décembre 2026.*

Voir aussi : [Thématiques](idee-thematiques.md).

## Objectif

Quand on reçoit une demande d'informations et qu'on y répond, on peut
l'enregistrer comme une **demande bibliographique**. Cela garde une trace des
recherches faites pour le public et montre quelles thématiques intéressent.

## Concepts

### Demande bibliographique

- Elle est enregistrée quand on reçoit une demande d'informations et qu'on y
  répond.
- On peut lui associer **des enregistrements** (les ouvrages utilisés pour
  répondre).
- On peut l'associer à **une ou plusieurs thématiques**, pour montrer que ces
  thématiques intéressent.

### Association entre une demande et une thématique

- Elle a une **date d'association**.

## Schéma des relations

```
Demande bibliographique ──< s'appuie sur >── Enregistrement   (plusieurs à plusieurs)
Demande bibliographique ──< intéresse >── Thématique          (plusieurs à plusieurs, avec date d'association)
```

## Questions ouvertes

- Quelles informations garder sur la demande : date de réception, date de
  réponse, objet, texte de la demande, texte de la réponse, canal (courriel,
  sur place, téléphone) ?
  - Oui tout ça.
- Faut-il garder les coordonnées du demandeur ? Si oui, il faudra en tenir
  compte pour le RGPD : durée de conservation, accès restreint.
  - Le but n'est pas de conserver à qui on a fait l'aide, mais de savoir qu'une telle aide a été faite.
- Faut-il enregistrer le bénévole qui a répondu, et celui qui a fait
  l'association avec la thématique ?
  - Oui, on enregistre le bénévole.
- Faut-il un statut (reçue, en cours, répondue) pour suivre les demandes qui
  n'ont pas encore de réponse ?
  - On peut rajouter un statut. Ca reste optionnel.
- Peut-on joindre des fichiers à une demande, comme pour les notes des
  thématiques ?
  - Oui on peut joindre des fichiers.
- Qui peut voir les demandes ? Probablement seulement les personnes connectées.
  - Les personnes qui sont au-dessus du niveau "lecteur".
- Faut-il compter les demandes par thématique pour savoir lesquelles intéressent
  le plus ?
  - On aura une vue statistique sur les demandes, mais ça ne sera pas fait dans un premier temps.

## Choix faits pendant le développement (validés)

- **Champs** : objet (obligatoire), dates de réception et de réponse, canal,
  statut facultatif, texte de la demande, texte de la réponse. Le formulaire
  rappelle de ne saisir ni le nom ni les coordonnées du demandeur.
- **Canaux** : courriel, téléphone, sur place, courrier, autre.
- **Statuts** : reçue, en cours, répondue, ou aucun.
- **Bénévole** : celui qui saisit la demande est proposé par défaut comme
  bénévole qui a répondu ; on peut en choisir un autre. La personne qui a saisi
  la demande et celle qui a fait chaque lien avec une thématique sont gardées.
- **Droits** : tout contributeur peut modifier une demande ; seuls la personne
  qui l'a saisie et les gestionnaires peuvent la supprimer.
- **Liste** : recherche dans l'objet et les textes, filtres par statut et par
  thématique.
