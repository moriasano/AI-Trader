"""
Per-symbol model training and cache.
Retrain when there is new price data; otherwise reuse cached model.
"""

import os
from pathlib import Path
from typing import Callable, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ai_trader.model.features import build_features
from ai_trader.model.labels import build_labels, TRADING_DAYS_1MO

# Minimum trading days of history (1 year ~= 252)
MIN_TRAINING_DAYS = 252
# Maximum trading days to use when available (2 years ~= 504). Use min(available, MAX_TRAINING_DAYS).
MAX_TRAINING_DAYS = 504

# Lookback for features (must be <= MIN_TRAINING_DAYS - forward_days for enough rows)
LOOKBACK_DAYS = 20


def _model_cache_dir() -> Path:
    """Directory for cached per-symbol models (project root / .model_cache)."""
    # ai_trader/model/train.py -> project root = parent of ai_trader
    pkg_root = Path(__file__).resolve().parent.parent.parent
    d = pkg_root / ".model_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cache_path(symbol: str, horizon: str) -> Path:
    """Path for cached model file for this symbol and horizon."""
    safe = (symbol or "").strip().upper().replace("/", "_")
    return _model_cache_dir() / f"model_{safe}_{horizon}.joblib"


def _last_data_date_from_df(df: pd.DataFrame) -> str:
    """Last date in the DataFrame as YYYY-MM-DD."""
    if df is None or df.empty:
        return ""
    idx = df.index[-1]
    return pd.Timestamp(idx).strftime("%Y-%m-%d")


def train_model(
    df: pd.DataFrame,
    symbol: str,
    horizon: str = "1mo",
    forward_days: int = TRADING_DAYS_1MO,
    status_callback: Optional[Callable[[str], None]] = None,
    market_close=None,
    vix_close=None,
    save_to_cache: bool = True,
) -> Optional[RandomForestClassifier]:
    """
    Train a per-symbol classifier for up/down (call/put).

    Requires at least MIN_TRAINING_DAYS of history. Uses up to MAX_TRAINING_DAYS
    (2 years) when more data is available. Builds features and labels, then fits
    a small RandomForest. Saves to .model_cache for reuse.

    Args:
        df: OHLCV DataFrame with DatetimeIndex (close, volume).
        symbol: Ticker symbol (for cache path).
        horizon: Label horizon (e.g. "1mo"); used for cache key.
        forward_days: Trading days for forward return (default 21).
        status_callback: Optional callback for status messages.
        market_close: Optional SPY/market close (DataFrame or Series) for spy_return_20d.
        vix_close: Optional VIX close (DataFrame or Series) for vix_level.

    Returns:
        Fitted RandomForestClassifier, or None if insufficient data.
    """
    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    if df is None or df.empty or len(df) < MIN_TRAINING_DAYS:
        return None

    report("Building features and labels…")
    # Normalize column names for labels (labels.py uses 'close' or 'Close')
    df = df.copy()
    if "Close" in df.columns and "close" not in df.columns:
        df = df.rename(columns={"Close": "close", "Open": "open", "High": "high", "Low": "low", "Volume": "volume"})
    # Use at most last 2 years of data when more is available
    if len(df) > MAX_TRAINING_DAYS:
        df = df.iloc[-MAX_TRAINING_DAYS:]

    X = build_features(
        df,
        lookback_days=LOOKBACK_DAYS,
        market_close=market_close,
        vix_close=vix_close,
    )
    y = build_labels(df, forward_days=forward_days)
    if X is None or y is None:
        return None

    # Align X and y (same index)
    common = X.index.intersection(y.index)
    if len(common) < 10:
        return None
    X = X.loc[common]
    y = y.loc[common]

    report("Training model…")
    clf = RandomForestClassifier(
        n_estimators=100,
        max_depth=7,
        random_state=42,
        n_jobs=-1,
        class_weight="balanced",
    )
    clf.fit(X, y)

    # Save cache: model + metadata (last data date, feature_names) so we know when to retrain
    if save_to_cache:
        last_date = _last_data_date_from_df(df)
        cache_path = _cache_path(symbol, horizon)
        payload = {
            "model": clf,
            "last_data_date": last_date,
            "horizon": horizon,
            "forward_days": forward_days,
            "feature_names": list(X.columns),
        }
        joblib.dump(payload, cache_path)

    return clf


def load_cached_model(
    symbol: str,
    horizon: str = "1mo",
    last_data_date: Optional[str] = None,
    expected_feature_names: Optional[List[str]] = None,
) -> Optional[RandomForestClassifier]:
    """
    Load cached model for symbol/horizon if it exists and is up to date.

    If last_data_date is provided and is newer than the cache's last_data_date,
    returns None (caller should retrain). If expected_feature_names is provided
    and the cache was trained with a different feature set, returns None so the
    caller retrains (e.g. after adding or removing features).

    Args:
        symbol: Ticker symbol.
        horizon: Horizon key (e.g. "1mo").
        last_data_date: Latest date in current price data (YYYY-MM-DD).
                        If None, always use cache if present.
        expected_feature_names: If provided, cache is invalid when its
                               feature_names differ (or are missing).

    Returns:
        Cached RandomForestClassifier or None.
    """
    path = _cache_path(symbol, horizon)
    if not path.exists():
        return None
    try:
        payload = joblib.load(path)
        model = payload.get("model")
        cached_date = payload.get("last_data_date", "")
        if last_data_date and cached_date and last_data_date > cached_date:
            return None  # New data available; caller should retrain
        if expected_feature_names is not None:
            cached_features = payload.get("feature_names")
            if cached_features != expected_feature_names:
                return None  # Feature set changed; caller should retrain
        return model
    except Exception:
        return None
