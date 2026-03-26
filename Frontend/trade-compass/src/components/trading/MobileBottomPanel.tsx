import { useRef, useEffect, useCallback } from "react";
import { Sparkles, Beaker } from "lucide-react";
import { cn } from "@/lib/utils";

import type { ReactNode } from "react";

type PanelTab = "ai" | "lab";

interface MobileBottomPanelProps {
  activeTab: PanelTab | null;
  onTabChange: (tab: PanelTab | null) => void;
  aiChatElement: ReactNode;
  strategyLabElement: ReactNode;
}

export function MobileBottomPanel({
  activeTab,
  onTabChange,
  aiChatElement,
  strategyLabElement,
}: MobileBottomPanelProps) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const isUserScrolling = useRef(false);

  const handleTabClick = useCallback(
    (tab: PanelTab) => {
      if (activeTab === tab) {
        onTabChange(null);
      } else {
        onTabChange(tab);
      }
    },
    [activeTab, onTabChange],
  );

  useEffect(() => {
    if (!scrollRef.current || activeTab === null) return;
    const idx = activeTab === "ai" ? 0 : 1;
    const container = scrollRef.current;
    isUserScrolling.current = false;
    container.scrollTo({ left: idx * container.offsetWidth, behavior: "smooth" });
  }, [activeTab]);

  const handleScroll = useCallback(() => {
    if (!scrollRef.current || activeTab === null) return;
    const container = scrollRef.current;
    const scrollLeft = container.scrollLeft;
    const width = container.offsetWidth;
    if (width === 0) return;

    const idx = Math.round(scrollLeft / width);
    const newTab: PanelTab = idx === 0 ? "ai" : "lab";
    if (newTab !== activeTab) {
      isUserScrolling.current = true;
      onTabChange(newTab);
    }
  }, [activeTab, onTabChange]);

  const isOpen = activeTab !== null;

  return (
    <div className="flex shrink-0 flex-col">
      {/* ── Tab bar (min 44px height for touch targets) ── */}
      <div className="flex shrink-0 border-t border-border/50 bg-card/50">
        <button
          type="button"
          onClick={() => handleTabClick("ai")}
          className={cn(
            "flex min-h-[44px] flex-1 items-center justify-center gap-1.5 text-[11px] font-medium transition-colors",
            activeTab === "ai"
              ? "border-b-2 border-primary text-primary"
              : "text-muted-foreground active:text-foreground",
          )}
        >
          <Sparkles className="h-3.5 w-3.5" />
          AI Chat
        </button>
        <button
          type="button"
          onClick={() => handleTabClick("lab")}
          className={cn(
            "flex min-h-[44px] flex-1 items-center justify-center gap-1.5 text-[11px] font-medium transition-colors",
            activeTab === "lab"
              ? "border-b-2 border-primary text-primary"
              : "text-muted-foreground active:text-foreground",
          )}
        >
          <Beaker className="h-3.5 w-3.5 -rotate-90" />
          Strategy Lab
        </button>
      </div>

      {/* ── Panel content (swipeable) ── */}
      {isOpen && (
        <div
          ref={scrollRef}
          onScroll={handleScroll}
          className="scrollbar-thin flex h-[45vh] shrink-0 snap-x snap-mandatory overflow-x-auto overflow-y-hidden"
          style={{ scrollSnapType: "x mandatory" }}
        >
          <div className="h-full w-full shrink-0 snap-center overflow-y-auto">{aiChatElement}</div>
          <div className="h-full w-full shrink-0 snap-center overflow-y-auto">
            {strategyLabElement}
          </div>
        </div>
      )}
    </div>
  );
}
