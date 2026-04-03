"""
src/strategies/institutional.py
Advanced S/R Detection with Validation.
UPDATED: Restored Broken Level Detection.
"""

import logging

import numpy as np
from scipy.signal import find_peaks
from scipy.stats import gaussian_kde

logger = logging.getLogger(__name__)


class InstitutionalScanner:
    def __init__(self, df):
        self.df = df

    def get_levels(self, method="pivots", sensitivity=0.5):
        if method == "clustering":
            return self._detect_clustering(sensitivity)
        else:
            return self._detect_pivots(sensitivity)

    def _detect_pivots(self, sensitivity):
        """Method A: Historical Pivot Projection with Breakage Check"""
        levels = []
        if self.df.empty:
            return []

        prominence_mult = max(0.1, 2.0 - (sensitivity * 2))
        avg_range = (self.df["high"] - self.df["low"]).mean()

        # 1. RESISTANCE (Highs)
        highs, _ = find_peaks(self.df["high"], distance=10, prominence=avg_range * prominence_mult)
        for idx in highs:
            price = self.df["high"].iloc[idx]
            # Check if this level was broken later
            future_prices = self.df["close"].iloc[idx + 1 :]

            # Logic: If price goes significantly above (1.001%), it's broken
            breakages = future_prices[future_prices > price * 1.001]

            # If broken, end the zone at the break time. If not, extend to end.
            if not breakages.empty:
                end_time = breakages.index[0]
            else:
                end_time = self.df.index[-1]

            levels.append(
                {"price": price, "type": "resistance", "zone_start": self.df.index[idx], "zone_end": end_time}
            )

        # 2. SUPPORT (Lows)
        lows, _ = find_peaks(-self.df["low"], distance=10, prominence=avg_range * prominence_mult)
        for idx in lows:
            price = self.df["low"].iloc[idx]
            future_prices = self.df["close"].iloc[idx + 1 :]

            # Logic: If price goes significantly below (0.999%), it's broken
            breakages = future_prices[future_prices < price * 0.999]

            if not breakages.empty:
                end_time = breakages.index[0]
            else:
                end_time = self.df.index[-1]

            levels.append({"price": price, "type": "support", "zone_start": self.df.index[idx], "zone_end": end_time})

        return levels

    def _detect_clustering(self, sensitivity):
        """Method B: Price Density (Volume Proxy)"""
        if self.df.empty:
            return []
        prices = self.df["close"].values
        bw = max(0.01, 0.5 - (sensitivity * 0.4))

        try:
            kde = gaussian_kde(prices, bw_method=bw)
            grid = np.linspace(prices.min(), prices.max(), 200)
            density = kde(grid)
            peaks, _ = find_peaks(density)
            levels = []
            mid_price = (prices.max() + prices.min()) / 2

            for p_idx in peaks:
                price = grid[p_idx]
                l_type = "resistance" if price > mid_price else "support"
                levels.append(
                    {
                        "price": price,
                        "type": l_type,
                        # Clustering levels are static zones across the whole timeframe
                        "zone_start": self.df.index[0],
                        "zone_end": self.df.index[-1],
                    }
                )
            return levels
        except (ValueError, np.linalg.LinAlgError) as e:
            logger.warning("Clustering detection failed: %s", e)
            return []
