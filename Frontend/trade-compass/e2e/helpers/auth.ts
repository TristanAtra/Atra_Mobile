import { type Page, expect } from "@playwright/test";

/**
 * Log in via the /login form using Supabase email+password auth.
 *
 * The test user must exist in Supabase AND be listed in the
 * `allowed_emails` table, otherwise ProtectedRoute will redirect
 * to /not-authorized after sign-in.
 */
export async function login(
  page: Page,
  email: string,
  password: string,
): Promise<void> {
  await page.goto("/login");

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Log in" }).click();

  // Wait for navigation away from /login.
  // ProtectedRoute shows a spinner while checking allowed_emails,
  // so we wait for the URL to settle on /app.
  await expect(page).toHaveURL("/app", { timeout: 20_000 });

  // Wait for the main app shell to render (header with "Atra Terminal").
  // Initial data load can take ~20s on cold start.
  await expect(page.getByText("Atra Terminal")).toBeVisible({ timeout: 30_000 });
}

/**
 * Read test credentials from environment variables.
 * Throws a clear error if they are missing so tests fail fast
 * with actionable guidance instead of cryptic auth errors.
 */
export function getTestCredentials(): { email: string; password: string } {
  const email = process.env.TEST_USER_EMAIL;
  const password = process.env.TEST_USER_PASSWORD;

  if (!email || !password) {
    throw new Error(
      "Missing E2E credentials. Set TEST_USER_EMAIL and TEST_USER_PASSWORD " +
        "in Frontend/trade-compass/.env.test before running Playwright tests.",
    );
  }

  return { email, password };
}
