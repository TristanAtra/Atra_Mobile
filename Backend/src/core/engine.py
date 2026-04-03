"""
src/core/engine.py
The Core Backtesting Engine.
UPDATED: Restored Trailing Stop Logic.
"""

import logging
from collections.abc import Callable

import numpy as np
import pandas as pd

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StrategyEngine:
    def __init__(self, df: pd.DataFrame, symbol: str = "USDJPY") -> None:
        self.df = df
        self.symbol = symbol.upper()

    def run_optimization(
        self,
        strategy_func: Callable[[pd.DataFrame, dict], pd.DataFrame],
        param_grid: dict,
        initial_capital: float = 10000,
    ) -> tuple[dict, pd.DataFrame]:
        best_result = None
        best_score = -999
        results_summary = []

        # Optimization Loop (TP/SL)
        tp_options = param_grid.get("tp", [0.5, 1.0, 1.5])
        sl_options = param_grid.get("sl", [0.2, 0.5, 0.8])

        # Log only once to avoid spamming
        logger.info(f"Optimization started for {self.symbol}...")

        for tp in tp_options:
            for sl in sl_options:
                current_params = param_grid.copy()
                current_params["tp"] = tp
                current_params["sl"] = sl

                res = self.backtest_single_run(strategy_func, current_params, initial_capital)

                # Scoring (Sharpe or Return)
                score = res["sharpe_ratio"] if not np.isnan(res["sharpe_ratio"]) else res["total_return"]

                results_summary.append(
                    {"tp": tp, "sl": sl, "return": res["total_return"], "trades": res["total_trades"]}
                )

                if score >= best_score or best_result is None:
                    best_score = score
                    best_result = res
                    best_result["best_params"] = {"tp": tp, "sl": sl}

        return best_result, pd.DataFrame(results_summary)

    def backtest_single_run(
        self,
        strategy_func: Callable[[pd.DataFrame, dict], pd.DataFrame],
        params: dict,
        capital: float,
    ) -> dict:
        # 1. Get Vectorized Signals first
        signals = strategy_func(self.df, params)

        trades = []
        balance = capital
        peak_balance = capital
        max_drawdown = 0

        position = 0
        entry_price = 0.0
        entry_time = None

        # Trailing Stop Variables
        highest_price_since_entry = 0.0
        lowest_price_since_entry = 0.0
        is_trailing_active = False

        # Params extraction
        lot_size = params.get("lots", 1.0)
        leverage = params.get("leverage", 30)
        asset_type = params.get("asset_type", "FOREX")

        # Trailing Params
        trail_active_pct = params.get("trail_active")
        trail_callback_pct = params.get("trail_callback")

        if asset_type == "STOCK":
            trade_units = lot_size
        else:
            trade_units = lot_size * 100000

        # --- MAIN LOOP ---
        for i in range(len(self.df)):
            idx = self.df.index[i]
            row = self.df.iloc[i]
            close = row["close"]
            high = row["high"]
            low = row["low"]

            # Update DD
            if balance > peak_balance:
                peak_balance = balance
            dd = (peak_balance - balance) / peak_balance * 100
            if dd > max_drawdown:
                max_drawdown = dd

            # --- EXIT LOGIC ---
            if position != 0:
                exit_price = None
                reason = ""

                # 1. Update High/Low metrics for Trailing
                if position == 1:
                    if high > highest_price_since_entry:
                        highest_price_since_entry = high
                elif position == -1:
                    if low < lowest_price_since_entry:
                        lowest_price_since_entry = low

                # 2. Check Signal Exit (e.g., MA Cross)
                if signals.iloc[i].get("exit") == 1:
                    exit_price = close
                    reason = "Signal Exit"

                # 3. Check Safety Net (TP / SL / Trailing)
                if not exit_price:
                    tp_pct = params.get("tp", 1.0) / 100.0
                    sl_pct = params.get("sl", 0.5) / 100.0

                    if position == 1:  # LONG
                        # Activation check
                        if trail_active_pct and not is_trailing_active:
                            if (highest_price_since_entry - entry_price) / entry_price * 100 >= trail_active_pct:
                                is_trailing_active = True

                        # Calculate effective SL
                        fixed_sl = entry_price * (1 - sl_pct)
                        eff_sl = fixed_sl

                        # Dynamic Trailing Logic
                        if is_trailing_active and trail_callback_pct:
                            dyn_sl = highest_price_since_entry * (1 - trail_callback_pct / 100.0)
                            if dyn_sl > fixed_sl:
                                eff_sl = dyn_sl  # Lock in profit

                        fixed_tp = entry_price * (1 + tp_pct)

                        if low <= eff_sl:
                            exit_price, reason = eff_sl, "SL/Trail"
                        elif high >= fixed_tp:
                            exit_price, reason = fixed_tp, "TP"

                    elif position == -1:  # SHORT
                        if trail_active_pct and not is_trailing_active:
                            if (entry_price - lowest_price_since_entry) / entry_price * 100 >= trail_active_pct:
                                is_trailing_active = True

                        fixed_sl = entry_price * (1 + sl_pct)
                        eff_sl = fixed_sl

                        if is_trailing_active and trail_callback_pct:
                            dyn_sl = lowest_price_since_entry * (1 + trail_callback_pct / 100.0)
                            if dyn_sl < fixed_sl:
                                eff_sl = dyn_sl

                        fixed_tp = entry_price * (1 - tp_pct)

                        if high >= eff_sl:
                            exit_price, reason = eff_sl, "SL/Trail"
                        elif low <= fixed_tp:
                            exit_price, reason = fixed_tp, "TP"

                # 4. Execute Exit
                if exit_price:
                    raw_pnl = (exit_price - entry_price) * trade_units * position
                    # JPY normalization
                    pnl = raw_pnl / exit_price if "JPY" in self.symbol and asset_type == "FOREX" else raw_pnl

                    balance += pnl
                    trades.append(
                        {
                            "Entry Time": entry_time,
                            "Exit Time": idx,
                            "Type": "LONG" if position == 1 else "SHORT",
                            "Entry Price": entry_price,
                            "Exit Price": exit_price,
                            "PnL": pnl,
                            "Reason": reason,
                        }
                    )
                    position = 0
                continue

            # --- ENTRY LOGIC ---
            if position == 0:
                signal_entry = signals.iloc[i].get("entry")

                if signal_entry and signal_entry != 0:
                    cost_basis = trade_units if asset_type == "FOREX" else close * trade_units
                    if cost_basis > (balance * leverage):
                        continue

                    position = signal_entry
                    entry_price = close
                    entry_time = idx
                    # Reset Trailing Metrics
                    highest_price_since_entry = close
                    lowest_price_since_entry = close
                    is_trailing_active = False

        return self._calculate_stats(trades, balance, capital, max_drawdown)

    def _calculate_stats(self, trades: list[dict], balance: float, capital: float, max_drawdown: float) -> dict:
        df_res = pd.DataFrame(trades)
        profit = balance - capital
        ret = (profit / capital) * 100
        sharpe, win_rate, pf = 0, 0, 0

        if not df_res.empty:
            if df_res["PnL"].std() != 0:
                sharpe = (df_res["PnL"].mean() / df_res["PnL"].std()) * np.sqrt(252)
            win_rate = (len(df_res[df_res["PnL"] > 0]) / len(df_res)) * 100
            gross_win = df_res[df_res["PnL"] > 0]["PnL"].sum()
            gross_loss = abs(df_res[df_res["PnL"] < 0]["PnL"].sum())
            pf = gross_win / gross_loss if gross_loss > 0 else 99

        return {
            "total_return": ret,
            "total_profit_usd": profit,
            "total_trades": len(trades),
            "sharpe_ratio": sharpe,
            "win_rate": win_rate,
            "profit_factor": pf,
            "max_drawdown": max_drawdown,
            "trades": trades,
            "final_balance": balance,
        }
