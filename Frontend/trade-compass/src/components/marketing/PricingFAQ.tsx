import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";

const FAQ_ITEMS = [
  {
    q: "What's included in the free tier?",
    a: "The free tier gives you 5 AI analyses per day using standard mode (GPT-4o), access to all 9 indicator types, 6 timeframes, basic single-indicator backtesting, and full charting. It's designed to give you a complete picture of what the AI analyst can do before upgrading.",
  },
  {
    q: "What are the two AI modes?",
    a: "Standard mode uses GPT-4o and is fast and capable for most analysis tasks. Reasoning mode uses xAI/Grok and is designed for harder setups — it exposes the full chain of thought and is better at multi-step inference. Reasoning mode is available on Pro and Team plans.",
  },
  {
    q: "What can the AI actually do?",
    a: "The AI has 8 purpose-built tools: get_market_context (reads price action and indicators), scan_symbols (screens for setups), score_setup (rates current conditions), run_backtest (single-indicator backtest), run_multi_indicator_backtest (AND/OR logic across multiple indicators), list_strategies, get_news, and compare_results. It decides which tools to call based on your question.",
  },
  {
    q: "What's on the roadmap?",
    a: "Phase 3 adds persistent memory (the AI remembers your preferences and past sessions), watchlists, and alerts. Phase 4 introduces autonomous modes — the AI monitors and acts within rules you define. These are planned features, not yet built. We're transparent about what exists today versus what's coming.",
  },
  {
    q: "Where does the market data come from?",
    a: "All market data is sourced from Polygon.io. OHLCV bars are fetched in real time for supported symbols across US equities, ETFs, and major indices, across 6 timeframes from 1-minute to daily.",
  },
  {
    q: "Is my data secure?",
    a: "Authentication is handled by Supabase with industry-standard JWT tokens. We never store trading credentials or brokerage connections. All API traffic is encrypted via HTTPS. Analysis queries are logged for quality purposes only — never sold or used to train models.",
  },
  {
    q: "Can I cancel or switch plans?",
    a: "Yes. You can cancel or change plans at any time from your account settings. When upgrading, you're charged the prorated difference immediately. When downgrading, the change takes effect at the next billing cycle. No surprise charges.",
  },
];

export function PricingFAQ() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto max-w-3xl px-4 sm:px-6 lg:px-8">
        <SectionHeading label="FAQ" title="Common questions." />

        <AnimatedSection delay={0.1} className="mt-12">
          <Accordion type="single" collapsible className="w-full">
            {FAQ_ITEMS.map((item, i) => (
              <AccordionItem key={i} value={`faq-${i}`} className="border-border/40">
                <AccordionTrigger className="text-left text-sm font-medium text-foreground hover:no-underline">
                  {item.q}
                </AccordionTrigger>
                <AccordionContent className="text-sm leading-relaxed text-muted-foreground">
                  {item.a}
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </AnimatedSection>
      </div>
    </section>
  );
}
