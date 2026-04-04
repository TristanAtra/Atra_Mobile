import { cn } from "@/lib/utils";
import { AnimatedSection } from "./AnimatedSection";

interface SectionHeadingProps {
  label?: string;
  title: string;
  description?: string;
  align?: "left" | "center";
  /** Use "dark" when rendered on a dark scene background */
  variant?: "default" | "dark";
  className?: string;
}

export function SectionHeading({
  label,
  title,
  description,
  align = "center",
  variant = "default",
  className,
}: SectionHeadingProps) {
  const isDark = variant === "dark";

  return (
    <AnimatedSection
      className={cn("mx-auto max-w-3xl", align === "center" && "text-center", className)}
    >
      {label && (
        <p
          className={cn(
            "text-sm font-semibold uppercase tracking-widest",
            isDark ? "text-white/60" : "text-primary",
          )}
        >
          {label}
        </p>
      )}
      <h2
        className={cn(
          "mt-2 text-3xl font-bold tracking-tight sm:text-4xl",
          isDark ? "text-white" : "text-foreground",
        )}
      >
        {title}
      </h2>
      {description && (
        <p
          className={cn(
            "mt-4 text-lg leading-relaxed",
            isDark ? "text-white/70" : "text-muted-foreground",
          )}
        >
          {description}
        </p>
      )}
    </AnimatedSection>
  );
}
