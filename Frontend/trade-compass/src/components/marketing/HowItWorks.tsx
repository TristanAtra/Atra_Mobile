import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import { MessageSquare, Wrench, FileText } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface Step {
  number: string;
  icon: LucideIcon;
  title: string;
  description: string;
}

const STEPS: Step[] = [
  {
    number: "01",
    icon: MessageSquare,
    title: "Ask",
    description:
      "Type a question in plain English. No templates, no configuration. Just ask about any symbol, any setup.",
  },
  {
    number: "02",
    icon: Wrench,
    title: "Watch",
    description:
      "The AI calls 8 purpose-built tools — fetching live data, running indicators, scanning symbols, backtesting strategies.",
  },
  {
    number: "03",
    icon: FileText,
    title: "Read",
    description:
      "Get a full written analysis with data, reasoning, and trade signals. Ask follow-up questions to go deeper.",
  },
];

export function HowItWorks() {
  return (
    <section className="py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="How it works"
          title="Ask. Watch. Read."
          description="Three steps. No code. No spreadsheets."
        />

        <div className="relative mt-16 grid grid-cols-1 gap-10 md:grid-cols-3 md:gap-0">
          {/* Connector line — desktop only */}
          <div
            className="pointer-events-none absolute left-0 right-0 top-10 hidden h-px bg-border/60 md:block"
            aria-hidden
          />

          {STEPS.map((step, i) => (
            <AnimatedSection
              key={step.number}
              delay={i * 0.12}
              className="relative flex flex-col items-center text-center md:px-8"
            >
              {/* Number badge */}
              <div className="relative z-10 flex h-20 w-20 items-center justify-center rounded-full border border-border/60 bg-background">
                <span className="font-mono text-xs font-semibold uppercase tracking-widest text-muted-foreground">
                  {step.number}
                </span>
                <div className="absolute -bottom-1 -right-1 rounded-full bg-primary/10 p-1.5">
                  <step.icon className="h-4 w-4 text-primary" />
                </div>
              </div>

              <h3 className="mt-6 text-lg font-semibold text-foreground">{step.title}</h3>
              <p className="mt-2 max-w-xs text-sm leading-relaxed text-muted-foreground">
                {step.description}
              </p>
            </AnimatedSection>
          ))}
        </div>
      </div>
    </section>
  );
}
