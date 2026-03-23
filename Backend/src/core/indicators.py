"""
src/core/indicators.py
Central logic for technical indicators.
Uses Pandas/Numpy to avoid complex dependencies like TA-Lib.
"""

import numpy as np
import pandas as pd


def calculate_sma(series, window):
    return series.rolling(window=window).mean()


def calculate_ema(series, window):
    return series.ewm(span=window, adjust=False).mean()


def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

    # Handle division by zero: if loss is 0, RSI should be 100 (perfect upward movement)
    # Replace 0 with NaN to avoid division warning, then handle NaN cases
    rs = gain / loss.replace(0, np.nan)
    # When loss is 0 (perfect upward movement), RSI = 100
    # When gain is 0 (perfect downward movement), RSI = 0
    # Otherwise, calculate normal RSI
    rsi = 100 - (100 / (1 + rs))
    # Fill NaN values: if loss was 0 (no losses), RSI = 100; if gain was 0, RSI = 0
    rsi = rsi.fillna(100.0)  # Perfect upward movement when loss == 0
    return rsi


def calculate_macd(series, fast=12, slow=26, signal=9):
    exp1 = calculate_ema(series, fast)
    exp2 = calculate_ema(series, slow)
    macd_line = exp1 - exp2
    signal_line = calculate_ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def calculate_bollinger(series, period=20, std_dev=2.0):
    """
    Calculate Bollinger Bands.

    Args:
        series: pandas Series of closing prices
        period: Period for SMA calculation (default: 20)
        std_dev: Number of standard deviations for bands (default: 2.0)

    Returns:
        Tuple of (upper_band, middle_band, lower_band) as pandas Series
    """
    middle = calculate_sma(series, period)
    std = series.rolling(window=period).std()
    upper = middle + (std_dev * std)
    lower = middle - (std_dev * std)
    return upper, middle, lower


def calculate_atr(df, period=14):
    """
    Average True Range (ATR) using Wilder's smoothing.
    Requires df with columns: high, low, close.
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]
    prev_close = close.shift(1)

    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # Use EMA for smoothing (Wilder's RMA equivalent for our purposes)
    atr = true_range.ewm(span=period, adjust=False).mean()
    return atr


def calculate_donchian(df, period=20):
    """
    Calculate Donchian Channels (Turtle Trading breakout bands).

    Args:
        df: DataFrame with columns: high, low
        period: Period for highest high / lowest low calculation (default: 20)

    Returns:
        Tuple of (upper_band, middle_band, lower_band) as pandas Series
    """
    high = df["high"]
    low = df["low"]

    upper = high.rolling(window=period).max()
    lower = low.rolling(window=period).min()
    middle = (upper + lower) / 2

    return upper, middle, lower


def calculate_williams_r(df, period=14):
    """
    Calculate Williams %R (momentum oscillator).

    Args:
        df: DataFrame with columns: high, low, close
        period: Period for highest high / lowest low calculation (default: 14)

    Returns:
        pandas Series of Williams %R values (ranges from -100 to 0)
    """
    high = df["high"]
    low = df["low"]
    close = df["close"]

    highest_high = high.rolling(window=period).max()
    lowest_low = low.rolling(window=period).min()

    # Williams %R = (Highest High - Close) / (Highest High - Lowest Low) * -100
    numerator = highest_high - close
    denominator = highest_high - lowest_low

    # Handle division by zero: when highest_high == lowest_low, set to -50 (middle)
    williams_r = (numerator / denominator.replace(0, np.nan)) * -100
    williams_r = williams_r.fillna(-50.0)  # Middle value when no range

    return williams_r


def calculate_obv(df):
    """
    Calculate On-Balance Volume (OBV).

    OBV is a cumulative indicator that adds volume on up days and subtracts volume on down days.
    For forex or data without volume, uses tick volume (normalized price range) as a proxy.

    Args:
        df: DataFrame with columns: close, volume (optional), high, low (for tick volume)

    Returns:
        pandas Series of OBV values
    """
    close = df["close"]

    # Check if we have valid volume data (exists and has meaningful non-zero values)
    # Note: Data provider already does fillna(0), so we check for non-zero values directly
    has_volume = (
        "volume" in df.columns and (df["volume"] != 0).any()  # Has at least one non-zero value
    )

    if has_volume:
        # Use actual volume if available
        volume = df["volume"].fillna(0)
    else:
        # For forex or data without volume: use tick volume proxy
        # Tick volume = normalized price range (high - low) / close
        # This represents the number of price changes/ticks in the period
        if "high" in df.columns and "low" in df.columns:
            high = df["high"]
            low = df["low"]
            # Normalized range as tick volume proxy
            # For forex: (high - low) / close gives normalized range
            # Multiply by 100 to scale it to reasonable values (similar to volume)
            # This ensures OBV has meaningful changes even for small price movements
            # Reduced from 10000 to 100 to keep cumulative values more readable
            price_range = high - low
            # Handle missing high/low: use absolute price change as fallback
            price_change_abs = close.diff().abs()
            # Use price_range where available, fallback to price_change for missing values
            volume = (price_range / close * 100).fillna(price_change_abs / close * 100).fillna(0)
            # Ensure minimum tick volume of 1 to avoid flat OBV
            volume = volume.replace(0, 1)
        else:
            # Fallback: use absolute price change as tick volume
            price_change = close.diff().abs()
            volume = (price_change / close * 100).fillna(0)
            # Ensure minimum tick volume of 1 to avoid flat OBV
            volume = volume.replace(0, 1)

    # Calculate price change direction
    price_change = close.diff()

    # Initialize OBV with first volume/tick volume value
    obv = pd.Series(index=df.index, dtype=float)
    obv.iloc[0] = volume.iloc[0]

    # Calculate OBV: add volume on up days, subtract on down days, keep same on unchanged
    for i in range(1, len(df)):
        if price_change.iloc[i] > 0:
            # Price increased: add volume/tick volume
            obv.iloc[i] = obv.iloc[i - 1] + volume.iloc[i]
        elif price_change.iloc[i] < 0:
            # Price decreased: subtract volume/tick volume
            obv.iloc[i] = obv.iloc[i - 1] - volume.iloc[i]
        else:
            # Price unchanged: keep previous OBV
            obv.iloc[i] = obv.iloc[i - 1]

    return obv
