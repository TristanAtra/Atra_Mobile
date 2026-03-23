"""
src/strategies/breakout.py
Handles Breakout (Trend) and Reversal (Mean Reversion) signals.
Includes Gap-Fill logic for realistic entry prices.
"""

import numpy as np
import pandas as pd


class SwingZoneDetector:
    def __init__(self, df, window=50):
        """
        Initialize S/R detector with window optimization.

        Args:
            df: DataFrame with OHLC data
            window: Lookback window for swing detection (default: 50 for major structures)
                   - 10-20: Scalper/Noisy (many lines)
                   - 20-50: Standard swing (current default)
                   - 50-100: Major structure (most "human-like")
        """
        self.df = df
        # Validate window doesn't exceed data length
        max_window = (len(df) - 1) // 2 if len(df) > 0 else 20
        self.window = min(window, max_window, 100)  # Cap at 100 for major structures

    def get_levels(self):
        if len(self.df) < (self.window * 2) + 1:
            return []
        df = self.df
        highs = df["high"].values
        lows = df["low"].values
        w = self.window
        size = 2 * w + 1

        # Vectorized rolling extrema (centered window)
        roll_max = pd.Series(highs).rolling(window=size, center=True).max()
        roll_min = pd.Series(lows).rolling(window=size, center=True).min()
        roll_max_vals = roll_max.values
        roll_min_vals = roll_min.values

        n = len(highs)
        valid = (np.arange(n) >= w) & (np.arange(n) < n - w)
        resistance_mask = valid & np.isfinite(roll_max_vals) & (highs == roll_max_vals)
        support_mask = valid & np.isfinite(roll_min_vals) & (lows == roll_min_vals)

        resistance_indices = np.where(resistance_mask)[0]
        support_indices = np.where(support_mask)[0]

        levels = []
        for i in resistance_indices:
            levels.append(
                {
                    "price": float(highs[i]),
                    "type": "resistance",
                    "index": int(i),
                    "conf_index": int(i + w),
                }
            )
        for i in support_indices:
            levels.append(
                {
                    "price": float(lows[i]),
                    "type": "support",
                    "index": int(i),
                    "conf_index": int(i + w),
                }
            )
        return levels


def generate_breakout_signals(df, params):
    signals = []

    # 1. PARAMS
    if "sensitivity" in params:
        sens = max(0.1, min(1.0, float(params["sensitivity"])))
        raw_window = int(33 - (sens * 30))
        # Allow windows up to 100 for major structure detection
        window = max(3, min(raw_window, 100))
    else:
        window = int(params.get("lookback", 50))  # Default to 50 for human-like detection

    trigger_pct = float(params.get("trigger_pct", 0.001))

    # New: 'breakout' (Trend) or 'reversal' (Mean Reversion)
    style = params.get("style", "breakout").lower()

    # 2. DETECT LEVELS
    detector = SwingZoneDetector(df, window=window)
    levels = detector.get_levels()
    if not levels:
        return []

    # Start loop after the first possible confirmation
    start_idx = window * 2 + 1

    # 3. SIGNAL LOOP
    for i in range(start_idx, len(df)):
        current_time = df.index[i]
        high = df["high"].iloc[i]
        low = df["low"].iloc[i]
        open_price = df["open"].iloc[i]  # Needed for Gap Fix

        # --- CRITICAL FIX IS HERE ---
        # Only use levels that were CONFIRMED before the current candle 'i'.
        # This removes the look-ahead bias.
        active_levels = [l for l in levels if l["conf_index"] < i]

        if not active_levels:
            continue

        recent_res = [l for l in active_levels if l["type"] == "resistance"]
        recent_sup = [l for l in active_levels if l["type"] == "support"]

        last_res_price = recent_res[-1]["price"] if recent_res else None
        last_sup_price = recent_sup[-1]["price"] if recent_sup else None

        # --- RESISTANCE LOGIC ---
        if last_res_price:
            trigger_price = last_res_price * (1 + trigger_pct)

            # Check for touch/break
            if high > trigger_price:
                # GAP FIX: If we opened above trigger, fill at Open
                fill_price = open_price if open_price > trigger_price else trigger_price

                if style == "breakout":
                    # Trend: Buy the break
                    signals.append({"time": current_time, "type": "LONG", "price": fill_price})
                else:
                    # Reversal: Sell the resistance
                    signals.append({"time": current_time, "type": "SHORT", "price": fill_price})

                continue  # Avoid double signal

        # --- SUPPORT LOGIC ---
        if last_sup_price:
            trigger_price = last_sup_price * (1 - trigger_pct)

            if low < trigger_price:
                # GAP FIX: If we opened below trigger, fill at Open
                fill_price = open_price if open_price < trigger_price else trigger_price

                if style == "breakout":
                    # Trend: Sell the breakdown
                    signals.append({"time": current_time, "type": "SHORT", "price": fill_price})
                else:
                    # Reversal: Buy the support
                    signals.append({"time": current_time, "type": "LONG", "price": fill_price})

    return signals
