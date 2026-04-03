import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import { Eye, Zap, BrainCircuit, Bot, ShieldCheck, Check } from "lucide-react";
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
    title: "Perception",
    description:
      "The AI reads real market data — price action, indicators, support/resistance — not just text. Every analysis is grounded in live OHLCV data fetched in real time.",
    bullets: [
      "Candlestick data via Polygon.io across 6 timeframes",
      "9 indicator types computed on-demand",
      "Support/resistance detection built in",
    ],
  },
  {
    icon: Zap,
    title: "Action",
    description:
      "8 purpose-built tools give the AI hands: scanning symbols, scoring setups, running backtests, and comparing strategies. Not generating text about trading — doing the work.",
    bullets: [
      "scan_symbols, score_setup, run_backtest, compare_results",
      "Multi-indicator backtest engine with AND/OR logic",
      "get_news, get_market_context, list_strategies",
    ],
  },
  {
    icon: BrainCircuit,
    title: "Memory",
    description:
      "Your trading profile, risk preferences, and conversation history inform every response. Multi-turn conversations let you drill down without repeating context.",
    bullets: [
      "User trading profile persisted across sessions",
      "Multi-turn conversational analysis",
      "Context carries forward within a session",
    ],
  },
  {
    icon: Bot,
    title: "Autonomy",
    description:
      "The AI decides which tools to call, in what order, and what to prioritize — without hand-holding. You ask once. It works end-to-end.",
    bullets: [
      "Orchestrates multi-step analysis from a single prompt",
      "Standard mode (GPT-4o) + Reasoning mode (xAI/Grok)",
      "No templates, no configuration required",
    ],
  },
  {
    icon: ShieldCheck,
    title: "Transparency",
    description:
      "You see every tool call, every data point, every step in the reasoning chain. No black boxes. The AI shows its work so you can verify before acting.",
    bullets: [
      "Tool call indicators show what the AI is doing",
      "Data sources and indicator values are surfaced",
      "Reasoning mode exposes the full chain of thought",
    ],
  },
];

export function HomeFeatures() {
  return (
    <section className="py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="The five layers"
          title="Built for the AI to work, not just answer."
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
