import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

interface Integration {
  name: string;
  role: string;
}

const INTEGRATIONS: Integration[] = [
  { name: "Polygon.io", role: "Market Data" },
  { name: "OpenAI", role: "AI Analysis" },
  { name: "xAI / Grok", role: "Reasoning" },
  { name: "Supabase", role: "Auth & Storage" },
  { name: "Google", role: "Sign-In" },
];

export function IntegrationGrid() {
  return (
    <section className="border-t border-border/40 bg-card/50 py-20 sm:py-24">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="Integrations"
          title="Built on best-in-class infrastructure."
          description="Every layer of the AI harness is powered by best-in-class providers — real data, fast reasoning, and secure auth."
        />

        <AnimatedSection delay={0.1} className="mt-14">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-5">
            {INTEGRATIONS.map((int) => (
              <div
                key={int.name}
                className="flex flex-col items-center gap-2 rounded-xl border border-border/40 bg-background px-4 py-6 text-center transition-colors hover:border-primary/20"
              >
                <span className="font-mono text-sm font-semibold tracking-tight text-foreground">
                  {int.name}
                </span>
                <span className="text-xs text-muted-foreground">{int.role}</span>
              </div>
            ))}
          </div>
        </AnimatedSection>
      </div>
    </section>
  );
}
