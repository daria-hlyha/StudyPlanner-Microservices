
import { defineConfig } from '@playwright/test'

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
    baseURL: 'http://localhost:5173',
    browserName: 'chromium',
    headless: true,

    timezoneId: 'Europe/Kyiv',

    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },

  // Автоматичний запуск Frontend

  webServer: {
    command: 'npm run dev -- --port 5173 --strictPort',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 60000,
    stdout: 'pipe',
    stderr: 'pipe',
  },
})
