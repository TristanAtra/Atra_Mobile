"""
src/components/charts.py
THE PRO ENGINE: Uses TradingView Lightweight Charts (via dash_tvlwc).
FIXED: Correct API usage (Parallel lists for Data, Types, Options, and Markers).
"""

import logging

import dash_tvlwc as tvlwc
import pandas as pd

logger = logging.getLogger(__name__)


def create_main_chart(
    df, symbol, timeframe, ma_periods=None, sr_levels=None, trades=None, sup_offset=0.0, res_offset=0.0
):
    """
    Generates a TradingView Lightweight Chart Component.
    """
    if df is None or df.empty:
        return _empty_chart()

    # 1. Format Data
    df = df.copy()
    # Pandas datetime is in nanoseconds. Convert to int64 first to avoid Windows error, then to Seconds.
    df["time"] = df.index.astype("int64") // 10**9

    # Prepare the Parallel Lists required by dash_tvlwc
    s_data = []  # List of data arrays
    s_types = []  # List of strings ('candlestick', 'line')
    s_options = []  # List of option dictionaries
    s_markers = []  # List of marker lists

    # --- SERIES 1: CANDLESTICKS ---
    candle_data = df[["time", "open", "high", "low", "close"]].to_dict("records")
    s_data.append(candle_data)
    s_types.append("candlestick")
    s_options.append(
        {
            "title": symbol,
            "priceScaleId": "right",
            "upColor": "#26A69A",
            "downColor": "#EF5350",
            "borderUpColor": "#26A69A",
            "borderDownColor": "#EF5350",
            "wickUpColor": "#26A69A",
            "wickDownColor": "#EF5350",
        }
    )

    # Prepare Markers (They attach to the Candlestick series)
    candle_markers = []
    if trades:
        for t in trades:
            try:
                t_time = int(pd.Timestamp(t["Entry Time"]).timestamp())
                candle_markers.append(
                    {
                        "time": t_time,
                        "position": "belowBar" if t["Type"] == "LONG" else "aboveBar",
                        "color": "lime" if t["Type"] == "LONG" else "red",
                        "shape": "arrowUp" if t["Type"] == "LONG" else "arrowDown",
                        "text": f"ENTRY @ {t['Entry Price']:.2f}",
                    }
                )

                if "Exit Time" in t:
                    x_time = int(pd.Timestamp(t["Exit Time"]).timestamp())
                    candle_markers.append(
                        {
                            "time": x_time,
                            "position": "aboveBar" if t["Type"] == "LONG" else "belowBar",
                            "color": "yellow",
                            "shape": "circle",
                            "text": f"EXIT ({t['Reason']}) @ {t['Exit Price']:.2f}",
                        }
                    )
            except (KeyError, ValueError, TypeError) as e:
                logger.warning("Skipping malformed trade marker: %s", e)
    s_markers.append(candle_markers)

    # --- SERIES 2: MOVING AVERAGES ---
    if ma_periods:
        colors = ["#FFE135", "#00FFFF", "#FF00FF"]
        for i, period in enumerate(ma_periods):
            if period and period > 0:
                ma_data = df.copy()
                ma_data["value"] = ma_data["close"].rolling(window=int(period)).mean()
                ma_data = ma_data.dropna()

                s_data.append(ma_data[["time", "value"]].to_dict("records"))
                s_types.append("line")
                s_options.append(
                    {"title": f"SMA {period}", "color": colors[i % 3], "lineWidth": 2, "priceScaleId": "right"}
                )
                s_markers.append([])  # No markers for MAs

    # --- SERIES 3: SUPPORT & RESISTANCE ---
    if sr_levels:
        for level in sr_levels:
            # Offset Math
            base = level["price"]
            offset = sup_offset if level["type"] == "support" else res_offset
            final_price = base * (1 + (offset or 0.0) / 100.0)
            color = "#00FF00" if level["type"] == "support" else "#FF0000"

            mask = (df.index >= level["zone_start"]) & (df.index <= level["zone_end"])
            zone_df = df[mask].copy()

            if not zone_df.empty:
                zone_df["value"] = final_price

                s_data.append(zone_df[["time", "value"]].to_dict("records"))
                s_types.append("line")
                s_options.append(
                    {
                        "color": color,
                        "lineWidth": 2,
                        "lineStyle": 2,  # Dashed
                        "priceScaleId": "right",
                    }
                )
                s_markers.append([])  # No markers for lines

    # 5. Return Component with Correct Arguments
    return tvlwc.Tvlwc(
        id="home-chart",
        seriesData=s_data,
        seriesTypes=s_types,
        seriesOptions=s_options,
        seriesMarkers=s_markers,
        chartOptions={
            "layout": {"backgroundColor": "#121212", "textColor": "#d1d4dc"},
            "grid": {
                "vertLines": {"color": "rgba(42, 46, 57, 0.2)"},
                "horzLines": {"color": "rgba(42, 46, 57, 0.2)"},
            },
            "timeScale": {"timeVisible": True, "secondsVisible": False},
            "crosshair": {"mode": 1},
            "rightPriceScale": {"borderColor": "rgba(197, 203, 206, 0.8)"},
        },
        width="100%",
        height="70vh",
    )


def _empty_chart():
    return tvlwc.Tvlwc(
        id="home-chart",
        seriesData=[],
        seriesTypes=[],
        seriesOptions=[],
        chartOptions={"layout": {"backgroundColor": "#121212", "textColor": "#d1d4dc"}},
        width="100%",
        height="70vh",
    )
