import { MarketingLayout } from "@/components/marketing/MarketingLayout";
import { PageSEO } from "@/components/PageSEO";
import { AnimatedSection } from "@/components/marketing/AnimatedSection";
import { AboutMission } from "@/components/marketing/AboutMission";
import { AboutValues } from "@/components/marketing/AboutValues";
import { RoadmapPreview } from "@/components/marketing/RoadmapPreview";
import { AboutSecurity } from "@/components/marketing/AboutSecurity";
import { CTABanner } from "@/components/marketing/CTABanner";

const About = () => {
  return (
    <>
      <PageSEO
        path="/about"
        title="About — Atra"
        description="Learn about Atra's mission to make AI-powered market analysis accessible to every trader."
      />
      <MarketingLayout>
        {/* Hero */}
        <section className="relative overflow-hidden py-20 sm:py-28">
          <div
            className="pointer-events-none absolute inset-0 bg-gradient-to-b from-primary/[0.05] via-transparent to-transparent"
            aria-hidden
          />
          <AnimatedSection className="relative z-10 mx-auto max-w-3xl px-4 text-center sm:px-6">
            <p className="text-sm font-semibold uppercase tracking-widest text-primary">About</p>
            <h1 className="mt-4 text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
              Built for traders, by traders.
            </h1>
            <p className="mt-6 text-lg leading-relaxed text-muted-foreground">
              The gap between a chatbot on a chart and a real analyst is the gap between a search
              engine and an employee. We're building the platform that closes it.
            </p>
          </AnimatedSection>
        </section>

        <AboutMission />
        <AboutValues />
        <RoadmapPreview />
        <AboutSecurity />

        <CTABanner
          title="Meet your AI analyst."
          description="Start with the free tier. No credit card, no commitment."
          buttonText="Get Started Free"
        />
      </MarketingLayout>
    </>
  );
};

export default About;
