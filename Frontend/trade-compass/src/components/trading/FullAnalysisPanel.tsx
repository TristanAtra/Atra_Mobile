import { useMemo, useState, useRef, useCallback } from "react";
import {
  FileText,
  Loader2,
  TrendingUp,
  TrendingDown,
  Activity,
  BarChart3,
  Target,
  Compass,
  CandlestickChart,
  AlertCircle,
  Sparkles,
  X,
  MessageSquare,
  Send,
  ThumbsUp,
  ThumbsDown,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";
import { authFetch } from "@/lib/authFetch";
import { logger } from "@/lib/logger";
import type { FullAnalysisResponse } from "@/hooks/useFullAnalysis";
import type { UserProfile } from "@/types/userProfile";
import type { AskConversationTurn } from "@/hooks/useAIAnalysis";

interface AskEntry {
  question: string;
  answer: string;
  logId: string | null;
  thumbsRating: boolean | null;
}

interface FullAnalysisPanelProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onRunAnalysis: () => void;
  result: FullAnalysisResponse | null;
  isLoading: boolean;
  error: Error | null;
  symbol: string;
  timeframe: string;
  userProfile?: UserProfile | null;
}

const SECTION_META: Record<string, { icon: typeof TrendingUp; color: string }> = {
  "trend analysis": { icon: TrendingUp, color: "text-chart-1" },
  "momentum assessment": { icon: Activity, color: "text-chart-2" },
  "volatility profile": { icon: BarChart3, color: "text-chart-3" },
  "support & resistance": { icon: Target, color: "text-chart-4" },
  "price structure": { icon: CandlestickChart, color: "text-chart-5" },
  "trading bias": { icon: Compass, color: "text-primary" },
};

const SECTION_ORDER = [
  "trend analysis",
  "momentum assessment",
  "volatility profile",
  "support & resistance",
  "price structure",
  "trading bias",
];

function getSectionMeta(heading: string) {
  const key = heading.toLowerCase();
  return SECTION_META[key] ?? { icon: Activity, color: "text-muted-foreground" };
}

interface AnalysisSection {
  heading: string;
  body: string;
}

function parseAnalysis(markdown: string): AnalysisSection[] {
  const sections: AnalysisSection[] = [];
  const lines = markdown.split("\n");
  let currentHeading = "";
  let currentBody: string[] = [];

  for (const line of lines) {
    const headingMatch = line.match(/^#{1,3}\s+(.+)/);
    if (headingMatch) {
      if (currentHeading) {
        sections.push({ heading: currentHeading, body: currentBody.join("\n").trim() });
      }
      currentHeading = headingMatch[1].trim();
      currentBody = [];
    } else {
      currentBody.push(line);
    }
  }

  if (currentHeading) {
    sections.push({ heading: currentHeading, body: currentBody.join("\n").trim() });
  }

  return sections;
}

function renderBody(text: string) {
  return text.split("\n").map((line, i) => {
    if (!line.trim()) return null;

    const isBullet = line.match(/^\s*[-*]\s+(.*)/);
    const content = isBullet ? isBullet[1] : line;

    const rendered = content.split(/(\*\*[^*]+\*\*)/).map((part, j) => {
      if (part.startsWith("**") && part.endsWith("**")) {
        return (
          <span key={j} className="font-semibold text-foreground">
            {part.slice(2, -2)}
          </span>
        );
      }
      return <span key={j}>{part}</span>;
    });

    if (isBullet) {
      return (
        <li
          key={i}
          className="ml-3 list-inside list-disc text-[11px] leading-relaxed text-muted-foreground"
        >
          {rendered}
        </li>
      );
    }

    return (
      <p key={i} className="text-[11px] leading-relaxed text-muted-foreground">
        {rendered}
      </p>
    );
  });
}

function SectionSkeleton() {
  return (
    <div className="rounded-lg border border-border/60 bg-card/50">
      <div className="flex items-center gap-2 border-b border-border/40 px-3 py-2">
        <Skeleton className="h-3.5 w-3.5 rounded" />
        <Skeleton className="h-3 w-28" />
      </div>
      <div className="space-y-1.5 px-3 py-2.5">
        <Skeleton className="h-3 w-full" />
        <Skeleton className="h-3 w-5/6" />
        <Skeleton className="h-3 w-4/6" />
      </div>
    </div>
  );
}

export function FullAnalysisPanel({
  isOpen,
  onOpenChange,
  onRunAnalysis,
  result,
  isLoading,
  error,
  symbol,
  timeframe,
  userProfile,
}: FullAnalysisPanelProps) {
  const sections = useMemo(() => (result ? parseAnalysis(result.analysis) : []), [result]);

  const [questionInput, setQuestionInput] = useState("");
  const [askHistory, setAskHistory] = useState<AskEntry[]>([]);
  const [isAskLoading, setIsAskLoading] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const askEndRef = useRef<HTMLDivElement>(null);

  const sendFeedback = useCallback(async (logId: string, rating: boolean, entryIdx: number) => {
    setAskHistory((prev) =>
      prev.map((e, i) => (i === entryIdx ? { ...e, thumbsRating: rating } : e)),
    );
    try {
      await authFetch("/ai/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ log_id: logId, rating }),
      });
    } catch (err) {
      logger.warn("Feedback submission failed:", err);
    }
  }, []);

  const handleAsk = useCallback(
    async (question: string) => {
      if (!question.trim() || isAskLoading) return;
      setAskError(null);
      setIsAskLoading(true);

      const conversationHistory: AskConversationTurn[] = askHistory.flatMap((e) => [
        { role: "user" as const, content: e.question },
        { role: "assistant" as const, content: e.answer },
      ]);

      try {
        const response = await authFetch("/ai/ask", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            symbol,
            timeframe,
            question,
            user_profile: userProfile ?? undefined,
            conversation_history: conversationHistory,
          }),
        });

        if (!response.ok) {
          const err = await response.json().catch(() => ({ detail: response.statusText }));
          throw new Error(err?.detail ?? `Request failed (${response.status})`);
        }

        const data = await response.json();
        setAskHistory((prev) => [
          ...prev,
          { question, answer: data.answer, logId: data.log_id ?? null, thumbsRating: null },
        ]);
        setTimeout(() => askEndRef.current?.scrollIntoView({ behavior: "smooth" }), 50);
      } catch (err) {
        setAskError(err instanceof Error ? err.message : "Request failed");
      } finally {
        setIsAskLoading(false);
      }
    },
    [askHistory, isAskLoading, symbol, timeframe, userProfile],
  );

  const biasSectionRaw = sections.find((s) => s.heading.toLowerCase() === "trading bias");
  const biasText = biasSectionRaw?.body.toLowerCase() ?? "";
  const isBullish = biasText.includes("bullish");
  const isBearish = biasText.includes("bearish");

  const orderedSections = useMemo(() => {
    const sectionMap = new Map(sections.map((s) => [s.heading.toLowerCase(), s]));
    const ordered: AnalysisSection[] = [];
    for (const key of SECTION_ORDER) {
      const match = sectionMap.get(key);
      if (match) ordered.push(match);
    }
    // Append any unrecognised sections that the LLM might have added
    for (const section of sections) {
      if (!SECTION_ORDER.includes(section.heading.toLowerCase())) {
        ordered.push(section);
      }
    }
    return ordered;
  }, [sections]);

  if (!isOpen) return null;

  return (
    <div className="flex h-full w-80 flex-shrink-0 flex-col border-r border-border/50 bg-background">
      {/* Header */}
      <div className="flex shrink-0 items-center justify-between border-b border-border/50 px-4 py-3">
        <div className="flex items-center gap-2 text-sm font-medium">
          <FileText className="h-4 w-4 text-primary" />
          Full Analysis
        </div>
        <Button
          variant="ghost"
          size="sm"
          className="h-6 w-6 p-0"
          onClick={() => onOpenChange(false)}
        >
          <X className="h-3.5 w-3.5" />
        </Button>
      </div>

      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Action bar */}
        <div className="flex items-center gap-2 border-b border-border/50 px-4 py-3">
          <div className="flex-1">
            <p className="font-mono text-xs font-semibold text-foreground">{symbol}</p>
            <p className="text-[10px] text-muted-foreground">{timeframe.toUpperCase()} timeframe</p>
          </div>
          <Button
            size="sm"
            onClick={onRunAnalysis}
            disabled={isLoading}
            className="h-8 gap-1.5 px-3 text-xs"
          >
            {isLoading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Analyzing...
              </>
            ) : (
              <>
                <Sparkles className="h-3.5 w-3.5" />
                Run Analysis
              </>
            )}
          </Button>
        </div>

        {/* Content area */}
        <ScrollArea className="flex-1">
          <div className="space-y-3 px-4 py-3">
            {/* Loading skeleton — one card per section */}
            {isLoading && (
              <>
                {SECTION_ORDER.map((key) => (
                  <SectionSkeleton key={key} />
                ))}
              </>
            )}

            {/* Error state */}
            {!isLoading && error && (
              <div className="flex flex-col items-center gap-3 py-8">
                <div className="rounded-full bg-destructive/10 p-3">
                  <AlertCircle className="h-5 w-5 text-destructive" />
                </div>
                <div className="text-center">
                  <p className="text-xs font-medium text-foreground">Analysis failed</p>
                  <p className="mt-1 max-w-[14rem] text-[10px] text-muted-foreground">
                    {error.message}
                  </p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={onRunAnalysis}
                  className="mt-1 h-7 text-[10px]"
                >
                  Try again
                </Button>
              </div>
            )}

            {/* Empty state */}
            {!isLoading && !error && !result && (
              <div className="flex flex-col items-center gap-3 py-12">
                <div className="rounded-full bg-muted p-3">
                  <FileText className="h-5 w-5 text-muted-foreground" />
                </div>
                <div className="text-center">
                  <p className="text-xs font-medium text-foreground">6-Section Report</p>
                  <p className="mt-1 max-w-[13rem] text-[10px] text-muted-foreground">
                    Get a comprehensive structured report: Trend Analysis, Momentum, Volatility,
                    Support &amp; Resistance, Price Structure, and Trading Bias.
                  </p>
                </div>
                <Button size="sm" onClick={onRunAnalysis} className="mt-1 h-8 gap-1.5 px-4 text-xs">
                  <Sparkles className="h-3.5 w-3.5" />
                  Run Full Analysis
                </Button>
              </div>
            )}

            {/* Results */}
            {!isLoading && result && orderedSections.length > 0 && (
              <>
                {/* Trading Bias hero badge */}
                {biasSectionRaw && (
                  <div
                    className={cn(
                      "flex items-start gap-2 rounded-lg border px-3 py-2.5",
                      isBullish && "border-bullish/30 bg-bullish/5",
                      isBearish && "border-bearish/30 bg-bearish/5",
                      !isBullish && !isBearish && "border-border/60 bg-muted/30",
                    )}
                  >
                    {isBullish ? (
                      <TrendingUp className="mt-0.5 h-4 w-4 shrink-0 text-bullish" />
                    ) : isBearish ? (
                      <TrendingDown className="mt-0.5 h-4 w-4 shrink-0 text-bearish" />
                    ) : (
                      <Compass className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                    )}
                    <div className="min-w-0">
                      <p className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                        Trading Bias
                      </p>
                      <p
                        className={cn(
                          "mt-0.5 text-[11px] font-medium leading-snug",
                          isBullish && "text-bullish",
                          isBearish && "text-bearish",
                          !isBullish && !isBearish && "text-foreground",
                        )}
                      >
                        {biasSectionRaw.body}
                      </p>
                    </div>
                  </div>
                )}

                {/* All sections (Trading Bias rendered separately above; still show in list) */}
                {orderedSections.map((section, i) => {
                  const meta = getSectionMeta(section.heading);
                  const Icon = meta.icon;
                  return (
                    <div key={i} className="rounded-lg border border-border/60 bg-card/50">
                      <div className="flex items-center gap-2 border-b border-border/40 px-3 py-2">
                        <Icon className={cn("h-3.5 w-3.5", meta.color)} />
                        <span className="text-[11px] font-semibold text-foreground">
                          {section.heading}
                        </span>
                      </div>
                      <div className="space-y-1.5 px-3 py-2.5">{renderBody(section.body)}</div>
                    </div>
                  );
                })}

                <div className="pb-2 pt-1 text-center text-[9px] text-muted-foreground/60">
                  {result.symbol} {result.timeframe.toUpperCase()} · 6-section structured report
                </div>
              </>
            )}

            {/* ── Follow-up Q&A with session memory ── */}
            {result && (
              <div className="mt-1 border-t border-border/50 pt-3">
                <div className="flex items-center gap-1.5 pb-2">
                  <MessageSquare className="h-3.5 w-3.5 text-primary" />
                  <span className="text-[11px] font-semibold text-foreground">Ask a follow-up</span>
                </div>

                {/* Conversation history */}
                {askHistory.map((entry, i) => (
                  <div key={i} className="mb-2 space-y-1">
                    <div className="bg-primary/8 rounded-md px-2.5 py-1.5">
                      <p className="text-[10px] font-medium text-primary/80">You</p>
                      <p className="text-[11px] text-foreground">{entry.question}</p>
                    </div>
                    <div className="rounded-md bg-muted/50 px-2.5 py-1.5">
                      <p className="text-[10px] font-medium text-muted-foreground">AI</p>
                      <div className="space-y-0.5">{renderBody(entry.answer)}</div>
                      {entry.logId && (
                        <div className="mt-1.5 flex gap-1">
                          <button
                            onClick={() => sendFeedback(entry.logId!, true, i)}
                            className={cn(
                              "rounded p-0.5 transition-colors",
                              entry.thumbsRating === true
                                ? "text-green-500"
                                : "text-muted-foreground/40 hover:text-muted-foreground",
                            )}
                            title="Helpful"
                          >
                            <ThumbsUp className="h-3 w-3" />
                          </button>
                          <button
                            onClick={() => sendFeedback(entry.logId!, false, i)}
                            className={cn(
                              "rounded p-0.5 transition-colors",
                              entry.thumbsRating === false
                                ? "text-destructive"
                                : "text-muted-foreground/40 hover:text-muted-foreground",
                            )}
                            title="Not helpful"
                          >
                            <ThumbsDown className="h-3 w-3" />
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                <div ref={askEndRef} />

                {askError && (
                  <p className="mb-2 text-[10px] text-destructive">
                    {askError.includes("financial markets or trading")
                      ? "Please keep questions about this chart and market."
                      : askError}
                  </p>
                )}

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    const trimmed = questionInput.trim();
                    if (trimmed.length >= 5) {
                      handleAsk(trimmed);
                      setQuestionInput("");
                    }
                  }}
                  className="flex gap-1.5"
                >
                  <div className="relative flex-1">
                    <Input
                      value={questionInput}
                      onChange={(e) => setQuestionInput(e.target.value.slice(0, 500))}
                      placeholder="Ask about this analysis..."
                      disabled={isAskLoading}
                      className="h-8 pr-8 text-xs"
                    />
                    {isAskLoading && (
                      <Loader2 className="absolute right-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 animate-spin text-muted-foreground" />
                    )}
                  </div>
                  <Button
                    type="submit"
                    size="sm"
                    disabled={questionInput.trim().length < 5 || isAskLoading}
                    className="h-8 w-8 p-0"
                  >
                    <Send className="h-3.5 w-3.5" />
                  </Button>
                </form>
                <p className="mt-1 text-[9px] text-muted-foreground/50">
                  {questionInput.length}/500 · questions persist for this session
                </p>
              </div>
            )}
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
