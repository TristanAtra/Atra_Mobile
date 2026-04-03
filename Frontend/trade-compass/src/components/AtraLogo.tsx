import { cn } from "@/lib/utils";

interface AtraLogoProps {
  /** Control whether the "ATRA" wordmark appears next to the icon */
  showText?: boolean;
  /** Extra classes applied to the outer wrapper */
  className?: string;
  /** Height of the icon in pixels (width derived from aspect ratio) */
  iconSize?: number;
  /** Text size Tailwind class e.g. "text-xl" */
  textSize?: string;
}

export function AtraLogo({
  showText = true,
  className,
  iconSize = 36,
  textSize = "text-2xl",
}: AtraLogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-3", className)}>
      {/* Overlapping A's — square, no bg, black thick lines */}
      <svg
        xmlns="http://www.w3.org/2000/svg"
        width={iconSize}
        height={iconSize}
        viewBox="0 0 100 100"
        role="img"
        aria-label="Atra"
        className="shrink-0"
      >
        {/* Upright A (legs) */}
        <line x1="50" y1="22" x2="18" y2="88" stroke="currentColor" strokeWidth="8" strokeLinecap="round" />
        <line x1="50" y1="22" x2="82" y2="88" stroke="currentColor" strokeWidth="8" strokeLinecap="round" />
        {/* Inverted A (arms) */}
        <line x1="50" y1="65" x2="8" y2="12" stroke="currentColor" strokeWidth="8" strokeLinecap="round" />
        <line x1="50" y1="65" x2="92" y2="12" stroke="currentColor" strokeWidth="8" strokeLinecap="round" />
      </svg>

      {showText && (
        <span className={cn("font-medium tracking-[0.22em] text-foreground", textSize)}>ATRA</span>
      )}
    </span>
  );
}
