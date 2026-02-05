"""
Label construction for the prediction model.
Forward 1-month return with 1% threshold: up (call) vs down (put).
"""

from typing import Optional

import pandas as pd
import numpy as np

# Approximate 1 month in trading days
TRADING_DAYS_1MO = 21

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
