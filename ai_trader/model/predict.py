"""
Prediction API: get_prediction(symbol, horizon) returns direction + confidence.
Uses cached data and per-symbol model; retrains when new data is available.
"""

from typing import Optional, Callable, Dict, Any

import pandas as pd

from ai_trader.data import get_cached_prices, fetch_historic_prices, cache_prices
from ai_trader.db import (
    get_accuracy_global,
    get_accuracy_for_symbol,
    get_accuracy_for_symbol_horizon,
)
from ai_trader.strike import round_strike_to_increment
from ai_trader.model.features import build_features, FEATURE_NAMES, FEATURE_SET_VERSION
from ai_trader.model.labels import HORIZON_TO_FORWARD_DAYS, TRADING_DAYS_1MO
from ai_trader.model.train import (
    train_model,
    load_cached_model,
    MIN_TRAINING_DAYS,
    LOOKBACK_DAYS,
)
from ai_trader.model.generalized import (
    get_generalized_model,
    blend_probabilities,
)

# Tickers for external features (market and volatility regime)
MARKET_TICKER = "SPY"
VIX_TICKER = "^VIX"


def _ensure_market_and_vix(
    min_rows: int = 1,
    status_callback: Optional[Callable[[str], None]] = None,
) -> tuple:
    """
    Ensure SPY and VIX data are cached. Fetch if missing or too short.
    Returns (spy_df or None, vix_df or None) for use as market_close, vix_close.
    """
    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    spy_df = get_cached_prices(MARKET_TICKER)
    if spy_df is None or len(spy_df) < min_rows:
        report("Loading market data…")
        spy_df = fetch_historic_prices(MARKET_TICKER, period="2y")
        if spy_df is not None and not spy_df.empty:
            cache_prices(MARKET_TICKER, spy_df)

    vix_df = get_cached_prices(VIX_TICKER)
    if vix_df is None or len(vix_df) < min_rows:
        if spy_df is None or spy_df.empty:
            report("Loading market data…")
        vix_df = fetch_historic_prices(VIX_TICKER, period="2y")
        if vix_df is not None and not vix_df.empty:
            cache_prices(VIX_TICKER, vix_df)

    return (spy_df, vix_df)


def get_prediction(
    symbol: str,
    horizon: str = "1mo",
    status_callback: Optional[Callable[[str], None]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Get put/call and confidence for a symbol.

    Loads cached price data (or fetches if missing); requires at least MIN_TRAINING_DAYS
    trading days of history. Uses cached per-symbol model or trains one; retrains when
    new data is available.
    Returns direction ("call" | "put") and confidence (0–100%).

    Args:
        symbol: Ticker symbol (e.g. AAPL).
        horizon: Prediction horizon; supported: "1d", "1w", "2w", "1mo" (see labels.HORIZON_TO_FORWARD_DAYS).
        status_callback: Optional callback for status messages (e.g. "Loading data…").

    Returns:
        {"direction": "call"|"put", "confidence": float, "suggested_strike": float|None, "features": dict, "feature_set_version": str} or None if insufficient data/error.
        suggested_strike is rule-based (ATM at last close) for v1; see HANDOFF-STRIKE.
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
        df = fetch_historic_prices(symbol, period="2y")
        if df is None or df.empty:
            return None
        cache_prices(symbol, df)
    if len(df) < MIN_TRAINING_DAYS:
        return None

    # Normalize column names for features/labels
    if "Close" in df.columns and "close" not in df.columns:
        df = df.rename(columns={"Close": "close", "Open": "open", "High": "high", "Low": "low", "Volume": "volume"})

    spy_df, vix_df = _ensure_market_and_vix(
        min_rows=LOOKBACK_DAYS + 1,
        status_callback=report,
    )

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
            market_close=spy_df,
            vix_close=vix_df,
        )
    if model is None:
        return None

    # Phase D: point-in-time accuracy as of latest data date (so predictions use current accuracy).
    acc_global = get_accuracy_global(as_of_date=last_data_date_str, source=None)
    acc_best_trade = get_accuracy_global(as_of_date=last_data_date_str, source="best_trade")
    acc_symbol = get_accuracy_for_symbol(symbol, as_of_date=last_data_date_str, source=None)
    acc_symbol_horizon = get_accuracy_for_symbol_horizon(
        symbol, horizon, as_of_date=last_data_date_str, source=None
    )

    report("Predicting…")
    X = build_features(
        df,
        lookback_days=LOOKBACK_DAYS,
        market_close=spy_df,
        vix_close=vix_df,
        accuracy_global=acc_global,
        accuracy_best_trade=acc_best_trade,
        accuracy_symbol=acc_symbol,
        accuracy_symbol_horizon=acc_symbol_horizon,
    )
    if X is None or X.empty:
        return None
    X_latest = X.iloc[[-1]]
    proba = model.predict_proba(X_latest)
    p_ticker_call = float(proba[0][1])
    # Hybrid Option A: blend with generalized model (resolved-only) when available
    gen_result = get_generalized_model()
    p_generalized_call = None
    resolved_count = 0
    if gen_result is not None:
        gen_model, resolved_count = gen_result
        try:
            X_align = X_latest[FEATURE_NAMES]
            p_generalized_call = float(gen_model.predict_proba(X_align)[0][1])
        except Exception:
            pass
    p_call_final = blend_probabilities(p_ticker_call, p_generalized_call, resolved_count)
    direction = "call" if p_call_final >= 0.5 else "put"
    confidence = (p_call_final * 100) if direction == "call" else ((1.0 - p_call_final) * 100)

    # Serialize features for storage (rounded to 4 decimals for stability/readability).
    features_row = X_latest.iloc[0]
    features = {k: round(float(v), 4) for k, v in features_row.items()}

    # Suggested strike: rule-based (ATM at last close) for v1. See HANDOFF-STRIKE.
    close_col = "close" if "close" in df.columns else "Close"
    last_close = float(df.iloc[-1][close_col])
    suggested_strike = round_strike_to_increment(last_close) if last_close > 0 else None

    return {
        "direction": direction,
        "confidence": round(confidence, 1),
        "features": features,
        "feature_set_version": FEATURE_SET_VERSION,
        "suggested_strike": suggested_strike,
    }


def get_prediction_as_of(
    symbol: str,
    horizon: str = "1mo",
    as_of_date: Optional[str] = None,
    status_callback: Optional[Callable[[str], None]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Get put/call and confidence for a symbol as if we were at the end of as_of_date.
    Uses only price and market data on or before as_of_date (no future data).
    Used for backfilling snapshots for days when the app was not opened.

    Args:
        symbol: Ticker symbol (e.g. AAPL).
        horizon: Prediction horizon (e.g. "1mo").
        as_of_date: Date string YYYY-MM-DD. Data is truncated to this date (inclusive).
        status_callback: Optional callback for status messages.

    Returns:
        {"direction": "call"|"put", "confidence": float, "suggested_strike": float|None, "features": dict, ...} or None.
    """
    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    symbol = (symbol or "").strip().upper()
    if not symbol or not as_of_date:
        return None

    try:
        as_of_ts = pd.Timestamp(as_of_date)
    except (ValueError, TypeError):
        return None

    report("Loading data…")
    df = get_cached_prices(symbol)
    if df is None or len(df) < MIN_TRAINING_DAYS:
        report("Fetching more history…")
        df = fetch_historic_prices(symbol, period="2y")
        if df is None or df.empty:
            return None
        cache_prices(symbol, df)
    if len(df) < MIN_TRAINING_DAYS:
        return None

    # Truncate to as_of_date (no future data)
    df = df[df.index <= as_of_ts].copy()
    if len(df) < MIN_TRAINING_DAYS:
        return None

    if "Close" in df.columns and "close" not in df.columns:
        df = df.rename(columns={"Close": "close", "Open": "open", "High": "high", "Low": "low", "Volume": "volume"})

    spy_df, vix_df = _ensure_market_and_vix(
        min_rows=LOOKBACK_DAYS + 1,
        status_callback=report,
    )
    if spy_df is not None and not spy_df.empty:
        spy_df = spy_df[spy_df.index <= as_of_ts]
    if vix_df is not None and not vix_df.empty:
        vix_df = vix_df[vix_df.index <= as_of_ts]

    forward_days = HORIZON_TO_FORWARD_DAYS.get(horizon) or TRADING_DAYS_1MO

    report("Training model (as of date)…")
    model = train_model(
        df,
        symbol,
        horizon=horizon,
        forward_days=forward_days,
        status_callback=status_callback,
        market_close=spy_df,
        vix_close=vix_df,
        save_to_cache=False,
    )
    if model is None:
        return None

    # Phase D/D+: point-in-time accuracy as of as_of_date.
    acc_global = get_accuracy_global(as_of_date=as_of_date, source=None)
    acc_best_trade = get_accuracy_global(as_of_date=as_of_date, source="best_trade")
    acc_symbol = get_accuracy_for_symbol(symbol, as_of_date=as_of_date, source=None)
    acc_symbol_horizon = get_accuracy_for_symbol_horizon(
        symbol, horizon, as_of_date=as_of_date, source=None
    )

    report("Predicting…")
    X = build_features(
        df,
        lookback_days=LOOKBACK_DAYS,
        market_close=spy_df,
        vix_close=vix_df,
        accuracy_global=acc_global,
        accuracy_best_trade=acc_best_trade,
        accuracy_symbol=acc_symbol,
        accuracy_symbol_horizon=acc_symbol_horizon,
    )
    if X is None or X.empty:
        return None
    X_latest = X.iloc[[-1]]
    proba = model.predict_proba(X_latest)
    p_ticker_call = float(proba[0][1])
    # Hybrid Option A: same blend as get_prediction (generalized model is global, not as-of specific)
    gen_result = get_generalized_model()
    p_generalized_call = None
    resolved_count = 0
    if gen_result is not None:
        gen_model, resolved_count = gen_result
        try:
            X_align = X_latest[FEATURE_NAMES]
            p_generalized_call = float(gen_model.predict_proba(X_align)[0][1])
        except Exception:
            pass
    p_call_final = blend_probabilities(p_ticker_call, p_generalized_call, resolved_count)
    direction = "call" if p_call_final >= 0.5 else "put"
    confidence = (p_call_final * 100) if direction == "call" else ((1.0 - p_call_final) * 100)

    features_row = X_latest.iloc[0]
    features = {k: round(float(v), 4) for k, v in features_row.items()}

    close_col = "close" if "close" in df.columns else "Close"
    last_close = float(df.iloc[-1][close_col])
    suggested_strike = round_strike_to_increment(last_close) if last_close > 0 else None

    return {
        "direction": direction,
        "confidence": round(confidence, 1),
        "features": features,
        "feature_set_version": FEATURE_SET_VERSION,
        "suggested_strike": suggested_strike,
    }
