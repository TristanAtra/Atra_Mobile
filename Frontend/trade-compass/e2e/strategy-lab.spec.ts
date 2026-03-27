import { test, expect } from "@playwright/test";
import { login, getTestCredentials } from "./helpers/auth";

test.describe("Strategy Lab", () => {
  test.beforeEach(async ({ page }) => {
    const { email, password } = getTestCredentials();
    await login(page, email, password);
  });

  test("main app renders chart and control bar", async ({ page }) => {
    await expect(page.getByText("Atra Terminal")).toBeVisible();

    // Symbol is displayed in the control bar (default AAPL or restored from user state)
    const symbolButton = page
      .locator("header")
      .getByRole("button")
      .filter({ hasText: /^[A-Z.]{1,6}$/ });
    await expect(symbolButton.first()).toBeVisible();

    // Timeframe buttons are visible
    await expect(page.getByRole("button", { name: "1H" })).toBeVisible();
  });

  test("opens Strategy Lab panel and shows step 1", async ({ page }) => {
    await page.getByRole("button", { name: "Strategy Lab" }).click();

    const lab = page.getByRole("dialog", { name: "Strategy Lab" });

    // Strategy Lab sheet opens with title
    await expect(page.getByRole("heading", { name: "Strategy Lab" })).toBeVisible({
      timeout: 10_000,
    });

    // Step indicator shows "Step 1 of 2"
    await expect(lab.getByText("Step 1 of 2")).toBeVisible();

    // Capital, Direction, and Indicators sections are visible
    await expect(lab.getByText("Capital (USD)")).toBeVisible();
    await expect(lab.getByText("Buy (Long)")).toBeVisible();
    await expect(lab.getByText("Indicators", { exact: true })).toBeVisible();
  });
});
