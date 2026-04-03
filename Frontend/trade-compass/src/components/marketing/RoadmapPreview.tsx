import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

interface Phase {
  number: string;
  title: string;
  description: string;
  status: "LIVE" | "BUILDING" | "PLANNED";
}

const PHASES: Phase[] = [
  {
    number: "Phase 1",
    title: "The AI Has Eyes",
    description:
      "Live market data, 9 indicator types, chart analysis, support/resistance detection. The AI can see.",
    status: "LIVE",
  },
  {
    number: "Phase 2",
    title: "The AI Has Hands",
    description:
      "8 AI tools: scan symbols, score setups, run backtests, compare results. The AI can act.",
    status: "LIVE",
  },
  {
    number: "Phase 3",
    title: "The AI Never Sleeps",
    description:
      "Persistent memory, watchlists, scheduled scans, and alerts. The AI stays on watch.",
    status: "BUILDING",
  },
  {
    number: "Phase 4",
    title: "The AI Evolves",
    description:
      "Learns your risk tolerance, adapts its analysis style, builds a model of your portfolio.",
    status: "PLANNED",
  },
];

const STATUS_STYLES: Record<Phase["status"], string> = {
  LIVE: "border-transparent bg-primary text-primary-foreground",
  BUILDING: "border-transparent bg-amber-500/20 text-amber-400",
  PLANNED: "border-border/60 text-muted-foreground",
};

export function RoadmapPreview() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="Roadmap"
          title="Building toward full autonomy."
          description="Four phases. Each one expands what the AI can perceive, do, remember, and learn."
        />

        <div className="relative mt-14">
          {/* Connector line — hidden on mobile */}
          <div
            className="absolute left-0 right-0 top-7 hidden h-px bg-border/40 md:block"
            aria-hidden
          />

          <div className="grid grid-cols-1 gap-8 md:grid-cols-4">
            {PHASES.map((phase, i) => (
              <AnimatedSection key={phase.number} delay={i * 0.1}>
                <div className="flex flex-col">
                  {/* Dot on the connector line */}
                  <div className="mb-5 hidden items-center md:flex">
                    <div
                      className={cn(
                        "h-3.5 w-3.5 rounded-full border-2",
                        phase.status === "LIVE"
                          ? "border-primary bg-primary"
                          : phase.status === "BUILDING"
                            ? "border-amber-500 bg-amber-500/30"
                            : "border-border/60 bg-background",
                      )}
                    />
                  </div>

                  <div
                    className={cn(
                      "flex-1 rounded-xl border p-5",
                      phase.status === "LIVE"
                        ? "border-primary/30 bg-primary/5"
                        : phase.status === "BUILDING"
                          ? "border-amber-500/20 bg-amber-500/5"
                          : "border-border/40 bg-card",
                    )}
                  >
                    <div className="mb-3 flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-muted-foreground">
                        {phase.number}
                      </span>
                      <Badge className={cn("text-xs", STATUS_STYLES[phase.status])}>
                        {phase.status}
                      </Badge>
                    </div>
                    <h3 className="mb-2 text-sm font-semibold text-foreground">{phase.title}</h3>
                    <p className="text-xs leading-relaxed text-muted-foreground">
                      {phase.description}
                    </p>
                  </div>
                </div>
              </AnimatedSection>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
