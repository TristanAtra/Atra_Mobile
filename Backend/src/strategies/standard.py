"""
src/strategies/standard.py
Standard indicator-based strategies for the SaaS platform.
"""

from src.core.indicators import calculate_macd, calculate_rsi


def generate_rsi_signals(df, params):
    """
    RSI Strategy: Buy when RSI < 30 (Oversold), Sell when RSI > 70 (Overbought)
    """
    period = int(params.get("period", 14))
    lower = int(params.get("lower", 30))
    upper = int(params.get("upper", 70))

    df = df.copy()
    df["rsi"] = calculate_rsi(df["close"], period)

    signals = []

    for i in range(1, len(df)):
        # Buy Logic
        if df["rsi"].iloc[i - 1] < lower and df["rsi"].iloc[i] >= lower:
            signals.append(
                {
                    "time": df.index[i],
                    "type": "LONG",
                    "price": df["close"].iloc[i],
                    "sl": df["close"].iloc[i] * (1 - params["sl"][0] / 100),
                    "tp": df["close"].iloc[i] * (1 + params["tp"][0] / 100),
                }
            )
        # Sell Logic (Short)
        elif df["rsi"].iloc[i - 1] > upper and df["rsi"].iloc[i] <= upper:
            signals.append(
                {
                    "time": df.index[i],
                    "type": "SHORT",
                    "price": df["close"].iloc[i],
                    "sl": df["close"].iloc[i] * (1 + params["sl"][0] / 100),
                    "tp": df["close"].iloc[i] * (1 - params["tp"][0] / 100),
                }
            )

    return signals


def generate_macd_signals(df, params):
    """
    MACD Strategy: Buy when MACD crosses above Signal.
    """
    fast = int(params.get("fast", 12))
    slow = int(params.get("slow", 26))
    sig_span = int(params.get("signal", 9))

    df = df.copy()
    macd, signal, _ = calculate_macd(df["close"], fast, slow, sig_span)

    signals = []

    # Check for crossovers
    for i in range(1, len(df)):
        # Crossover Up (Buy)
        if macd.iloc[i - 1] < signal.iloc[i - 1] and macd.iloc[i] > signal.iloc[i]:
            signals.append(
                {
                    "time": df.index[i],
                    "type": "LONG",
                    "price": df["close"].iloc[i],
                    "sl": df["close"].iloc[i] * (1 - params["sl"][0] / 100),
                    "tp": df["close"].iloc[i] * (1 + params["tp"][0] / 100),
                }
            )
        # Crossover Down (Sell)
        elif macd.iloc[i - 1] > signal.iloc[i - 1] and macd.iloc[i] < signal.iloc[i]:
            signals.append(
                {
                    "time": df.index[i],
                    "type": "SHORT",
                    "price": df["close"].iloc[i],
                    "sl": df["close"].iloc[i] * (1 + params["sl"][0] / 100),
                    "tp": df["close"].iloc[i] * (1 - params["tp"][0] / 100),
                }
            )

    return signals
