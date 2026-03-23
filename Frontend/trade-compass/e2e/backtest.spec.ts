import { test, expect, type Page } from "@playwright/test";
import { login, getTestCredentials } from "./helpers/auth";

/**
 * Ensure the Strategy Lab dialog is open and on Step 1 with no indicators.
 *
 * Handles three hydration hazards:
 *  1. Hydration may close the dialog (restoring isOpen=false).
 *  2. Hydration may restore a later step (currentStep > 1).
 *  3. Hydration may restore indicator chips that need clearing.
 *
 * Indicator chips are only rendered on Step 1, so we must navigate
 * there before attempting to clear them.
 */
async function resetToCleanStep1(page: Page): Promise<void> {
  // Hydration is async — useUserAppState loads from Supabase and may
  // overwrite the component state after the panel first renders.
  await page.waitForTimeout(3_000);

  const lab = page.getByRole("dialog", { name: "Strategy Lab" });

  // Re-open the dialog if hydration closed it.
  if (!(await lab.isVisible())) {
    await page.getByRole("button", { name: "Strategy Lab" }).click();
    await expect(lab).toBeVisible({ timeout: 5_000 });
  }

  // Navigate back to Step 1 if hydration restored a later step.
  // Use isVisible() (non-throwing, instant) before isEnabled() (waits for element).
  let safety = 5;
  while (!(await lab.getByText("Step 1 of 3").isVisible()) && safety > 0) {
    const back = lab.getByRole("button", { name: "Back" });
    if ((await back.isVisible()) && (await back.isEnabled())) {
      await back.click();
      await page.waitForTimeout(300);
    } else {
      break;
    }
    safety--;
  }

  // Clear any indicator chips restored from persisted user state.
  // Uses page.evaluate() to reliably click the X buttons (class "ml-1")
  // inside the dialog, bypassing scoped-locator issues with Tailwind.
  const removed = await page.evaluate(() => {
    const dialog = document.querySelector('[role="dialog"]');
    if (!dialog) return 0;
    const buttons = Array.from(
      dialog.querySelectorAll<HTMLButtonElement>("button.ml-1"),
    );
    buttons.forEach((btn) => btn.click());
    return buttons.length;
  });

  if (removed > 0) {
    await page.waitForTimeout(1_000);
  }
}

/**
 * Click an item inside a Radix popover by dispatching a native click event.
 *
 * Radix popovers render in a portal whose computed position can fall
 * outside Playwright's viewport boundary, causing normal click() to
 * fail with "Element is outside of the viewport". dispatchEvent()
 * bypasses all coordinate / viewport logic.
 */
async function clickPopoverItem(page: Page, text: string): Promise<void> {
  const item = page.getByText(text, { exact: false }).first();
  await expect(item).toBeVisible();
  await item.dispatchEvent("click");
}

// Serial: both tests share a single Supabase user account whose persisted
// state (step, indicators) is mutated by each test run.
test.describe.serial("Backtest", () => {
  // Login (~20s) + hydration (~3s) + backtest API (~10s) + assertions
  test.setTimeout(90_000);

  test.beforeEach(async ({ page }) => {
    const { email, password } = getTestCredentials();
    await login(page, email, password);

    // Open Strategy Lab and wait for panel to render
    await page.getByRole("button", { name: "Strategy Lab" }).click();
    await expect(page.getByRole("heading", { name: "Strategy Lab" })).toBeVisible({
      timeout: 10_000,
    });

    // Wait for hydration, navigate to Step 1, and clear persisted indicators
    await resetToCleanStep1(page);

    await expect(page.getByText("Step 1 of 3")).toBeVisible();
  });

  test("runs a backtest with SMA indicator and shows results", async ({ page }) => {
    const lab = page.getByRole("dialog", { name: "Strategy Lab" });

    // Verify we're on Step 1 and the dialog is ready
    await expect(lab.getByText("Step 1 of 3")).toBeVisible();

    const longCheckbox = lab.getByText("Buy (Long)").locator("..");
    await expect(longCheckbox.locator("input[type=checkbox]")).toBeChecked();

    // Add SMA indicator via popover
    await expect(lab.getByRole("button", { name: "Add" })).toBeVisible();
    await lab.getByRole("button", { name: "Add" }).click();
    await clickPopoverItem(page, "SMA");
    await expect(lab.getByText("SMA").first()).toBeVisible();

    await lab.getByRole("button", { name: "Next" }).click();
    await expect(lab.getByText("Step 2 of 3")).toBeVisible();

    // Add entry condition
    await lab.getByRole("button", { name: "Add Buy Condition" }).click();
    await expect(lab.getByText("MA Cross Up", { exact: false })).toBeVisible();

    await lab.getByRole("button", { name: "Next" }).click();
    await expect(lab.getByText("Step 3 of 3")).toBeVisible();

    // Run Backtest
    await lab.getByRole("button", { name: "Run Backtest" }).click();

    await expect(lab.getByText("Backtest results")).toBeVisible({ timeout: 30_000 });

    // MetricCard labels are split word-per-span (flex-col), so getByText
    // can't match multi-word labels. Assert on the .metric-card class instead.
    const metricCards = lab.locator(".metric-card");
    await expect(metricCards).toHaveCount(6);
    await expect(metricCards.first()).toBeVisible();
  });

  test("backtest results include a trades table", async ({ page }) => {
    const lab = page.getByRole("dialog", { name: "Strategy Lab" });

    // Verify we're on Step 1 and "Add" button is ready after clearing
    await expect(lab.getByText("Step 1 of 3")).toBeVisible();
    await expect(lab.getByRole("button", { name: "Add" })).toBeVisible();

    await lab.getByRole("button", { name: "Add" }).click();
    await clickPopoverItem(page, "SMA");

    await lab.getByRole("button", { name: "Next" }).click();
    await lab.getByRole("button", { name: "Add Buy Condition" }).click();
    await lab.getByRole("button", { name: "Next" }).click();
    await lab.getByRole("button", { name: "Run Backtest" }).click();

    await expect(lab.getByText("Backtest results")).toBeVisible({ timeout: 30_000 });

    await expect(lab.getByRole("columnheader", { name: "Entry", exact: true })).toBeVisible();
    await expect(lab.getByRole("columnheader", { name: "Type" })).toBeVisible();
    await expect(lab.getByRole("columnheader", { name: "PnL" })).toBeVisible();

    const tradeRows = lab.locator("tbody tr");
    await expect(tradeRows.first()).toBeVisible({ timeout: 5_000 });
  });
});
