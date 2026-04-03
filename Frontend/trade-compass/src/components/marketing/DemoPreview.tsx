import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

export function DemoPreview() {
  return (
    <section className="overflow-hidden border-t border-border/40 bg-gradient-to-b from-card/50 to-transparent py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="See it in action"
          title="Your AI analyst's desk."
          description="Chart perception, tool calls, and multi-turn analysis — all in one workspace."
        />

        <AnimatedSection delay={0.15} className="relative mx-auto mt-14 max-w-5xl sm:mt-16">
          {/* Glow behind the card */}
          <div
            className="pointer-events-none absolute -inset-4 -z-10 rounded-2xl bg-primary/[0.06] blur-2xl"
            aria-hidden
          />

          {/* Browser chrome card */}
          <div className="overflow-hidden rounded-xl border border-border/40 bg-card shadow-2xl shadow-primary/5">
            {/* Title bar */}
            <div className="flex items-center gap-2 border-b border-border/40 bg-muted/50 px-4 py-2.5">
              <span className="h-2.5 w-2.5 rounded-full bg-border" />
              <span className="h-2.5 w-2.5 rounded-full bg-border" />
              <span className="h-2.5 w-2.5 rounded-full bg-border" />
              <span className="ml-3 font-mono text-[11px] tracking-wide text-muted-foreground">
                app.atratechs.com
              </span>
            </div>

            {/* Screenshot */}
            <img
              src="/app-screenshot.png"
              alt="Atra Terminal — AI analysis, candlestick chart, and strategy backtesting"
              className="w-full"
              loading="lazy"
            />
          </div>

          <p className="mt-6 text-center text-sm text-muted-foreground">
            The Atra Terminal — charting, AI analysis, and strategy backtesting in one view.
          </p>
        </AnimatedSection>
      </div>
    </section>
  );
}
