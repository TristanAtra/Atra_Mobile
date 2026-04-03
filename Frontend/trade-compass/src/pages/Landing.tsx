import { Button } from "@/components/ui/button";
import { PageSEO } from "@/components/PageSEO";
import { MarketingLayout } from "@/components/marketing/MarketingLayout";
import { AnimatedSection } from "@/components/marketing/AnimatedSection";
import { StatsBar } from "@/components/marketing/StatsBar";
import { HomeFeatures } from "@/components/marketing/HomeFeatures";
import { WowMoment } from "@/components/marketing/WowMoment";
import { PositioningSection } from "@/components/marketing/PositioningSection";
import { DemoPreview } from "@/components/marketing/DemoPreview";
import { RoadmapPreview } from "@/components/marketing/RoadmapPreview";
import { CTABanner } from "@/components/marketing/CTABanner";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { ArrowRight } from "lucide-react";

const Landing = () => {
  const navigate = useNavigate();
  const { user } = useAuth();

  const handleLaunchApp = () => {
    navigate(user ? "/app" : "/login");
  };

  return (
    <>
      <PageSEO
        path="/"
        title="Atra — Terminal"
        description="Atra Terminal — Market analysis, indicators, and backtesting for smarter trading decisions."
      />
      <MarketingLayout>
        {/* Hero */}
        <section className="relative overflow-hidden">
          <div
            className="pointer-events-none absolute inset-0 bg-gradient-to-b from-primary/[0.07] via-transparent to-transparent"
            aria-hidden
          />
          <div className="relative z-10 mx-auto max-w-7xl px-4 pt-24 sm:px-6 sm:pt-32 lg:px-8">
            <AnimatedSection className="mx-auto max-w-3xl text-center">
              <p className="text-sm font-semibold uppercase tracking-widest text-primary">
                AI-Powered Trading Analysis
              </p>
              <h1 className="mt-4 text-4xl font-bold tracking-tight text-foreground sm:text-5xl lg:text-6xl">
                The Large Language Analyst.
              </h1>
              <p className="mx-auto mt-6 max-w-2xl text-lg text-muted-foreground sm:text-xl">
                What if your AI could read the chart, test a strategy, write the report — and
                eventually trade it for you?
              </p>
              <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:justify-center">
                <Button
                  size="lg"
                  onClick={handleLaunchApp}
                  className="gap-2 px-8 text-base"
                  data-testid="hero-cta"
                >
                  Start Analyzing
                  <ArrowRight className="h-5 w-5" />
                </Button>
                <Button
                  variant="outline"
                  size="lg"
                  onClick={() => navigate("/solutions")}
                  className="px-8 text-base"
                  data-testid="hero-secondary"
                >
                  See How It Works
                </Button>
              </div>
            </AnimatedSection>
          </div>

          {/* Spacer before stats */}
          <div className="h-20 sm:h-28" />
        </section>

        <StatsBar />
        <HomeFeatures />
        <WowMoment />
        <PositioningSection />
        <DemoPreview />
        <RoadmapPreview />

        <CTABanner
          title="Meet your AI analyst."
          description="No credit card required. Free tier includes AI analysis, charting, and backtesting."
        />
      </MarketingLayout>
    </>
  );
};

export default Landing;
