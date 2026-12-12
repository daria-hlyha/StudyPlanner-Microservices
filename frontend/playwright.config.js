
import { defineConfig } from '@playwright/test'

const FRONTEND_URL =
  process.env.TEST_FRONTEND_URL || 'http://localhost:5173'

const FRONTEND_COMMAND =
  process.env.TEST_FRONTEND_COMMAND ||
  'npm run dev -- --port 5173 --strictPort'

export default defineConfig({
  testDir: './tests',

  fullyParallel: false,
  workers: 1,
  retries: 0,

  timeout: 30000,

  expect: {
    timeout: 10000,
  },

  reporter: [
    ['list'],
    ['html', { open: 'never' }],
  ],

  use: {
    baseURL: FRONTEND_URL,
    browserName: 'chromium',
    headless: true,

    timezoneId: 'Europe/Kyiv',

    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },

  // Автоматичний запуск Frontend

  webServer: {
    command: FRONTEND_COMMAND,
    url: FRONTEND_URL,
    reuseExistingServer: true,
    timeout: 60000,
    stdout: 'pipe',
    stderr: 'pipe',
  },
})
