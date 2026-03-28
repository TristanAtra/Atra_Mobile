import { useState } from "react";
import { ChevronRight, TrendingUp, Clock, Shield, MessageCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import type {
  CommunicationTone,
  ExperienceLevel,
  RiskTolerance,
  TradingStyle,
  UserProfile,
} from "@/types/userProfile";

interface OnboardingModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onComplete: (profile: UserProfile) => void;
  onSkip: (profile: UserProfile) => void;
}

interface OptionCard<T> {
  value: T;
  label: string;
  description: string;
}

const EXPERIENCE_OPTIONS: OptionCard<ExperienceLevel>[] = [
  { value: "beginner", label: "Beginner", description: "New to trading, learning the basics" },
  {
    value: "intermediate",
    label: "Intermediate",
    description: "Comfortable with charts and indicators",
  },
  { value: "advanced", label: "Advanced", description: "Experienced with complex strategies" },
];

const STYLE_OPTIONS: OptionCard<TradingStyle>[] = [
  {
    value: "day_trading",
    label: "Day Trading",
    description: "Open and close positions within the same day",
  },
  { value: "swing", label: "Swing Trading", description: "Hold positions for days to weeks" },
  { value: "long_term", label: "Long-Term", description: "Hold positions for months to years" },
  { value: "mixed", label: "Mixed", description: "Combination of different time horizons" },
];

const RISK_OPTIONS: OptionCard<RiskTolerance>[] = [
  { value: "low", label: "Low", description: "Prefer capital preservation over big gains" },
  { value: "medium", label: "Medium", description: "Balanced risk-reward approach" },
  { value: "high", label: "High", description: "Comfortable with volatility for higher returns" },
];

const TONE_OPTIONS: OptionCard<CommunicationTone>[] = [
  { value: "casual", label: "Casual", description: "Conversational and easy-going explanations" },
  { value: "professional", label: "Professional", description: "Formal, data-driven analysis" },
  { value: "educational", label: "Educational", description: "Detailed explanations with context" },
];

const STEP_ICONS = [
  <TrendingUp key="trend" className="h-5 w-5" />,
  <Clock key="clock" className="h-5 w-5" />,
  <Shield key="shield" className="h-5 w-5" />,
  <MessageCircle key="msg" className="h-5 w-5" />,
];

const STEP_TITLES = [
  "Your Experience Level",
  "Your Trading Style",
  "Your Risk Tolerance",
  "Communication Preference",
];

const STEP_DESCRIPTIONS = [
  "How would you describe your trading experience?",
  "What kind of trader are you?",
  "How do you approach risk?",
  "How should the AI communicate with you?",
];

function SelectionCard<T extends string>({
  option,
  selected,
  onSelect,
}: {
  option: OptionCard<T>;
  selected: boolean;
  onSelect: (value: T) => void;
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(option.value)}
      className={cn(
        "w-full rounded-lg border p-4 text-left transition-all hover:border-primary/60 focus:outline-none focus:ring-2 focus:ring-ring",
        selected ? "border-primary bg-primary/10" : "border-border bg-card",
      )}
    >
      <div className="text-sm font-medium text-foreground">{option.label}</div>
      <div className="mt-0.5 text-xs text-muted-foreground">{option.description}</div>
    </button>
  );
}

export function OnboardingModal({ open, onOpenChange, onComplete, onSkip }: OnboardingModalProps) {
  const [step, setStep] = useState(0);
  const [profile, setProfile] = useState<UserProfile>({});

  const totalSteps = 4;
  const isLastStep = step === totalSteps - 1;

  const handleSelect = (field: keyof UserProfile, value: string) => {
    setProfile((prev) => ({ ...prev, [field]: value }));
  };

  const handleNext = () => {
    if (isLastStep) {
      onComplete(profile);
    } else {
      setStep((s) => s + 1);
    }
  };

  const handleSkip = () => {
    onSkip(profile);
  };

  const handleOpenChange = (nextOpen: boolean) => {
    if (!nextOpen) {
      handleSkip();
    }
    onOpenChange(nextOpen);
  };

  const renderStep = () => {
    switch (step) {
      case 0:
        return EXPERIENCE_OPTIONS.map((opt) => (
          <SelectionCard
            key={opt.value}
            option={opt}
            selected={profile.experience_level === opt.value}
            onSelect={(v) => handleSelect("experience_level", v)}
          />
        ));
      case 1:
        return STYLE_OPTIONS.map((opt) => (
          <SelectionCard
            key={opt.value}
            option={opt}
            selected={profile.trading_style === opt.value}
            onSelect={(v) => handleSelect("trading_style", v)}
          />
        ));
      case 2:
        return RISK_OPTIONS.map((opt) => (
          <SelectionCard
            key={opt.value}
            option={opt}
            selected={profile.risk_tolerance === opt.value}
            onSelect={(v) => handleSelect("risk_tolerance", v)}
          />
        ));
      case 3:
        return TONE_OPTIONS.map((opt) => (
          <SelectionCard
            key={opt.value}
            option={opt}
            selected={profile.communication_tone === opt.value}
            onSelect={(v) => handleSelect("communication_tone", v)}
          />
        ));
      default:
        return null;
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="max-w-md gap-0 overflow-hidden p-0">
        {/* Progress bar */}
        <div className="h-1 w-full bg-muted">
          <div
            className="h-1 bg-primary transition-all duration-300"
            style={{ width: `${((step + 1) / totalSteps) * 100}%` }}
          />
        </div>

        <div className="p-6">
          <DialogHeader className="mb-5">
            <div className="mb-2 flex items-center gap-2 text-primary">
              {STEP_ICONS[step]}
              <span className="text-xs font-medium text-muted-foreground">
                Step {step + 1} of {totalSteps}
              </span>
            </div>
            <DialogTitle className="text-lg">{STEP_TITLES[step]}</DialogTitle>
            <DialogDescription>{STEP_DESCRIPTIONS[step]}</DialogDescription>
          </DialogHeader>

          <div className="flex flex-col gap-2.5">{renderStep()}</div>

          <div className="mt-6 flex items-center justify-between">
            <Button
              variant="ghost"
              size="sm"
              onClick={handleSkip}
              className="text-xs text-muted-foreground"
            >
              Skip for now
            </Button>
            <Button size="sm" onClick={handleNext} className="gap-1.5">
              {isLastStep ? "Finish" : "Next"}
              {!isLastStep && <ChevronRight className="h-3.5 w-3.5" />}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
