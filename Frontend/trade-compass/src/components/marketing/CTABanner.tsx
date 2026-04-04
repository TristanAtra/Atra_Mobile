import { Button } from "@/components/ui/button";
import { AnimatedSection } from "./AnimatedSection";
import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";

interface CTABannerProps {
  title?: string;
  description?: string;
  buttonText?: string;
  /** "dark" uses the dark teal background matching the security section */
  variant?: "default" | "dark";
}

export function CTABanner({
  title = "Meet your AI analyst.",
  description = "Atra gives the AI perception, tools, and transparency — so it can work like a real analyst, not just answer questions.",
  buttonText = "Start Analyzing",
  variant = "default",
}: CTABannerProps) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const isDark = variant === "dark";

  const handleClick = () => {
    navigate(user ? "/app" : "/login");
  };

  return (
    <section
      className={
        isDark
          ? "bg-[hsl(168,35%,12%)]"
          : "border-t border-border/40 bg-gradient-to-b from-primary/[0.04] to-transparent"
      }
    >
      <AnimatedSection className="mx-auto max-w-3xl px-4 py-20 text-center sm:py-24">
        <h2
          className={`text-2xl font-bold tracking-tight sm:text-3xl ${isDark ? "text-white" : "text-foreground"}`}
        >
          {title}
        </h2>
        <p className={`mt-4 text-lg ${isDark ? "text-white/60" : "text-muted-foreground"}`}>
          {description}
        </p>
        <div className="mt-8">
          <Button
            size="lg"
            onClick={handleClick}
            className="gap-2 px-8 text-base"
            data-testid="cta-banner-button"
          >
            {buttonText}
            <ArrowRight className="h-5 w-5" />
          </Button>
        </div>
      </AnimatedSection>
    </section>
  );
}
