import posthog from "posthog-js";

const POSTHOG_KEY = import.meta.env.VITE_POSTHOG_KEY as string | undefined;
const POSTHOG_HOST = import.meta.env.VITE_POSTHOG_HOST as string | undefined;

/**
 * Initialise PostHog.  Call once at app startup (main.tsx).
 * Does nothing if the env vars are not set (e.g. local dev without keys).
 */
export function initAnalytics(): void {
  if (!POSTHOG_KEY) return;

  posthog.init(POSTHOG_KEY, {
    api_host: POSTHOG_HOST || "https://us.i.posthog.com",
    // Capture page views automatically on route changes
    capture_pageview: true,
    // Capture page leave events for session duration
    capture_pageleave: true,
    // Don't autocapture every click — we track specific events manually
    autocapture: false,
    // Respect Do Not Track browser setting
    respect_dnt: true,
    // Disable in development unless key is explicitly set
    loaded: (ph) => {
      if (import.meta.env.DEV && !POSTHOG_KEY) {
        ph.opt_out_capturing();
      }
    },
  });
}

/**
 * Identify the current user (call after login / signup).
 * Links all subsequent events to this user in PostHog.
 */
export function identifyUser(userId: string, email?: string): void {
  if (!POSTHOG_KEY) return;
  posthog.identify(userId, email ? { email } : undefined);
}

/**
 * Reset identity (call on logout).
 * Ensures the next user on the same browser gets a fresh profile.
 */
export function resetUser(): void {
  if (!POSTHOG_KEY) return;
  posthog.reset();
}

/**
 * Track a named event with optional properties.
 *
 * @example
 *   track("backtest_started", { symbol: "AAPL", strategy: "breakout" });
 *   track("indicator_toggled", { indicator: "RSI", enabled: true });
 */
export function track(event: string, properties?: Record<string, unknown>): void {
  if (!POSTHOG_KEY) return;
  posthog.capture(event, properties);
}
