import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertCircle,
  BarChart3,
  Brain,
  CandlestickChart,
  Compass,
  FileText,
  History,
  Loader2,
  RotateCcw,
  Send,
  Sparkles,
  Target,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  TrendingDown,
  TrendingUp,
  X,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { cn } from "@/lib/utils";
import { track } from "@/lib/analytics";
import { useAIConversation } from "@/hooks/useAIConversation";
import { useFullAnalysis } from "@/hooks/useFullAnalysis";
import { BacktestResultCard } from "@/components/trading/ai/BacktestResultCard";
import { ToolCallCard } from "@/components/trading/ai/ToolCallCard";
import { AnalystCapabilities } from "@/components/trading/ai/AnalystCapabilities";
import { ComingSoonBanner } from "@/components/trading/ai/ComingSoonBanner";
import { ConversationHistory } from "@/components/trading/ai/ConversationHistory";
import type {
  AgentModelMode,
  AIStrategyConfig,
  AgentToolCallInfo,
  BacktestResultSummary,
  ChatMessage,
} from "@/types/ai";
import type { BacktestResult, IndicatorConfig, MultiIndicatorType } from "@/types/trading";
import type { UserProfile } from "@/types/userProfile";
import type { SavedSymbol } from "@/types/userAppState";
import {
  BACKTEST_TOOL_NAMES,
  mapToolCallToRules,
  selectBestBacktestResult,
} from "@/utils/aiStrategyMapping";

interface AIChatProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  symbol: string;
  timeframe: string;
  onApplyStrategy?: (config: AIStrategyConfig) => void;
  userProfile?: UserProfile | null;
  savedSymbols?: SavedSymbol[];
  loginGreeting?: string | null;
  isGreetingLoading?: boolean;
}

interface QuickAction {
  label: string;
  goal: string;
}

function getInitialActions(watchlistSymbols: string[]): QuickAction[] {
  const scanGoal =
    watchlistSymbols.length > 0
      ? `Scan these symbols and tell me which have the most interesting setups: ${watchlistSymbols.join(", ")}`
      : "Scan SPY, QQQ, DIA, IWM, AAPL, MSFT, TSLA, GOOGL and tell me which have the most interesting setups";

  return [
    {
      label: "Run a full market read",
      goal: "Analyze the current chart and give me your full assessment",
    },
    {
      label: "Find a strategy for this setup",
      goal: "Suggest a trading strategy based on current market conditions",
    },
    {
      label: "Test multiple approaches",
      goal: "Compare different strategies and tell me which performs best",
    },
    {
      label: "Scan for setups",
      goal: scanGoal,
    },
  ];
}

const WELCOME_ASSISTANT_COPY =
  "I'm your market analyst. I can read charts, run backtests, score setups, and compare strategies. Pick a shortcut below or ask me anything.";

const FOLLOWUP_ACTIONS: QuickAction[] = [
  { label: "Backtest this idea", goal: "Run a backtest using the strategy you suggested" },
  {
    label: "Optimize the parameters",
    goal: "Optimize the strategy parameters to improve performance",
  },
  {
    label: "Compare Long vs Short",
    goal: "Compare long-only vs short-only performance for this strategy",
  },
  {
    label: "Break down these results",
    goal: "Explain the backtest results and what they mean for trading",
  },
];

const LOADING_STAGES = [
  "Reading the chart...",
  "Scanning market data...",
  "Running analysis...",
  "Writing up findings...",
];

const VALID_INDICATOR_TYPES = new Set<MultiIndicatorType>([
  "ma",
  "ema",
  "rsi",
  "sr",
  "macd",
  "boll",
  "atr",
  "donchian",
  "williams",
  "obv",
]);

const LEGACY_STRATEGY_DEFAULTS: Record<string, () => IndicatorConfig[]> = {
  ma_cross: () => [
    { id: "ai-ma", type: "ma", label: "SMA", params: { fast_period: 20, slow_period: 50 } },
  ],
  rsi: () => [
    {
      id: "ai-rsi",
      type: "rsi",
      label: "RSI",
      params: { rsi_period: 14, overbought: 70, oversold: 30 },
    },
  ],
  macd: () => [
    {
      id: "ai-macd",
      type: "macd",
      label: "MACD",
      params: { fast_ema: 12, slow_ema: 26, signal_period: 9 },
    },
  ],
  breakout: () => [
    { id: "ai-sr", type: "sr", label: "S/R Breakout", params: { sensitivity: 0.5 } },
  ],
};

function mapToolCallToIndicators(toolCall: AgentToolCallInfo): IndicatorConfig[] {
  const args = toolCall.arguments;

  if (toolCall.tool_name === "run_backtest") {
    const strategy = args.strategy as string | undefined;
    const params = args.params as Record<string, unknown> | undefined;
    const factory = LEGACY_STRATEGY_DEFAULTS[strategy ?? ""];
    if (!factory) return [];
    const indicators = factory();
    if (params && indicators.length > 0) {
      indicators[0].params = { ...indicators[0].params, ...params };
    }
    return indicators;
  }

  if (toolCall.tool_name === "run_multi_indicator_backtest") {
    const raw = args.indicators as Record<string, unknown>[] | undefined;
    if (!Array.isArray(raw)) return [];
    return raw
      .filter((ind) => VALID_INDICATOR_TYPES.has(ind.type as MultiIndicatorType))
      .map((ind) => ({
        id: (ind.id as string) ?? `ai-${ind.type}`,
        type: ind.type as MultiIndicatorType,
        label: (ind.label as string) ?? String(ind.type).toUpperCase(),
        params: (ind.params as IndicatorConfig["params"]) ?? {},
      }));
  }

  // run_quick_start_backtest: single indicator from args
  if (toolCall.tool_name === "run_quick_start_backtest") {
    const indType = args.indicator_type as string | undefined;
    if (!indType || !VALID_INDICATOR_TYPES.has(indType as MultiIndicatorType)) return [];
    return [
      {
        id: `ai-qs-${indType}`,
        type: indType as MultiIndicatorType,
        label: indType.toUpperCase(),
        params: (args.params as IndicatorConfig["params"]) ?? {},
      },
    ];
  }

  // find_best_strategy: extract from top_5[0]
  if (toolCall.tool_name === "find_best_strategy") {
    const top5 = args.top_5 as Record<string, unknown>[] | undefined;
    if (!Array.isArray(top5) || top5.length === 0) return [];
    const best = top5[0];
    const indType = best.indicator_type as string | undefined;
    if (!indType || !VALID_INDICATOR_TYPES.has(indType as MultiIndicatorType)) return [];
    return [
      {
        id: `ai-best-${indType}`,
        type: indType as MultiIndicatorType,
        label: indType.toUpperCase(),
        params: (best.params_used as IndicatorConfig["params"]) ?? {},
      },
    ];
  }

  return [];
}

function buildBacktestResult(summary: BacktestResultSummary): BacktestResult {
  return {
    total_trades: summary.total_trades,
    win_rate: summary.win_rate,
    total_return: summary.total_return,
    max_drawdown: summary.max_drawdown,
    sharpe_ratio: summary.sharpe_ratio,
    profit_factor: summary.profit_factor,
    trades: summary.trades ?? [],
  };
}

// ---------------------------------------------------------------------------
// Full Analysis inline rendering helpers
// ---------------------------------------------------------------------------

const FULL_ANALYSIS_SECTION_META: Record<string, { icon: typeof TrendingUp; color: string }> = {
  "trend analysis": { icon: TrendingUp, color: "text-chart-1" },
  "momentum assessment": { icon: Activity, color: "text-chart-2" },
  "volatility profile": { icon: BarChart3, color: "text-chart-3" },
  "support & resistance": { icon: Target, color: "text-chart-4" },
  "price structure": { icon: CandlestickChart, color: "text-chart-5" },
  "trading bias": { icon: Compass, color: "text-primary" },
};

interface AnalysisSection {
  heading: string;
  body: string;
}

function parseFullAnalysis(markdown: string): AnalysisSection[] {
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

function FullAnalysisInline({
  result,
  isLoading,
  modelMode,
}: {
  result: { symbol: string; timeframe: string; analysis: string } | null;
  isLoading: boolean;
  modelMode: AgentModelMode;
}) {
  if (isLoading) {
    return (
      <div className="flex items-center gap-2 rounded-lg border border-border/40 bg-card/40 px-3 py-2">
        <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
        <span className="text-sm text-muted-foreground">
          {modelMode === "reasoning"
            ? "Running multi-pass deep analysis…"
            : "Running full analysis…"}
        </span>
      </div>
    );
  }

  if (!result) return null;

  const sections = parseFullAnalysis(result.analysis);
  const biasSection = sections.find((s) => s.heading.toLowerCase() === "trading bias");
  const biasText = biasSection?.body.toLowerCase() ?? "";
  const isBullish = biasText.includes("bullish");
  const isBearish = biasText.includes("bearish");

  return (
    <div className="space-y-2">
      {modelMode === "reasoning" && (
        <div className="mb-3 flex items-center gap-1.5">
          <span className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-xs font-medium text-amber-400">
            <Sparkles className="h-2.5 w-2.5" />
            Deep Analysis
          </span>
        </div>
      )}
      <div className="flex items-center gap-1.5">
        <FileText className="h-3.5 w-3.5 text-primary" />
        <span className="text-sm font-semibold text-foreground">Full Analysis Report</span>
        <span className="ml-auto font-mono text-xs text-muted-foreground">
          {result.symbol} {result.timeframe.toUpperCase()}
        </span>
      </div>

      {biasSection && (
        <div
          className={cn(
            "flex items-start gap-2 rounded-lg border px-3 py-2",
            isBullish && "border-bullish/30 bg-bullish/5",
            isBearish && "border-bearish/30 bg-bearish/5",
            !isBullish && !isBearish && "border-border/60 bg-muted/30",
          )}
        >
          {isBullish ? (
            <TrendingUp className="mt-0.5 h-3.5 w-3.5 shrink-0 text-bullish" />
          ) : isBearish ? (
            <TrendingDown className="mt-0.5 h-3.5 w-3.5 shrink-0 text-bearish" />
          ) : (
            <Compass className="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground" />
          )}
          <p
            className={cn(
              "text-sm leading-relaxed",
              isBullish && "text-bullish",
              isBearish && "text-bearish",
              !isBullish && !isBearish && "text-foreground",
            )}
          >
            {biasSection.body}
          </p>
        </div>
      )}

      {sections.map((section, i) => {
        const meta = FULL_ANALYSIS_SECTION_META[section.heading.toLowerCase()] ?? {
          icon: Activity,
          color: "text-muted-foreground",
        };
        const Icon = meta.icon;
        return (
          <div key={i} className="rounded-lg border border-border/60 bg-card/50">
            <div className="flex items-center gap-2 border-b border-border/40 px-3 py-1.5">
              <Icon className={cn("h-3 w-3", meta.color)} />
              <span className="text-xs font-semibold text-foreground">{section.heading}</span>
            </div>
            <div className="px-3 py-2 text-sm leading-relaxed text-foreground/90">
              <ReactMarkdown
                remarkPlugins={[remarkGfm]}
                components={{
                  p: ({ children }) => <p className="mb-1.5 last:mb-0">{children}</p>,
                  table: ({ children }) => (
                    <div className="my-1.5 overflow-x-auto rounded border border-border/30">
                      <table className="w-full text-xs">{children}</table>
                    </div>
                  ),
                  thead: ({ children }) => (
                    <thead className="border-b border-border/30 bg-muted/20">{children}</thead>
                  ),
                  th: ({ children }) => (
                    <th className="px-2 py-1 text-left font-medium text-foreground">{children}</th>
                  ),
                  td: ({ children }) => (
                    <td className="px-2 py-1 text-muted-foreground">{children}</td>
                  ),
                }}
              >
                {section.body}
              </ReactMarkdown>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function LoadingIndicator() {
  const [stageIdx, setStageIdx] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setStageIdx((prev) => (prev + 1) % LOADING_STAGES.length);
    }, 3000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex items-center gap-2 py-2">
      <div className="relative">
        <div className="absolute inset-0 animate-ping rounded-full bg-primary/20" />
        <div className="relative rounded-full bg-primary/10 p-1.5">
          <Loader2 className="h-3 w-3 animate-spin text-primary" />
        </div>
      </div>
      <span className="text-sm text-muted-foreground">{LOADING_STAGES[stageIdx]}</span>
    </div>
  );
}

function MessageBubble({
  message,
  modelMode,
  onApplyStrategy,
  onFeedback,
}: {
  message: ChatMessage;
  modelMode: AgentModelMode;
  onApplyStrategy?: (config: AIStrategyConfig) => void;
  onFeedback?: (logId: string, rating: boolean) => void;
}) {
  const [thumbsRating, setThumbsRating] = useState<boolean | null>(null);

  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-lg bg-primary/15 px-3 py-2.5">
          <p className="text-[15px] leading-6 text-foreground">{message.content}</p>
        </div>
      </div>
    );
  }

  if (message.isLoading) {
    return <LoadingIndicator />;
  }

  // Full analysis messages render with the structured section layout
  if (message.messageType === "full_analysis") {
    return (
      <FullAnalysisInline
        result={{ symbol: "", timeframe: "", analysis: message.content }}
        isLoading={false}
        modelMode={modelMode}
      />
    );
  }

  const handleThumb = (rating: boolean) => {
    if (!message.logId || !onFeedback) return;
    setThumbsRating(rating);
    onFeedback(message.logId, rating);
  };

  return (
    <div className="space-y-1.5">
      {/* Tool call transparency cards */}
      {message.toolCalls && message.toolCalls.length > 0 && (
        <div className="space-y-0.5">
          {message.toolCalls.map((tc, i) => (
            <ToolCallCard key={`${message.id}-tc-${i}`} toolCall={tc} />
          ))}
        </div>
      )}

      {/* Backtest result cards */}
      {message.backtestResults && message.backtestResults.length > 0 && (
        <>
          <div>
            {message.backtestResults.map((br, i) => {
              const backtestToolCalls = (message.toolCalls ?? []).filter((tc) =>
                (BACKTEST_TOOL_NAMES as readonly string[]).includes(tc.tool_name),
              );
              const matchingToolCall = backtestToolCalls[i] ?? backtestToolCalls[0];

              const handleApply =
                onApplyStrategy && matchingToolCall
                  ? () => {
                      const indicators = mapToolCallToIndicators(matchingToolCall);
                      const { entryRules, exitRules } = mapToolCallToRules(matchingToolCall);
                      const backtestResult = buildBacktestResult(br);
                      onApplyStrategy({ indicators, backtestResult, entryRules, exitRules });
                    }
                  : undefined;

              return (
                <BacktestResultCard
                  key={`${message.id}-bt-${i}`}
                  result={br}
                  onApply={handleApply}
                />
              );
            })}
          </div>
          <ComingSoonBanner
            featureKey="paper_trading"
            featureLabel="I'll paper-trade this for you"
          />
        </>
      )}

      {/* AI Markdown response */}
      {message.content && (
        <div className="prose-ai rounded-lg border border-border/40 bg-card/40 px-3.5 py-2.5 text-[15px] leading-6 text-foreground/95">
          <ReactMarkdown
            components={{
              h1: ({ children }) => (
                <h3 className="mb-2 mt-3 text-base font-semibold tracking-tight text-foreground first:mt-0">
                  {children}
                </h3>
              ),
              h2: ({ children }) => (
                <h4 className="mb-1.5 mt-2.5 text-[15px] font-semibold tracking-tight text-foreground first:mt-0">
                  {children}
                </h4>
              ),
              h3: ({ children }) => (
                <h5 className="mb-1.5 mt-2 text-sm font-semibold tracking-tight text-foreground first:mt-0">
                  {children}
                </h5>
              ),
              p: ({ children }) => (
                <p className="mb-2.5 text-[15px] leading-7 text-foreground/95 last:mb-0">
                  {children}
                </p>
              ),
              ul: ({ children }) => (
                <ul className="mb-2.5 ml-4 list-disc space-y-1 last:mb-0">{children}</ul>
              ),
              ol: ({ children }) => (
                <ol className="mb-2.5 ml-4 list-decimal space-y-1 last:mb-0">{children}</ol>
              ),
              li: ({ children }) => (
                <li className="text-[15px] leading-7 text-foreground/95">{children}</li>
              ),
              strong: ({ children }) => (
                <strong className="font-semibold text-foreground">{children}</strong>
              ),
              em: ({ children }) => <em className="italic text-foreground/90">{children}</em>,
              code: ({ children, className }) => {
                const isBlock = className?.includes("language-");
                if (isBlock) {
                  return (
                    <code className="block overflow-x-auto rounded bg-muted/50 px-2.5 py-2 font-mono text-xs text-foreground">
                      {children}
                    </code>
                  );
                }
                return (
                  <code className="rounded bg-muted/50 px-1.5 py-0.5 font-mono text-[0.8125rem] text-foreground">
                    {children}
                  </code>
                );
              },
              table: ({ children }) => (
                <div className="my-2 overflow-x-auto rounded border border-border/30">
                  <table className="w-full text-xs">{children}</table>
                </div>
              ),
              thead: ({ children }) => (
                <thead className="border-b border-border/30 bg-muted/20">{children}</thead>
              ),
              th: ({ children }) => (
                <th className="px-2 py-1 text-left font-medium text-foreground">{children}</th>
              ),
              td: ({ children }) => <td className="px-2 py-1 text-muted-foreground">{children}</td>,
              hr: () => <hr className="my-2 border-border/30" />,
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>
      )}

      {/* Thumbs up/down feedback — only shown when log_id is available */}
      {message.logId && onFeedback && (
        <div className="flex items-center gap-1 pt-0.5">
          <button
            type="button"
            onClick={() => handleThumb(true)}
            className={cn(
              "rounded p-0.5 transition-colors hover:bg-muted",
              thumbsRating === true ? "text-green-500" : "text-muted-foreground/40",
            )}
            title="Helpful"
            aria-label="Mark as helpful"
          >
            <ThumbsUp className="h-3 w-3" />
          </button>
          <button
            type="button"
            onClick={() => handleThumb(false)}
            className={cn(
              "rounded p-0.5 transition-colors hover:bg-muted",
              thumbsRating === false ? "text-destructive" : "text-muted-foreground/40",
            )}
            title="Not helpful"
            aria-label="Mark as not helpful"
          >
            <ThumbsDown className="h-3 w-3" />
          </button>
        </div>
      )}
    </div>
  );
}

/**
 * Extract the symbols actually analyzed in the most recent assistant message.
 * Sources (priority): tool call arguments > full analysis user message > empty.
 */
function extractAnalyzedSymbols(msgs: ChatMessage[]): string[] {
  for (let i = msgs.length - 1; i >= 0; i--) {
    const msg = msgs[i];
    if (msg.role !== "assistant" || msg.isLoading) continue;

    if (msg.toolCalls && msg.toolCalls.length > 0) {
      const symbols = new Set<string>();
      for (const tc of msg.toolCalls) {
        const args = tc.arguments;
        if (typeof args.symbol === "string") symbols.add(args.symbol.toUpperCase());
        if (Array.isArray(args.symbols)) {
          for (const s of args.symbols) {
            if (typeof s === "string") symbols.add(s.toUpperCase());
          }
        }
      }
      if (symbols.size > 0) return Array.from(symbols);
    }

    if (msg.messageType === "full_analysis" && i > 0) {
      const userMsg = msgs[i - 1];
      const match = userMsg?.content?.match(/full analysis for (\S+)/i);
      if (match) return [match[1].toUpperCase()];
    }
  }
  return [];
}

export function AIChat({
  isOpen,
  onOpenChange,
  symbol,
  timeframe,
  onApplyStrategy,
  userProfile,
  savedSymbols,
  loginGreeting,
  isGreetingLoading,
}: AIChatProps) {
  const {
    messages,
    isLoading,
    error,
    modelMode,
    conversationId,
    conversations,
    setModelMode,
    sendMessage,
    clearConversation,
    sendFeedback,
    sendFullAnalysis,
    loadConversation,
    refreshConversations,
    deleteConversation,
  } = useAIConversation(symbol, timeframe, userProfile);
  const fullAnalysisMutation = useFullAnalysis();
  const [input, setInput] = useState("");
  const [historyOpen, setHistoryOpen] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  // Auto-apply the best profitable backtest to Strategy Lab when AI finishes
  const autoAppliedRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (!onApplyStrategy || isLoading) return;
    const lastMsg = messages[messages.length - 1];
    if (!lastMsg || lastMsg.role !== "assistant" || !lastMsg.backtestResults?.length) return;
    if (autoAppliedRef.current.has(lastMsg.id)) return;
    autoAppliedRef.current.add(lastMsg.id);

    const btToolCalls = (lastMsg.toolCalls ?? []).filter((tc) =>
      (BACKTEST_TOOL_NAMES as readonly string[]).includes(tc.tool_name),
    );
    const best = selectBestBacktestResult(lastMsg.backtestResults, btToolCalls);
    if (!best) return;

    const indicators = mapToolCallToIndicators(best.toolCall);
    const { entryRules, exitRules } = mapToolCallToRules(best.toolCall);
    const backtestResult = buildBacktestResult(best.result);
    onApplyStrategy({ indicators, backtestResult, entryRules, exitRules });
  }, [messages, isLoading, onApplyStrategy]);

  const handleSend = useCallback(
    (goal: string) => {
      const trimmed = goal.trim();
      if (trimmed.length < 3 || isLoading) return;
      track("ai_chat_message_sent", { symbol, timeframe, model_mode: modelMode });
      sendMessage(trimmed);
      setInput("");
    },
    [isLoading, modelMode, sendMessage, symbol, timeframe],
  );

  const handleSubmit = useCallback(
    (e: React.FormEvent) => {
      e.preventDefault();
      handleSend(input);
    },
    [handleSend, input],
  );

  const handleQuickAction = useCallback(
    (goal: string) => {
      handleSend(goal);
    },
    [handleSend],
  );

  const hasMessages = messages.length > 0;

  const analyzedSymbols = useMemo(() => extractAnalyzedSymbols(messages), [messages]);

  const contextDisplay = useMemo(() => {
    if (!hasMessages || analyzedSymbols.length === 0) {
      return { label: "Default context", symbols: [symbol], timeframe, isDefault: true };
    }
    if (analyzedSymbols.length === 1 && analyzedSymbols[0] === symbol.toUpperCase()) {
      return { label: "Analyzing", symbols: [symbol], timeframe, isDefault: false };
    }
    if (analyzedSymbols.length === 1) {
      return { label: "Analyzing", symbols: analyzedSymbols, timeframe, isDefault: false };
    }
    return { label: "Scanning", symbols: analyzedSymbols, timeframe, isDefault: false };
  }, [hasMessages, analyzedSymbols, symbol, timeframe]);

  const hasBacktestResults = messages.some(
    (m) => m.backtestResults && m.backtestResults.length > 0,
  );

  const initialActions = useMemo(
    () => getInitialActions((savedSymbols ?? []).map((s) => s.symbol)),
    [savedSymbols],
  );

  const quickActions = useMemo<QuickAction[]>(() => {
    if (!hasMessages) return initialActions;
    if (hasBacktestResults) return FOLLOWUP_ACTIONS;
    return [...FOLLOWUP_ACTIONS.slice(0, 1), ...initialActions.slice(1)];
  }, [hasMessages, hasBacktestResults, initialActions]);

  const lastUserGoal = useMemo(() => {
    const userMsgs = messages.filter((m) => m.role === "user");
    return userMsgs.length > 0 ? userMsgs[userMsgs.length - 1].content : null;
  }, [messages]);

  const handleRetry = useCallback(() => {
    if (lastUserGoal) {
      track("ai_chat_retry", { symbol, timeframe, model_mode: modelMode });
      sendMessage(lastUserGoal);
    }
  }, [lastUserGoal, modelMode, sendMessage, symbol, timeframe]);

  return (
    <div className="flex h-full w-full flex-shrink-0 flex-col border-r border-border/50 bg-background antialiased [-webkit-font-smoothing:antialiased]">
      {/* Header */}
      <div className="flex shrink-0 items-center justify-between border-b border-border/50 px-4 py-3">
        <div className="flex items-center gap-2 text-sm font-medium">
          <Sparkles className="h-4 w-4 text-primary" />
          Analyst
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            className="h-7 gap-1 px-2 text-xs"
            onClick={() => {
              track("ai_full_analysis_started", { symbol, timeframe, model_mode: modelMode });
              fullAnalysisMutation.mutate(
                {
                  symbol,
                  timeframe,
                  user_profile: userProfile ?? undefined,
                  model_mode: modelMode,
                },
                {
                  onSuccess: (result) => sendFullAnalysis(result),
                },
              );
            }}
            disabled={fullAnalysisMutation.isPending}
            title="Run full 6-section analysis"
          >
            {fullAnalysisMutation.isPending ? (
              <Loader2 className="h-3 w-3 animate-spin text-primary" />
            ) : (
              <FileText className="h-3 w-3 text-primary" />
            )}
            <span>Full Analysis</span>
          </Button>
          <Popover
            open={historyOpen}
            onOpenChange={(open) => {
              setHistoryOpen(open);
              if (open) refreshConversations();
            }}
          >
            <PopoverTrigger asChild>
              <Button
                variant="ghost"
                size="sm"
                className="h-6 w-6 p-0"
                title="Conversation history"
                aria-label="Conversation history"
              >
                <History className="h-3 w-3 text-muted-foreground" />
              </Button>
            </PopoverTrigger>
            <PopoverContent align="end" className="w-72 p-0">
              <ConversationHistory
                conversations={conversations}
                currentId={conversationId}
                onSelect={(id) => {
                  loadConversation(id);
                  setHistoryOpen(false);
                }}
                onDelete={deleteConversation}
              />
            </PopoverContent>
          </Popover>
          {hasMessages && (
            <Button
              variant="ghost"
              size="sm"
              className="h-6 w-6 p-0"
              onClick={clearConversation}
              title="Clear conversation"
            >
              <Trash2 className="h-3 w-3 text-muted-foreground" />
            </Button>
          )}
          <Button
            variant="ghost"
            size="sm"
            className="h-6 w-6 p-0"
            onClick={() => onOpenChange(false)}
          >
            <X className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Context bar — reflects what the analyst is actually analyzing */}
      <div className="flex flex-wrap items-center gap-2 border-b border-border/50 px-4 py-2">
        <p className="text-xs text-muted-foreground">{contextDisplay.label}:</p>
        <div className="flex items-center gap-1.5">
          {contextDisplay.symbols.length <= 4 ? (
            contextDisplay.symbols.map((sym) => (
              <span
                key={sym}
                className={cn(
                  "font-mono text-sm font-semibold",
                  sym === symbol.toUpperCase() ? "text-foreground" : "text-primary",
                )}
              >
                {sym}
              </span>
            ))
          ) : (
            <>
              {contextDisplay.symbols.slice(0, 3).map((sym) => (
                <span key={sym} className="font-mono text-sm font-semibold text-primary">
                  {sym}
                </span>
              ))}
              <span className="text-xs text-muted-foreground">
                +{contextDisplay.symbols.length - 3} more
              </span>
            </>
          )}
        </div>
        <span className="text-xs text-muted-foreground">
          {contextDisplay.timeframe.toUpperCase()}
        </span>
      </div>

      {/* Message area */}
      <ScrollArea className="flex-1">
        <div ref={scrollRef} className="space-y-3 px-4 py-3">
          {/* Welcome: assistant-style intro + shortcuts (no user messages yet) */}
          {!hasMessages && !error && (
            <div className="space-y-2.5 pt-1">
              <div className="max-w-[95%] rounded-lg border border-border/40 bg-card/40 px-3.5 py-2.5">
                <p className="text-sm leading-relaxed text-foreground/90">
                  {WELCOME_ASSISTANT_COPY}
                </p>
              </div>
              {isGreetingLoading ? (
                <div className="max-w-[95%] rounded-lg border border-primary/20 bg-primary/5 px-3.5 py-2.5">
                  <div className="mb-1.5 flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 animate-pulse text-primary" />
                    <span className="text-xs font-medium text-primary">Market Update</span>
                  </div>
                  <p className="animate-pulse text-xs text-muted-foreground">
                    Loading market update…
                  </p>
                </div>
              ) : loginGreeting ? (
                <div className="max-w-[95%] rounded-lg border border-primary/20 bg-primary/5 px-3.5 py-2.5">
                  <div className="mb-1.5 flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-primary" />
                    <span className="text-xs font-medium text-primary">Market Update</span>
                  </div>
                  <div className="prose-ai text-sm leading-relaxed text-foreground/90">
                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={{
                        p: ({ children }) => <p className="mb-1.5 last:mb-0">{children}</p>,
                        strong: ({ children }) => (
                          <strong className="font-semibold text-foreground">{children}</strong>
                        ),
                      }}
                    >
                      {loginGreeting}
                    </ReactMarkdown>
                  </div>
                </div>
              ) : !savedSymbols?.length ? (
                <div className="max-w-[95%] rounded-lg border border-border/40 bg-card/40 px-3.5 py-2.5">
                  <div className="mb-1 flex items-center gap-1.5">
                    <Sparkles className="h-3.5 w-3.5 text-muted-foreground" />
                    <span className="text-xs font-medium text-muted-foreground">Market Update</span>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Save symbols to your watchlist to get a daily market briefing.
                  </p>
                </div>
              ) : null}
              <AnalystCapabilities />
              <div className="flex flex-wrap gap-1.5">
                {initialActions.map((action) => (
                  <Button
                    key={action.label}
                    variant="outline"
                    size="sm"
                    disabled={isLoading}
                    onClick={() => handleQuickAction(action.goal)}
                    className="h-7 px-2.5 text-xs"
                  >
                    {action.label}
                  </Button>
                ))}
              </div>
            </div>
          )}

          {/* Full Analysis loading indicator (before it becomes a message) */}
          {fullAnalysisMutation.isPending && (
            <FullAnalysisInline result={null} isLoading={true} modelMode={modelMode} />
          )}

          {/* Messages */}
          {messages.map((msg) => (
            <MessageBubble
              key={msg.id}
              message={msg}
              modelMode={modelMode}
              onApplyStrategy={onApplyStrategy}
              onFeedback={sendFeedback}
            />
          ))}

          {/* Error with retry */}
          {error && !isLoading && (
            <div className="rounded-lg border border-destructive/30 bg-destructive/5 px-3.5 py-2.5">
              <div className="flex items-start gap-2">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-destructive" />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium text-destructive">Request failed</p>
                  <p className="mt-0.5 text-xs text-destructive/85">{error.message}</p>
                </div>
              </div>
              {lastUserGoal && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleRetry}
                  className="mt-2 h-7 w-full gap-1.5 text-xs"
                >
                  <RotateCcw className="h-3 w-3" />
                  Retry
                </Button>
              )}
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Model mode — above input (replaces prior chip row placement) */}
      <div className="shrink-0 border-t border-border/50 px-4 py-2">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <ToggleGroup
            type="single"
            value={modelMode}
            onValueChange={(v: string) => {
              if (v === "standard" || v === "reasoning") {
                setModelMode(v);
                track("ai_chat_model_mode_changed", { model_mode: v });
              }
            }}
            variant="outline"
            size="sm"
            className="min-h-0 w-fit gap-0 rounded-md p-0.5"
            aria-label="AI model mode"
          >
            <ToggleGroupItem
              value="standard"
              className="h-7 px-2.5 text-xs data-[state=on]:bg-primary/15 data-[state=on]:text-primary"
              title="Faster responses using the standard model"
            >
              <Sparkles className="mr-1 h-3 w-3" aria-hidden />
              Standard
            </ToggleGroupItem>
            <ToggleGroupItem
              value="reasoning"
              className="h-7 px-2.5 text-xs data-[state=on]:bg-primary/15 data-[state=on]:text-primary"
              title="Deeper analysis; may be slower. Requires server-side Grok configuration."
            >
              <Brain className="mr-1 h-3 w-3" aria-hidden />
              Reasoning
            </ToggleGroupItem>
          </ToggleGroup>
          <p className="text-[11px] leading-snug text-muted-foreground sm:max-w-[14rem] sm:text-right">
            {modelMode === "reasoning"
              ? "Uses the reasoning model when configured on the server."
              : "Default chat model."}
          </p>
        </div>
      </div>

      {/* Contextual quick actions once the user has sent a message */}
      {hasMessages && (
        <div
          className={cn(
            "flex flex-wrap gap-1.5 border-t border-border/50 px-4 py-2",
            isLoading && "pointer-events-none opacity-50",
          )}
        >
          {quickActions.map((action) => (
            <Button
              key={action.label}
              variant="outline"
              size="sm"
              disabled={isLoading}
              onClick={() => handleQuickAction(action.goal)}
              className="h-7 px-2.5 text-xs"
            >
              {action.label}
            </Button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="shrink-0 border-t border-border/50 px-4 py-3">
        <form onSubmit={handleSubmit} className="flex gap-1.5">
          <div className="relative flex-1">
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value.slice(0, 500))}
              placeholder="Ask the analyst..."
              disabled={isLoading}
              className="h-9 pr-14 text-sm"
            />
            <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] text-muted-foreground/60">
              {input.length}/500
            </span>
          </div>
          <Button
            type="submit"
            size="sm"
            disabled={input.trim().length < 3 || isLoading}
            className="h-9 w-9 shrink-0 p-0"
          >
            {isLoading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Send className="h-3.5 w-3.5" />
            )}
          </Button>
        </form>
        <p className="mt-1.5 text-center text-[11px] text-foreground">
          AI-generated analysis for educational purposes. Not financial advice.
        </p>
      </div>
    </div>
  );
}
