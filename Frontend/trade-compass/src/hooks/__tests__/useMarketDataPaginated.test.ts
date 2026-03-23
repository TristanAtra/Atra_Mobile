import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor, act } from "@testing-library/react";
import { createWrapper } from "@/test/queryWrapper";
import {
  useMarketDataPaginated,
  mergeAndDeduplicate,
  mergeRanges,
} from "@/hooks/useMarketDataPaginated";
import type { Candle } from "@/types/trading";

vi.mock("@/lib/authFetch");
vi.mock("@/lib/logger");

function mockFetchResponse(body: unknown, opts?: Partial<Response>): Response {
  return {
    ok: true,
    status: 200,
    json: () => Promise.resolve(body),
    text: () => Promise.resolve(""),
    statusText: "OK",
    headers: new Headers(),
    redirected: false,
    type: "basic",
    url: "",
    clone: () => mockFetchResponse(body, opts),
    body: null,
    bodyUsed: false,
    arrayBuffer: () => Promise.resolve(new ArrayBuffer(0)),
    blob: () => Promise.resolve(new Blob()),
    formData: () => Promise.resolve(new FormData()),
    ...opts,
  } as Response;
}

function makeCandle(time: number, close: number): Candle {
  return { time, open: close - 1, high: close + 1, low: close - 2, close, volume: 1000 };
}

// ─── Pure function tests: mergeAndDeduplicate ───────────────────────

describe("mergeAndDeduplicate", () => {
  it("merges two arrays with no overlap, sorted by time", () => {
    const a: Candle[] = [makeCandle(3000, 103), makeCandle(1000, 100)];
    const b: Candle[] = [makeCandle(4000, 104), makeCandle(2000, 102)];

    const result = mergeAndDeduplicate(a, b);

    expect(result.map((c) => c.time)).toEqual([1000, 2000, 3000, 4000]);
  });

  it("deduplicates by timestamp — newer data wins", () => {
    const existing: Candle[] = [makeCandle(1000, 100), makeCandle(2000, 200)];
    const newer: Candle[] = [makeCandle(2000, 999), makeCandle(3000, 300)];

    const result = mergeAndDeduplicate(existing, newer);

    expect(result).toHaveLength(3);
    const at2000 = result.find((c) => c.time === 2000);
    expect(at2000?.close).toBe(999);
  });

  it("returns second array when first is empty", () => {
    const b: Candle[] = [makeCandle(1000, 100), makeCandle(2000, 200)];

    const result = mergeAndDeduplicate([], b);

    expect(result).toEqual(b);
  });

  it("returns first array when second is empty", () => {
    const a: Candle[] = [makeCandle(1000, 100), makeCandle(2000, 200)];

    const result = mergeAndDeduplicate(a, []);

    expect(result).toEqual(a);
  });

  it("result is always sorted oldest-to-newest regardless of input order", () => {
    const a: Candle[] = [makeCandle(5000, 105), makeCandle(1000, 100)];
    const b: Candle[] = [makeCandle(3000, 103), makeCandle(7000, 107)];

    const result = mergeAndDeduplicate(a, b);

    for (let i = 1; i < result.length; i++) {
      expect(result[i].time).toBeGreaterThan(result[i - 1].time);
    }
  });
});

// ─── Pure function tests: mergeRanges ───────────────────────────────

describe("mergeRanges", () => {
  it("merges overlapping ranges", () => {
    const ranges = [
      { from: 1000, to: 2000 },
      { from: 1500, to: 3000 },
    ];

    const result = mergeRanges(ranges);

    expect(result).toEqual([{ from: 1000, to: 3000 }]);
  });

  it("keeps non-overlapping ranges separate", () => {
    const ranges = [
      { from: 1000, to: 2000 },
      { from: 3000, to: 4000 },
    ];

    const result = mergeRanges(ranges);

    expect(result).toHaveLength(2);
    expect(result).toEqual([
      { from: 1000, to: 2000 },
      { from: 3000, to: 4000 },
    ]);
  });

  it("returns empty array for empty input", () => {
    expect(mergeRanges([])).toEqual([]);
  });
});

// ─── Hook tests: useMarketDataPaginated ─────────────────────────────

describe("useMarketDataPaginated", () => {
  let authFetchMock: ReturnType<typeof vi.fn>;

  const sampleCandles: Candle[] = [
    makeCandle(1000, 100),
    makeCandle(2000, 101),
    makeCandle(3000, 102),
  ];

  beforeEach(async () => {
    vi.clearAllMocks();
    const mod = await import("@/lib/authFetch");
    authFetchMock = mod.authFetch as unknown as ReturnType<typeof vi.fn>;
  });

  it("fetches initial data and returns sorted candles", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(sampleCandles));

    const { result } = renderHook(() => useMarketDataPaginated("USDJPY", "1h"), {
      wrapper: createWrapper(),
    });

    expect(result.current.isLoading).toBe(true);

    await waitFor(() => expect(result.current.isLoading).toBe(false));

    expect(result.current.data).toHaveLength(3);
    expect(result.current.data[0].time).toBe(1000);
    expect(result.current.data[2].time).toBe(3000);
  });

  it("sets hasReachedEnd when loadMoreData receives empty response", async () => {
    // First call: initial fetch returns candles
    // Second call: loadMoreData returns empty array
    authFetchMock
      .mockResolvedValueOnce(mockFetchResponse(sampleCandles))
      .mockResolvedValueOnce(mockFetchResponse([]));

    const { result } = renderHook(() => useMarketDataPaginated("USDJPY", "1h"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.hasReachedEnd).toBe(false);

    await act(async () => {
      await result.current.loadMoreData(999);
    });

    expect(result.current.hasReachedEnd).toBe(true);
  });
});
