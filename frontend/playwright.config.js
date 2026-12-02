import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: 'http://127.0.0.1:15173',
    launchOptions: { executablePath: process.env.WALLET_BROWSER_PATH },
  },
  webServer: [
    {
      command: 'uv run --project ../backend --locked uvicorn main:app --app-dir ../backend --port 18000',
      url: 'http://127.0.0.1:18000/openapi.json',
      env: { TURSO_DATABASE_URL: '', TURSO_AUTH_TOKEN: '', VERCEL: '0' },
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 15173 --strictPort',
      url: 'http://127.0.0.1:15173',
      env: { WALLET_DEV_API_ORIGIN: 'http://127.0.0.1:18000' },
    },
  ],
});
