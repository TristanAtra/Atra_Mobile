import { createRoot } from "react-dom/client";
import * as Sentry from "@sentry/react";
import { HelmetProvider } from "react-helmet-async";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { initAnalytics } from "@/lib/analytics";
import App from "./App.tsx";
import "./index.css";

// Initialize Sentry error monitoring only in production (no-op if DSN not set or dev)
const sentryDsn = import.meta.env.VITE_SENTRY_DSN as string | undefined;
if (sentryDsn && !import.meta.env.DEV) {
  Sentry.init({
    dsn: sentryDsn,
    environment: import.meta.env.DEV ? "development" : "production",
    // Only send 100% of errors; sample 20% of performance traces
    sampleRate: 1.0,
    tracesSampleRate: 0.2,
    // Don't send PII by default
    sendDefaultPii: false,
  });
}

// Initialize PostHog analytics (no-op if VITE_POSTHOG_KEY is not set)
initAnalytics();

createRoot(document.getElementById("root")!).render(
  <HelmetProvider>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </HelmetProvider>,
);
