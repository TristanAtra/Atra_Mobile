import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { createWrapper } from "@/test/queryWrapper";
import { useIndicator, useIndicatorData, useIndicatorDataBatch } from "@/hooks/useIndicators";
import type { IndicatorDataPoint } from "@/types/indicators";

vi.mock("@/lib/authFetch");
vi.mock("@/lib/logger");
vi.mock("@/config/featureFlags");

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

const rsiData: IndicatorDataPoint[] = [
  { time: 1000, value: 55 },
  { time: 2000, value: 62 },
  { time: 3000, value: 48 },
];

const smaFastData: IndicatorDataPoint[] = [
  { time: 1000, value: 100 },
  { time: 2000, value: 102 },
  { time: 3000, value: 104 },
];

const smaSlowData: IndicatorDataPoint[] = [
  { time: 1000, value: 98 },
  { time: 2000, value: 99 },
  { time: 3000, value: 101 },
];

const emaFastData: IndicatorDataPoint[] = [
  { time: 1000, value: 150 },
  { time: 2000, value: 152 },
  { time: 3000, value: 155 },
];

const emaSlowData: IndicatorDataPoint[] = [
  { time: 1000, value: 148 },
  { time: 2000, value: 149 },
  { time: 3000, value: 151 },
];

// ─── useIndicator ───────────────────────────────────────────────────

describe("useIndicator", () => {
  let authFetchMock: ReturnType<typeof vi.fn>;
  let getFeatureFlagMock: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    vi.clearAllMocks();
    const authMod = await import("@/lib/authFetch");
    authFetchMock = authMod.authFetch as unknown as ReturnType<typeof vi.fn>;
    const ffMod = await import("@/config/featureFlags");
    getFeatureFlagMock = ffMod.getFeatureFlag as unknown as ReturnType<typeof vi.fn>;
    getFeatureFlagMock.mockReturnValue(false);
  });

  it("returns indicator data for a valid type/symbol/timeframe", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(rsiData));

    const { result } = renderHook(() => useIndicator("rsi", "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(rsiData);
  });

  it("does not fetch when enabled is false", async () => {
    const { result } = renderHook(() => useIndicator("rsi", "AAPL", "1d", false), {
      wrapper: createWrapper(),
    });

    await new Promise((r) => setTimeout(r, 50));

    expect(authFetchMock).not.toHaveBeenCalled();
    expect(result.current.fetchStatus).toBe("idle");
  });

  it("surfaces error when authFetch returns response.ok=false", async () => {
    authFetchMock.mockResolvedValue(
      mockFetchResponse(null, { ok: false, status: 500, statusText: "Internal Server Error" }),
    );

    const { result } = renderHook(() => useIndicator("rsi", "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error?.message).toContain("Internal Server Error");
  });
});

// ─── useIndicatorData ───────────────────────────────────────────────

describe("useIndicatorData", () => {
  let authFetchMock: ReturnType<typeof vi.fn>;
  let getFeatureFlagMock: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    vi.clearAllMocks();
    const authMod = await import("@/lib/authFetch");
    authFetchMock = authMod.authFetch as unknown as ReturnType<typeof vi.fn>;
    const ffMod = await import("@/config/featureFlags");
    getFeatureFlagMock = ffMod.getFeatureFlag as unknown as ReturnType<typeof vi.fn>;
    getFeatureFlagMock.mockReturnValue(false);
  });

  it("returns RSI data when activeIndicators includes 'rsi'", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(rsiData));

    const { result } = renderHook(() => useIndicatorData(["rsi"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.data.rsi).toBeDefined());
    expect(result.current.data.rsi).toEqual(rsiData);
  });

  it("merges SMA fast/slow into array with value and alt fields", async () => {
    authFetchMock.mockImplementation((url: string) => {
      if (url.includes("period=10")) return Promise.resolve(mockFetchResponse(smaFastData));
      if (url.includes("period=20")) return Promise.resolve(mockFetchResponse(smaSlowData));
      return Promise.resolve(mockFetchResponse([]));
    });

    const { result } = renderHook(() => useIndicatorData(["sma"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.data.sma).toBeDefined());
    expect(result.current.data.sma).toHaveLength(3);
    expect(result.current.data.sma![0]).toEqual({ time: 1000, value: 100, alt: 98 });
    expect(result.current.data.sma![1]).toEqual({ time: 2000, value: 102, alt: 99 });
    expect(result.current.data.sma![2]).toEqual({ time: 3000, value: 104, alt: 101 });
  });

  it("merges EMA fast/slow into array with value and alt fields", async () => {
    authFetchMock.mockImplementation((url: string) => {
      if (url.includes("period=12")) return Promise.resolve(mockFetchResponse(emaFastData));
      if (url.includes("period=26")) return Promise.resolve(mockFetchResponse(emaSlowData));
      return Promise.resolve(mockFetchResponse([]));
    });

    const { result } = renderHook(() => useIndicatorData(["ema"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.data.ema).toBeDefined());
    expect(result.current.data.ema).toHaveLength(3);
    expect(result.current.data.ema![0]).toEqual({ time: 1000, value: 150, alt: 148 });
  });

  it("returns empty data and isLoading=false when activeIndicators is empty", () => {
    const { result } = renderHook(() => useIndicatorData([], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    expect(result.current.data).toEqual({});
    expect(result.current.isLoading).toBe(false);
  });

  it("uses custom params in the authFetch URL", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(rsiData));

    const { result } = renderHook(
      () =>
        useIndicatorData(["rsi"], "AAPL", "1d", {
          rsi: { period: 21, overbought: 70, oversold: 30 },
        }),
      { wrapper: createWrapper() },
    );

    await waitFor(() => expect(result.current.data.rsi).toBeDefined());
    expect(authFetchMock).toHaveBeenCalledWith(
      expect.stringContaining("period=21"),
      expect.any(Object),
    );
  });

  it("SMA merging handles arrays of different lengths", async () => {
    const shortSlowData = smaSlowData.slice(0, 2);

    authFetchMock.mockImplementation((url: string) => {
      if (url.includes("period=10")) return Promise.resolve(mockFetchResponse(smaFastData));
      if (url.includes("period=20")) return Promise.resolve(mockFetchResponse(shortSlowData));
      return Promise.resolve(mockFetchResponse([]));
    });

    const { result } = renderHook(() => useIndicatorData(["sma"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.data.sma).toBeDefined());
    expect(result.current.data.sma).toHaveLength(2);
    expect(result.current.data.sma![0].value).toBe(100);
    expect(result.current.data.sma![0].alt).toBe(98);
    expect(result.current.data.sma![1].value).toBe(102);
    expect(result.current.data.sma![1].alt).toBe(99);
  });

  it("isLoading reflects aggregate loading state of active queries", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(rsiData));

    const { result } = renderHook(() => useIndicatorData(["rsi"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    expect(result.current.isLoading).toBe(true);

    await waitFor(() => expect(result.current.isLoading).toBe(false));
    expect(result.current.data.rsi).toBeDefined();
  });
});

// ─── useIndicatorDataBatch ──────────────────────────────────────────

describe("useIndicatorDataBatch", () => {
  let authFetchMock: ReturnType<typeof vi.fn>;
  let getFeatureFlagMock: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    vi.clearAllMocks();
    const authMod = await import("@/lib/authFetch");
    authFetchMock = authMod.authFetch as unknown as ReturnType<typeof vi.fn>;
    const ffMod = await import("@/config/featureFlags");
    getFeatureFlagMock = ffMod.getFeatureFlag as unknown as ReturnType<typeof vi.fn>;
    getFeatureFlagMock.mockReturnValue(false);
  });

  it("calls /indicators/batch with POST when indicatorBatch flag is true", async () => {
    getFeatureFlagMock.mockImplementation((flag: string) => flag === "indicatorBatch");

    authFetchMock.mockResolvedValue(mockFetchResponse({ data: { rsi: rsiData }, errors: [] }));

    const { result } = renderHook(() => useIndicatorDataBatch(["rsi"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.data.rsi).toBeDefined());
    expect(authFetchMock).toHaveBeenCalledWith(
      "/indicators/batch",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("uses individual fetches when indicatorBatch flag is false", async () => {
    getFeatureFlagMock.mockReturnValue(false);
    authFetchMock.mockResolvedValue(mockFetchResponse(rsiData));

    const { result } = renderHook(() => useIndicatorDataBatch(["rsi"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.data.rsi).toBeDefined());
    expect(result.current.isFallback).toBe(true);
    const batchCalls = authFetchMock.mock.calls.filter(
      (call: unknown[]) => call[0] === "/indicators/batch",
    );
    expect(batchCalls).toHaveLength(0);
  });

  it("falls back to individual fetches when batch request fails", async () => {
    getFeatureFlagMock.mockImplementation((flag: string) => flag === "indicatorBatch");

    authFetchMock.mockImplementation((url: string) => {
      if (url === "/indicators/batch") {
        return Promise.reject(new Error("Network error"));
      }
      return Promise.resolve(mockFetchResponse(rsiData));
    });

    const { result } = renderHook(() => useIndicatorDataBatch(["rsi"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(
      () => {
        expect(result.current.isFallback).toBe(true);
        expect(result.current.data.rsi).toBeDefined();
      },
      { timeout: 5000 },
    );
  });

  it("falls back when batch response contains errors", async () => {
    getFeatureFlagMock.mockImplementation((flag: string) => flag === "indicatorBatch");

    authFetchMock.mockImplementation((url: string) => {
      if (url === "/indicators/batch") {
        return Promise.resolve(
          mockFetchResponse({
            data: {},
            errors: [{ type: "rsi", message: "computation failed" }],
          }),
        );
      }
      return Promise.resolve(mockFetchResponse(rsiData));
    });

    const { result } = renderHook(() => useIndicatorDataBatch(["rsi"], "AAPL", "1d"), {
      wrapper: createWrapper(),
    });

    await waitFor(
      () => {
        expect(result.current.isFallback).toBe(true);
      },
      { timeout: 5000 },
    );
  });
});
