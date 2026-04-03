import { MarketingLayout } from "@/components/marketing/MarketingLayout";
import { PageSEO } from "@/components/PageSEO";
import { AnimatedSection } from "@/components/marketing/AnimatedSection";
import { SolutionPillar } from "@/components/marketing/SolutionPillar";
import { AutonomyLevels } from "@/components/marketing/AutonomyLevels";
import { IndicatorShowcase } from "@/components/marketing/IndicatorShowcase";
import { ComparisonTable } from "@/components/marketing/ComparisonTable";
import { IntegrationGrid } from "@/components/marketing/IntegrationGrid";
import { CTABanner } from "@/components/marketing/CTABanner";
import { BrainCircuit, LineChart, FlaskConical } from "lucide-react";

const Solutions = () => {
  return (
    <>
      <PageSEO
        path="/solutions"
        title="Solutions — Atra"
        description="Built for the AI. Supervised by you. Perception, action, memory, autonomy, transparency — the full analyst stack."
      />
      <MarketingLayout>
        {/* Page hero */}
        <section className="relative overflow-hidden py-20 sm:py-28">
          <div
            className="pointer-events-none absolute inset-0 bg-gradient-to-b from-primary/[0.05] via-transparent to-transparent"
            aria-hidden
          />
          <AnimatedSection className="relative z-10 mx-auto max-w-3xl px-4 text-center sm:px-6">
            <p className="text-sm font-semibold uppercase tracking-widest text-primary">
              Solutions
            </p>
            <h1 className="mt-4 text-4xl font-bold tracking-tight text-foreground sm:text-5xl">
              Built for the AI. Supervised by you.
            </h1>
            <p className="mt-6 text-lg leading-relaxed text-muted-foreground">
              Every layer of the platform is designed so the AI can perceive markets, take action,
              and report back — with you in control of every decision.
            </p>
          </AnimatedSection>
        </section>

        {/* Pillar 1 — Perception + Action */}
        <SolutionPillar
          icon={BrainCircuit}
          title="AI Analyst"
          subtitle="Perception and action"
          narrative="Ask a question in plain English. The AI queries live market data, runs 8 specialized tools, identifies support and resistance, backtests strategies, and writes a complete analysis — all in a single turn."
          capabilities={[
            "8 AI tools: market context, symbol scan, setup scoring, backtest, news, and more",
            "Standard mode (OpenAI) for fast analysis; Reasoning mode (xAI/Grok) for deep research",
            "Multi-turn conversations — the AI remembers context within a session",
            "Automatic backtest with win rate, total return, and max drawdown",
            "Full written report with actionable trade signals",
          ]}
        />

        {/* Pillar 2 — Charting as AI's eyes */}
        <SolutionPillar
          icon={LineChart}
          title="Real-Time Charting"
          subtitle="The AI's eyes on the market"
          narrative="Every chart the AI analyzes is backed by live Polygon.io OHLCV data. The same 9 indicator types the AI uses are available to you — so you can see exactly what the AI sees."
          capabilities={[
            "Interactive candlestick charts with zoom, pan, and crosshair",
            "9 indicator types: RSI, SMA, EMA, MACD, Bollinger Bands, ATR, Donchian, Williams %R, OBV",
            "Six timeframes: 1-minute to monthly",
            "Live data from Polygon.io — no stale quotes",
            "Support and resistance levels detected automatically",
          ]}
          reversed
        />

        {/* Indicator chips */}
        <IndicatorShowcase />

        {/* Pillar 3 — Backtest engine as AI's hands */}
        <SolutionPillar
          icon={FlaskConical}
          title="Strategy Lab"
          subtitle="The AI's hands on the backtest engine"
          narrative="The AI uses the same backtest engine you do. Run multi-indicator strategies with AND/OR logic against real historical OHLCV data. See every trade, every signal, every result."
          capabilities={[
            "Multi-indicator backtest engine with AND/OR condition logic",
            "10 indicator types supported in the backtest engine",
            "Full trade log with entry/exit timestamps and P&L",
            "Win rate, total return, max drawdown, and Sharpe ratio",
            "Compare multiple strategies side by side",
          ]}
        />

        <AutonomyLevels />
        <ComparisonTable />
        <IntegrationGrid />

        <CTABanner
          title="See the platform in action."
          description="Start with the free tier — AI analysis, charting, and backtesting included."
          buttonText="Get Started Free"
        />
      </MarketingLayout>
    </>
  );
};

export default Solutions;
