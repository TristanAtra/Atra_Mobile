import { MarketingLayout } from "@/components/marketing/MarketingLayout";
import { PageSEO } from "@/components/PageSEO";
import { AnimatedSection } from "@/components/marketing/AnimatedSection";
import { SceneSection } from "@/components/marketing/SceneSection";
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
        {/* Hero — soft cloud fading into cream */}
        <SceneSection image="/scenes/33072127.jpg" overlay="bright">
          <div className="pb-32 pt-20 sm:pb-40 sm:pt-28">
            <AnimatedSection className="mx-auto max-w-3xl px-4 text-center sm:px-6">
              <h1 className="mt-4 text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
                Built for traders, by traders.
              </h1>
              <p className="mt-6 text-lg leading-relaxed text-muted-foreground">
                The gap between a chatbot on a chart and a real analyst is the gap between a search
                engine and an employee. We're building the platform that closes it.
              </p>
            </AnimatedSection>
          </div>
        </SceneSection>

        <AboutMission />
        <AboutValues />
        <RoadmapPreview />
        <AboutSecurity />

        <CTABanner
          title="Meet your AI analyst."
          description="Start with the free tier. No credit card, no commitment."
          buttonText="Get Started Free"
          variant="dark"
        />
      </MarketingLayout>
    </>
  );
};

export default About;
