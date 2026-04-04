import { cn } from "@/lib/utils";
import type { ReactNode } from "react";

interface SceneSectionProps {
  children: ReactNode;
  image: string;
  /** Overlay style:
   * - "fade-to-cream": dark top overlay fading to cream bg (for dark sky photos, white text)
   * - "bright": white wash overlay fading to cream bg (for bright photos, dark text)
   */
  overlay?: "fade-to-cream" | "bright";
  className?: string;
}

export function SceneSection({
  children,
  image,
  overlay = "fade-to-cream",
  className,
}: SceneSectionProps) {
  return (
    <section className={cn("relative overflow-hidden", className)}>
      <img
        src={image}
        alt=""
        aria-hidden
        className="pointer-events-none absolute inset-0 h-full w-full object-cover"
        loading="lazy"
      />
      <div
        className={cn(
          "pointer-events-none absolute inset-0",
          overlay === "fade-to-cream" &&
            "bg-gradient-to-b from-black/25 via-transparent to-[hsl(43,100%,98%)]",
          overlay === "bright" &&
            "bg-gradient-to-b from-white/60 via-white/40 to-[hsl(43,100%,98%)]",
        )}
        aria-hidden
      />
      <div className="relative z-10">{children}</div>
    </section>
  );
}
