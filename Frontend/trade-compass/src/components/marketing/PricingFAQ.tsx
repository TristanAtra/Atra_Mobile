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
    a: "The free tier gives you 5 AI analyses per day using standard mode, access to all 9 indicator types, 6 timeframes, basic single-indicator backtesting, and full charting. It's designed to give you a complete picture of what the AI analyst can do before upgrading.",
  },
  {
    q: "What are the two AI modes?",
    a: "Standard mode is fast and capable for most analysis tasks. Reasoning mode is designed for harder setups — it exposes the full chain of thought and is better at multi-step inference. Reasoning mode is available on Pro and Team plans.",
  },
  {
    q: "What can the AI actually do?",
    a: "The AI has 8 purpose-built tools that let it read market context, scan symbols for setups, score current conditions, run single and multi-indicator backtests with AND/OR logic, compare strategies, and pull relevant news. It decides which tools to call based on your question.",
  },
  {
    q: "What's on the roadmap?",
    a: "Next phases add persistent memory (the AI remembers your preferences and past sessions), watchlists, and alerts. After that: autonomous modes — the AI monitors and acts within rules you define. These are planned features, not yet built. We're transparent about what exists today versus what's coming.",
  },
  {
    q: "Where does the market data come from?",
    a: "OHLCV bars are fetched in real time from institutional-grade data providers for supported symbols across US equities, ETFs, and major indices, across 6 timeframes from 1-minute to daily.",
  },
  {
    q: "Is my data secure?",
    a: "Authentication uses industry-standard JWT tokens. We never store trading credentials or brokerage connections. All API traffic is encrypted via HTTPS. Analysis queries are logged for quality purposes only — never sold or used to train models.",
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
