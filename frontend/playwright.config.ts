import { defineConfig, devices } from "@playwright/test";

const frontendPort = process.env.E2E_FRONTEND_PORT ?? "3000";
const backendPort = process.env.E2E_BACKEND_PORT ?? "8010";
const reuseExistingServer = process.env.E2E_REUSE_SERVERS === "true";
const inheritedEnv = Object.fromEntries(
  Object.entries(process.env).filter(
    (entry): entry is [string, string] => entry[1] !== undefined,
  ),
);

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
          ? { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH }
          : {},
      },
    },
  ],
  webServer: [
    {
      command: "node ../frontend/e2e/start-backend.mjs",
      cwd: "../backend",
      url: `http://127.0.0.1:${backendPort}/api/v1/system/ready`,
      reuseExistingServer,
      timeout: 120_000,
      env: {
        ...inheritedEnv,
        E2E_BACKEND_PORT: backendPort,
        E2E_FRONTEND_PORT: frontendPort,
      },
    },
    {
      command: `npm run dev -- --hostname 127.0.0.1 --port ${frontendPort}`,
      url: `http://127.0.0.1:${frontendPort}`,
      reuseExistingServer,
      timeout: 120_000,
      env: {
        ...inheritedEnv,
        NEXT_PUBLIC_API_BASE_URL: `http://127.0.0.1:${backendPort}/api/v1`,
      },
    },
  ],
});
