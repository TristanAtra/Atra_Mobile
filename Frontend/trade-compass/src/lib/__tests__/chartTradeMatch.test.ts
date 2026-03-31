import { describe, it, expect } from "vitest";
import {
  buildChartBarTradeIndex,
  matchTradeForChartBar,
  matchTradeForChartBarFromIndex,
} from "@/lib/chartTradeMatch";
import { fromChartTime } from "@/lib/chartTime";
import type { Trade } from "@/types/trading";

const T0 = 1_700_000_000;

function makeTrade(overrides: Partial<Trade> & Pick<Trade, "id">): Trade {
  return {
    id: overrides.id,
    entry_time: overrides.entry_time ?? 0,
    exit_time: overrides.exit_time ?? 0,
    entry_price: overrides.entry_price ?? 100,
    exit_price: overrides.exit_price ?? 101,
    type: overrides.type ?? "LONG",
    size: overrides.size ?? 1,
    pnl: overrides.pnl ?? 0,
    pnl_percent: overrides.pnl_percent ?? 0,
  };
}

describe("matchTradeForChartBar", () => {
  it("returns null for undefined or empty trades", () => {
    expect(matchTradeForChartBar(undefined, T0)).toBeNull();
    expect(matchTradeForChartBar([], T0)).toBeNull();
  });

  it("returns the only matching trade", () => {
    const entryApi = fromChartTime(T0);
    const exitApi = fromChartTime(T0 + 3600);
    const t = makeTrade({
      id: "a",
      entry_time: entryApi,
      exit_time: exitApi,
    });
    const m = matchTradeForChartBar([t], T0);
    expect(m).not.toBeNull();
    expect(m!.trade.id).toBe("a");
    expect(m!.entryOnBar).toBe(true);
    expect(m!.exitOnBar).toBe(false);
  });

  it("prefers entry on bar over exit-only when both match the same bar", () => {
    const apiOnBar = fromChartTime(T0);
    const exitOnly = makeTrade({
      id: "exit-only",
      entry_time: fromChartTime(T0 - 86_400),
      exit_time: apiOnBar,
    });
    const entryOnly = makeTrade({
      id: "entry-only",
      entry_time: apiOnBar,
      exit_time: fromChartTime(T0 + 86_400),
    });
    const m = matchTradeForChartBar([exitOnly, entryOnly], T0);
    expect(m!.trade.id).toBe("entry-only");
    expect(m!.entryOnBar).toBe(true);
    expect(m!.exitOnBar).toBe(false);
  });

  it("among multiple entries on the same bar entry_time is equal so id breaks the tie", () => {
    const apiOnBar = fromChartTime(T0);
    const first = makeTrade({
      id: "b",
      entry_time: apiOnBar,
      exit_time: fromChartTime(T0 + 10),
    });
    const second = makeTrade({
      id: "a",
      entry_time: apiOnBar,
      exit_time: fromChartTime(T0 + 20),
    });
    const m = matchTradeForChartBar([first, second], T0);
    expect(m!.trade.id).toBe("a");
  });

  it("among exit-only on the same bar exit_time is equal so id breaks the tie", () => {
    const apiExit = fromChartTime(T0);
    const first = makeTrade({
      id: "z",
      entry_time: fromChartTime(T0 - 100_000),
      exit_time: apiExit,
    });
    const second = makeTrade({
      id: "y",
      entry_time: fromChartTime(T0 - 99_000),
      exit_time: apiExit,
    });
    const m = matchTradeForChartBar([first, second], T0);
    expect(m!.trade.id).toBe("y");
    expect(m!.entryOnBar).toBe(false);
    expect(m!.exitOnBar).toBe(true);
  });

  it("breaks ties on same entry_time with id sort", () => {
    const apiOnBar = fromChartTime(T0);
    const t1 = makeTrade({ id: "m", entry_time: apiOnBar, exit_time: fromChartTime(T0 + 1) });
    const t2 = makeTrade({ id: "n", entry_time: apiOnBar, exit_time: fromChartTime(T0 + 2) });
    const m = matchTradeForChartBar([t2, t1], T0);
    expect(m!.trade.id).toBe("m");
  });
});

describe("matchTradeForChartBarFromIndex vs matchTradeForChartBar", () => {
  it("returns the same result for overlapping synthetic trades at several bars", () => {
    const apiOnBar = fromChartTime(T0);
    const trades = [
      makeTrade({
        id: "exit-only",
        entry_time: fromChartTime(T0 - 86_400),
        exit_time: apiOnBar,
      }),
      makeTrade({
        id: "entry-only",
        entry_time: apiOnBar,
        exit_time: fromChartTime(T0 + 86_400),
      }),
      makeTrade({
        id: "z",
        entry_time: fromChartTime(T0 - 100_000),
        exit_time: apiOnBar,
      }),
      makeTrade({
        id: "y",
        entry_time: fromChartTime(T0 - 99_000),
        exit_time: apiOnBar,
      }),
    ];
    const index = buildChartBarTradeIndex(trades);
    const chartTimes = new Set<number>();
    for (const t of trades) {
      chartTimes.add(fromChartTime(t.entry_time));
      chartTimes.add(fromChartTime(t.exit_time));
    }
    chartTimes.add(T0);
    chartTimes.add(fromChartTime(T0 + 86_400));

    for (const ct of chartTimes) {
      const full = matchTradeForChartBar(trades, ct);
      const indexed = matchTradeForChartBarFromIndex(index, ct);
      expect(indexed).toEqual(full);
    }
  });
});
