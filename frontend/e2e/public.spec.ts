import { expect, test } from "@playwright/test";

test("public navigation, login, registration, and not-found pages are coherent", async ({
  page,
}) => {
  const consoleErrors: string[] = [];
  const runtimeErrors: string[] = [];

  page.on("console", (message) => {
    if (message.type() === "error") {
      consoleErrors.push(message.text());
    }
  });
  page.on("pageerror", (error) => {
    runtimeErrors.push(error.message);
  });

  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Welcome to AI UNIVERSE/i }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Sign in to start" }),
  ).toBeVisible();

  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();

  await page.goto("/register");
  await expect(
    page.getByRole("heading", { name: "Create account" }),
  ).toBeVisible();
  await expect(
    page.getByText("Registration is server-enforced for adults aged 18 and older."),
  ).toBeVisible();

  await page.goto("/this-route-does-not-exist");
  await expect(
    page.getByRole("heading", { name: "Page not found" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "Return home" })).toBeVisible();

  // Auth probes intentionally return 401 for guests, and the unknown route
  // returns a 404 document. Those are expected network responses, not
  // uncaught JavaScript failures.
  const unexpectedConsoleErrors = consoleErrors.filter(
    (message) => !message.includes("Failed to load resource"),
  );

  expect(unexpectedConsoleErrors).toEqual([]);
  expect(runtimeErrors).toEqual([]);
});

test("private workspace routes are gated before any data is shown", async ({
  page,
}) => {
  for (const route of [
    "/chat",
    "/knowledge",
    "/agents",
    "/account",
    "/settings",
    "/admin",
  ]) {
    await page.goto(route);
    await expect(page.getByText("Sign in required")).toBeVisible();
    await expect(
      page.getByText(
        "AI UNIVERSE conversations, usage, and workspace data are private to your account.",
      ),
    ).toBeVisible();
  }
});

test("the public shell remains usable at a mobile viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });

  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: /Welcome to AI UNIVERSE/i }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Sign in to start" }),
  ).toBeVisible();

  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  await expect(page.locator('input[type="email"]')).toBeVisible();
  await expect(page.locator('input[type="password"]')).toBeVisible();
});
