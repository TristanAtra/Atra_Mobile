import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

interface Indicator {
  abbr: string;
  name: string;
}

const INDICATORS: Indicator[] = [
  { abbr: "RSI", name: "Relative Strength Index" },
  { abbr: "SMA", name: "Simple Moving Average" },
  { abbr: "EMA", name: "Exponential Moving Average" },
  { abbr: "MACD", name: "Moving Average Convergence Divergence" },
  { abbr: "BB", name: "Bollinger Bands" },
  { abbr: "ATR", name: "Average True Range" },
  { abbr: "DC", name: "Donchian Channels" },
  { abbr: "WR", name: "Williams %R" },
  { abbr: "OBV", name: "On-Balance Volume" },
];

export function IndicatorShowcase() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-24">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="Indicators"
          title="9 indicator types."
          description="Calculated in real-time, available to the AI and overlaid on your charts."
        />

        <AnimatedSection delay={0.1} className="mt-14">
          <div className="flex flex-wrap justify-center gap-3">
            {INDICATORS.map((ind) => (
              <div
                key={ind.abbr}
                className="group flex items-baseline gap-2 rounded-lg border border-border/40 bg-card px-4 py-2.5 transition-colors hover:border-primary/30"
              >
                <span className="font-mono text-sm font-semibold tracking-wide text-foreground">
                  {ind.abbr}
                </span>
                <span className="text-xs text-muted-foreground">{ind.name}</span>
              </div>
            ))}
          </div>
        </AnimatedSection>
      </div>
    </section>
  );
}
