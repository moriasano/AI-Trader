"""
Application business logic used by the Streamlit app: cache refresh and create-prediction flow.
Keeps app.py thin (UI only); logic and data access live here.
"""

from typing import Any, Callable, Dict, List, Optional

from ai_trader.data import fetch_historic_prices, get_cached_prices, cache_prices
from ai_trader.db import add_tracked_prediction, list_tracked_predictions
from ai_trader.model import get_prediction

# Minimum cached rows to avoid refetch before prediction (≈1 year of trading days)
MIN_CACHED_DAYS = 252


def refresh_watchlist_cache() -> None:
    """
    Re-fetch historic data for every symbol in the watchlist and cache it.
    Call once per session at startup (or when user clicks Refresh for data only).
    """
    predictions = list_tracked_predictions()
    symbols = list({p["symbol"] for p in predictions})
    for sym in symbols:
        df = fetch_historic_prices(sym, period="2y")
        if df is not None and not df.empty:
            cache_prices(sym, df)


def create_prediction(
    symbol: str,
    horizon: str = "1mo",
    status_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    Ensure we have enough data for the symbol, run the model, and add the prediction to the watchlist.

    Args:
        symbol: Ticker symbol (e.g. AAPL).
        horizon: Prediction horizon (e.g. "1mo").
        status_callback: Optional callback for status messages (e.g. "Fetching…").

    Returns:
        Dict with:
        - success: True if prediction was added.
        - message: Short message for the UI (e.g. "Added to watchlist" or error text).
        - result: If success, the get_prediction result dict (direction, confidence); else None.
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return {"success": False, "message": "No symbol entered.", "result": None}

    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    cached = get_cached_prices(symbol)
    if cached is None or cached.empty or len(cached) < MIN_CACHED_DAYS:
        report("Fetching historic data…")
        df = fetch_historic_prices(symbol, period="2y")
        if df is None or df.empty:
            return {
                "success": False,
                "message": f"No data for {symbol}. Check the symbol and try again.",
                "result": None,
            }
        cache_prices(symbol, df)

    result = get_prediction(symbol, horizon=horizon, status_callback=report)
    if result:
        add_tracked_prediction(
            symbol,
            result["direction"],
            result["confidence"],
            horizon=horizon,
            features_dict=result.get("features"),
            feature_set_version=result.get("feature_set_version"),
        )
        return {
            "success": True,
            "message": f"**{result['direction'].upper()}** — {result['confidence']}% confidence. Added to watchlist.",
            "result": result,
        }
    return {
        "success": False,
        "message": f"Not enough data for {symbol}. Need at least 1 year of history.",
        "result": None,
    }


def refresh_data_for_symbols(symbols: List[str]) -> None:
    """
    Re-fetch and cache historic data for the given list of symbols.
    Used when the user clicks Refresh (data + recalc).
    """
    for sym in symbols:
        df = fetch_historic_prices(sym, period="2y")
        if df is not None and not df.empty:
            cache_prices(sym, df)
