import { useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  BarChart3,
  Compass,
  Loader2,
  MessageSquare,
  Send,
  Sparkles,
  Target,
  ThumbsDown,
  ThumbsUp,
  TrendingDown,
  TrendingUp,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import type { AIAnalysisResponse, AskChartResponse } from "@/hooks/useAIAnalysis";

interface AIAnalysisPanelProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  onRunAnalysis: () => void;
  result: AIAnalysisResponse | null;
  isLoading: boolean;
  error: Error | null;
  symbol: string;
  timeframe: string;
  onAskQuestion: (question: string) => void;
  askResult: AskChartResponse | null;
  isAskLoading: boolean;
  askError: Error | null;
  onAskFeedback?: (logId: string, rating: boolean) => void;
}

const SECTION_META: Record<string, { icon: typeof TrendingUp; color: string }> = {
  trend: { icon: TrendingUp, color: "text-chart-1" },
  momentum: { icon: Activity, color: "text-chart-2" },
  volatility: { icon: BarChart3, color: "text-chart-3" },
  "key levels": { icon: Target, color: "text-chart-4" },
  bias: { icon: Compass, color: "text-chart-5" },
};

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

export function AIAnalysisPanel({
  isOpen,
  onOpenChange,
  onRunAnalysis,
  result,
  isLoading,
  error,
  symbol,
  timeframe,
  onAskQuestion,
  askResult,
  isAskLoading,
  askError,
  onAskFeedback,
}: AIAnalysisPanelProps) {
  const [questionInput, setQuestionInput] = useState("");
  const [askThumbsRating, setAskThumbsRating] = useState<boolean | null>(null);
  const sections = useMemo(() => (result ? parseAnalysis(result.analysis) : []), [result]);

  const biasSection = sections.find((s) => s.heading.toLowerCase() === "bias");
  const biasText = biasSection?.body.toLowerCase() ?? "";
  const isBullish = biasText.includes("bullish");
  const isBearish = biasText.includes("bearish");

  return (
    <div className="flex h-full w-80 flex-shrink-0 flex-col border-r border-border/50 bg-background">
      <div className="flex shrink-0 items-center justify-between border-b border-border/50 px-4 py-3">
        <div className="flex items-center gap-2 text-sm font-medium">
          <Sparkles className="h-4 w-4 text-primary" />
          AI Analysis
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
                Analyze
              </>
            )}
          </Button>
        </div>

        {/* Content area */}
        <ScrollArea className="flex-1">
          <div className="px-4 py-3">
            {/* Loading state */}
            {isLoading && (
              <div className="flex flex-col items-center gap-3 py-12">
                <div className="relative">
                  <div className="absolute inset-0 animate-ping rounded-full bg-primary/20" />
                  <div className="relative rounded-full bg-primary/10 p-3">
                    <Sparkles className="h-5 w-5 animate-pulse text-primary" />
                  </div>
                </div>
                <div className="text-center">
                  <p className="text-xs font-medium text-foreground">Analyzing {symbol}</p>
                  <p className="mt-0.5 text-[10px] text-muted-foreground">
                    Computing indicators & generating insights...
                  </p>
                </div>
              </div>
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
                  <Sparkles className="h-5 w-5 text-muted-foreground" />
                </div>
                <div className="text-center">
                  <p className="text-xs font-medium text-foreground">AI-Powered Analysis</p>
                  <p className="mt-1 max-w-[13rem] text-[10px] text-muted-foreground">
                    Get instant technical analysis powered by GPT. Trend, momentum, volatility, and
                    key levels — all in one click.
                  </p>
                </div>
                <Button size="sm" onClick={onRunAnalysis} className="mt-1 h-8 gap-1.5 px-4 text-xs">
                  <Sparkles className="h-3.5 w-3.5" />
                  Run Analysis
                </Button>
              </div>
            )}

            {/* Results */}
            {!isLoading && result && sections.length > 0 && (
              <div className="space-y-3">
                {/* Bias badge */}
                {biasSection && (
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
                        Bias
                      </p>
                      <p
                        className={cn(
                          "mt-0.5 text-[11px] font-medium leading-snug",
                          isBullish && "text-bullish",
                          isBearish && "text-bearish",
                          !isBullish && !isBearish && "text-foreground",
                        )}
                      >
                        {biasSection.body}
                      </p>
                    </div>
                  </div>
                )}

                {/* Analysis sections */}
                {sections
                  .filter((s) => s.heading.toLowerCase() !== "bias")
                  .filter((s) => !s.heading.toLowerCase().includes("technical analysis"))
                  .map((section, i) => {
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
                  {result.symbol} {result.timeframe.toUpperCase()}
                </div>
              </div>
            )}

            {/* ── Ask a question ── */}
            <div className="mt-3 border-t border-border/50 pt-3">
              <div className="flex items-center gap-1.5 pb-2">
                <MessageSquare className="h-3.5 w-3.5 text-primary" />
                <span className="text-[11px] font-semibold text-foreground">
                  Ask about this chart
                </span>
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const trimmed = questionInput.trim();
                  if (trimmed.length >= 5) {
                    onAskQuestion(trimmed);
                    setQuestionInput("");
                    setAskThumbsRating(null);
                  }
                }}
                className="flex gap-1.5"
              >
                <div className="relative flex-1">
                  <Input
                    value={questionInput}
                    onChange={(e) => setQuestionInput(e.target.value.slice(0, 500))}
                    placeholder="Ask about this chart..."
                    disabled={isAskLoading}
                    className="h-8 pr-12 text-xs"
                  />
                  <span className="pointer-events-none absolute right-2 top-1/2 -translate-y-1/2 text-[9px] text-muted-foreground/50">
                    {questionInput.length}/500
                  </span>
                </div>
                <Button
                  type="submit"
                  size="sm"
                  disabled={questionInput.trim().length < 5 || isAskLoading}
                  className="h-8 w-8 shrink-0 p-0"
                >
                  {isAskLoading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                </Button>
              </form>

              {/* Ask loading */}
              {isAskLoading && (
                <div className="mt-3 flex items-center gap-2 py-4 text-center">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
                  <span className="text-[10px] text-muted-foreground">Thinking...</span>
                </div>
              )}

              {/* Ask error — classification rejection gets a friendly inline warning */}
              {!isAskLoading && askError && (
                <div
                  className={cn(
                    "mt-3 rounded-lg border px-3 py-2.5",
                    askError.message.includes("financial markets or trading")
                      ? "border-yellow-500/30 bg-yellow-500/5"
                      : "border-destructive/30 bg-destructive/5",
                  )}
                >
                  <p
                    className={cn(
                      "text-[11px]",
                      askError.message.includes("financial markets or trading")
                        ? "text-yellow-600 dark:text-yellow-400"
                        : "text-destructive",
                    )}
                  >
                    {askError.message.includes("financial markets or trading")
                      ? "I can only answer questions about financial markets and trading. Try rephrasing your question."
                      : askError.message}
                  </p>
                </div>
              )}

              {/* Ask result */}
              {!isAskLoading && askResult && (
                <div className="mt-3 space-y-2">
                  <p className="text-[10px] font-medium italic text-muted-foreground">
                    &ldquo;{askResult.question}&rdquo;
                  </p>
                  <div className="rounded-lg border border-border/60 bg-card/50">
                    <div className="space-y-1.5 px-3 py-2.5">{renderBody(askResult.answer)}</div>
                  </div>
                  {askResult.log_id && onAskFeedback && (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => {
                          if (!askResult.log_id || !onAskFeedback) return;
                          setAskThumbsRating(true);
                          onAskFeedback(askResult.log_id, true);
                        }}
                        className={cn(
                          "rounded p-0.5 transition-colors hover:bg-muted",
                          askThumbsRating === true ? "text-green-500" : "text-muted-foreground/40",
                        )}
                        title="Helpful"
                        aria-label="Mark as helpful"
                      >
                        <ThumbsUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          if (!askResult.log_id || !onAskFeedback) return;
                          setAskThumbsRating(false);
                          onAskFeedback(askResult.log_id, false);
                        }}
                        className={cn(
                          "rounded p-0.5 transition-colors hover:bg-muted",
                          askThumbsRating === false
                            ? "text-destructive"
                            : "text-muted-foreground/40",
                        )}
                        title="Not helpful"
                        aria-label="Mark as not helpful"
                      >
                        <ThumbsDown className="h-3 w-3" />
                      </button>
                    </div>
                  )}
                  <p className="text-center text-[9px] text-muted-foreground/50">
                    AI-generated analysis for educational purposes. Not financial advice.
                  </p>
                </div>
              )}
            </div>
          </div>
        </ScrollArea>
      </div>
    </div>
  );
}
