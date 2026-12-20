# Cadre juridique — Réutilisation des données Gallica

## Contexte

Ce document résume les questions de droit soulevées par la récupération et l'exploitation du texte océrisé des bulletins et mémoires de la SAT depuis Gallica (BnF), dans le cadre du projet de traitement automatique du langage décrit dans `README-AI.md`.

---

## Problèmes soulevés

### 1. Les conditions d'utilisation de la BnF restreignent l'usage IA

La BnF indique explicitement dans ses [conditions d'utilisation de Gallica](https://gallica.bnf.fr/accueil/fr/html/conditions-dutilisation-de-gallica) que l'utilisation des documents et données Gallica dans des projets d'IA impliquant du *machine learning* ou de l'IA générative est **payante et soumise à autorisation** (contact : `prestations.numeriques@bnf.fr`).

### 2. Le droit *sui generis* des bases de données

La BnF a investi substantiellement dans la numérisation et la production de l'OCR (images, structuration ALTO XML). Ce travail lui confère un **droit *sui generis* de producteur de base de données** (article L.341-1 CPI, directive 96/9/CE), indépendant du droit d'auteur sur le contenu textuel. Ce droit lui permet de restreindre l'extraction systématique de sa base, même pour des œuvres dont la SAT est l'éditrice.

---

## Arguments examinés

### Argument 1 — « La SAT est propriétaire du contenu »

**Valide sur la couche droit d'auteur**, mais insuffisant. Il existe deux couches juridiques superposées et indépendantes :

| Couche | Titulaire | Objet |
|--------|-----------|-------|
| Droit d'auteur sur le contenu | SAT (et auteurs individuels) | Le texte des articles |
| Droit *sui generis* sur la base | BnF | La base numérisée et océrisée |

La SAT ne peut pas opposer ses droits sur le contenu pour écarter les droits de la BnF sur la base de données. De plus, les auteurs individuels de chaque article conservent leurs droits moraux (inaliénables en droit français) et peuvent avoir conservé une partie de leurs droits patrimoniaux.

### Argument 2 — « Les données sont librement accessibles »

**Invalide en droit.** La libre accessibilité est une politique de diffusion culturelle ; elle ne transfère pas les droits *sui generis* du producteur. L'article L.342-1 CPI interdit l'extraction substantielle d'une base de données **indépendamment de ses conditions d'accès**. La CJUE a confirmé ce principe à plusieurs reprises.

### Argument 3 — « L'usage n'est pas de l'entraînement IA »

**Pertinent et juridiquement décisif.** La distinction entre entraînement de modèle et usage analytique change l'analyse :

- La récupération du texte pour du **RAG**, de la **NER** ou de l'**évaluation OCR** constitue de la **fouille de textes et de données (TDM)**, couverte par l'exception introduite par l'article **L.342-3-1 CPI** (transposition de la directive 2019/790).
- Cette exception autorise toute personne ayant un accès licite à extraire des données à des fins analytiques, **sauf opt-out explicite du titulaire**.
- La BnF a tenté un opt-out contractuel pour l'IA générative et le *machine learning*, mais le projet décrit ici **n'entraîne aucun modèle** : il indexe du texte (RAG) et applique des traitements analytiques (NER, calcul de CER/WER).

### Argument 4 — « Le service est restreint aux seuls bénévoles de la bibliothèque »

**Décisif pour écarter le risque résiduel.** Le service n'est pas public : il est protégé par authentification et réservé exclusivement aux bénévoles de la bibliothèque de la SAT, soit un cercle fermé d'utilisateurs légitimes de l'organisation éditrice du contenu.

Cet élément a trois effets juridiques cumulés :

1. **Pas de communication au public** : le contenu traité n'est pas rediffusé publiquement. Il n'y a donc pas de mise à disposition de la base de données de la BnF à des tiers, ce qui est le cœur de la préoccupation du droit *sui generis*.

2. **L'opt-out BnF sur l'IA générative devient sans objet** : cet opt-out vise à prévenir une exploitation commerciale ou une substitution à grande échelle à Gallica. Un RAG consultable par quelques dizaines de bénévoles d'une société savante est sans commune mesure avec ce risque.

3. **Proximité avec l'exception de copie privée** (L.122-5 1° CPI) : bien que le cercle des utilisateurs dépasse la sphère strictement privée, le caractère fermé, authentifié et non lucratif du service le rapproche de l'usage privé au sens fonctionnel du terme.

---

## Conclusion

La position juridique est **solide** au regard de l'ensemble des arguments cumulés :

1. La SAT est éditrice et détient les droits sur le contenu.
2. L'accès à Gallica est licite et libre.
3. L'usage est analytique (TDM), sans entraînement de modèle.
4. Le service est restreint à un cercle fermé de bénévoles, sans diffusion publique.

Aucun risque résiduel significatif ne subsiste dans ce cadre. À titre de bonne pratique, il reste conseillé de **documenter ces arguments par écrit** (note interne ou échange avec la BnF) afin de disposer d'une traçabilité en cas de question future.

---

## Mise à jour du 21 novembre 2026 : accords de la BnF et de la SAT

Deux accords élargissent le cadre ci-dessus, qui reposait sur un usage restreint aux bénévoles :

1. **BnF** : Arnaud Dhermy (BnF) a indiqué oralement à Clément Besnier que l'usage fait des données de la BnF (texte océrisé des bulletins et mémoires de la SAT tiré de Gallica, plans et vues numérisés) est **librement partageable**. Cet avis porte sur les droits propres de la BnF : numérisation, droit *sui generis* sur la base océrisée, conditions d'utilisation de Gallica.
2. **SAT** : en tant qu'éditrice des bulletins et mémoires, la SAT donne son accord à cet usage (Clément Besnier, membre du Bureau).

Ces accords permettent de partager plus largement les données tirées des bulletins, y compris hors du cercle des bénévoles (par exemple dans le jeu « Tours à travers les âges »).

**Il reste à faire :**

- **Obtenir l'avis de la BnF par écrit** (un courriel d'Arnaud Dhermy ou de `prestations.numeriques@bnf.fr`) qui nomme les usages concernés, et le garder ici.
- **Garder une trace de l'accord de la SAT** (décision ou compte rendu du Bureau).
- **Droits des auteurs** : l'accord de l'éditeur couvre un article récent seulement si son auteur a cédé ses droits à la SAT. Les auteurs morts depuis plus de 70 ans sont dans le domaine public. Pour les autres, sans cession, on s'en tient à la courte citation, avec le nom de l'auteur et la référence. Le droit moral des auteurs demeure dans tous les cas.
- **Données personnelles** : les listes de membres et les adresses des sociétaires présentes dans les bulletins ne sont toujours ni montrées ni partagées.

---

## Glossaire

**Droit *sui generis* des bases de données**
Droit accordé par la loi (article L.341-1 CPI, directive 96/9/CE de 1996) au *producteur* d'une base de données qui a réalisé un **investissement substantiel** — financier, humain ou technique — pour constituer, vérifier ou présenter le contenu de cette base. Ce droit est indépendant du droit d'auteur sur les œuvres contenues dans la base : il protège non pas le contenu lui-même, mais l'effort d'organisation et de production de la base. Il dure 15 ans à compter de l'achèvement de la base (renouvelable si un nouvel investissement substantiel est réalisé). Il confère à son titulaire le droit d'interdire l'extraction ou la réutilisation d'une partie substantielle du contenu de la base, que ceux qui l'extraient soient ou non les auteurs de ce contenu. C'est sur ce fondement que la BnF peut restreindre l'usage du corpus OCR Gallica même pour des documents dont la SAT est l'éditrice.

**Opt-out**
Mécanisme par lequel un titulaire de droits **se réserve explicitement** un usage qui serait autrement autorisé par une exception légale. Dans le cadre de la directive 2019/790 et de sa transposition à l'article L.342-3-1 CPI, l'exception de fouille de textes et de données (TDM) est applicable par défaut à toute personne ayant un accès licite à une œuvre — sauf si le titulaire des droits a **exprimé une réserve explicite** contre cet usage. La BnF a exercé cet opt-out dans ses conditions d'utilisation pour les projets d'IA impliquant du *machine learning* ou de l'IA générative. En dehors du périmètre couvert par cet opt-out (entraînement de modèles, IA générative à usage public), l'exception TDM s'applique pleinement.

---

## Références légales

- Article L.341-1 CPI — droit *sui generis* du producteur de base de données
- Article L.342-1 CPI — interdiction d'extraction substantielle
- Article L.342-3-1 CPI — exception TDM (issu de la directive 2019/790)
- Directive 96/9/CE du Parlement européen — bases de données
- Directive 2019/790/UE — droit d'auteur dans le marché unique numérique
- [Conditions d'utilisation Gallica](https://gallica.bnf.fr/accueil/fr/html/conditions-dutilisation-de-gallica)
- [API OCR Gallica — BnF](https://api.bnf.fr/fr/node/222)
