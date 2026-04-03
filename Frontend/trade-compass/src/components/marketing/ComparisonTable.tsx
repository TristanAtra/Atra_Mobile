import { AnimatedSection } from "./AnimatedSection";
import { SectionHeading } from "./SectionHeading";
import { Check, X, Minus } from "lucide-react";
import type { ReactNode } from "react";

type CellValue = "yes" | "no" | "partial";

interface Row {
  feature: string;
  atra: CellValue;
  chatgpt: CellValue;
  algo: CellValue;
}

const ROWS: Row[] = [
  { feature: "Analyst AI with 8 purpose-built tools", atra: "yes", chatgpt: "no", algo: "no" },
  { feature: "Real-time OHLCV via Polygon.io", atra: "yes", chatgpt: "no", algo: "yes" },
  { feature: "9 indicator types, computed on-demand", atra: "yes", chatgpt: "no", algo: "yes" },
  { feature: "Multi-indicator backtest engine", atra: "yes", chatgpt: "no", algo: "partial" },
  { feature: "Reasoning mode (xAI/Grok)", atra: "yes", chatgpt: "no", algo: "no" },
  { feature: "Multi-turn conversational analysis", atra: "yes", chatgpt: "partial", algo: "no" },
  { feature: "Reads charts, not just text prompts", atra: "yes", chatgpt: "partial", algo: "no" },
  { feature: "Free tier available", atra: "yes", chatgpt: "yes", algo: "partial" },
];

const CELL_ICON: Record<CellValue, ReactNode> = {
  yes: <Check className="h-4 w-4 text-primary" />,
  no: <X className="h-4 w-4 text-muted-foreground/40" />,
  partial: <Minus className="h-4 w-4 text-muted-foreground/60" />,
};

export function ComparisonTable() {
  return (
    <section className="border-t border-border/40 py-20 sm:py-28">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <SectionHeading label="Compare" title="Why traders choose Atra." />

        <AnimatedSection delay={0.1} className="mt-14">
          <div className="overflow-x-auto rounded-xl border border-border/40">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-border/40 bg-muted/30">
                  <th className="px-5 py-3.5 font-medium text-muted-foreground">Feature</th>
                  <th className="px-5 py-3.5 text-center font-semibold text-foreground">
                    <span className="inline-block rounded-md bg-primary/10 px-3 py-0.5 font-mono text-xs tracking-wide text-primary">
                      ATRA
                    </span>
                  </th>
                  <th className="px-5 py-3.5 text-center font-medium text-muted-foreground">
                    ChatGPT Wrappers
                  </th>
                  <th className="px-5 py-3.5 text-center font-medium text-muted-foreground">
                    Algo Platforms
                  </th>
                </tr>
              </thead>
              <tbody>
                {ROWS.map((row, i) => (
                  <tr
                    key={row.feature}
                    className={i < ROWS.length - 1 ? "border-b border-border/30" : ""}
                  >
                    <td className="px-5 py-3 text-muted-foreground">{row.feature}</td>
                    <td className="px-5 py-3">
                      <div className="flex justify-center">{CELL_ICON[row.atra]}</div>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex justify-center">{CELL_ICON[row.chatgpt]}</div>
                    </td>
                    <td className="px-5 py-3">
                      <div className="flex justify-center">{CELL_ICON[row.algo]}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </AnimatedSection>
      </div>
    </section>
  );
}
