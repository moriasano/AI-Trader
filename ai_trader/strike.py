"""
Strike price helpers: rounding and predicted strike from entry + direction.
Shared by app_logic and ui/table so Updated prediction strike is consistent with direction.
"""

from typing import Optional

import pandas as pd

from ai_trader.data import get_cached_prices
from ai_trader.model.labels import HORIZON_TO_FORWARD_DAYS


def round_strike_to_increment(price: float) -> float:
    """
    Round to standard strike increment (v1 rule-based). Under $200 use $0.50; $200+ use $1.
    See HANDOFF-STRIKE.md (standard increments by symbol/price tier).
    """
    if price <= 0:
        return price
    if price < 200:
        return round(price * 2) / 2.0
    return round(price)


def compute_predicted_strike(
    entry_price: float,
    direction: str,
    horizon: str,
    symbol: str,
    prices_df: Optional[pd.DataFrame] = None,
    forward_days: Optional[int] = None,
) -> Optional[float]:
    """
    Predicted price at expiry (strike): entry + expected move in direction of the bet.
    Uses historical volatility scaled to horizon; fallback 2% move if vol unavailable.
    direction: "call" | "put". Returns value rounded to strike increments, or None.
    CALL -> strike above entry; PUT -> strike below entry (always consistent for display).

    When forward_days is provided (e.g. remaining trading days for Today's Update),
    it overrides horizon for vol scaling so any integer number of days is supported.
    """
    if entry_price <= 0:
        return None
    if forward_days is not None and forward_days > 0:
        days_for_vol = forward_days
    else:
        days_for_vol = HORIZON_TO_FORWARD_DAYS.get(horizon, 21)
    df = prices_df if prices_df is not None else get_cached_prices((symbol or "").strip().upper())
    move = 0.02  # fallback 2% so strike differs from entry
    if df is not None and not df.empty and len(df) >= 22:
        close_col = "close" if "close" in df.columns else "Close"
        if close_col in df.columns:
            close = df[close_col].astype(float)
            returns = close.pct_change().dropna()
            if len(returns) >= 20:
                vol_annual = returns.tail(252).std() * (252 ** 0.5)
                if pd.notna(vol_annual) and vol_annual > 0:
                    vol_period = vol_annual * ((days_for_vol / 252) ** 0.5)
                    move = min(float(vol_period), 0.25)
    if (direction or "").lower() == "put":
        predicted_end = entry_price * (1.0 - move)
        predicted_end = max(predicted_end, 0.01)
    else:
        predicted_end = entry_price * (1.0 + move)
    return round_strike_to_increment(predicted_end)
