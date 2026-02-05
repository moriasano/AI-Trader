"""
Feature engineering for the prediction model.
Builds a small set of price/volume features from OHLCV history.
"""

from typing import Optional

import pandas as pd
import numpy as np


def _close_series(df: pd.DataFrame) -> pd.Series:
    """Return close price series (handles both 'close' and 'Close')."""
    if "close" in df.columns:
        return df["close"]
    if "Close" in df.columns:
        return df["Close"]
    raise ValueError("DataFrame must have 'close' or 'Close' column")


def _volume_series(df: pd.DataFrame) -> pd.Series:
    """Return volume series (handles both 'volume' and 'Volume')."""
    if "volume" in df.columns:
        return df["volume"]
    if "Volume" in df.columns:
        return df["Volume"]
    return pd.Series(index=df.index, dtype=float)  # no volume


def build_features(df: pd.DataFrame, lookback_days: int = 20) -> Optional[pd.DataFrame]:
    """
    Build a feature matrix from OHLCV history.

    Features (all over lookback_days where applicable):
    - return_5d: 5-day past return
    - return_20d: 20-day past return (or full lookback)
    - volatility_20d: std of daily returns over lookback
    - volume_ratio: current volume / mean(volume over lookback)
    - ma_crossover: (5d MA - 20d MA) / 20d MA

    Args:
        df: DataFrame with DatetimeIndex and OHLCV columns (close, volume).
        lookback_days: Number of trading days used for rolling features.

    Returns:
        DataFrame with same index (where computable) and feature columns,
        or None if insufficient data (need at least lookback_days + 1 rows).
    """
    if df is None or df.empty or len(df) < lookback_days + 1:
        return None

    close = _close_series(df)
    volume = _volume_series(df)

    # Daily returns
    returns = close.pct_change().dropna()

    # Past returns (5d and 20d)
    return_5d = close.pct_change(5)
    return_20d = close.pct_change(lookback_days)

    # Volatility: rolling std of daily returns
    volatility_20d = returns.rolling(lookback_days, min_periods=min(10, lookback_days)).std()

    # Volume ratio: today's volume / mean(volume over lookback)
    vol_mean = volume.rolling(lookback_days, min_periods=1).mean()
    volume_ratio = volume / vol_mean.replace(0, np.nan)
    volume_ratio = volume_ratio.fillna(1.0)

    # MA crossover: (5d MA - 20d MA) / 20d MA
    ma5 = close.rolling(5, min_periods=1).mean()
    ma20 = close.rolling(lookback_days, min_periods=1).mean()
    ma_crossover = (ma5 - ma20) / ma20.replace(0, np.nan)
    ma_crossover = ma_crossover.fillna(0.0)

    out = pd.DataFrame(
        {
            "return_5d": return_5d,
            "return_20d": return_20d,
            "volatility_20d": volatility_20d,
            "volume_ratio": volume_ratio,
            "ma_crossover": ma_crossover,
        },
        index=df.index,
    )

    # Drop rows with any NaN (first lookback_days rows)
    out = out.dropna(how="any")
    if out.empty:
        return None
    return out
