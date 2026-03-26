import { cn } from "@/lib/utils";

interface AtraLogoProps {
  /** Control whether the "Atra" wordmark appears next to the icon */
  showText?: boolean;
  /** Extra classes applied to the outer wrapper */
  className?: string;
  /** Size of the square icon in pixels */
  iconSize?: number;
  /** Text size Tailwind class e.g. "text-xl" */
  textSize?: string;
}

export function AtraLogo({
  showText = true,
  className,
  iconSize = 28,
  textSize = "text-xl",
}: AtraLogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      {/* Rising-chart icon mark */}
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width={iconSize}
        height={iconSize}
        viewBox="0 0 32 32"
        role="img"
        aria-label="Atra"
        className="shrink-0"
      >
        <defs>
          <linearGradient id="atra-bg" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#0e2321" />
            <stop offset="100%" stopColor="#071615" />
          </linearGradient>
        </defs>
        <rect width="32" height="32" rx="6.4" fill="url(#atra-bg)" />
        <polyline
          points="3,23 8,25.5 13,22 26,6"
          fill="none"
          stroke="#33c9a0"
          strokeWidth="3"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        <circle cx="26" cy="6" r="4.2" fill="#f4faf8" />
        <circle cx="26" cy="6" r="2.2" fill="#33c9a0" />
      </svg>

      {showText && (
        <span className={cn("font-semibold tracking-tight text-foreground", textSize)}>Atra</span>
      )}
    </span>
  );
}
