"""
src/strategies/ma_cross.py
Logic for Moving Average Crossover Strategies.
"""

import logging

import pandas as pd

logger = logging.getLogger(__name__)


def generate_ma_signals(df, params):
    """
    Generates Entry signals based on MA Crossovers.

    Args:
        df: DataFrame with 'close', 'high', 'low', 'open' columns and DatetimeIndex
        params: Dict containing 'fast_period'/'fast_ma' and 'slow_period'/'slow_ma' integers

    Returns:
        List of signal dictionaries: [{'time': pd.Timestamp, 'type': 'LONG'/'SHORT', 'price': float}, ...]
    """
    signals = []

    # 1. Parse Parameters - support both naming conventions
    try:
        # Try new naming first (fast_period, slow_period)
        fast_period = int(params.get("fast_period", params.get("fast_ma", 20)))
        slow_period = int(params.get("slow_period", params.get("slow_ma", 50)))
    except (ValueError, TypeError):
        logger.warning("Invalid MA periods provided, defaulting to 20/50")
        fast_period = 20
        slow_period = 50

    if fast_period >= slow_period:
        logger.warning("Fast MA >= Slow MA. Crossover logic may be inverted.")
        return []  # Return empty if invalid periods

    # Need at least slow_period candles to calculate SMAs
    if len(df) < slow_period + 1:
        return []

    # 2. Calculate Indicators
    fast_ma = df["close"].rolling(window=fast_period).mean()
    slow_ma = df["close"].rolling(window=slow_period).mean()

    # 3. Detect Crossovers
    # We look at Previous vs Current to find the exact crossover moment
    prev_fast = fast_ma.shift(1)
    prev_slow = slow_ma.shift(1)

    # Start from index where both MAs are valid
    start_idx = slow_period

    # 4. Generate Signals
    for i in range(start_idx, len(df)):
        # Check if we have valid previous values
        if pd.isna(prev_fast.iloc[i]) or pd.isna(prev_slow.iloc[i]):
            continue
        if pd.isna(fast_ma.iloc[i]) or pd.isna(slow_ma.iloc[i]):
            continue

        current_time = df.index[i]
        current_close = df["close"].iloc[i]

        # Golden Cross (Fast crosses ABOVE Slow) -> LONG
        if prev_fast.iloc[i] <= prev_slow.iloc[i] and fast_ma.iloc[i] > slow_ma.iloc[i]:
            signals.append({"time": current_time, "type": "LONG", "price": current_close})

        # Death Cross (Fast crosses BELOW Slow) -> SHORT
        elif prev_fast.iloc[i] >= prev_slow.iloc[i] and fast_ma.iloc[i] < slow_ma.iloc[i]:
            signals.append({"time": current_time, "type": "SHORT", "price": current_close})

    return signals
