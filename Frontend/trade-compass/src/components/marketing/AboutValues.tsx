import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import { Eye, Zap, BrainCircuit, Bot, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface Value {
  icon: LucideIcon;
  title: string;
  description: string;
}

const VALUES: Value[] = [
  {
    icon: Eye,
    title: "Perception",
    description:
      "The AI reads real market data — price action, indicators, support/resistance — not just text. Every analysis is grounded in live OHLCV data. The AI sees the chart.",
  },
  {
    icon: Zap,
    title: "Action",
    description:
      "8 purpose-built tools give the AI hands: scanning symbols, scoring setups, running backtests, comparing strategies. Not generating text about trading — doing the work.",
  },
  {
    icon: BrainCircuit,
    title: "Memory",
    description:
      "Your trading profile and preferences persist across sessions. Multi-turn conversations let you drill down without restating context. The AI gets better at your style over time.",
  },
  {
    icon: Bot,
    title: "Autonomy",
    description:
      "The AI decides which tools to call, in what order, and what to prioritize — from a single question. You supervise. It works. That's the model we're building toward.",
  },
  {
    icon: ShieldCheck,
    title: "Transparency",
    description:
      "No black-box models. You see every tool call, every data point, every step in the reasoning chain. The AI shows its work so you can verify before acting.",
  },
];

export function AboutValues() {
  return (
    <section className="py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading label="Principles" title="The five layers we build around." />

        <div className="mt-14 grid grid-cols-1 gap-6 sm:grid-cols-2">
          {VALUES.map((value, i) => (
            <AnimatedSection key={value.title} delay={i * 0.08}>
              <div className="h-full rounded-xl border border-border/40 bg-card p-6 sm:p-8">
                <div className="inline-flex rounded-lg bg-primary/10 p-2.5">
                  <value.icon className="h-5 w-5 text-primary" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-foreground">{value.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                  {value.description}
                </p>
              </div>
            </AnimatedSection>
          ))}
        </div>
      </div>
    </section>
  );
}
