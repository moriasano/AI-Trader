"""
Feature engineering for the prediction model.
Builds a small set of price/volume features from OHLCV history.
"""

from typing import Optional, Union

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


def _high_series(df: pd.DataFrame) -> pd.Series:
    """Return high price series (handles both 'high' and 'High')."""
    if "high" in df.columns:
        return df["high"]
    if "High" in df.columns:
        return df["High"]
    return _close_series(df)  # fallback


def _low_series(df: pd.DataFrame) -> pd.Series:
    """Return low price series (handles both 'low' and 'Low')."""
    if "low" in df.columns:
        return df["low"]
    if "Low" in df.columns:
        return df["Low"]
    return _close_series(df)  # fallback


# Canonical list of feature column names (order must match build_features output).
# Used to invalidate cached models when the feature set changes.
# Phase D: accuracy_* are from resolved predictions (point-in-time when as_of_date set). See HANDOFF-SELF-IMPROVING.
FEATURE_NAMES = [
    "return_5d", "return_10d", "return_20d", "volatility_20d",
    "volume_ratio", "volume_trend", "ma_crossover", "dist_ma20",
    "rsi_14d", "hl_range_20d",
    "spy_return_20d", "vix_level", "relative_strength_20d",
    "accuracy_global", "accuracy_best_trade", "accuracy_symbol", "accuracy_symbol_horizon",
]

# Bump when the feature set or semantics change; stored with each prediction for backtest/compare.
FEATURE_SET_VERSION = "2"


def _series_from_df_or_series(
    x: Union[pd.DataFrame, pd.Series], index: pd.Index
) -> pd.Series:
    """Extract close-like series and align to index (ffill/bfill). Returns zeros if x is None/empty."""
    if x is None:
        return pd.Series(0.0, index=index)
    if isinstance(x, pd.Series):
        s = x.reindex(index).ffill().bfill().fillna(0.0)
        return s
    if x.empty:
        return pd.Series(0.0, index=index)
    close = x["close"] if "close" in x.columns else x["Close"]
    return close.reindex(index).ffill().bfill().fillna(0.0)


def build_features(
    df: pd.DataFrame,
    lookback_days: int = 20,
    market_close: Optional[Union[pd.DataFrame, pd.Series]] = None,
    vix_close: Optional[Union[pd.DataFrame, pd.Series]] = None,
    accuracy_global: float = 0.5,
    accuracy_best_trade: float = 0.5,
    accuracy_symbol: float = 0.5,
    accuracy_symbol_horizon: float = 0.5,
) -> Optional[pd.DataFrame]:
    """
    Build a feature matrix from OHLCV history, optional market/VIX data, and accuracy features.

    OHLCV features (all over lookback_days where applicable):
    - return_5d, return_10d, return_20d: past returns
    - volatility_20d: std of daily returns over lookback
    - volume_ratio, volume_trend: volume ratios
    - ma_crossover, dist_ma20: MA-based
    - rsi_14d, hl_range_20d: RSI and high-low range
    - spy_return_20d: SPY 20d return (market); 0 if market_close not provided
    - vix_level: VIX level; 0 if vix_close not provided
    - relative_strength_20d: stock 20d return minus SPY 20d return
    Phase D: accuracy_global, accuracy_best_trade, accuracy_symbol, accuracy_symbol_horizon
    (broadcast to every row; caller passes point-in-time values from db).

    Args:
        df: DataFrame with DatetimeIndex and OHLCV columns (close, volume).
        lookback_days: Number of trading days used for rolling features.
        market_close: Optional SPY (or market) close prices (DataFrame or Series) for spy_return_20d.
        vix_close: Optional VIX close (DataFrame or Series) for vix_level.
        accuracy_global: Global accuracy [0,1] (default 0.5 when no history).
        accuracy_best_trade: Best Trade–only accuracy [0,1].
        accuracy_symbol: Per-symbol accuracy [0,1].
        accuracy_symbol_horizon: Per-symbol, per-horizon accuracy [0,1].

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

    # Past returns (5d, 10d, 20d)
    return_5d = close.pct_change(5)
    return_10d = close.pct_change(10)
    return_20d = close.pct_change(lookback_days)

    # Volatility: rolling std of daily returns
    volatility_20d = returns.rolling(lookback_days, min_periods=min(10, lookback_days)).std()

    # Volume ratio and volume trend
    vol_mean = volume.rolling(lookback_days, min_periods=1).mean()
    volume_ratio = volume / vol_mean.replace(0, np.nan)
    volume_ratio = volume_ratio.fillna(1.0)
    vol_ma5 = volume.rolling(5, min_periods=1).mean()
    volume_trend = vol_ma5 / vol_mean.replace(0, np.nan)
    volume_trend = volume_trend.fillna(1.0)

    # MA crossover and distance from 20d MA
    ma5 = close.rolling(5, min_periods=1).mean()
    ma20 = close.rolling(lookback_days, min_periods=1).mean()
    ma_crossover = (ma5 - ma20) / ma20.replace(0, np.nan)
    ma_crossover = ma_crossover.fillna(0.0)
    dist_ma20 = (close - ma20) / ma20.replace(0, np.nan)
    dist_ma20 = dist_ma20.fillna(0.0)

    # RSI (14-day): 100 - 100/(1 + avg_gain/avg_loss)
    delta = close.pct_change()
    gain = delta.where(delta > 0, 0.0)
    loss = (-delta).where(delta < 0, 0.0)
    rsi_period = 14
    avg_gain = gain.rolling(rsi_period, min_periods=1).mean()
    avg_loss = loss.rolling(rsi_period, min_periods=1).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi_14d = 100.0 - (100.0 / (1.0 + rs))
    rsi_14d = rsi_14d.fillna(50.0)

    # High-low range: rolling mean of (high - low) / close
    high = _high_series(df)
    low = _low_series(df)
    daily_range_pct = (high - low) / close.replace(0, np.nan)
    hl_range_20d = daily_range_pct.rolling(lookback_days, min_periods=1).mean()
    hl_range_20d = hl_range_20d.fillna(0.0)

    # External: market (SPY) return and VIX level; relative strength vs market
    market_s = _series_from_df_or_series(market_close, df.index)
    vix_s = _series_from_df_or_series(vix_close, df.index)
    spy_return_20d = market_s.pct_change(lookback_days)
    spy_return_20d = spy_return_20d.fillna(0.0)
    vix_level = vix_s  # already aligned and filled
    relative_strength_20d = return_20d - spy_return_20d
    relative_strength_20d = relative_strength_20d.fillna(0.0)

    out = pd.DataFrame(
        {
            "return_5d": return_5d,
            "return_10d": return_10d,
            "return_20d": return_20d,
            "volatility_20d": volatility_20d,
            "volume_ratio": volume_ratio,
            "volume_trend": volume_trend,
            "ma_crossover": ma_crossover,
            "dist_ma20": dist_ma20,
            "rsi_14d": rsi_14d,
            "hl_range_20d": hl_range_20d,
            "spy_return_20d": spy_return_20d,
            "vix_level": vix_level,
            "relative_strength_20d": relative_strength_20d,
            "accuracy_global": accuracy_global,
            "accuracy_best_trade": accuracy_best_trade,
            "accuracy_symbol": accuracy_symbol,
            "accuracy_symbol_horizon": accuracy_symbol_horizon,
        },
        index=df.index,
    )

    # Drop rows with any NaN (first lookback_days rows)
    out = out.dropna(how="any")
    if out.empty:
        return None
    return out
