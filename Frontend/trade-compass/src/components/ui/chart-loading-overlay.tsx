import * as React from 'react';
import { Loader2 } from 'lucide-react';

interface ChartLoadingOverlayProps {
  /** Whether the overlay is visible */
  isLoading: boolean;
  /** Custom message to display (e.g., "Loading BTC/USDT 4H chart...") */
  message?: string;
  /** Optional sub-message for additional context */
  subMessage?: string;
}

/**
 * A blocking modal overlay that prevents all user interaction while loading.
 *
 * Styled to match the Atra Terminal warm light trading theme:
 *   - Frosted warm-cream backdrop
 *   - Card with the app's --card / --border / --primary tokens
 *   - Teal spinner + accents (the app's primary colour)
 */
export function ChartLoadingOverlay({
  isLoading,
  message = 'Loading chart data...',
  subMessage = 'Please wait while we fetch the latest data',
}: ChartLoadingOverlayProps) {
  /* ── Lock body scroll ─────────────────────────────────────────────── */
  React.useEffect(() => {
    if (!isLoading) return;
    const origOverflow = document.body.style.overflow;
    const origPR = document.body.style.paddingRight;
    const scrollW = window.innerWidth - document.documentElement.clientWidth;
    document.body.style.overflow = 'hidden';
    if (scrollW > 0) document.body.style.paddingRight = `${scrollW}px`;
    return () => {
      document.body.style.overflow = origOverflow;
      document.body.style.paddingRight = origPR;
    };
  }, [isLoading]);

  /* ── Block keyboard ───────────────────────────────────────────────── */
  React.useEffect(() => {
    if (!isLoading) return;
    const block = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') {
        e.preventDefault();
        e.stopPropagation();
      }
    };
    window.addEventListener('keydown', block, { capture: true });
    return () => window.removeEventListener('keydown', block, { capture: true });
  }, [isLoading]);

  if (!isLoading) return null;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 99999,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        /* Warm frosted-glass backdrop that matches the cream background */
        backgroundColor: 'hsla(40, 25%, 92%, 0.72)',
        backdropFilter: 'blur(6px)',
        WebkitBackdropFilter: 'blur(6px)',
      }}
      onClick={(e) => { e.stopPropagation(); e.preventDefault(); }}
      onMouseDown={(e) => { e.stopPropagation(); e.preventDefault(); }}
      onContextMenu={(e) => e.preventDefault()}
      onWheel={(e) => e.preventDefault()}
      onTouchMove={(e) => e.preventDefault()}
      role="alertdialog"
      aria-modal="true"
      aria-busy="true"
      aria-label="Loading chart data"
    >
      {/* ── Loading card ──────────────────────────────────────────── */}
      <div
        style={{
          /* Match the app's card colour: hsl(40 33% 97%) */
          background: 'hsl(40, 33%, 99%)',
          /* App border colour: hsl(37 12% 87%) */
          border: '1px solid hsl(37, 12%, 85%)',
          borderRadius: 12,
          padding: '36px 40px 32px',
          minWidth: 320,
          maxWidth: 400,
          /* Soft warm shadow like the glass-panel but stronger */
          boxShadow:
            '0 4px 24px hsla(40, 20%, 50%, 0.12), 0 1px 4px hsla(40, 20%, 50%, 0.08)',
        }}
      >
        {/* ── Spinner ─────────────────────────────────────────────── */}
        <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 20 }}>
          <div style={{ position: 'relative' }}>
            {/* Teal glow ring */}
            <div
              className="animate-pulse"
              style={{
                position: 'absolute',
                inset: -4,
                borderRadius: '50%',
                /* primary colour with low opacity */
                background: 'hsl(168, 35%, 45%, 0.15)',
                filter: 'blur(10px)',
              }}
            />
            {/* Spinner – uses app primary teal */}
            <Loader2
              className="animate-spin"
              style={{
                width: 44,
                height: 44,
                /* hsl(168 35% 45%) = app primary */
                color: 'hsl(168, 35%, 45%)',
                position: 'relative',
              }}
            />
          </div>
        </div>

        {/* ── Main message ────────────────────────────────────────── */}
        <p
          style={{
            textAlign: 'center',
            fontSize: 16,
            fontWeight: 600,
            /* foreground: hsl(0 0% 10%) */
            color: 'hsl(0, 0%, 15%)',
            marginBottom: 6,
            fontFamily: "'Inter', system-ui, sans-serif",
          }}
        >
          {message}
        </p>

        {/* ── Sub-message ─────────────────────────────────────────── */}
        {subMessage && (
          <p
            style={{
              textAlign: 'center',
              fontSize: 13,
              /* muted foreground */
              color: 'hsl(0, 0%, 48%)',
              fontFamily: "'Inter', system-ui, sans-serif",
            }}
          >
            {subMessage}
          </p>
        )}

        {/* ── Progress dots (teal) ────────────────────────────────── */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'center',
            gap: 6,
            marginTop: 18,
          }}
        >
          {[0, 150, 300].map((delay) => (
            <span
              key={delay}
              className="animate-bounce"
              style={{
                width: 7,
                height: 7,
                borderRadius: '50%',
                /* primary teal at 50% opacity */
                backgroundColor: 'hsl(168, 35%, 45%, 0.5)',
                animationDelay: `${delay}ms`,
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}

export default ChartLoadingOverlay;
