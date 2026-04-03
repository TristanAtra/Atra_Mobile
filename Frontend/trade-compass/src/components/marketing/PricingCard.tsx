import { Button } from "@/components/ui/button";
import { AnimatedSection } from "./AnimatedSection";
import { Check, ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { cn } from "@/lib/utils";

interface PricingCardProps {
  tier: string;
  monthlyPrice: number;
  annualPrice: number;
  description: string;
  features: string[];
  isPopular?: boolean;
  isAnnual: boolean;
  delay?: number;
}

export function PricingCard({
  tier,
  monthlyPrice,
  annualPrice,
  description,
  features,
  isPopular = false,
  isAnnual,
  delay = 0,
}: PricingCardProps) {
  const navigate = useNavigate();
  const { user } = useAuth();
  const price = isAnnual ? annualPrice : monthlyPrice;

  return (
    <AnimatedSection delay={delay}>
      <div
        className={cn(
          "relative flex h-full flex-col rounded-xl border p-6 transition-shadow sm:p-8",
          isPopular
            ? "border-primary/40 shadow-lg shadow-primary/5"
            : "border-border/40 hover:shadow-md hover:shadow-primary/5",
        )}
      >
        {isPopular && (
          <span className="absolute -top-3 left-6 rounded-full bg-primary px-4 py-1 text-xs font-semibold text-primary-foreground">
            Most Popular
          </span>
        )}

        <p className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
          {tier}
        </p>

        <div className="mt-4 flex items-baseline gap-1">
          <span className="font-mono text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
            ${price}
          </span>
          {price > 0 && <span className="text-sm text-muted-foreground">/mo</span>}
        </div>

        {isAnnual && annualPrice > 0 && (
          <p className="mt-1 font-mono text-xs text-muted-foreground">
            ${annualPrice * 12}/yr billed annually
          </p>
        )}

        <p className="mt-4 text-sm leading-relaxed text-muted-foreground">{description}</p>

        <ul className="mt-6 flex-1 space-y-3">
          {features.map((feature) => (
            <li key={feature} className="flex items-start gap-3 text-sm text-muted-foreground">
              <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
              {feature}
            </li>
          ))}
        </ul>

        <Button
          onClick={() => navigate(user ? "/app" : "/signup")}
          variant={isPopular ? "default" : "outline"}
          className="mt-8 w-full gap-2"
          data-testid={`pricing-cta-${tier.toLowerCase()}`}
        >
          {price === 0 ? "Get Started Free" : "Start Free Trial"}
          <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </AnimatedSection>
  );
}
