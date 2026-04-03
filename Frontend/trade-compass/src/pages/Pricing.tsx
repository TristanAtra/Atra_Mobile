import { useState } from "react";
import { MarketingLayout } from "@/components/marketing/MarketingLayout";
import { PageSEO } from "@/components/PageSEO";
import { AnimatedSection } from "@/components/marketing/AnimatedSection";
import { PricingToggle } from "@/components/marketing/PricingToggle";
import { PricingCard } from "@/components/marketing/PricingCard";
import { PricingFAQ } from "@/components/marketing/PricingFAQ";
import { CTABanner } from "@/components/marketing/CTABanner";

const TIERS = [
  {
    tier: "Free",
    monthlyPrice: 0,
    annualPrice: 0,
    description:
      "Get started with AI analysis, real-time charting, and backtesting — no credit card required.",
    features: [
      "5 AI analyses per day",
      "Standard AI mode (OpenAI)",
      "9 indicator types",
      "6 timeframes (1m to monthly)",
      "Basic single-indicator backtesting",
      "Community support",
    ],
  },
  {
    tier: "Pro",
    monthlyPrice: 29,
    annualPrice: 23,
    description:
      "Unlimited AI with reasoning mode, multi-indicator backtesting, symbol scanning, and news.",
    features: [
      "Unlimited AI analyses",
      "Reasoning mode (xAI/Grok) for deep research",
      "Multi-indicator backtest with AND/OR logic",
      "Symbol scanning across multiple tickers",
      "News integration in AI analysis",
      "Priority support",
    ],
    isPopular: true,
  },
  {
    tier: "Team",
    monthlyPrice: 79,
    annualPrice: 63,
    description:
      "Everything in Pro for your whole team, with shared history and API access coming soon.",
    features: [
      "Everything in Pro",
      "Up to 10 seats",
      "Shared conversation history (coming soon)",
      "API access (coming soon)",
      "Dedicated account manager",
      "Invoice billing",
    ],
  },
] as const;

const Pricing = () => {
  const [isAnnual, setIsAnnual] = useState(false);

  return (
    <>
      <PageSEO
        path="/pricing"
        title="Pricing — Atra"
        description="Simple, transparent pricing for AI-powered market analysis. Start free, upgrade when you're ready."
      />
      <MarketingLayout>
        {/* Hero */}
        <section className="relative overflow-hidden py-20 sm:py-28">
          <div
            className="pointer-events-none absolute inset-0 bg-gradient-to-b from-primary/[0.05] via-transparent to-transparent"
            aria-hidden
          />
          <div className="relative z-10 mx-auto max-w-3xl px-4 text-center sm:px-6">
            <AnimatedSection>
              <p className="text-sm font-semibold uppercase tracking-widest text-primary">
                Pricing
              </p>
              <h1 className="mt-4 text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
                One analyst. Three tiers.
              </h1>
              <p className="mt-6 text-lg text-muted-foreground">
                Start analyzing for free. Unlock reasoning mode, multi-indicator backtesting, and
                symbol scanning when you're ready.
              </p>
            </AnimatedSection>

            <AnimatedSection delay={0.1} className="mt-10 flex justify-center">
              <PricingToggle isAnnual={isAnnual} onToggle={setIsAnnual} />
            </AnimatedSection>
          </div>
        </section>

        {/* Tier cards */}
        <section className="pb-20 sm:pb-28">
          <div className="mx-auto grid max-w-5xl grid-cols-1 gap-6 px-4 sm:px-6 md:grid-cols-3 lg:px-8">
            {TIERS.map((tier, i) => (
              <PricingCard key={tier.tier} {...tier} isAnnual={isAnnual} delay={i * 0.08} />
            ))}
          </div>
        </section>

        <PricingFAQ />

        <CTABanner
          title="Start with the free tier today."
          description="No credit card required. Upgrade or cancel anytime."
          buttonText="Create Free Account"
        />
      </MarketingLayout>
    </>
  );
};

export default Pricing;
