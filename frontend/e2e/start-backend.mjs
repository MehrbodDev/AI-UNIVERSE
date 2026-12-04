import { spawn } from "node:child_process";
import { rmSync } from "node:fs";
import { resolve } from "node:path";

const backendPort = process.env.E2E_BACKEND_PORT ?? "8010";
const frontendPort = process.env.E2E_FRONTEND_PORT ?? "3000";

const python =
  process.env.E2E_BACKEND_PYTHON ??
  (process.platform === "win32"
    ? resolve(".venv", "Scripts", "python.exe")
    : "python3");

rmSync("e2e.db", { force: true });

const env = {
  ...process.env,
  DATABASE_URL: "sqlite+aiosqlite:///./e2e.db",
  AUTO_CREATE_SCHEMA: "true",
  APP_ENV: "testing",
  ALLOW_PUBLIC_REGISTRATION: "true",
  ENABLE_LEGACY_API: "false",
  EXPOSE_DEV_TOKENS: "true",
  CORS_ORIGINS: `http://127.0.0.1:${frontendPort},http://localhost:${frontendPort}`,
  BOOTSTRAP_ADMIN_EMAIL: "admin@example.com",
  BOOTSTRAP_ADMIN_PASSWORD: "AdminPassword123",
  BOOTSTRAP_ADMIN_DATE_OF_BIRTH: "1990-01-01",
};

const child = spawn(
  python,
  [
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    "127.0.0.1",
    "--port",
    backendPort,
  ],
  {
    env,
    stdio: "inherit",
    shell: false,
  },
);

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    if (!child.killed) {
      child.kill(signal);
    }
  });
}

child.on("error", (error) => {
  console.error("Failed to start E2E backend:", error);
  process.exitCode = 1;
});

child.on("exit", (code, signal) => {
  process.exitCode = code ?? (signal ? 1 : 0);
});