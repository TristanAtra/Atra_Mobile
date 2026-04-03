import { AnimatedSection } from "./AnimatedSection";

export function AboutMission() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto flex max-w-6xl flex-col gap-12 px-4 sm:px-6 md:flex-row md:gap-16 lg:px-8">
        {/* Left — editorial quote */}
        <AnimatedSection className="flex-1">
          <blockquote className="border-l-2 border-primary/40 pl-6">
            <p className="text-2xl font-bold leading-snug tracking-tight text-foreground sm:text-3xl md:text-4xl">
              The first platform built
              <br />
              for the AI to be
              <br />
              the trader.
            </p>
          </blockquote>
        </AnimatedSection>

        {/* Right — narrative */}
        <AnimatedSection delay={0.12} className="flex-1">
          <div className="prose prose-sm max-w-none text-muted-foreground">
            <p>
              Most "AI trading tools" are chatbots with a chart bolted on. You ask a question, it
              generates text. The data pipeline, the tools, the memory — none of it is designed for
              the AI to actually work.
            </p>
            <p>
              Atra is built differently. We designed the platform as a harness for the AI — giving
              it perception (real-time market data), action (8 purpose-built tools), and
              transparency (you see every tool call and data point it used). The AI doesn't answer
              questions about trading. It does the work.
            </p>
            <p>
              The gap between a chatbot and a real analyst is the gap between a search engine and an
              employee. Atra is building the employee.
            </p>
          </div>
        </AnimatedSection>
      </div>
    </section>
  );
}
