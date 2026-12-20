// Parcours des pages ajoutées pour les bénévoles : thématiques, demandes bibliographiques,
// favoris et listes de favoris. L'API est simulée dans chaque test (page.route) ; un jeton
// factice, non signé, suffit au front pour se croire connecté.
import { test, expect } from '@playwright/test'

// Même adresse que VITE_APP_SITE_API_URL ; E2E_API_URL permet de lancer les tests sur un autre port.
const API = (process.env.E2E_API_URL || 'http://localhost:5000').replace(/\/$/, '')
const DROITS = { lecteur: 1, contributeur: 2 }

function jetonFactice() {
  const encoder = (objet) => Buffer.from(JSON.stringify(objet)).toString('base64url')
  const exp = Math.floor(Date.now() / 1000) + 3600
  return `${encoder({ alg: 'none' })}.${encoder({ exp, right: 2, id: 1 })}.signature`
}

async function connecter(page, droit) {
  const etat = {
    connected: true,
    connectionInfo: {
      token: jetonFactice(), email: 'camille@test.local', first_name: 'Camille', family_name: 'Test',
      right: DROITS[droit], id: 1,
    },
  }
  await page.addInitScript((valeur) => window.localStorage.setItem('vuex', valeur), JSON.stringify(etat))
}

// Répond `donnees` (au format json_result) à une requête de l'API.
async function simuler(page, chemin, donnees, { methode = 'GET', statut = 200 } = {}) {
  await page.route(`${API}${chemin}`, (route) => {
    if (route.request().method() !== methode) return route.fallback()
    return route.fulfill({ status: statut, json: { success: statut < 400, message: '', ...donnees } })
  })
}

const LISTE = {
  id: 4, nom: 'Exposition des ponts', description: 'Printemps 2027', date_creation: '2026-12-19T10:00:00',
  n_favoris: 1,
}
const FAVORI = {
  id: 11, id_enregistrement: 101, note: 'à montrer', date_ajout: '2026-12-19T10:00:00', listes: [],
  enregistrement: { id: 101, cote: 'A 1', titre: 'Le pont Wilson', auteurs: 'Jean Dupont', annee: '1900' },
}

test.describe('Accès aux nouvelles pages', () => {
  for (const chemin of ['/mes-favoris', '/mes-listes-de-favoris', '/thematiques', '/demandes-bibliographiques']) {
    test(`${chemin} demande d'être connecté`, async ({ page }) => {
      await page.goto(chemin)
      await expect(page).toHaveURL(/connexion/)
    })
  }

  test('un lecteur n\'a pas accès aux thématiques', async ({ page }) => {
    await connecter(page, 'lecteur')
    await page.goto('/thematiques')
    await expect(page).toHaveURL(/connexion/)
  })

  test('le menu Mon profil mène aux favoris et aux listes de favoris', async ({ page }) => {
    await connecter(page, 'lecteur')
    await page.goto('/')
    await page.getByRole('button', { name: 'Mon profil' }).click()
    await expect(page.getByRole('menuitem', { name: 'Mes favoris' })).toBeVisible()
    await page.getByRole('menuitem', { name: 'Mes listes de favoris' }).click()
    await expect(page).toHaveURL(/\/mes-listes-de-favoris$/)
  })
})

test.describe('Listes de favoris', () => {
  test.beforeEach(async ({ page }) => {
    await connecter(page, 'lecteur')
    await simuler(page, '/listes-favoris/', { listes: [LISTE] })
    await simuler(page, '/favoris/', { favoris: [FAVORI] })
    await simuler(page, '/listes-favoris/4/?tri=*', { liste: LISTE, favoris: [FAVORI] })
  })

  test('créer une liste ouvre sa page', async ({ page }) => {
    await simuler(page, '/listes-favoris/', { liste: { ...LISTE, id: 4 } }, { methode: 'POST', statut: 201 })
    await page.goto('/mes-listes-de-favoris')
    await expect(page.getByRole('link', { name: 'Exposition des ponts' })).toBeVisible()
    await page.getByLabel('Nom de la nouvelle liste').fill('Exposition des ponts')
    await page.getByRole('button', { name: 'Créer' }).click()
    await expect(page).toHaveURL(/\/mes-listes-de-favoris\/4$/)
    await expect(page.getByRole('heading', { name: 'Exposition des ponts' })).toBeVisible()
    await expect(page.getByText('Printemps 2027')).toBeVisible()
    await expect(page.getByText('Le pont Wilson')).toBeVisible()
  })

  test('exporter la liste en PDF télécharge un fichier', async ({ page }) => {
    await page.route(`${API}/listes-favoris/4/export/**`, (route) =>
      route.fulfill({ status: 200, contentType: 'application/pdf', body: '%PDF-1.4 test' }))
    await page.goto('/mes-listes-de-favoris/4')
    await page.getByLabel('Inclure mes notes dans le PDF').check()
    const [requete] = await Promise.all([
      page.waitForRequest((r) => r.url().includes('/listes-favoris/4/export/')),
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Exporter en PDF' }).click(),
    ])
    const parametres = new URL(requete.url()).searchParams
    expect(parametres.get('format')).toBe('pdf')
    expect(parametres.get('notes')).toBe('1')
  })
})

test.describe('Demandes bibliographiques', () => {
  test('cliquer sur une demande de la liste l\'ouvre', async ({ page }) => {
    await connecter(page, 'contributeur')
    await simuler(page, '/thematiques/*', { thematiques: [] })
    await simuler(page, '/benevoles/', { benevoles: [{ id: 1, nom: 'Camille Test' }] })
    await simuler(page, '/demandes-bibliographiques/*', {
      demandes: [{ id: 7, objet: 'Moulins du Cher', date_reception: '2026-12-01', canal: 'courriel', statut: '',
        benevole: { id: 1, nom: 'Camille Test' }, thematiques: [] }],
    })
    await simuler(page, '/demandes-bibliographiques/7/', {
      demande: { id: 7, objet: 'Moulins du Cher', texte_demande: '', texte_reponse: '', canal: 'courriel',
        statut: '', date_reception: '2026-12-01', date_reponse: null, benevole: { id: 1, nom: 'Camille Test' },
        createur: 'Camille Test', date_creation: '2026-12-19T10:00:00', date_derniere_modification: null,
        enregistrements: [], thematiques: [], fichiers: [], peut_supprimer: true },
    })
    await page.goto('/demandes-bibliographiques')
    await page.getByRole('cell', { name: 'Moulins du Cher' }).click()
    await expect(page).toHaveURL(/\/demandes-bibliographiques\/7$/)
    await expect(page.getByLabel('Objet')).toHaveValue('Moulins du Cher')
  })
})
