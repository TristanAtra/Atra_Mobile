import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import { Eye, Wrench, BrainCircuit, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface Value {
  icon: LucideIcon;
  title: string;
  description: string;
}

const VALUES: Value[] = [
  {
    icon: Eye,
    title: "Market Perception",
    description:
      "The AI pulls live price data, runs indicators, and finds key levels. Every analysis starts with real numbers, not guesswork.",
  },
  {
    icon: Wrench,
    title: "Autonomous Execution",
    description:
      "Backtests, scans, scores, compares — the AI has tools that do what an analyst would do manually. It picks the right tool for your question.",
  },
  {
    icon: BrainCircuit,
    title: "Adaptive Memory",
    description:
      "Your risk profile and trading preferences shape every response. Follow-up questions build on what was already discussed.",
  },
  {
    icon: ShieldCheck,
    title: "Full Transparency",
    description:
      "You see every tool it called, every data point it used, and how it reached its conclusion. Nothing is hidden.",
  },
];

export function AboutValues() {
  return (
    <section className="py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="Principles"
          title="Built for the AI to work, not just answer questions."
        />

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
