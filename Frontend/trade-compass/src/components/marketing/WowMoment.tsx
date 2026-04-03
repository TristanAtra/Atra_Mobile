import { cn } from "@/lib/utils";
import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";

interface ToolCall {
  tool: string;
  label: string;
}

interface Message {
  role: "user" | "ai";
  text: string;
  toolCalls?: ToolCall[];
}

const CONVERSATION: Message[] = [
  {
    role: "user",
    text: "Is NVDA setting up for a breakout? Check the technicals and scan for similar setups.",
  },
  {
    role: "ai",
    text: "Let me pull the data and run a full scan.",
    toolCalls: [
      { tool: "get_market_context", label: "Fetching NVDA — daily, 6 months" },
      { tool: "score_setup", label: "Scoring breakout conditions" },
      { tool: "scan_symbols", label: "Scanning 50 symbols for similar patterns" },
    ],
  },
  {
    role: "ai",
    text: "NVDA is consolidating just below $875 resistance with RSI at 58 — not overbought, still has room. Volume on recent up-days is 40% above its 20-day average. The setup scores 7.4/10 for a breakout. Scan found 3 similar setups: AMD, SMCI, and AMD. Want me to run a backtest on this pattern?",
  },
  {
    role: "user",
    text: "Yes — backtest it over the last 2 years with a 2% entry trigger above resistance.",
  },
  {
    role: "ai",
    text: "Running the backtest now.",
    toolCalls: [{ tool: "run_backtest", label: "Backtesting breakout pattern — 2022–2024" }],
  },
  {
    role: "ai",
    text: "Over 24 months: 18 triggered entries, 72% win rate, average gain of 8.3% vs average loss of 3.1%. Max drawdown 12%. The setup has edge. Risk/reward is 2.7:1 at current levels.",
  },
];

function ToolCallIndicator({ toolCalls }: { toolCalls: ToolCall[] }) {
  return (
    <div className="mb-2 space-y-1.5">
      {toolCalls.map((tc) => (
        <div
          key={tc.tool}
          className="flex items-center gap-2 rounded-md border border-border/40 bg-muted/30 px-3 py-1.5"
        >
          <span className="h-1.5 w-1.5 shrink-0 animate-pulse rounded-full bg-primary" />
          <span className="font-mono text-xs text-muted-foreground">{tc.tool}</span>
          <span className="text-xs text-muted-foreground/60">— {tc.label}</span>
        </div>
      ))}
    </div>
  );
}

export function WowMoment() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
        <SectionHeading
          label="Your first 5 minutes"
          title="Ask anything. Watch it work."
          description="Plain English in. Full analysis out. Every tool call is visible so you know exactly how the answer was reached."
        />

        <AnimatedSection delay={0.15} className="mt-12">
          <div className="overflow-hidden rounded-2xl border border-border/40 bg-card shadow-xl shadow-black/20">
            {/* Window chrome */}
            <div className="flex items-center gap-1.5 border-b border-border/40 bg-muted/30 px-4 py-3">
              <div className="h-3 w-3 rounded-full bg-red-500/60" />
              <div className="h-3 w-3 rounded-full bg-amber-500/60" />
              <div className="h-3 w-3 rounded-full bg-green-500/60" />
              <span className="ml-3 text-xs text-muted-foreground/50">Atra AI Analyst</span>
            </div>

            {/* Messages */}
            <div className="space-y-4 p-5 sm:p-6">
              {CONVERSATION.map((msg, i) => (
                <div
                  key={i}
                  className={cn("flex", msg.role === "user" ? "justify-end" : "justify-start")}
                >
                  <div
                    className={cn(
                      "max-w-[85%]",
                      msg.role === "user" ? "items-end" : "items-start",
                      "flex flex-col gap-1.5",
                    )}
                  >
                    {msg.toolCalls && <ToolCallIndicator toolCalls={msg.toolCalls} />}
                    {msg.text && (
                      <div
                        className={cn(
                          "rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
                          msg.role === "user"
                            ? "bg-primary text-primary-foreground"
                            : "border border-border/40 bg-muted/40 text-foreground",
                        )}
                      >
                        {msg.text}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </AnimatedSection>

        <AnimatedSection delay={0.3}>
          <p className="mt-6 text-center text-sm text-muted-foreground/60">
            Simulated conversation. Results vary by market conditions.
          </p>
        </AnimatedSection>
      </div>
    </section>
  );
}
