import { AnimatedSection } from "./AnimatedSection";
import { Check } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface SolutionPillarProps {
  icon: LucideIcon;
  title: string;
  subtitle: string;
  narrative: string;
  capabilities: string[];
  reversed?: boolean;
}

export function SolutionPillar({
  icon: Icon,
  title,
  subtitle,
  narrative,
  capabilities,
  reversed = false,
}: SolutionPillarProps) {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div
        className={`mx-auto flex max-w-6xl flex-col items-center gap-12 px-4 sm:px-6 md:flex-row md:gap-16 lg:px-8 ${reversed ? "md:flex-row-reverse" : ""}`}
      >
        {/* Text side */}
        <AnimatedSection className="flex-1">
          <div className="inline-flex rounded-lg bg-primary/10 p-3">
            <Icon className="h-6 w-6 text-primary" />
          </div>
          <p className="mt-4 font-mono text-xs font-medium uppercase tracking-widest text-primary">
            {subtitle}
          </p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
            {title}
          </h2>
          <p className="mt-4 max-w-lg text-base leading-relaxed text-muted-foreground">
            {narrative}
          </p>
          <ul className="mt-8 space-y-3">
            {capabilities.map((cap) => (
              <li key={cap} className="flex items-start gap-3 text-sm text-muted-foreground">
                <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                {cap}
              </li>
            ))}
          </ul>
        </AnimatedSection>

        {/* Visual side */}
        <AnimatedSection delay={0.12} className="flex-1">
          <div className="aspect-[4/3] w-full rounded-xl border border-border/40 bg-gradient-to-br from-primary/[0.05] via-transparent to-card shadow-sm" />
        </AnimatedSection>
      </div>
    </section>
  );
}
