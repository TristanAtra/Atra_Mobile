"""
src/core/backtest_service.py
Backtest business logic extracted from api.py.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pandas as pd
from fastapi import HTTPException

from src.core.dependencies import shared_data_provider
from src.core.indicator_service import timeframe_seconds
from src.core.pnl import calculate_position_size, calculate_trade_pnl
from src.core.simulator import calculate_metrics, downsample_equity_curve, normalize_status
from src.models.schemas import BacktestRequest, BacktestResult, Trade
from src.strategies.breakout import generate_breakout_signals
from src.strategies.ma_cross import generate_ma_signals
from src.strategies.multi_indicator import MultiIndicatorEngine, generate_multi_indicator_signals
from src.strategies.standard import generate_macd_signals, generate_rsi_signals

logger = logging.getLogger(__name__)


def run_legacy_backtest(request: BacktestRequest):
    """Handle legacy single-strategy backtest format."""
    req_data = request.dict()
    strategy_params = req_data.get("params", {}).copy()

    if "sensitivity" in req_data:
        strategy_params["sensitivity"] = req_data["sensitivity"]

    # 1. Parsing Params
    history_bars = int(strategy_params.get("history_bars", strategy_params.get("lookback", 0)))
    tp_pct = float(strategy_params.get("takeProfit", strategy_params.get("tp", 2.0))) / 100
    sl_pct = float(strategy_params.get("stopLoss", strategy_params.get("sl", 1.0))) / 100
    trigger_pct = float(strategy_params.get("entryTrigger", strategy_params.get("trigger_pct", 0.1))) / 100

    # Update params passed to strategy
    strategy_params["trigger_pct"] = trigger_pct
    strategy_params["style"] = strategy_params.get("style", "breakout")  # 'breakout' or 'reversal'

    # 2. Fetch Data
    symbol = request.symbol
    if len(symbol) == 6 and symbol.isalpha() and symbol.isupper():
        symbol = f"C:{symbol}"

    df = shared_data_provider.fetch_data(symbol, request.timeframe)
    if df is None or df.empty:
        raise HTTPException(404, "No data found")
    if history_bars > 0:
        df = df.tail(history_bars).copy()

    # 3. Generate Signals
    strat = request.strategy.lower()
    signals = []

    if strat == "breakout":
        signals = generate_breakout_signals(df, strategy_params)
    elif strat in ["ma_cross", "ma"]:
        # Extract fast_period and slow_period from params (user may send these directly)
        fast_period = strategy_params.get("fast_period", strategy_params.get("p1", 20))
        slow_period = strategy_params.get("slow_period", strategy_params.get("p2", 50))
        strategy_params["fast_period"] = int(fast_period)
        strategy_params["slow_period"] = int(slow_period)

        # Extract exit condition flags with defaults (for backward compatibility)
        exit_tp_sl = strategy_params.get("exit_tp_sl", True)
        exit_opposite_cross = strategy_params.get("exit_opposite_cross", False)
        exit_time_limit = strategy_params.get("exit_time_limit", True)
        max_holding_candles = strategy_params.get("max_holding_candles", 200)

        # Validation: ensure at least one exit condition is enabled
        if not exit_tp_sl and not exit_opposite_cross and not exit_time_limit:
            # Default to TP/SL + Time Limit if all are disabled
            exit_tp_sl = True
            exit_time_limit = True

        # Store exit conditions in strategy_params for use in backtest loop
        strategy_params["exit_tp_sl"] = bool(exit_tp_sl)
        strategy_params["exit_opposite_cross"] = bool(exit_opposite_cross)
        strategy_params["exit_time_limit"] = bool(exit_time_limit)
        strategy_params["max_holding_candles"] = max(1, int(max_holding_candles))  # Ensure positive integer

        signals = generate_ma_signals(df, strategy_params)
    elif strat == "rsi":
        strategy_params["period"] = int(strategy_params.get("p1", 14))
        strategy_params["overbought"] = int(strategy_params.get("p2", 70))
        strategy_params["oversold"] = int(strategy_params.get("p3", 30))
        signals = generate_rsi_signals(df, strategy_params)
    elif strat == "macd":
        strategy_params["fast"] = int(strategy_params.get("p1", 12))
        strategy_params["slow"] = int(strategy_params.get("p2", 26))
        strategy_params["signal"] = int(strategy_params.get("p3", 9))
        signals = generate_macd_signals(df, strategy_params)
    else:
        signals = generate_breakout_signals(df, strategy_params)

    # 4. Run Simulation
    balance = request.initial_balance
    trades = []
    equity_curve = []
    peak_balance = balance
    max_drawdown = 0.0
    last_exit_time = pd.Timestamp.min.replace(tzinfo=df.index.tz)

    for sig in signals:
        try:
            if sig["time"] < last_exit_time:
                continue  # One trade at a time
            if sig["time"] not in df.index:
                continue

            idx = df.index.get_loc(sig["time"])
            entry_price = sig["price"]

            # Setup Targets
            if sig["type"] == "LONG":
                tp_price = entry_price * (1 + tp_pct)
                sl_price = entry_price * (1 - sl_pct)
            else:  # SHORT
                tp_price = entry_price * (1 - tp_pct)
                sl_price = entry_price * (1 + sl_pct)

            # --- CHECK A: INTRABAR (Same Candle) ---
            current_bar = df.iloc[idx]
            exit_price = entry_price
            status = "OPEN"
            exit_time = current_bar.name
            trade_finished = False

            if sig["type"] == "LONG":
                if current_bar["low"] <= sl_price:
                    exit_price = sl_price
                    status = "LOSS"
                    trade_finished = True
                elif current_bar["high"] >= tp_price:
                    exit_price = tp_price
                    status = "WIN"
                    trade_finished = True
            else:  # SHORT
                if current_bar["high"] >= sl_price:
                    exit_price = sl_price
                    status = "LOSS"
                    trade_finished = True
                elif current_bar["low"] <= tp_price:
                    exit_price = tp_price
                    status = "WIN"
                    trade_finished = True

            # --- CHECK B: FUTURE CANDLES ---
            if not trade_finished:
                # Get exit condition flags (only relevant for MA crossover strategy)
                exit_tp_sl = strategy_params.get("exit_tp_sl", True)
                exit_opposite_cross = strategy_params.get("exit_opposite_cross", False)
                exit_time_limit = strategy_params.get("exit_time_limit", True)
                max_holding_candles = strategy_params.get("max_holding_candles", 200)

                # Determine future_df range based on exit conditions
                if exit_time_limit:
                    future_df = df.iloc[idx + 1 : idx + 1 + max_holding_candles]
                else:
                    # If no time limit, use a very large window (1000 candles) as fallback
                    future_df = df.iloc[idx + 1 : idx + 1001]

                if future_df.empty:
                    continue

                # Default exit (if time limit is enabled, exit at last candle; otherwise at last available)
                exit_time = future_df.index[-1]
                exit_price = future_df.iloc[-1]["close"]

                # Calculate MA values for opposite crossover detection (only if needed)
                fast_ma_values = None
                slow_ma_values = None
                prev_fast_ma = None
                prev_slow_ma = None

                if exit_opposite_cross and strat in ["ma_cross", "ma"]:
                    fast_period = strategy_params.get("fast_period", 20)
                    slow_period = strategy_params.get("slow_period", 50)
                    fast_ma_values = df["close"].rolling(window=fast_period).mean()
                    slow_ma_values = df["close"].rolling(window=slow_period).mean()
                    prev_fast_ma = fast_ma_values.shift(1)
                    prev_slow_ma = slow_ma_values.shift(1)

                # Check each future candle for exit conditions (priority: TP/SL → Opposite Cross → Time Limit)
                for i in range(len(future_df)):
                    row = future_df.iloc[i]
                    row_index = future_df.index[i]
                    row_idx = df.index.get_loc(row_index)

                    # 1. Check TP/SL exit (if enabled) - HIGHEST PRIORITY
                    if exit_tp_sl:
                        if sig["type"] == "LONG":
                            if row["low"] <= sl_price:
                                exit_price = sl_price
                                status = "LOSS"
                                exit_time = row_index
                                break
                            elif row["high"] >= tp_price:
                                exit_price = tp_price
                                status = "WIN"
                                exit_time = row_index
                                break
                        else:  # SHORT
                            if row["high"] >= sl_price:
                                exit_price = sl_price
                                status = "LOSS"
                                exit_time = row_index
                                break
                            elif row["low"] <= tp_price:
                                exit_price = tp_price
                                status = "WIN"
                                exit_time = row_index
                                break

                    # 2. Check opposite crossover exit (if enabled) - SECOND PRIORITY
                    if exit_opposite_cross and fast_ma_values is not None and slow_ma_values is not None:
                        if (
                            pd.notna(fast_ma_values.iloc[row_idx])
                            and pd.notna(slow_ma_values.iloc[row_idx])
                            and pd.notna(prev_fast_ma.iloc[row_idx])
                            and pd.notna(prev_slow_ma.iloc[row_idx])
                        ):
                            current_fast = fast_ma_values.iloc[row_idx]
                            current_slow = slow_ma_values.iloc[row_idx]
                            prev_fast = prev_fast_ma.iloc[row_idx]
                            prev_slow = prev_slow_ma.iloc[row_idx]

                            if sig["type"] == "LONG":
                                # Death cross: fast crosses below slow -> exit LONG
                                if prev_fast >= prev_slow and current_fast < current_slow:
                                    exit_price = row["close"]
                                    exit_time = row_index
                                    status = "SIGNAL_EXIT"
                                    break
                            else:  # SHORT
                                # Golden cross: fast crosses above slow -> exit SHORT
                                if prev_fast <= prev_slow and current_fast > current_slow:
                                    exit_price = row["close"]
                                    exit_time = row_index
                                    status = "SIGNAL_EXIT"
                                    break

                    # 3. Time Limit exit is handled by the loop ending (fallback exit at last candle)

            last_exit_time = exit_time

            # --- STATUS NORMALIZATION ---
            price_diff_raw = (exit_price - entry_price) if sig["type"] == "LONG" else (entry_price - exit_price)
            status = normalize_status(status, price_diff_raw)

            # --- MONEY MANAGEMENT ---
            lot_size, units = calculate_position_size(balance, entry_price, symbol, request.asset_class)

            # Legacy path: re-derive lot_size from floored units for P&L consistency
            if request.asset_class == "forex":
                lot_size = units / 100000.0

            pnl_in_usd = calculate_trade_pnl(
                price_diff_raw,
                symbol,
                request.asset_class,
                entry_price,
                exit_price,
                lot_size=lot_size,
                units=units,
            )

            balance += pnl_in_usd

            peak_balance = max(peak_balance, balance)
            dd = (peak_balance - balance) / peak_balance if peak_balance > 0 else 0
            max_drawdown = max(max_drawdown, dd)

            # Generate unique trade ID
            trade_id = f"trade-{len(trades) + 1}"

            trades.append(
                Trade(
                    id=trade_id,
                    entry_time=int(sig["time"].timestamp()),
                    exit_time=int(exit_time.timestamp()),
                    entry_price=entry_price,
                    exit_price=exit_price,
                    type=sig["type"],
                    size=round(units, 2),
                    pnl=round(pnl_in_usd, 2),
                    pnl_percent=round((pnl_in_usd / (balance - pnl_in_usd)) * 100, 2)
                    if (balance - pnl_in_usd) > 0
                    else 0,
                    status=status,
                )
            )
            equity_curve.append({"time": int(exit_time.timestamp()), "value": balance})

        except Exception:
            continue

    trades.sort(key=lambda x: x.entry_time)

    metrics = calculate_metrics(
        trades,
        equity_curve,
        request.initial_balance,
        balance,
        max_drawdown,
        timeframe=request.timeframe,
        num_bars=len(df),
    )

    return BacktestResult(
        total_trades=len(trades),
        win_rate=metrics["win_rate"],
        total_return=metrics["total_return"],
        max_drawdown=metrics["max_drawdown"],
        sharpe_ratio=metrics["sharpe_ratio"],
        profit_factor=metrics["profit_factor"],
        trades=trades,
        equity_curve=downsample_equity_curve(equity_curve),
    )


_OPPOSITE_CONDITION = {
    "ma_cross_up": "ma_cross_down",
    "ma_cross_down": "ma_cross_up",
    "ma_fast_above_slow": "ma_fast_below_slow",
    "ma_fast_below_slow": "ma_fast_above_slow",
    "ema_cross_up": "ema_cross_down",
    "ema_cross_down": "ema_cross_up",
    "ema_fast_above_slow": "ema_fast_below_slow",
    "ema_fast_below_slow": "ema_fast_above_slow",
    "atr_rising": "atr_falling",
    "atr_falling": "atr_rising",
    "rsi_oversold": "rsi_overbought",
    "rsi_overbought": "rsi_oversold",
    "macd_cross_up": "macd_cross_down",
    "macd_cross_down": "macd_cross_up",
    "macd_above_signal": "macd_below_signal",
    "macd_below_signal": "macd_above_signal",
    "boll_touch_lower": "boll_touch_upper",
    "boll_touch_upper": "boll_touch_lower",
    "donchian_breakout_up": "donchian_breakout_down",
    "donchian_breakout_down": "donchian_breakout_up",
    "donchian_touch_upper": "donchian_touch_lower",
    "donchian_touch_lower": "donchian_touch_upper",
    "williams_oversold": "williams_overbought",
    "williams_overbought": "williams_oversold",
    "obv_rising": "obv_falling",
    "obv_falling": "obv_rising",
}


def _flip_rule_conditions(rule: dict[str, Any] | None) -> dict[str, Any] | None:
    """Flip each condition in a trade rule to its opposite (e.g. macd_cross_up -> macd_cross_down)."""
    if not rule or not rule.get("conditions"):
        return None
    flipped = []
    for cond in rule["conditions"]:
        opp = _OPPOSITE_CONDITION.get(cond.get("condition", ""))
        if opp:
            flipped.append({**cond, "condition": opp})
    if not flipped:
        return None
    return {"conditions": flipped, "logic": rule.get("logic", "OR")}


def _rule_has_conditions(rule: dict[str, Any] | None) -> bool:
    """True if rule is a non-empty TradeRule dict (at least one condition)."""
    return bool(rule and rule.get("conditions"))


def run_multi_indicator_backtest(req_data: dict[str, Any]) -> BacktestResult:
    """
    Handle new multi-indicator backtest format.

    This function runs backtests using multiple indicators with custom entry/exit rules.
    Supports optional lookback_bars parameter to limit backtesting to a specific number
    of recent bars (e.g., last 1000 bars) instead of using all available data.

    Args:
        req_data: Dictionary containing backtest parameters including:
            - symbol: Trading symbol
            - timeframe: Timeframe string
            - asset_class: 'forex', 'stock', or 'crypto'
            - initial_capital: Starting capital
            - indicators: List of indicator configurations
            - entry_rules: Long and short entry rules
            - exit_rules: Exit rules (TP/SL/signal exits)
            - lookback_bars (optional): Limit backtest to last N bars (100-50000)

    Returns:
        BacktestResult with trade statistics and equity curve

    Note:
        - If lookback_bars is provided, only the last N bars are used for backtesting
        - If lookback_bars is None, all available data is used
        - Validates lookback_bars range (100-50000) with auto-clamping
    """
    # 1. Parse request
    symbol = req_data["symbol"]
    timeframe = req_data["timeframe"]
    asset_class = req_data["asset_class"]
    initial_capital = float(req_data["initial_capital"])
    if initial_capital < 0:
        raise HTTPException(status_code=400, detail="initial_capital cannot be negative")
    indicators = req_data["indicators"]
    entry_rules = req_data["entry_rules"]
    exit_rules = req_data["exit_rules"]

    # Extract lookback_bars (user-defined backtest period; default 100 bars)
    lookback_bars = req_data.get("lookback_bars", 100)
    # Treat explicit null from older clients as "use default"
    if lookback_bars is None:
        lookback_bars = 100
    lookback_bars = int(lookback_bars)
    if lookback_bars < 0:
        raise HTTPException(status_code=400, detail="lookback_bars cannot be negative")
    # Validate lookback_bars range (100-50000)
    if lookback_bars < 100:
        logger.warning(f"lookback_bars {lookback_bars} is too small, using minimum 100")
        lookback_bars = 100
    elif lookback_bars > 50000:
        logger.warning(f"lookback_bars {lookback_bars} exceeds max 50000, clamping to 50000")
        lookback_bars = 50000

    # Extract exit rule parameters:
    # - If tp/sl/max_holding_candles are null/missing => DISABLED (no hidden defaults)
    # - opposite_signal: when True, indicator exits come only from signal_exit / signal_exit_long / signal_exit_short
    tp_value = exit_rules.get("tp", None)
    tp_pct = (float(tp_value) / 100.0) if tp_value is not None else None

    sl_value = exit_rules.get("sl", None)
    sl_pct = (float(sl_value) / 100.0) if sl_value is not None else None

    signal_exit_rule = exit_rules.get("signal_exit", None)
    signal_exit_long = exit_rules.get("signal_exit_long", None)
    signal_exit_short = exit_rules.get("signal_exit_short", None)

    if exit_rules.get("opposite_signal", False) and not (
        _rule_has_conditions(signal_exit_rule)
        or _rule_has_conditions(signal_exit_long)
        or _rule_has_conditions(signal_exit_short)
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "opposite_signal requires at least one of signal_exit, signal_exit_long, or "
                "signal_exit_short with at least one condition"
            ),
        )

    max_holding_candles_value = exit_rules.get("max_holding_candles", None)
    max_holding_candles = int(max_holding_candles_value) if max_holding_candles_value is not None else None

    # 2. Fetch Data
    if len(symbol) == 6 and symbol.isalpha() and symbol.isupper():
        symbol = f"C:{symbol}"

    df = shared_data_provider.fetch_data(symbol, timeframe)
    if df is None or df.empty:
        raise HTTPException(404, "No data found")

    # If user wants more bars than currently available (default cache is ~60 days),
    # fetch additional historical chunks in parallel waves until we have enough (or we run out).
    if len(df) < lookback_bars:
        chunks = [df]
        current_oldest_ts = int(df.index[0].timestamp())
        max_chunks = 50  # Safety cap: 50 * 1000 bars = 50k bars
        chunk_limit = 1000
        max_concurrent = 5  # Parallel fetches per wave
        seconds_per_bar = timeframe_seconds(timeframe)

        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            while True:
                combined_len_est = sum(len(c) for c in chunks)
                if combined_len_est >= lookback_bars:
                    break
                if len(chunks) >= max_chunks:
                    logger.warning(f"Reached max_chunks={max_chunks} while fetching historical data for backtest")
                    break

                remaining = lookback_bars - combined_len_est
                n_this_wave = min(max_concurrent, max(1, (remaining + chunk_limit - 1) // chunk_limit))
                # Submit a wave of parallel fetches: to_ts = current_oldest - 1 - k * chunk_limit * seconds_per_bar
                futures = []
                for k in range(n_this_wave):
                    to_ts = max(0, current_oldest_ts - 1 - k * chunk_limit * seconds_per_bar)
                    limit = min(chunk_limit, remaining)
                    fut = executor.submit(
                        shared_data_provider.fetch_historical_data, symbol, timeframe, to_timestamp=to_ts, limit=limit
                    )
                    futures.append((k, to_ts, fut))
                    remaining -= chunk_limit
                    if remaining <= 0:
                        break

                wave_chunks = []
                for _k, _to_ts, fut in futures:
                    try:
                        chunk = fut.result()
                        if chunk is not None and not chunk.empty:
                            wave_chunks.append(chunk)
                    except Exception as e:
                        logger.warning(f"Historical chunk fetch failed (to_ts={_to_ts}): {e}")

                if not wave_chunks:
                    logger.info("No more historical data available while extending backtest range")
                    break

                # Sort by oldest first and prepend to chunks (oldest chunk first)
                wave_chunks.sort(key=lambda c: c.index[0].timestamp())
                for c in wave_chunks:
                    chunks.insert(0, c)
                current_oldest_ts = int(chunks[0].index[0].timestamp())

        # Merge all chunks chronologically and dedupe
        df = pd.concat(chunks).sort_index()
        df = df[~df.index.duplicated(keep="last")]

        if len(df) < lookback_bars:
            logger.info(
                f"Backtest requested {lookback_bars} bars but only {len(df)} bars were available after historical fetch"
            )

    # Apply lookback_bars filter (use last N bars)
    if len(df) > lookback_bars:
        df = df.tail(lookback_bars).copy()
    logger.info(f"Using {len(df)} bars for backtest (lookback_bars={lookback_bars})")

    # Single engine: used for entry signal generation, S/R level lookups, and signal-exit evaluation
    engine = MultiIndicatorEngine(df, indicators)

    has_any_signal_exit = any([signal_exit_rule, signal_exit_long, signal_exit_short])

    # 3. Generate Entry Signals using multi-indicator engine
    signals = generate_multi_indicator_signals(df, indicators, entry_rules, engine=engine)

    # 4. Run Simulation
    balance = initial_capital
    trades = []
    equity_curve = []
    peak_balance = balance
    max_drawdown = 0.0
    last_exit_time = pd.Timestamp.min.replace(tzinfo=df.index.tz)

    for sig in signals:
        try:
            if sig["time"] < last_exit_time:
                continue  # One trade at a time
            if sig["time"] not in df.index:
                continue

            idx = df.index.get_loc(sig["time"])
            entry_price = sig["price"]

            # Setup TP/SL from fixed percentages
            tp_price = (
                entry_price * (1 + tp_pct)
                if tp_pct is not None and sig["type"] == "LONG"
                else entry_price * (1 - tp_pct)
                if tp_pct is not None
                else None
            )
            sl_price = (
                entry_price * (1 - sl_pct)
                if sl_pct is not None and sig["type"] == "LONG"
                else entry_price * (1 + sl_pct)
                if sl_pct is not None
                else None
            )

            # --- CHECK A: INTRABAR (Same Candle) ---
            current_bar = df.iloc[idx]
            exit_price = entry_price
            status = "OPEN"
            exit_time = current_bar.name
            trade_finished = False

            # TP/SL (only if enabled)
            if sig["type"] == "LONG":
                if sl_price is not None and current_bar["low"] <= sl_price:
                    exit_price = sl_price
                    status = "LOSS"
                    trade_finished = True
                elif tp_price is not None and current_bar["high"] >= tp_price:
                    exit_price = tp_price
                    status = "WIN"
                    trade_finished = True
            else:  # SHORT
                if sl_price is not None and current_bar["high"] >= sl_price:
                    exit_price = sl_price
                    status = "LOSS"
                    trade_finished = True
                elif tp_price is not None and current_bar["low"] <= tp_price:
                    exit_price = tp_price
                    status = "WIN"
                    trade_finished = True

            # --- CHECK B: FUTURE CANDLES (vectorized TP/SL, then signal-exit loop) ---
            if not trade_finished:
                if max_holding_candles is not None:
                    future_df = df.iloc[idx + 1 : idx + 1 + max_holding_candles]
                else:
                    future_df = df.iloc[idx + 1 :]
                if future_df.empty:
                    continue

                exit_time = future_df.index[-1]
                exit_price = float(future_df.iloc[-1]["close"])
                first_exit_pos = len(future_df)

                # Vectorized: first bar where TP or SL is hit
                if tp_price is not None or sl_price is not None:
                    if sig["type"] == "LONG":
                        hit_sl = (
                            (future_df["low"] <= sl_price)
                            if sl_price is not None
                            else pd.Series(False, index=future_df.index)
                        )
                        hit_tp = (
                            (future_df["high"] >= tp_price)
                            if tp_price is not None
                            else pd.Series(False, index=future_df.index)
                        )
                    else:
                        hit_sl = (
                            (future_df["high"] >= sl_price)
                            if sl_price is not None
                            else pd.Series(False, index=future_df.index)
                        )
                        hit_tp = (
                            (future_df["low"] <= tp_price)
                            if tp_price is not None
                            else pd.Series(False, index=future_df.index)
                        )
                    pos_sl = future_df.index.get_loc(hit_sl.idxmax()) if hit_sl.any() else len(future_df)
                    pos_tp = future_df.index.get_loc(hit_tp.idxmax()) if hit_tp.any() else len(future_df)
                    first_exit_pos = min(pos_sl, pos_tp)
                    if first_exit_pos < len(future_df):
                        row = future_df.iloc[first_exit_pos]
                        exit_time = row.name
                        if sig["type"] == "LONG":
                            if sl_price is not None and row["low"] <= sl_price:
                                exit_price = sl_price
                                status = "LOSS"
                            else:
                                exit_price = tp_price
                                status = "WIN"
                        else:
                            if sl_price is not None and row["high"] >= sl_price:
                                exit_price = sl_price
                                status = "LOSS"
                            else:
                                exit_price = tp_price
                                status = "WIN"

                # Signal exit: bar-by-bar only up to first_exit_pos
                if has_any_signal_exit:
                    effective_exit_rule = (
                        signal_exit_long
                        if sig["type"] == "LONG" and signal_exit_long
                        else signal_exit_short
                        if sig["type"] == "SHORT" and signal_exit_short
                        else signal_exit_rule
                    )
                    if effective_exit_rule:
                        for i in range(0, min(first_exit_pos, len(future_df))):
                            row = future_df.iloc[i]
                            row_idx = df.index.get_loc(row.name)
                            if engine.evaluate_rule(effective_exit_rule, row_idx):
                                exit_price = float(row["close"])
                                exit_time = row.name
                                status = "SIGNAL_EXIT"
                                break

            last_exit_time = exit_time

            # --- STATUS NORMALIZATION ---
            price_diff_raw = (exit_price - entry_price) if sig["type"] == "LONG" else (entry_price - exit_price)
            status = normalize_status(status, price_diff_raw)

            # --- MONEY MANAGEMENT ---
            lot_size, units = calculate_position_size(balance, entry_price, symbol, asset_class)

            pnl_in_usd = calculate_trade_pnl(
                price_diff_raw,
                symbol,
                asset_class,
                entry_price,
                exit_price,
                lot_size=lot_size,
                units=units,
            )

            balance += pnl_in_usd

            peak_balance = max(peak_balance, balance)
            dd = (peak_balance - balance) / peak_balance if peak_balance > 0 else 0
            max_drawdown = max(max_drawdown, dd)

            # Generate unique trade ID
            trade_id = f"trade-{len(trades) + 1}"

            trades.append(
                Trade(
                    id=trade_id,
                    entry_time=int(sig["time"].timestamp()),
                    exit_time=int(exit_time.timestamp()),
                    entry_price=entry_price,
                    exit_price=exit_price,
                    type=sig["type"],
                    size=round(units, 2),
                    pnl=round(pnl_in_usd, 2),
                    pnl_percent=round((pnl_in_usd / (balance - pnl_in_usd)) * 100, 2)
                    if (balance - pnl_in_usd) > 0
                    else 0,
                    status=status,
                )
            )
            equity_curve.append({"time": int(exit_time.timestamp()), "value": balance})

        except Exception as e:
            logger.error(f"Error processing signal: {e}")
            continue

    # Calculate metrics (same as legacy)
    trades.sort(key=lambda x: x.entry_time)

    metrics = calculate_metrics(
        trades,
        equity_curve,
        initial_capital,
        balance,
        max_drawdown,
        timeframe=timeframe,
        num_bars=len(df),
    )

    return BacktestResult(
        total_trades=len(trades),
        win_rate=metrics["win_rate"],
        total_return=metrics["total_return"],
        max_drawdown=metrics["max_drawdown"],
        sharpe_ratio=metrics["sharpe_ratio"],
        profit_factor=metrics["profit_factor"],
        trades=trades,
        equity_curve=downsample_equity_curve(equity_curve),
    )
