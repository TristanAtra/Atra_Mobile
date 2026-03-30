import { Button } from "@/components/ui/button";
import { AtraLogo } from "@/components/AtraLogo";
import { PageSEO } from "@/components/PageSEO";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/contexts/AuthContext";
import { ArrowRight } from "lucide-react";

const Landing = () => {
  const navigate = useNavigate();
  const { user } = useAuth();

  const handleLaunchApp = () => {
    if (user) {
      navigate("/app");
    } else {
      navigate("/login");
    }
  };

  const handleLogin = () => {
    navigate("/login");
  };

  return (
    <>
      <PageSEO
        path="/"
        title="Atra — Terminal"
        description="Atra Terminal — Market analysis, indicators, and backtesting for smarter trading decisions."
      />
      <div className="min-h-screen bg-background">
        {/* Navigation */}
        <nav className="sticky top-0 z-50 border-b border-border/60 bg-card/80 backdrop-blur-md">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex h-16 items-center justify-between">
              <AtraLogo />
              <div className="flex items-center gap-3">
                <Button variant="ghost" onClick={handleLogin} className="text-sm">
                  Log in
                </Button>
                <Button onClick={handleLaunchApp} className="gap-2">
                  Start Analyzing
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
          </div>
        </nav>

        {/* Hero */}
        <section className="relative overflow-hidden">
          <div
            className="pointer-events-none absolute inset-0 bg-gradient-to-b from-primary/[0.07] via-transparent to-transparent"
            aria-hidden
          />
          <div className="relative z-10 mx-auto max-w-7xl px-4 pt-24 sm:px-6 sm:pt-32 lg:px-8">
            <div className="mx-auto max-w-3xl text-center">
              <h1 className="text-3xl font-bold tracking-tight text-foreground sm:text-4xl lg:text-5xl">
                The Large Language Analyst.
              </h1>
              <p className="mx-auto mt-5 max-w-2xl text-lg text-muted-foreground sm:text-xl">
                What if your AI could read the chart, test a strategy, and write the report?
              </p>
              <div className="mt-8">
                <Button size="lg" onClick={handleLaunchApp} className="gap-2 px-8 text-base">
                  Start Analyzing
                  <ArrowRight className="h-5 w-5" />
                </Button>
              </div>
            </div>

            {/* App screenshot */}
            <div className="relative mx-auto mt-16 max-w-5xl pb-20 sm:pb-24">
              <div className="overflow-hidden rounded-xl border border-border/40 shadow-2xl shadow-primary/5">
                <img
                  src="/app-screenshot.png"
                  alt="Atra Terminal — AI analysis, candlestick chart, and strategy backtesting"
                  className="w-full"
                  loading="eager"
                />
              </div>
            </div>
          </div>
        </section>

        {/* Three core functions */}
        <section className="border-t border-border/40 py-20 sm:py-24">
          <div className="mx-auto grid max-w-5xl grid-cols-1 gap-12 px-4 sm:grid-cols-3 sm:gap-8 sm:px-6 lg:px-8">
            <div>
              <h3 className="text-sm font-semibold uppercase tracking-widest text-foreground">
                AI Analyst
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                Ask a question, get a full market analysis. The AI reads price action, indicators,
                and support/resistance — runs a backtest, and writes the report for you.
              </p>
            </div>
            <div>
              <h3 className="text-sm font-semibold uppercase tracking-widest text-foreground">
                Real-Time Charting
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                Interactive candlestick charts with SMA, EMA, RSI, MACD, Bollinger Bands, and more.
                Any symbol, any timeframe — data fetched live.
              </p>
            </div>
            <div>
              <h3 className="text-sm font-semibold uppercase tracking-widest text-foreground">
                Strategy Lab
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
                Build entry and exit rules with a visual rule builder, backtest against historical
                data, and see win rate, return, drawdown, and every trade — no code required.
              </p>
            </div>
          </div>
        </section>

        {/* Footer */}
        <footer className="border-t border-border/40 py-8">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <p className="text-center text-xs text-muted-foreground">
              &copy; {new Date().getFullYear()} Atra. All rights reserved.
            </p>
          </div>
        </footer>
      </div>
    </>
  );
};

export default Landing;
