import {defineConfig, devices} from '@playwright/test';

const API_PORT = 8011;
const WEB_PORT = 4173;
const WEB_ORIGIN = `http://127.0.0.1:${WEB_PORT}`;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['line'], ['html', {open: 'never'}]] : 'line',
  globalTeardown: './e2e/global-teardown.ts',
  use: {
    ...devices['Desktop Chrome'],
    baseURL: WEB_ORIGIN,
    screenshot: 'only-on-failure',
    trace: 'on-first-retry',
  },
  webServer: [
    {
      command: `cd ../api && uv run uvicorn text_to_sql_api.api.main:app --host 127.0.0.1 --port ${API_PORT}`,
      url: `http://127.0.0.1:${API_PORT}/api/v1/health`,
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        ...process.env,
        TEXT_TO_SQL_ENVIRONMENT: 'test',
        TEXT_TO_SQL_CSV_UPLOAD_ROOT: '/tmp/queryproof-e2e-uploads',
        TEXT_TO_SQL_CORS_ORIGINS: JSON.stringify([WEB_ORIGIN]),
      },
    },
    {
      command: `npm run dev -- --host 127.0.0.1 --port ${WEB_PORT}`,
      url: WEB_ORIGIN,
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        ...process.env,
        VITE_API_BASE_URL: `http://127.0.0.1:${API_PORT}/api/v1`,
      },
    },
  ],
});
