"""
Prediction API: get_prediction(symbol, horizon) returns direction + confidence.
Uses cached data and per-symbol model; retrains when new data is available.
"""

from typing import Optional, Callable, Dict, Any

import pandas as pd

from ai_trader.data import get_cached_prices, fetch_historic_prices, cache_prices
from ai_trader.model.features import build_features, FEATURE_NAMES
from ai_trader.model.labels import HORIZON_TO_FORWARD_DAYS, TRADING_DAYS_1MO
from ai_trader.model.train import (
    train_model,
    load_cached_model,
    MIN_TRAINING_DAYS,
    LOOKBACK_DAYS,
)


def get_prediction(
    symbol: str,
    horizon: str = "1mo",
    status_callback: Optional[Callable[[str], None]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Get put/call and confidence for a symbol.

    Loads cached price data (or fetches if missing); ensures at least 6 months.
    Uses cached per-symbol model or trains one; retrains when new data is available.
    Returns direction ("call" | "put") and confidence (0–100%).

    Args:
        symbol: Ticker symbol (e.g. AAPL).
        horizon: Prediction horizon (e.g. "1mo"); only "1mo" supported for now.
        status_callback: Optional callback for status messages (e.g. "Loading data…").

    Returns:
        {"direction": "call"|"put", "confidence": float} or None if insufficient data/error.
    """
    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None

    report("Loading data…")
    df = get_cached_prices(symbol)
    if df is None or len(df) < MIN_TRAINING_DAYS:
        report("Fetching more history…")
        df = fetch_historic_prices(symbol, period="1y")
        if df is None or df.empty:
            return None
        cache_prices(symbol, df)
    if len(df) < MIN_TRAINING_DAYS:
        return None

    # Normalize column names for features/labels
    if "Close" in df.columns and "close" not in df.columns:
        df = df.rename(columns={"Close": "close", "Open": "open", "High": "high", "Low": "low", "Volume": "volume"})

    last_data_date = df.index[-1]
    if hasattr(last_data_date, "strftime"):
        last_data_date_str = pd.Timestamp(last_data_date).strftime("%Y-%m-%d")
    else:
        last_data_date_str = str(last_data_date)[:10]

    forward_days = HORIZON_TO_FORWARD_DAYS.get(horizon) or TRADING_DAYS_1MO

    model = load_cached_model(
        symbol, horizon, last_data_date_str, expected_feature_names=FEATURE_NAMES
    )
    if model is None:
        model = train_model(
            df,
            symbol,
            horizon=horizon,
            forward_days=forward_days,
            status_callback=status_callback,
        )
    if model is None:
        return None

    report("Predicting…")
    X = build_features(df, lookback_days=LOOKBACK_DAYS)
    if X is None or X.empty:
        return None
    X_latest = X.iloc[[-1]]
    proba = model.predict_proba(X_latest)
    pred = model.predict(X_latest)[0]
    # Labels: 1 = call (up), 0 = put (down)
    if pred == 1:
        direction = "call"
        confidence = float(proba[0][1]) * 100
    else:
        direction = "put"
        confidence = float(proba[0][0]) * 100

    return {
        "direction": direction,
        "confidence": round(confidence, 1),
    }
