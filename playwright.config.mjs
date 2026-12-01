import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: 'tests/browser',
  use: {
    browserName: 'chromium',
    channel: process.env.CHECKOUT_COMPASS_BROWSER_CHANNEL,
    baseURL: 'http://127.0.0.1:4173',
  },
  webServer: {
    command: 'python -m http.server 4173 --bind 127.0.0.1 --directory dist',
    url: 'http://127.0.0.1:4173',
    timeout: 15_000,
  },
});
