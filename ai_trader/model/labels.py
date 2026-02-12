"""
Label construction for the prediction model.
Forward return with 1% threshold: up (call) vs down (put).
Supports multiple horizons (1d, 1w, 2w, 1mo, 2mo, 3mo).
"""

from typing import Optional

import pandas as pd
import numpy as np

# Trading days per horizon (for forward return / labels)
TRADING_DAYS_1D = 1
TRADING_DAYS_1W = 5
TRADING_DAYS_2W = 10
TRADING_DAYS_1MO = 21
TRADING_DAYS_2MO = 42
TRADING_DAYS_3MO = 63

# Horizon string -> forward_days (used by train/predict)
HORIZON_TO_FORWARD_DAYS = {
    "1d": TRADING_DAYS_1D,
    "1w": TRADING_DAYS_1W,
    "2w": TRADING_DAYS_2W,
    "1mo": TRADING_DAYS_1MO,
    "2mo": TRADING_DAYS_2MO,
    "3mo": TRADING_DAYS_3MO,
}

# Supported model horizons (trading days). Used to map "remaining trading days" to a cached model.
# See HANDOFF-STRIKE.md: Today's Update uses nearest supported horizon (Option B); TODO improve.
SUPPORTED_FORWARD_DAYS = sorted(HORIZON_TO_FORWARD_DAYS.values())


def remaining_trading_days_to_horizon(remaining_days: int) -> str:
    """
    Map remaining trading days to the nearest supported model horizon key.
    Tie-break: prefer the longer horizon (e.g. 3 days -> 1w not 1d).
    Used for Today's Update so we don't train/cache a model per integer day.
    """
    if remaining_days <= 0:
        return "1d"
    best = min(
        SUPPORTED_FORWARD_DAYS,
        key=lambda h: (abs(h - remaining_days), -h),
    )
    return next(k for k, v in HORIZON_TO_FORWARD_DAYS.items() if v == best)

# Threshold: ignore tiny moves; "up" only if forward return > this
UP_THRESHOLD = 0.01  # 1%


def build_labels(
    df: pd.DataFrame,
    forward_days: int = TRADING_DAYS_1MO,
    up_threshold: float = UP_THRESHOLD,
) -> Optional[pd.Series]:
    """
    Build binary labels from forward return.

    For each date t, label = 1 (up / call) if forward return from t to t+forward_days > up_threshold,
    else 0 (down / put). Rows that don't have enough future data are dropped.

    Args:
        df: DataFrame with DatetimeIndex; must have 'close' or 'Close'.
        forward_days: Number of trading days ahead for forward return.
        up_threshold: Minimum return to count as "up" (e.g. 0.01 = 1%).

    Returns:
        Series with same index as df where computable, values 0 (put) or 1 (call).
        None if insufficient data.
    """
    if df is None or df.empty or len(df) < forward_days + 1:
        return None

    close = df["close"] if "close" in df.columns else df["Close"]
    forward_return = close.shift(-forward_days) / close - 1.0
    labels = (forward_return > up_threshold).astype(np.int64)
    # Drop last forward_days rows (no future data)
    labels = labels.iloc[:-forward_days]
    return labels


def build_labels_hit_strike(
    df: pd.DataFrame,
    forward_days: int = TRADING_DAYS_1MO,
    up_threshold: float = UP_THRESHOLD,
) -> Optional[pd.Series]:
    """
    Build binary "hit strike" labels for future P(hit strike) training.
    For each date t: strike = close at t; end_close = close at t+forward_days.
    Call (forward return > threshold): hit = 1 if end_close >= strike else 0.
    Put (forward return <= threshold): hit = 1 if end_close <= strike else 0.
    See HANDOFF-STRIKE.md and HANDOFF-ML.md. End price only (no peak).

    Returns:
        Series with same index as df where computable, values 0 or 1. None if insufficient data.
    """
    if df is None or df.empty or len(df) < forward_days + 1:
        return None

    close = df["close"] if "close" in df.columns else df["Close"]
    strike = close
    forward_close = close.shift(-forward_days)
    forward_return = forward_close / close - 1.0
    direction = (forward_return > up_threshold).astype(np.int64)  # 1=call, 0=put

    hit = ((direction == 1) & (forward_close >= strike)) | ((direction == 0) & (forward_close <= strike))
    hit = hit.astype(np.int64).iloc[:-forward_days]
    return hit
