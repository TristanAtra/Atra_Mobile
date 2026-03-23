import type { Candle } from "@/types/trading";
import type { IndicatorDataPoint } from "@/types/indicators";

/**
 * Shared helpers
 */

function getCloseSeries(candles: Candle[]): number[] {
  return candles.map((c) => c.close);
}

function getHighSeries(candles: Candle[]): number[] {
  return candles.map((c) => c.high);
}

function getLowSeries(candles: Candle[]): number[] {
  return candles.map((c) => c.low);
}

function getVolumeSeries(candles: Candle[]): (number | undefined)[] {
  return candles.map((c) => c.volume);
}

function getTimes(candles: Candle[]): number[] {
  return candles.map((c) => c.time);
}

/**
 * Simple moving average (SMA)
 */
export function calculateSMA(candles: Candle[], period: number): IndicatorDataPoint[] {
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = closes.length;
  if (period <= 0 || n === 0) return [];

  const result: IndicatorDataPoint[] = [];
  let sum = 0;

  for (let i = 0; i < n; i++) {
    sum += closes[i];
    if (i >= period) {
      sum -= closes[i - period];
    }
    if (i >= period - 1) {
      result.push({ time: times[i], value: sum / period });
    }
  }

  return result;
}

/**
 * Exponential moving average (EMA)
 */
export function calculateEMA(candles: Candle[], period: number): IndicatorDataPoint[] {
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = closes.length;
  if (period <= 0 || n === 0) return [];

  const alpha = 2 / (period + 1);
  const result: IndicatorDataPoint[] = [];

  let ema = closes[0];
  result.push({ time: times[0], value: ema });

  for (let i = 1; i < n; i++) {
    ema = alpha * closes[i] + (1 - alpha) * ema;
    result.push({ time: times[i], value: ema });
  }

  return result;
}

/**
 * RSI (based on backend implementation: rolling average of gains/losses)
 */
export function calculateRSI(candles: Candle[], period: number): IndicatorDataPoint[] {
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = closes.length;
  if (period <= 0 || n < 2) return [];

  const gains: number[] = new Array(n).fill(0);
  const losses: number[] = new Array(n).fill(0);

  for (let i = 1; i < n; i++) {
    const delta = closes[i] - closes[i - 1];
    if (delta > 0) {
      gains[i] = delta;
      losses[i] = 0;
    } else if (delta < 0) {
      gains[i] = 0;
      losses[i] = -delta;
    } else {
      gains[i] = 0;
      losses[i] = 0;
    }
  }

  const result: IndicatorDataPoint[] = [];
  let sumGain = 0;
  let sumLoss = 0;

  // seed rolling averages
  for (let i = 1; i <= period; i++) {
    sumGain += gains[i];
    sumLoss += losses[i];
  }

  for (let i = period + 1; i < n; i++) {
    sumGain += gains[i] - gains[i - period];
    sumLoss += losses[i] - losses[i - period];

    const avgGain = sumGain / period;
    const avgLoss = sumLoss / period;

    let rsi: number;
    if (avgLoss === 0) {
      // perfect upward movement
      rsi = 100;
    } else {
      const rs = avgGain / avgLoss;
      rsi = 100 - 100 / (1 + rs);
    }

    result.push({ time: times[i], value: rsi });
  }

  return result;
}

/**
 * MACD (EMA fast/slow + signal + histogram)
 */
export function calculateMACD(
  candles: Candle[],
  fast: number,
  slow: number,
  signal: number,
): IndicatorDataPoint[] {
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = closes.length;
  if (n === 0) return [];

  const emaFast: number[] = [];
  const emaSlow: number[] = [];

  const alphaFast = 2 / (fast + 1);
  const alphaSlow = 2 / (slow + 1);

  let emaF = closes[0];
  let emaS = closes[0];
  emaFast.push(emaF);
  emaSlow.push(emaS);

  for (let i = 1; i < n; i++) {
    emaF = alphaFast * closes[i] + (1 - alphaFast) * emaF;
    emaS = alphaSlow * closes[i] + (1 - alphaSlow) * emaS;
    emaFast.push(emaF);
    emaSlow.push(emaS);
  }

  const macdLine: number[] = [];
  for (let i = 0; i < n; i++) {
    macdLine.push(emaFast[i] - emaSlow[i]);
  }

  const alphaSignal = 2 / (signal + 1);
  const signalLine: number[] = [];
  let sig = macdLine[0];
  signalLine.push(sig);

  for (let i = 1; i < n; i++) {
    sig = alphaSignal * macdLine[i] + (1 - alphaSignal) * sig;
    signalLine.push(sig);
  }

  const result: IndicatorDataPoint[] = [];
  for (let i = 0; i < n; i++) {
    result.push({
      time: times[i],
      macd: macdLine[i],
      signal: signalLine[i],
      histogram: macdLine[i] - signalLine[i],
    });
  }

  return result;
}

/**
 * Bollinger Bands
 */
export function calculateBollinger(
  candles: Candle[],
  period: number,
  stdDev: number,
): IndicatorDataPoint[] {
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = closes.length;
  if (period <= 0 || n === 0) return [];

  const result: IndicatorDataPoint[] = [];
  let sum = 0;
  let sumSq = 0;

  for (let i = 0; i < n; i++) {
    const x = closes[i];
    sum += x;
    sumSq += x * x;

    if (i >= period) {
      const old = closes[i - period];
      sum -= old;
      sumSq -= old * old;
    }

    if (i >= period - 1) {
      const mean = sum / period;
      const variance = sumSq / period - mean * mean;
      const std = Math.sqrt(Math.max(variance, 0));
      result.push({
        time: times[i],
        upper: mean + stdDev * std,
        middle: mean,
        lower: mean - stdDev * std,
      });
    }
  }

  return result;
}

/**
 * ATR (Average True Range) with EMA smoothing
 */
export function calculateATR(candles: Candle[], period: number): IndicatorDataPoint[] {
  const highs = getHighSeries(candles);
  const lows = getLowSeries(candles);
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = candles.length;
  if (period <= 0 || n < 2) return [];

  const trueRange: number[] = new Array(n).fill(0);

  for (let i = 1; i < n; i++) {
    const high = highs[i];
    const low = lows[i];
    const prevClose = closes[i - 1];

    const tr1 = high - low;
    const tr2 = Math.abs(high - prevClose);
    const tr3 = Math.abs(low - prevClose);
    trueRange[i] = Math.max(tr1, tr2, tr3);
  }

  const alpha = 2 / (period + 1);
  const result: IndicatorDataPoint[] = [];

  let atr = trueRange[1];
  result.push({ time: times[1], value: atr });

  for (let i = 2; i < n; i++) {
    atr = alpha * trueRange[i] + (1 - alpha) * atr;
    result.push({ time: times[i], value: atr });
  }

  return result;
}

/**
 * Donchian Channels
 */
export function calculateDonchian(candles: Candle[], period: number): IndicatorDataPoint[] {
  const highs = getHighSeries(candles);
  const lows = getLowSeries(candles);
  const times = getTimes(candles);
  const n = candles.length;
  if (period <= 0 || n === 0) return [];

  const result: IndicatorDataPoint[] = [];

  for (let i = 0; i < n; i++) {
    const start = Math.max(0, i - period + 1);
    let high = highs[start];
    let low = lows[start];
    for (let j = start + 1; j <= i; j++) {
      if (highs[j] > high) high = highs[j];
      if (lows[j] < low) low = lows[j];
    }
    const middle = (high + low) / 2;
    result.push({
      time: times[i],
      upper: high,
      middle,
      lower: low,
    });
  }

  return result;
}

/**
 * Williams %R
 */
export function calculateWilliamsR(candles: Candle[], period: number): IndicatorDataPoint[] {
  const highs = getHighSeries(candles);
  const lows = getLowSeries(candles);
  const closes = getCloseSeries(candles);
  const times = getTimes(candles);
  const n = candles.length;
  if (period <= 0 || n === 0) return [];

  const result: IndicatorDataPoint[] = [];

  for (let i = 0; i < n; i++) {
    const start = Math.max(0, i - period + 1);
    let highestHigh = highs[start];
    let lowestLow = lows[start];
    for (let j = start + 1; j <= i; j++) {
      if (highs[j] > highestHigh) highestHigh = highs[j];
      if (lows[j] < lowestLow) lowestLow = lows[j];
    }
    const numerator = highestHigh - closes[i];
    const denominator = highestHigh - lowestLow;
    let wr: number;
    if (denominator === 0) {
      wr = -50; // middle when no range
    } else {
      wr = (numerator / denominator) * -100;
    }
    result.push({ time: times[i], value: wr });
  }

  return result;
}

/**
 * OBV (On-Balance Volume) with volume proxy if real volume missing.
 * Mirrors the backend logic in src/core/indicators.py at a high level.
 */
export function calculateOBV(candles: Candle[]): IndicatorDataPoint[] {
  const times = getTimes(candles);
  const closes = getCloseSeries(candles);
  const highs = getHighSeries(candles);
  const lows = getLowSeries(candles);
  const volumes = getVolumeSeries(candles);
  const n = candles.length;
  if (n === 0) return [];

  const hasVolume = volumes.some((v) => v !== undefined && v !== 0);
  let volSeries: number[] = new Array(n).fill(0);

  if (hasVolume) {
    volSeries = volumes.map((v) => v ?? 0);
  } else {
    // Tick volume proxy based on range / close
    for (let i = 0; i < n; i++) {
      const close = closes[i];
      const high = highs[i];
      const low = lows[i];
      const priceRange = high - low;
      const priceChangeAbs = i > 0 ? Math.abs(closes[i] - closes[i - 1]) : 0;
      let vol = 0;
      if (close !== 0) {
        if (priceRange !== 0) {
          vol = (priceRange / close) * 100;
        } else if (priceChangeAbs !== 0) {
          vol = (priceChangeAbs / close) * 100;
        }
      }
      if (!isFinite(vol) || vol === 0) {
        vol = 1; // minimum tick volume
      }
      volSeries[i] = vol;
    }
  }

  const obvValues: number[] = new Array(n);
  obvValues[0] = volSeries[0];

  for (let i = 1; i < n; i++) {
    const priceChange = closes[i] - closes[i - 1];
    if (priceChange > 0) {
      obvValues[i] = obvValues[i - 1] + volSeries[i];
    } else if (priceChange < 0) {
      obvValues[i] = obvValues[i - 1] - volSeries[i];
    } else {
      obvValues[i] = obvValues[i - 1];
    }
  }

  const result: IndicatorDataPoint[] = [];
  for (let i = 0; i < n; i++) {
    result.push({ time: times[i], value: obvValues[i] });
  }

  return result;
}
