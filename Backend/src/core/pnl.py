"""
src/core/pnl.py
Position sizing and P&L calculation logic extracted from api.py.
Supports forex (USD-quote, USD-base, cross pairs) and stocks/crypto.
"""

import math


def calculate_position_size(
    balance: float,
    entry_price: float,
    symbol: str,
    asset_class: str,
) -> tuple:
    """
    Calculate position size (lot_size and units) based on asset class.

    Args:
        balance: Current account balance in USD.
        entry_price: Entry price for the trade.
        symbol: Clean symbol (e.g. "EURUSD", "USDJPY", "AAPL") -- no "C:" prefix.
        asset_class: One of 'forex', 'stock', 'crypto'.

    Returns:
        (lot_size, units) where lot_size is forex lot size (or None for non-forex)
        and units is the integer number of units to trade.
    """
    clean_symbol = symbol.replace("C:", "").upper()

    if asset_class == "forex":
        capital_per_trade = balance

        if clean_symbol.startswith("USD"):
            lot_size = capital_per_trade / 100_000.0
        else:
            capital_in_base = capital_per_trade / entry_price
            lot_size = capital_in_base / 100_000.0

        lot_size = max(lot_size, 0.01)
        units = math.floor(lot_size * 100_000)
        return lot_size, units

    # Stocks / crypto
    units = math.floor(balance / entry_price)
    return None, units


def calculate_trade_pnl(
    price_diff: float,
    symbol: str,
    asset_class: str,
    entry_price: float,
    exit_price: float,
    lot_size: float | None = None,
    units: int = 0,
) -> float:
    """
    Calculate the P&L in USD for a single trade.

    For forex the calculation depends on the pair type:
      - USD-quote (e.g. EURUSD): pnl = price_diff * lot_size * 100,000
      - USD-base  (e.g. USDJPY): pnl = (price_diff * lot_size * 100,000) / entry_price
      - Cross-JPY (e.g. EURJPY): pnl = (price_diff / exit_price) * lot_size * 100,000
      - Other cross (e.g. EURGBP): pnl = price_diff * units

    For stocks/crypto:
      pnl = price_diff * units

    Args:
        price_diff: Signed price difference (positive = favourable).
        symbol: Clean symbol (no "C:" prefix).
        asset_class: One of 'forex', 'stock', 'crypto'.
        entry_price: Entry price of the trade.
        exit_price: Exit price of the trade.
        lot_size: Forex lot size (returned by calculate_position_size).
        units: Number of units (returned by calculate_position_size).

    Returns:
        P&L in USD.
    """
    clean_symbol = symbol.replace("C:", "").upper()

    if asset_class == "forex":
        if lot_size is None:
            lot_size = units / 100_000.0

        if clean_symbol.endswith("USD"):
            return price_diff * lot_size * 100_000
        elif clean_symbol.startswith("USD"):
            return (price_diff * lot_size * 100_000) / entry_price
        else:
            if "JPY" in clean_symbol:
                return (price_diff / exit_price) * lot_size * 100_000
            else:
                return price_diff * units

    # Stocks / crypto
    return price_diff * units
