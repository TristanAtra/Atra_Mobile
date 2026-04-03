import { cn } from "@/lib/utils";
import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

interface Level {
  code: string;
  title: string;
  description: string;
  example: string;
  active: boolean;
}

const LEVELS: Level[] = [
  {
    code: "L0",
    title: "Tool",
    description: "You ask, it answers. No memory, no initiative, no tools.",
    example: "Most chatbots today",
    active: false,
  },
  {
    code: "L1",
    title: "Analyst",
    description:
      "Reads live data, runs tools, writes structured reports. Reasons through uncertainty.",
    example: "Atra today",
    active: true,
  },
  {
    code: "L2",
    title: "Observer",
    description: "Monitors markets continuously. Alerts you when conditions match your criteria.",
    example: "Next — Phase 3",
    active: false,
  },
  {
    code: "L3",
    title: "Advisor",
    description: "Proactively surfaces setups with confidence scores. You review; it recommends.",
    example: "Planned",
    active: false,
  },
  {
    code: "L4",
    title: "Autonomous",
    description: "Executes within rules you define. Full auditability. You supervise; it acts.",
    example: "Vision",
    active: false,
  },
];

export function AutonomyLevels() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="Autonomy spectrum"
          title="Where Atra sits today — and where it's going."
          description="Every level expands what the AI can do on your behalf. You always stay in control."
        />

        <div className="mt-14 space-y-3">
          {LEVELS.map((level, i) => (
            <AnimatedSection key={level.code} delay={i * 0.08}>
              <div
                className={cn(
                  "flex items-start gap-5 rounded-xl border p-5 transition-colors",
                  level.active
                    ? "border-primary/40 bg-primary/5"
                    : "border-border/30 bg-card opacity-50",
                )}
                aria-current={level.active ? "true" : undefined}
              >
                <div
                  className={cn(
                    "flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-sm font-bold",
                    level.active
                      ? "bg-primary text-primary-foreground"
                      : "bg-muted text-muted-foreground",
                  )}
                >
                  {level.code}
                </div>

                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                    <h3
                      className={cn(
                        "text-sm font-semibold",
                        level.active ? "text-foreground" : "text-muted-foreground",
                      )}
                    >
                      {level.title}
                    </h3>
                    <span className="text-xs text-muted-foreground/60">{level.example}</span>
                  </div>
                  <p
                    className={cn(
                      "mt-1 text-sm leading-relaxed",
                      level.active ? "text-muted-foreground" : "text-muted-foreground/50",
                    )}
                  >
                    {level.description}
                  </p>
                </div>

                {level.active && (
                  <div className="hidden shrink-0 items-center sm:flex">
                    <span className="rounded-full border border-primary/30 bg-primary/10 px-2.5 py-0.5 text-xs font-medium text-primary">
                      You are here
                    </span>
                  </div>
                )}
              </div>
            </AnimatedSection>
          ))}
        </div>
      </div>
    </section>
  );
}
