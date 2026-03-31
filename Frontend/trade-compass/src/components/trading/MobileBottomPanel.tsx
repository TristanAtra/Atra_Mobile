import { useCallback } from "react";
import { Sparkles, Beaker, Maximize2, X } from "lucide-react";
import { cn } from "@/lib/utils";

import type { ReactNode } from "react";

type PanelTab = "ai" | "lab";

interface MobileBottomPanelProps {
  activeTab: PanelTab | null;
  onTabChange: (tab: PanelTab | null) => void;
  aiChatElement: ReactNode;
  strategyLabElement: ReactNode;
  isExpanded: boolean;
  onExpandedChange: (expanded: boolean) => void;
}

export function MobileBottomPanel({
  activeTab,
  onTabChange,
  aiChatElement,
  strategyLabElement,
  isExpanded,
  onExpandedChange,
}: MobileBottomPanelProps) {
  const handleTabClick = useCallback(
    (tab: PanelTab) => {
      if (activeTab === tab) {
        onTabChange(null);
        onExpandedChange(false);
      } else {
        onTabChange(tab);
      }
    },
    [activeTab, onTabChange, onExpandedChange],
  );

  const isOpen = activeTab !== null;

  const panelClasses = isExpanded
    ? "fixed inset-0 z-50 flex flex-col bg-background"
    : "flex shrink-0 flex-col";

  return (
    <div className={panelClasses}>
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

        {/* Expand / collapse button */}
        {isOpen && (
          <button
            type="button"
            onClick={() => onExpandedChange(!isExpanded)}
            className="flex min-h-[44px] w-11 items-center justify-center text-muted-foreground transition-colors active:text-foreground"
            aria-label={isExpanded ? "Minimize panel" : "Expand panel"}
          >
            {isExpanded ? <X className="h-4 w-4" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        )}
      </div>

      {/* ── Panel content (conditional render, no swipe carousel) ── */}
      {isOpen && (
        <div
          className={cn(
            "overflow-y-auto",
            isExpanded ? "flex-1" : activeTab === "ai" ? "h-[55vh] shrink-0" : "h-[40vh] shrink-0",
          )}
        >
          {activeTab === "ai" && <div className="h-full">{aiChatElement}</div>}
          {activeTab === "lab" && <div className="h-full">{strategyLabElement}</div>}
        </div>
      )}
    </div>
  );
}
