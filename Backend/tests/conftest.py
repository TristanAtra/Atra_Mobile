"""
Shared pytest fixtures for the ATRA backend test suite.
Provides deterministic DataFrames and Series used across multiple test modules.
"""

import os

# config.settings loads at import time; tests need a model id without mandating CI env.
os.environ.setdefault("AI_STANDARD_MODEL", "gpt-4o-mini")

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def simple_series():
    """A 50-bar deterministic close-price series with mixed up/down movement."""
    np.random.seed(42)
    base = 100.0
    returns = np.random.randn(50) * 0.5
    prices = base + np.cumsum(returns)
    return pd.Series(prices, name="close")


@pytest.fixture
def monotonic_up_series():
    """A strictly increasing series (every bar is higher)."""
    return pd.Series([100.0 + i * 0.5 for i in range(30)])


@pytest.fixture
def monotonic_down_series():
    """A strictly decreasing series (every bar is lower)."""
    return pd.Series([100.0 - i * 0.5 for i in range(30)])


@pytest.fixture
def flat_series():
    """A series where every value is identical (edge case)."""
    return pd.Series([100.0] * 30)


@pytest.fixture
def ohlcv_df():
    """A 50-bar OHLCV DataFrame with deterministic, realistic relationships."""
    np.random.seed(42)
    n = 50
    base = 100.0
    close = base + np.cumsum(np.random.randn(n) * 0.5)
    high = close + np.abs(np.random.randn(n) * 0.3) + 0.1
    low = close - np.abs(np.random.randn(n) * 0.3) - 0.1
    open_ = close + np.random.randn(n) * 0.2
    volume = np.random.randint(1000, 10000, n).astype(float)

    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=pd.date_range("2024-01-01", periods=n, freq="D"),
    )


@pytest.fixture
def ohlcv_no_volume(ohlcv_df):
    """Same as ohlcv_df but without the volume column (forex proxy path)."""
    return ohlcv_df.drop(columns=["volume"])


@pytest.fixture
def ohlcv_zero_volume(ohlcv_df):
    """Same as ohlcv_df but volume is all zeros (forex-like data with volume column present)."""
    df = ohlcv_df.copy()
    df["volume"] = 0.0
    return df


@pytest.fixture
def flat_ohlcv_df():
    """A 20-bar OHLCV DataFrame where H=L=O=C (flat market edge case)."""
    n = 20
    price = [100.0] * n
    return pd.DataFrame(
        {
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": [1000.0] * n,
        },
        index=pd.date_range("2024-01-01", periods=n, freq="D"),
    )
