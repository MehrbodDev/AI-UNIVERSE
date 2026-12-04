import { expect, test, type Page } from "@playwright/test";

const password = "StrongPass123";

function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 10000)}@example.com`;
}

async function register(page: Page, email: string) {
  await page.goto("/register");
  await page.locator('input[type="email"]').waitFor({ state: "visible" });
  await page.waitForTimeout(250);
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[autocomplete="nickname"]').fill("E2E User");
  await page.locator('input[type="date"]').fill("2000-01-01");
  await page.locator('input[autocomplete="new-password"]').fill(password);
  await page.getByRole("checkbox").nth(0).check();
  await page.getByRole("checkbox").nth(1).check();
  await page.getByRole("button", { name: "Create account" }).click();

  await expect(
    page.getByText(`If ${email} was not already registered`),
  ).toBeVisible();

  const tokenText = await page.locator("code").first().textContent();
  const tokenMatch = (tokenText ?? "").match(/[A-Za-z0-9_-]{20,}/);
  const token = tokenMatch?.[0] ?? "";
  expect(token.length).toBeGreaterThan(20);

  await page.getByRole("link", { name: "Verify email" }).click();
  await page.getByPlaceholder("Verification token").fill(token);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByText(/Email verified for/)).toBeVisible();

  await login(page, email);
}

async function login(
  page: Page,
  email: string,
  accountPassword: string = password,
) {
  await page.goto("/login");
  await page.locator('input[type="password"]').waitFor({ state: "visible" });
  await page.waitForTimeout(250);
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[type="password"]').fill(accountPassword);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/$/);
}

test("registration is server-enforced and grants a private dashboard", async ({
  page,
}) => {
  const email = uniqueEmail("adult");
  await register(page, email);

  await expect(page.getByText(email).first()).toBeVisible();
  await expect(page.getByText(/\d+ registered/)).toBeVisible();
});

test("a conversation is created, compared, and persists after reload", async ({
  page,
}) => {
  const email = uniqueEmail("chat");
  await register(page, email);

  await page.goto("/chat");
  await expect(page.getByText("Start a multi-provider conversation")).toBeVisible();
  await expect(
    page.getByText("Internal mock · not an external model"),
  ).toBeVisible();

  const unavailableProvider = page.getByRole("button", {
    name: /ChatGPT:/,
  });
  await expect(unavailableProvider).toBeDisabled();

  const composer = page.getByPlaceholder("Message AI UNIVERSE...");
  await composer.fill("Hello from the browser test");

  const sendButton = page.getByRole("button", { name: "Send", exact: true });
  await expect(sendButton).toBeEnabled();
  await sendButton.click();

  await expect(
    page.getByText("Hello! This is the AI UNIVERSE Mock Provider."),
  ).toBeVisible();

  await composer.fill("Second browser turn");
  await sendButton.click();
  await expect(page.getByText("Earlier user messages:")).toBeVisible();
  await expect(
    page.getByText("Earlier user messages:"),
  ).toContainText("Hello from the browser test");

  await page.reload();

  await expect(
    page.getByText("Hello! This is the AI UNIVERSE Mock Provider.").first(),
  ).toBeVisible();
  await expect(page.getByText("Earlier user messages:")).toBeVisible();
  await expect(
    page
      .locator("p")
      .filter({ hasText: "Hello from the browser test" })
      .first(),
  ).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).first().click();
  await page.goto("/chat");
  await expect(page.getByText("Sign in required")).toBeVisible();

  await login(page, email);
  await page.goto("/chat");
  await expect(
    page
      .locator("p")
      .filter({ hasText: "Hello from the browser test" })
      .first(),
  ).toBeVisible();
});

test("account deletion removes access and invalidates the credentials", async ({
  page,
}) => {
  const email = uniqueEmail("delete");
  await register(page, email);

  await page.goto("/account");
  await page
    .getByPlaceholder("Confirm with your password")
    .fill(password);
  await page
    .getByLabel("I understand that deletion is permanent.")
    .check();
  await page
    .getByRole("button", { name: "Permanently delete account" })
    .click();

  await expect(page).toHaveURL(/\/login$/);

  await page.goto("/login");
  await page.locator('input[type="password"]').waitFor({ state: "visible" });
  await page.waitForTimeout(250);
  await page.locator('input[type="email"]').fill(email);
  await page.locator('input[type="password"]').fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();

  await expect(page.getByText("Invalid email or password.")).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});

test("knowledge base and agents use real backend workflows", async ({
  page,
}) => {
  const email = uniqueEmail("workspace");
  await register(page, email);

  await page.goto("/knowledge");
  await page.locator('input[type="file"]').setInputFiles({
    name: "notes.txt",
    mimeType: "text/plain",
    buffer: Buffer.from(
      "AI UNIVERSE supports multiple providers. Mock is the internal testing provider.",
    ),
  });
  await page.getByPlaceholder("Optional title").fill("E2E knowledge");
  await page.getByRole("button", { name: "Upload" }).click();
  await expect(page.getByText("E2E knowledge").first()).toBeVisible();

  await page
    .getByPlaceholder("What do the selected documents say about...?")
    .fill("Which provider is used for testing?");
  await page.getByRole("button", { name: "Ask documents" }).click();
  await expect(page.getByText(/^Answer\b.*mock/i)).toBeVisible();
  await expect(
    page.getByText(/AI UNIVERSE supports multiple providers/).last(),
  ).toBeVisible();

  await page.goto("/agents");
  await page.getByPlaceholder("Agent name").fill("E2E Agent");
  await page
    .getByPlaceholder("Short description")
    .fill("Browser-created agent");
  await page
    .getByPlaceholder("Instructions and boundaries")
    .fill("Answer concisely.");
  await page.getByRole("button", { name: "Create agent" }).click();
  await expect(page.getByText("E2E Agent").first()).toBeVisible();

  await page
    .getByPlaceholder("Task for this agent...")
    .fill("Summarize the test.");
  await page.getByRole("button", { name: "Run agent" }).click();
  await expect(page.getByText(/^Latest run\b.*E2E Agent/i)).toBeVisible();
});

test("admin invitations provide controlled-beta onboarding", async ({
  page,
}) => {
  await login(page, "admin@example.com", "AdminPassword123");
  await page.goto("/admin");
  await expect(page.getByText("Invite a beta user")).toBeVisible();

  const invitedEmail = uniqueEmail("invitee");
  await page.getByPlaceholder("Invitee email").fill(invitedEmail);
  await page.getByRole("button", { name: "Create invitation" }).click();
  await expect(page.getByText("Invitation created.")).toBeVisible();

  const tokenText = await page.locator("code").first().textContent();
  const tokenMatch = (tokenText ?? "").match(/[A-Za-z0-9_-]{20,}/);
  const token = tokenMatch?.[0] ?? "";
  expect(token.length).toBeGreaterThan(20);

  await page.getByRole("button", { name: "Sign out" }).first().click();
  await page.goto("/invite");
  await page.getByPlaceholder("Invitation token").fill(token);
  await page.locator('input[type="date"]').fill("2000-01-01");
  await page
    .getByPlaceholder("Password (12+ characters)")
    .fill(password);
  await page.getByRole("checkbox").nth(0).check();
  await page.getByRole("checkbox").nth(1).check();
  await page.getByRole("button", { name: "Create verified account" }).click();

  await expect(
    page.getByText(`Account created for ${invitedEmail}.`),
  ).toBeVisible();
  await login(page, invitedEmail);
  await expect(page.getByText(invitedEmail).first()).toBeVisible();
});

test("arena compares providers and account settings persist", async ({
  page,
}) => {
  const email = uniqueEmail("arena");
  await register(page, email);

  await page.goto("/arena");
  await page
    .getByPlaceholder(
      "Prompt every selected provider with the same message...",
    )
    .fill("Compare providers");
  const sendButton = page.getByRole("button", { name: "Send", exact: true });
  await expect(sendButton).toBeEnabled();
  await sendButton.click();
  await expect(page.getByText(/provider response\(s\)/)).toBeVisible();

  await page.goto("/settings");
  await page.locator('input[type="number"]').fill("30");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await expect(page.getByText("Preferences saved.")).toBeVisible();
  await page.reload();
  await expect(page.locator('input[type="number"]')).toHaveValue("30");

  await page.goto("/account");
  await expect(page.getByText("Active sessions")).toBeVisible();
  await expect(page.getByText("Current session")).toBeVisible();
});
