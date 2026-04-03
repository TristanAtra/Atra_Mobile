import { AnimatedSection } from "./AnimatedSection";
import { ShieldCheck, Lock, EyeOff } from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface TrustItem {
  icon: LucideIcon;
  label: string;
  description: string;
}

const ITEMS: TrustItem[] = [
  {
    icon: ShieldCheck,
    label: "Supabase Auth",
    description:
      "Industry-standard JWT authentication via Supabase. No trading credentials, brokerage connections, or API keys are ever stored.",
  },
  {
    icon: Lock,
    label: "Encrypted in Transit",
    description:
      "All API traffic is encrypted via HTTPS. Data in transit and at rest is protected by modern TLS standards.",
  },
  {
    icon: EyeOff,
    label: "Privacy First",
    description:
      "Your analysis queries are logged for quality purposes only — never sold, never shared, never used to train models.",
  },
];

export function AboutSecurity() {
  return (
    <section className="bg-[hsl(168,35%,12%)] py-20 sm:py-24">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <AnimatedSection>
          <p className="text-center font-mono text-xs font-medium uppercase tracking-widest text-[hsl(168,35%,55%)]">
            Security & Trust
          </p>
          <h2 className="mt-3 text-center text-2xl font-bold tracking-tight text-white sm:text-3xl">
            Built on infrastructure you can trust.
          </h2>
        </AnimatedSection>

        <div className="mt-14 grid grid-cols-1 gap-6 sm:grid-cols-3">
          {ITEMS.map((item, i) => (
            <AnimatedSection key={item.label} delay={i * 0.1}>
              <div className="rounded-xl border border-white/10 bg-white/[0.04] p-6 sm:p-8">
                <item.icon className="h-6 w-6 text-[hsl(168,35%,55%)]" />
                <p className="mt-4 font-mono text-sm font-semibold tracking-wide text-white">
                  {item.label}
                </p>
                <p className="mt-2 text-sm leading-relaxed text-white/60">{item.description}</p>
              </div>
            </AnimatedSection>
          ))}
        </div>
      </div>
    </section>
  );
}
