import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import { Eye, Wrench, BrainCircuit, ShieldCheck, Check } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface Pillar {
  icon: LucideIcon;
  title: string;
  description: string;
  bullets: string[];
}

const PILLARS: Pillar[] = [
  {
    icon: Eye,
    title: "Market Perception",
    description:
      "The AI pulls live price data, calculates indicators, and detects support and resistance levels — the same way a human analyst would open a chart and study it.",
    bullets: [
      "Live candlestick data across 6 timeframes",
      "9 indicator types calculated in real time",
      "Key levels identified automatically",
    ],
  },
  {
    icon: Wrench,
    title: "Autonomous Execution",
    description:
      "Instead of just talking about markets, the AI runs backtests, scans for setups, scores trade conditions, and compares strategies. It has 8 tools — and it decides which ones to use.",
    bullets: [
      "Backtests strategies against real historical data",
      "Scans multiple symbols for matching patterns",
      "Compares strategies side by side with real numbers",
    ],
  },
  {
    icon: BrainCircuit,
    title: "Adaptive Memory",
    description:
      "The AI remembers your trading profile, risk preferences, and what you talked about earlier in the conversation. You don't have to repeat yourself.",
    bullets: [
      "Your preferences carry across every conversation",
      "Follow-up questions build on prior context",
      "Two modes: fast analysis or deep reasoning",
    ],
  },
  {
    icon: ShieldCheck,
    title: "Full Transparency",
    description:
      "Every step is visible. You see which tools it called, what data it read, and how it reached its conclusion. No black box. You verify before you act.",
    bullets: [
      "Every tool call and data source is displayed",
      "Indicator values and levels are surfaced",
      "Reasoning mode shows the full chain of thought",
    ],
  },
];

export function HomeFeatures() {
  return (
    <section className="py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="How Atra works"
          title="Built for the AI to work, not just answer questions."
        />

        <div className="mt-14 grid grid-cols-1 gap-6 sm:mt-16 sm:grid-cols-2">
          {PILLARS.map((pillar, i) => (
            <AnimatedSection key={pillar.title} delay={i * 0.08}>
              <div className="h-full rounded-xl border border-border/40 bg-card p-6 sm:p-8">
                <div className="inline-flex rounded-lg bg-primary/10 p-3">
                  <pillar.icon className="h-5 w-5 text-primary" />
                </div>
                <h3 className="mt-4 text-lg font-semibold tracking-tight text-foreground">
                  {pillar.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {pillar.description}
                </p>
                <ul className="mt-5 space-y-2">
                  {pillar.bullets.map((bullet) => (
                    <li
                      key={bullet}
                      className="flex items-start gap-2.5 text-sm text-muted-foreground"
                    >
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
                      {bullet}
                    </li>
                  ))}
                </ul>
              </div>
            </AnimatedSection>
          ))}
        </div>
      </div>
    </section>
  );
}
