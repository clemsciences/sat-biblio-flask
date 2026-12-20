# Tests — sat-biblio-interface

## Prérequis

- Node.js installé, dépendances à jour (`npm install`)
- Pour les tests E2E : rien d'autre, Playwright démarre une fausse API (`e2e/mock-api-server.mjs`) et Vite

---

## Tests unitaires (Vitest)

Couvrent les services purs et le store Vuex, sans navigateur ni backend.

| Fichier | Ce qui est testé |
|---|---|
| `src/services/__tests__/authentication.spec.js` | `isValidJwt` — validité et expiration du JWT |
| `src/services/__tests__/rights.spec.js` | `canContribute`, `canEdit`, `canManage`, `isAdmin`, `getRightString` |
| `src/__tests__/store.spec.js` | Mutations `connect`/`disconnect`, getters `getUserRight`, `isAdmin`, `canContribute` |

### Tests de composants

Ils montent un composant avec `@vue/test-utils` et remplacent `@/services/api` par des fonctions
simulées (`vi.mock`) : aucun appel réseau. `src/components/__tests__/monter.js` fournit le montage
(BootstrapVueNext, store, `$route` et `$router` factices) et les réponses simulées `reponse()` / `echec()`.

| Fichier | Ce qui est testé |
|---|---|
| `ListeDemandes.spec.js` | Liste des demandes, ouverture au clic sur une ligne, filtre par thématique venu de l'adresse |
| `DemandesEtRecherches.spec.js` | Formulaire de demande (création, modification, lien à une thématique) ; Mes recherches (lien vers le catalogue, filtres réservés aux administrateurs, suppression) |
| `Thematiques.spec.js` | Recherche d'ouvrage par cote ou par titre, page d'une thématique selon les droits, liens d'un ouvrage |
| `FichiersJoints.spec.js` | Refus au-delà de 3 Mo, envoi, NAS indisponible, message d'un téléchargement refusé, suppression confirmée |
| `BoutonFavori.spec.js` | Ajout et retrait d'un favori, listes cochées, création de liste depuis la fiche |
| `ListesFavoris.spec.js` | Mes favoris, Mes listes de favoris, page d'une liste (tri, ajout, retrait, exports Excel et PDF, suppression) |

### Commandes

```bash
# Mode watch (relance à chaque sauvegarde)
npm run test

# Exécution unique
npm run test:run

# Rapport de couverture
npm run test:coverage
```

---

## Tests E2E (Playwright)

Pilotent un vrai navigateur Chromium contre l'application. Le serveur Vite est démarré automatiquement par Playwright si aucune instance ne tourne déjà.

L'API est remplacée par `e2e/mock-api-server.mjs` (réponses vides) ; les tests qui ont besoin de
données les simulent eux-mêmes avec `page.route`.

`e2e/espace-benevoles.spec.js` vérifie les pages des bénévoles : connexion exigée, thématiques
refusées au lecteur, menu Mon profil, création d'une liste de favoris, export PDF, ouverture d'une
demande bibliographique. La connexion est simulée par un jeton factice placé dans le `localStorage`.

`e2e/navigation.spec.js` vérifie :
- Chargement de la page d'accueil
- Accessibilité des listes publiques (enregistrements, auteurs)
- Affichage de la page de connexion
- Redirection vers `/connexion` depuis une route protégée
- Comportement à la connexion avec des identifiants invalides

### Commandes

```bash
# Lancer tous les tests E2E
npm run test:e2e

# Un seul fichier
npx playwright test e2e/navigation.spec.js

# Si les ports 5000 ou 5173 sont déjà pris (backend de développement lancé, par exemple)
E2E_API_PORT=5057 E2E_WEB_PORT=5174 npm run test:e2e

# Mode UI — timeline, snapshots DOM, logs réseau
npx playwright test --ui

# Voir le navigateur s'exécuter
npx playwright test --headed

# Déboguer pas à pas (Playwright Inspector)
npx playwright test e2e/navigation.spec.js --debug

# Générer un test depuis le navigateur
npx playwright codegen http://localhost:5173
```

### Artefacts en cas d'échec

Playwright enregistre automatiquement une capture d'écran et une vidéo dans `test-results/` quand un test échoue.

---

## Tests de l'API (pytest)

Dans `tests/`, à la racine du dépôt. Chaque test tourne sur une base SQLite jetable, dans un dossier
temporaire ; `tests/conftest.py` refuse de démarrer si la base n'y est pas. Les fichiers joints vont
dans un dossier temporaire, et les tests SFTP utilisent un petit serveur SFTP local
(`tests/serveur_sftp.py`) : le NAS n'est jamais contacté.

| Fichier | Ce qui est testé |
|---|---|
| `test_thematiques.py` | Droits (contributeur, bénévole de la thématique, gestionnaire), ouvrages, notes, liens |
| `test_demandes_bibliographiques.py` | Création, consultation et modification par leur auteur, filtres, liens |
| `test_fichiers_joints.py` | Types et tailles refusés, droits, suppression en cascade, NAS indisponible (503), stockage SFTP |
| `test_espace_personnel.py` | Recherches enregistrées, favoris, listes de favoris, exports Excel et PDF |
| `test_migration.py` | La migration monte, redescend, et correspond aux modèles |

```bash
# Depuis la racine du dépôt
pip install -e ".[test]"
pytest
```

La configuration de développement lit ses secrets dans `sat_biblio_server/config/` ; en CI, des
fichiers factices sont créés avant de lancer les tests.
