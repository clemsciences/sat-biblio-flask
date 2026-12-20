import { defineConfig, devices } from '@playwright/test'

// Ports par défaut : ceux du développement. E2E_API_PORT et E2E_WEB_PORT permettent de lancer
// les tests quand ces ports sont déjà pris (par exemple par un backend qui tourne).
const portApi = process.env.E2E_API_PORT || '5000'
const portWeb = process.env.E2E_WEB_PORT || '5173'
process.env.E2E_API_URL = `http://localhost:${portApi}`

export default defineConfig({
  testDir: './e2e',
  timeout: 15_000,
  retries: 0,
  // En CI, on garde aussi un rapport HTML, publié comme artefact du workflow.
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: `http://localhost:${portWeb}`,
    headless: true,
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
  // Lance automatiquement l'API factice puis le serveur Vite avant les tests.
  // En CI, on démarre toujours nos propres serveurs (reuseExistingServer: false).
  webServer: [
    {
      command: 'node e2e/mock-api-server.mjs',
      url: `http://localhost:${portApi}/health`,
      env: { MOCK_API_PORT: portApi },
      reuseExistingServer: !process.env.CI,
      timeout: 15_000,
    },
    {
      command: `npx vite --port ${portWeb} --strictPort`,
      url: `http://localhost:${portWeb}`,
      env: { VITE_APP_SITE_API_URL: `http://localhost:${portApi}/` },
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
    },
  ],
})
