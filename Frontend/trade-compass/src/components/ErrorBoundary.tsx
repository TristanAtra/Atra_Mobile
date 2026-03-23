import { Component, type ErrorInfo, type ReactNode } from "react";
import * as Sentry from "@sentry/react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
}

/**
 * Top-level error boundary that catches rendering errors anywhere in the
 * component tree.  Without this, a single uncaught error crashes the
 * entire app to a white screen with no way for the user to recover.
 *
 * With this boundary the user sees a friendly fallback UI and can reload
 * the page to try again.
 */
export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    if (!import.meta.env.DEV) {
      Sentry.captureException(error, { extra: { componentStack: errorInfo.componentStack } });
    }
    console.error("[ErrorBoundary] Uncaught rendering error:", error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen flex-col bg-background">
          {/* Nav bar — matches Landing, Login, SignUp pages */}
          <nav className="border-b border-border/60 bg-card/50 backdrop-blur-sm">
            <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
              <div className="flex h-16 items-center justify-between">
                <span className="text-xl font-semibold tracking-tight text-foreground">ATRA</span>
              </div>
            </div>
          </nav>

          {/* Error message — centered card, same layout as Login / NotAuthorized */}
          <main className="flex flex-1 items-center justify-center p-4">
            <div className="w-full max-w-md rounded-lg border border-border bg-card text-card-foreground shadow-sm">
              <div className="flex flex-col space-y-1.5 p-6">
                <h2 className="text-2xl font-semibold leading-none tracking-tight">
                  Something went wrong
                </h2>
                <p className="text-sm text-muted-foreground">
                  An unexpected error occurred. Please reload the page to continue.
                </p>
              </div>
              <div className="p-6 pt-0">
                <p className="text-sm text-muted-foreground">
                  If this keeps happening, please contact us at{" "}
                  <a
                    href="mailto:info@atratechs.com"
                    className="text-primary underline underline-offset-4 hover:no-underline"
                  >
                    info@atratechs.com
                  </a>
                </p>
              </div>
              <div className="flex items-center p-6 pt-0">
                <button
                  onClick={() => window.location.reload()}
                  className="inline-flex h-10 w-full items-center justify-center gap-2 whitespace-nowrap rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground ring-offset-background transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                >
                  Reload page
                </button>
              </div>
            </div>
          </main>
        </div>
      );
    }

    return this.props.children;
  }
}
