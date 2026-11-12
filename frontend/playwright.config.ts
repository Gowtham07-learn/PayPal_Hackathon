import { defineConfig } from "@playwright/test";

const python = process.platform === "win32"
  ? "../backend/.venv/Scripts/python.exe"
  : "../backend/.venv/bin/python";

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 180_000,
  expect: {
    timeout: 30_000,
  },
  use: {
    baseURL: "http://127.0.0.1:5174",
    headless: true,
    viewport: { width: 1366, height: 850 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: [
    {
      command: `"${python}" -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8001`,
      url: "http://127.0.0.1:8001/api/health",
      timeout: 120_000,
      env: {
        AI_PROVIDER: "fixture",
        DATABASE_URL: "sqlite:///./playwright-demo.db",
        INTENT_HMAC_SECRET: "e2e-only-hmac-secret-at-least-32-characters",
        PAYPAL_CLIENT_ID: "",
        PAYPAL_CLIENT_SECRET: "",
      },
    },
    {
      command: "npm run dev -- --host 127.0.0.1 --port 5174 --strictPort",
      url: "http://127.0.0.1:5174",
      timeout: 120_000,
      env: { VITE_DEV_PROXY_TARGET: "http://127.0.0.1:8001" },
    },
  ],
});
