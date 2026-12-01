import { defineConfig, devices } from "@playwright/test";

const backendPython = process.env.E2E_BACKEND_PYTHON ?? "python3";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:3000",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command:
        `rm -f e2e.db && DATABASE_URL=sqlite+aiosqlite:///./e2e.db AUTO_CREATE_SCHEMA=true APP_ENV=testing ALLOW_PUBLIC_REGISTRATION=true ENABLE_LEGACY_API=false EXPOSE_DEV_TOKENS=true CORS_ORIGINS=http://127.0.0.1:3000,http://localhost:3000 BOOTSTRAP_ADMIN_EMAIL=admin@example.com BOOTSTRAP_ADMIN_PASSWORD=AdminPassword123 BOOTSTRAP_ADMIN_DATE_OF_BIRTH=1990-01-01 ${backendPython} -m uvicorn app.main:app --host 127.0.0.1 --port 8010`,
      cwd: "../backend",
      url: "http://127.0.0.1:8010/api/v1/system/health",
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "npm run dev -- --hostname 127.0.0.1 --port 3000",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
