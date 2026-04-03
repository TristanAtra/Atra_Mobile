import { Check, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

interface Trait {
  positive: boolean;
  label: string;
}

interface CompetitorCard {
  name: string;
  description: string;
  traits: Trait[];
  highlighted?: boolean;
}

const CARDS: CompetitorCard[] = [
  {
    name: "ChatGPT Wrappers",
    description: "Chat about stocks. No real tools, no live data, no backtesting.",
    traits: [
      { positive: false, label: "No live market data" },
      { positive: false, label: "No backtesting engine" },
      { positive: false, label: "No technical indicators" },
      { positive: false, label: "Hallucinate numbers" },
      { positive: true, label: "Natural language" },
    ],
  },
  {
    name: "Algo Platforms",
    description: "Powerful backtesting. Requires code, no AI, steep learning curve.",
    traits: [
      { positive: true, label: "Real market data" },
      { positive: true, label: "Backtesting engine" },
      { positive: true, label: "Technical indicators" },
      { positive: false, label: "No AI intelligence" },
      { positive: false, label: "Requires coding" },
    ],
  },
  {
    name: "Atra",
    description: "AI with real tools, live data, and reasoning you can see. No code needed.",
    highlighted: true,
    traits: [
      { positive: true, label: "8 AI tools with live data" },
      { positive: true, label: "Multi-indicator backtesting" },
      { positive: true, label: "9 indicator types" },
      { positive: true, label: "Reasoning chain visible" },
      { positive: true, label: "Plain English interface" },
    ],
  },
];

export function PositioningSection() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading label="Positioning" title="Not a wrapper. Not a platform. A harness." />

        <div className="mt-14 grid grid-cols-1 gap-6 md:grid-cols-3">
          {CARDS.map((card, i) => (
            <AnimatedSection key={card.name} delay={i * 0.12}>
              <div
                className={cn(
                  "flex h-full flex-col rounded-xl border bg-card p-6",
                  card.highlighted
                    ? "border-primary/40 shadow-lg shadow-primary/5"
                    : "border-border/40",
                )}
              >
                <div className="mb-1 flex items-center gap-2">
                  <h3 className="text-base font-semibold text-foreground">{card.name}</h3>
                  {card.highlighted && <Badge variant="default">Different</Badge>}
                </div>
                <p className="mb-5 text-sm leading-relaxed text-muted-foreground">
                  {card.description}
                </p>
                <ul className="mt-auto space-y-2.5">
                  {card.traits.map((trait) => (
                    <li key={trait.label} className="flex items-center gap-2.5 text-sm">
                      {trait.positive ? (
                        <Check className="h-4 w-4 shrink-0 text-primary" aria-hidden />
                      ) : (
                        <X className="h-4 w-4 shrink-0 text-muted-foreground/50" aria-hidden />
                      )}
                      <span
                        className={trait.positive ? "text-foreground" : "text-muted-foreground/70"}
                      >
                        {trait.label}
                      </span>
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
