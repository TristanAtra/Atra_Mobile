import { test, expect } from "@playwright/test";
import { login, getTestCredentials } from "./helpers/auth";

test.describe("Authentication", () => {
  test("logs in with valid credentials and reaches /app", async ({ page }) => {
    const { email, password } = getTestCredentials();
    await login(page, email, password);

    await expect(page).toHaveURL("/app");
    await expect(page.getByText("Atra Terminal")).toBeVisible();
  });

  test("shows error for invalid credentials", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill("invalid@example.com");
    await page.getByLabel("Password").fill("wrong-password-12345");
    await page.getByRole("button", { name: "Log in" }).click();

    await expect(page.getByRole("alert")).toBeVisible({ timeout: 10_000 });
  });

  test("logs out and returns to landing page", async ({ page }) => {
    const { email, password } = getTestCredentials();
    await login(page, email, password);

    await page.getByRole("button", { name: "Log out" }).click();
    await expect(page).toHaveURL(/\/(login)?$/, { timeout: 10_000 });
  });
});
