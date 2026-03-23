import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { createWrapper } from "@/test/queryWrapper";
import { useBacktest, useMultiIndicatorBacktest } from "@/hooks/useBacktest";
import type { BacktestParams, BacktestResult, MultiIndicatorBacktestParams } from "@/types/trading";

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

const validBacktestParams: BacktestParams = {
  strategy: "ma_cross",
  symbol: "USDJPY",
  timeframe: "1h",
  sensitivity: 0.5,
  asset_class: "forex",
  initial_capital: 10000,
  params: { tp: 2, sl: 1, fast_period: 10, slow_period: 20 },
};

const mockBacktestResult: BacktestResult = {
  total_return: 12.5,
  win_rate: 0.55,
  max_drawdown: -8.3,
  sharpe_ratio: 1.42,
  total_trades: 24,
  profit_factor: 1.65,
  trades: [
    {
      id: "t1",
      entry_time: 1700000000,
      exit_time: 1700003600,
      entry_price: 149.5,
      exit_price: 150.2,
      type: "LONG",
      size: 1000,
      pnl: 700,
      pnl_percent: 0.47,
    },
  ],
};

describe("useBacktest", () => {
  let authFetchMock: ReturnType<typeof vi.fn>;

  beforeEach(async () => {
    vi.clearAllMocks();
    const mod = await import("@/lib/authFetch");
    authFetchMock = mod.authFetch as unknown as ReturnType<typeof vi.fn>;
  });

  it("returns backtest result on successful mutation", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(mockBacktestResult));

    const { result } = renderHook(() => useBacktest(), { wrapper: createWrapper() });

    result.current.mutate(validBacktestParams);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockBacktestResult);
  });

  it("surfaces error when response is not ok (500)", async () => {
    authFetchMock.mockResolvedValue(
      mockFetchResponse(null, { ok: false, status: 500, statusText: "Internal Server Error" }),
    );

    const { result } = renderHook(() => useBacktest(), { wrapper: createWrapper() });

    result.current.mutate(validBacktestParams);

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error?.message).toContain("Internal Server Error");
  });

  it("calls authFetch with /backtest and POST method", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(mockBacktestResult));

    const { result } = renderHook(() => useBacktest(), { wrapper: createWrapper() });

    result.current.mutate(validBacktestParams);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(authFetchMock).toHaveBeenCalledWith(
      "/backtest",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("sends JSON-stringified params in the request body", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(mockBacktestResult));

    const { result } = renderHook(() => useBacktest(), { wrapper: createWrapper() });

    result.current.mutate(validBacktestParams);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    const callArgs = authFetchMock.mock.calls[0][1];
    expect(JSON.parse(callArgs.body as string)).toEqual(validBacktestParams);
  });
});

describe("useMultiIndicatorBacktest", () => {
  let authFetchMock: ReturnType<typeof vi.fn>;

  const multiParams: MultiIndicatorBacktestParams = {
    symbol: "AAPL",
    timeframe: "1d",
    asset_class: "stock",
    initial_capital: 50000,
    indicators: [
      {
        id: "ind-1",
        type: "rsi",
        label: "RSI",
        params: { rsi_period: 14, overbought: 70, oversold: 30 },
      },
    ],
    entry_rules: {
      long: {
        conditions: [{ id: "c1", indicatorId: "ind-1", condition: "rsi_oversold" }],
        logic: "AND",
      },
      short: {
        conditions: [{ id: "c2", indicatorId: "ind-1", condition: "rsi_overbought" }],
        logic: "AND",
      },
    },
    exit_rules: { tp: 3, sl: 1.5, opposite_signal: false },
  };

  beforeEach(async () => {
    vi.clearAllMocks();
    const mod = await import("@/lib/authFetch");
    authFetchMock = mod.authFetch as unknown as ReturnType<typeof vi.fn>;
  });

  it("returns backtest result on successful mutation", async () => {
    authFetchMock.mockResolvedValue(mockFetchResponse(mockBacktestResult));

    const { result } = renderHook(() => useMultiIndicatorBacktest(), { wrapper: createWrapper() });

    result.current.mutate(multiParams);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockBacktestResult);
  });

  it("surfaces error when request fails", async () => {
    authFetchMock.mockResolvedValue(
      mockFetchResponse(null, { ok: false, status: 422, statusText: "Unprocessable Entity" }),
    );

    const { result } = renderHook(() => useMultiIndicatorBacktest(), { wrapper: createWrapper() });

    result.current.mutate(multiParams);

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error?.message).toContain("Unprocessable Entity");
  });
});
