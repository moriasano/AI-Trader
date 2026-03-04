"""
CENTRAL: Business logic (create_prediction, refresh, resolve, backfill). See docs/PLAN.md, HANDOFF-UI.md.

Application business logic used by both Streamlit (app.py) and the REST API (api/main.py).
Cache refresh, create_prediction, Best Trade preview/track, and refresh_data_for_symbols live here.
Keeps UI layers thin; no UI-specific logic.
"""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import pandas as pd

from ai_trader.data import fetch_historic_prices, get_cached_prices, cache_prices
from ai_trader.symbols import validate_symbol
from ai_trader.db import (
    add_tracked_prediction,
    add_prediction_snapshot,
    get_active_best_trade_prediction,
    get_prediction_snapshots_by_day,
    get_tracked_prediction,
    update_snapshot_suggested_strike_for_day,
    has_best_trade_run_today,
    list_past_due_unresolved_log,
    list_predictions_past_due_unresolved,
    list_resolved_with_strike,
    list_tracked_predictions,
    list_watchlist_symbols,
    resolve_log_entry,
    resolve_prediction,
    update_prediction_outcome,
    update_prediction_strike,
    update_tracked_prediction,
    upsert_best_trade_log_row,
    HORIZON_DAYS,
)
from ai_trader.model import get_prediction, get_prediction_as_of
from ai_trader.model.labels import UP_THRESHOLD, HORIZON_TO_FORWARD_DAYS
from ai_trader.strike import compute_predicted_strike, round_strike_to_increment
from ai_trader.ui.table import build_prediction_display_rows, build_synthetic_display_row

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

    valid, invalid_message = validate_symbol(symbol)
    if not valid:
        return {"success": False, "message": invalid_message, "result": None}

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
        created_at = datetime.utcnow().strftime("%Y-%m-%d")
        starting_price = compute_starting_price(symbol, created_at)
        suggested_strike = (
            compute_predicted_strike(starting_price, result["direction"], horizon, symbol)
            if starting_price
            else None
        )
        if suggested_strike is None and starting_price:
            suggested_strike = _round_strike_to_increment(starting_price)
        # TODO: Check for duplicate/similar active prediction (e.g. same symbol+horizon) before adding; warn or block. See PLAN.md §5.
        add_tracked_prediction(
            symbol,
            result["direction"],
            result["confidence"],
            horizon=horizon,
            features_dict=result.get("features"),
            feature_set_version=result.get("feature_set_version"),
            source="manual",
            starting_price=starting_price,
            suggested_strike=suggested_strike,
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


def _run_predictions_for_watchlist(
    horizon: str,
    top_n: int,
    status_callback: Optional[Callable[[str], None]] = None,
) -> tuple[bool, str, List[Dict[str, Any]]]:
    """
    Run predictions for all watchlist symbols, sort by confidence, return top_n result dicts.
    Each dict has: symbol, confidence, direction, features, feature_set_version.
    Returns (success, message, list_of_results).
    """
    symbols = list_watchlist_symbols()
    if not symbols:
        return (False, "Watchlist is empty. Add symbols to the watchlist first.", [])

    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    results: List[Dict[str, Any]] = []
    for sym in symbols:
        cached = get_cached_prices(sym)
        if cached is None or cached.empty or len(cached) < MIN_CACHED_DAYS:
            report(f"Fetching data for {sym}…")
            df = fetch_historic_prices(sym, period="2y")
            if df is None or df.empty:
                continue
            cache_prices(sym, df)
        result = get_prediction(sym, horizon=horizon, status_callback=report)
        if result:
            results.append({
                "symbol": sym,
                "confidence": result["confidence"],
                "direction": result["direction"],
                "features": result.get("features"),
                "feature_set_version": result.get("feature_set_version"),
            })

    if not results:
        return (
            False,
            "No predictions could be run for watchlist symbols (insufficient data or model failed).",
            [],
        )
    results.sort(key=lambda x: float(x["confidence"]), reverse=True)
    top = results[:top_n]
    return (True, f"Top {len(top)} for {horizon}.", top)


def get_best_predictions(
    horizon: str = "1mo",
    top_n: int = 3,
    status_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    Run predictions for all watchlist symbols, take top_n by confidence, add them to
    tracked_predictions with source='best_trade', and return display rows.

    Enforces 1 run per day (UTC). Not used by the current Best Trade UI, which uses
    get_best_predictions_preview (no DB write) + Track endpoint per card. Kept for
    backward compatibility or other callers.

    Returns:
        - success: bool
        - message: str (error or success message)
        - rows: list of display row dicts on success
    """
    if has_best_trade_run_today():
        return {
            "success": False,
            "message": "You can only run Get Best Prediction once per day.",
            "rows": [],
        }

    success, message, top = _run_predictions_for_watchlist(horizon, top_n, status_callback)
    if not success:
        return {"success": False, "message": message, "rows": []}

    created_at = datetime.utcnow().strftime("%Y-%m-%d")
    ids_added: List[int] = []
    for r in top:
        starting_price = compute_starting_price(r["symbol"], created_at)
        suggested_strike = (
            compute_predicted_strike(starting_price, r["direction"], horizon, r["symbol"])
            if starting_price
            else None
        )
        if suggested_strike is None and starting_price:
            suggested_strike = _round_strike_to_increment(starting_price)
        pid = add_tracked_prediction(
            r["symbol"],
            r["direction"],
            r["confidence"],
            horizon=horizon,
            features_dict=r.get("features"),
            feature_set_version=r.get("feature_set_version"),
            source="best_trade",
            starting_price=starting_price,
            suggested_strike=suggested_strike,
        )
        ids_added.append(pid)

    preds = [get_tracked_prediction(pid) for pid in ids_added]
    preds = [p for p in preds if p is not None]
    rows = build_prediction_display_rows(preds) if preds else []

    return {
        "success": True,
        "message": f"Added top {len(rows)} predictions to your watchlist.",
        "rows": rows,
    }


def track_best_trade_prediction(
    symbol: str,
    recommendation: str,
    confidence: float,
    horizon: str,
    features_dict: Optional[Dict[str, Any]] = None,
    feature_set_version: Optional[str] = None,
) -> Tuple[int, bool]:
    """
    Add or update one Best Trade suggestion on the watchlist (Track button).
    If an active Best Trade prediction already exists for the same (symbol, horizon), update that row
    and return (id, True). Otherwise insert and return (new_id, False).
    Computes starting_price and suggested_strike from cached data at creation.
    """
    symbol = (symbol or "").strip().upper()
    now = datetime.utcnow()
    created_at = now.strftime("%Y-%m-%d")
    days = HORIZON_DAYS.get(horizon, 30)
    end_date = (now + timedelta(days=days)).strftime("%Y-%m-%d")
    starting_price = compute_starting_price(symbol, created_at)
    suggested_strike = (
        compute_predicted_strike(starting_price, recommendation, horizon, symbol)
        if starting_price
        else None
    )
    if suggested_strike is None and starting_price:
        suggested_strike = _round_strike_to_increment(starting_price)
    features_json = json.dumps(features_dict) if features_dict is not None else None

    # Only update if we already have a Best Trade row for this (symbol, horizon) created *today* (UTC).
    # Next-day Track inserts a new row so "Tracking..." appears; same-day re-Track updates and shows "Updated existing...".
    today_utc = created_at  # already YYYY-MM-DD from now
    existing = get_active_best_trade_prediction(symbol, horizon, created_date=today_utc)
    if existing:
        pid = existing["id"]
        update_tracked_prediction(
            pid,
            recommendation=recommendation,
            confidence=confidence,
            created_at=created_at,
            end_date=end_date,
            features_json=features_json,
            feature_set_version=feature_set_version,
            starting_price=starting_price,
            suggested_strike=suggested_strike,
        )
        return (pid, True)
    new_id = add_tracked_prediction(
        symbol,
        recommendation,
        confidence,
        horizon=horizon,
        features_dict=features_dict,
        feature_set_version=feature_set_version,
        source="best_trade",
        starting_price=starting_price,
        suggested_strike=suggested_strike,
    )
    return (new_id, False)


def write_best_trade_log_rows(rows: List[Dict[str, Any]], created_at: str) -> None:
    """
    Write the given preview rows to best_trade_log (one-per-day per symbol, horizon).
    created_at: full timestamp (e.g. YYYY-MM-DDTHH:MM:SSZ) for this run. end_date computed per row from created_at + HORIZON_DAYS[horizon].
    """
    try:
        created_dt = datetime.strptime(created_at[:10], "%Y-%m-%d") if len(created_at) >= 10 else datetime.utcnow()
    except ValueError:
        created_dt = datetime.utcnow()

    for row in rows:
        symbol = (row.get("symbol") or "").strip().upper()
        horizon = row.get("horizon") or "1mo"
        days = HORIZON_DAYS.get(horizon, 30)
        end_dt = created_dt + timedelta(days=days)
        end_date = end_dt.strftime("%Y-%m-%d")
        features = row.get("features")
        features_json = json.dumps(features) if isinstance(features, dict) else (features if isinstance(features, str) else None)
        upsert_best_trade_log_row(
            symbol=symbol,
            horizon=horizon,
            created_at=created_at,
            recommendation=row.get("recommendation") or "call",
            confidence=float(row.get("confidence") or 0),
            end_date=end_date,
            features_json=features_json,
            feature_set_version=row.get("feature_set_version"),
            starting_price=float(row["starting_price"]) if row.get("starting_price") is not None else None,
            suggested_strike=float(row["suggested_strike"]) if row.get("suggested_strike") is not None else None,
        )


def get_best_predictions_preview(
    horizon: str = "1mo",
    top_n: int = 3,
    status_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    Run predictions for all watchlist symbols, take top_n by confidence, and return
    synthetic display rows without writing to the DB. Used by the Best Trade tab
    "Get Best" flow: frontend calls this once per horizon and shows suggestions;
    user clicks "Track" to add a suggestion via the track endpoint.

    Also writes the 3 rows to best_trade_log (one-per-day per symbol, horizon). See PROPOSAL-BEST-TRADE-FULL-LOG.md.

    Returns:
        - success: bool
        - message: str (error or success message)
        - rows: list of dicts with display fields plus recommendation, horizon,
          confidence, features, feature_set_version for the Track API (id=0).
    """
    success, message, top = _run_predictions_for_watchlist(horizon, top_n, status_callback)
    if not success:
        return {"success": False, "message": message, "rows": []}

    created_at = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    created_at_date = created_at[:10]
    rows = []
    for r in top:
        starting_price = compute_starting_price(r["symbol"], created_at_date)
        suggested_strike = (
            compute_predicted_strike(starting_price, r["direction"], horizon, r["symbol"])
            if starting_price
            else None
        )
        if suggested_strike is None and starting_price:
            suggested_strike = _round_strike_to_increment(starting_price)
        row = build_synthetic_display_row(
            symbol=r["symbol"],
            recommendation=r["direction"],
            confidence=r["confidence"],
            horizon=horizon,
            features=r.get("features"),
            feature_set_version=r.get("feature_set_version"),
            suggested_strike=suggested_strike,
            starting_price=starting_price,
        )
        rows.append(row)

    write_best_trade_log_rows(rows, created_at)

    return {
        "success": True,
        "message": message,
        "rows": rows,
    }


def aggregate_predictions_for_analytics(predictions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Aggregate a list of predictions for analytics display: counts by symbol, by horizon, and confidence list.
    Returns dict with keys: by_symbol, by_horizon, confidences.
    """
    by_symbol: Dict[str, int] = {}
    by_horizon: Dict[str, int] = {}
    confidences: List[float] = []
    for p in predictions:
        sym = p.get("symbol") or "—"
        by_symbol[sym] = by_symbol.get(sym, 0) + 1
        h = p.get("horizon") or "—"
        by_horizon[h] = by_horizon.get(h, 0) + 1
        confidences.append(float(p.get("confidence") or 0))
    return {"by_symbol": by_symbol, "by_horizon": by_horizon, "confidences": confidences}


def refresh_data_for_symbols(symbols: List[str]) -> None:
    """
    Re-fetch and cache historic data for the given list of symbols.
    Used when the user clicks Refresh (data + recalc).
    """
    for sym in symbols:
        df = fetch_historic_prices(sym, period="2y")
        if df is not None and not df.empty:
            cache_prices(sym, df)


_round_strike_to_increment = round_strike_to_increment


def compute_starting_price(  # noqa: D401 (internal helper)
    symbol: str,
    created_at: str,
    prices_df: Optional[pd.DataFrame] = None,
) -> Optional[float]:
    """Price at creation (last close on or before created_at). For point-in-time backfill, pass prices_df filtered to <= created_at."""
    if not created_at:
        return None
    df = prices_df if prices_df is not None else get_cached_prices((symbol or "").strip().upper())
    if df is None or df.empty:
        return None
    return _get_close_at(df, created_at[:10], on_or_after=False)


def compute_starting_price_and_strike(
    symbol: str,
    created_at: str,
    prices_df: Optional[pd.DataFrame] = None,
) -> tuple[Optional[float], Optional[float]]:
    """
    Compute price at creation (entry) and suggested strike (predicted price at expiry).
    created_at is date string (YYYY-MM-DD).
    If prices_df is provided, use it (caller must filter to dates <= created_at for point-in-time backfill).
    Returns (starting_price, suggested_strike) or (None, None) if no data.
    suggested_strike is predicted end price (direction + vol-based move), not ATM at creation.
    """
    entry = compute_starting_price(symbol, created_at, prices_df)
    if entry is None or entry <= 0:
        return (None, None)
    # Strike = predicted price at expiry; we need direction and horizon from caller when used for preview/track.
    # This legacy helper still returns ATM for backfill/callers that don't pass direction; see compute_predicted_strike.
    strike = _round_strike_to_increment(entry)
    return (entry, strike)


def _get_close_at(df: pd.DataFrame, date_str: str, on_or_after: bool) -> Optional[float]:
    """
    Close price at a date: first trading day on-or-after date_str (on_or_after=True)
    or last trading day on-or-before date_str (on_or_after=False). Returns None if no data.
    """
    if df is None or df.empty:
        return None
    close_col = "close" if "close" in df.columns else "Close"
    if close_col not in df.columns:
        return None
    try:
        ts = pd.Timestamp(date_str)
        if on_or_after:
            subset = df[df.index >= ts]
            if subset.empty:
                return None
            return float(subset.iloc[0][close_col])
        subset = df[df.index <= ts]
        if subset.empty:
            return None
        return float(subset.iloc[-1][close_col])
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def compute_resolution_for_row(row: dict, df: Optional[pd.DataFrame]) -> Optional[Tuple[int, float, float]]:
    """
    Shared resolution: given a row (symbol, recommendation, created_at, end_date, suggested_strike,
    starting_price, horizon) and price DataFrame, compute (outcome, start_close, end_close).
    Returns None if unresolvable (missing data). Used for both tracked_predictions and best_trade_log.
    """
    symbol = (row.get("symbol") or "").strip().upper()
    created_at = (row.get("created_at") or "")[:10]
    end_date = (row.get("end_date") or "")[:10]
    recommendation = (row.get("recommendation") or "").lower()
    suggested_strike = row.get("suggested_strike")
    if suggested_strike is not None:
        try:
            suggested_strike = float(suggested_strike)
        except (TypeError, ValueError):
            suggested_strike = None

    if not created_at or not end_date or df is None or df.empty:
        return None

    start_close = _get_close_at(df, created_at, on_or_after=True)
    end_close = _get_close_at(df, end_date, on_or_after=False)
    if start_close is None or end_close is None or start_close <= 0:
        return None

    if (suggested_strike is None or suggested_strike <= 0):
        starting_price = row.get("starting_price")
        if starting_price is not None:
            try:
                starting_price = float(starting_price)
            except (TypeError, ValueError):
                starting_price = None
        if starting_price is not None and starting_price > 0:
            try:
                ts = pd.Timestamp(created_at[:10])
                df_safe = df[df.index <= ts]
                if not df_safe.empty:
                    horizon_str = (row.get("horizon") or "1mo").strip() or "1mo"
                    derived = compute_predicted_strike(
                        starting_price,
                        recommendation,
                        horizon_str,
                        symbol,
                        prices_df=df_safe,
                    )
                    if derived is not None and derived > 0:
                        suggested_strike = derived
            except Exception:
                pass
            if suggested_strike is None:
                suggested_strike = _round_strike_to_increment(starting_price)

    if suggested_strike is not None and suggested_strike > 0:
        if recommendation == "call":
            outcome = 1 if end_close >= suggested_strike else 0
        else:
            outcome = 1 if end_close <= suggested_strike else 0
    else:
        actual_return = (end_close - start_close) / start_close
        actual_direction = 1 if actual_return > UP_THRESHOLD else 0
        predicted_direction = 1 if recommendation == "call" else 0
        outcome = 1 if actual_direction == predicted_direction else 0

    return (outcome, float(start_close), float(end_close))


def resolve_past_due_predictions() -> Dict[str, Any]:
    """
    Resolve all past-due predictions (end_date <= today, resolved_at IS NULL).
    Uses compute_resolution_for_row for strike-aware outcome. See HANDOFF-STRIKE.

    Returns:
        {"resolved": n, "unresolvable": [(id, symbol), ...]} for UI message.
    """
    unresolved = list_predictions_past_due_unresolved()
    resolved_count = 0
    unresolvable: List[tuple] = []

    for p in unresolved:
        pid = p["id"]
        symbol = (p.get("symbol") or "").strip().upper()
        df = get_cached_prices(symbol)
        result = compute_resolution_for_row(p, df)
        if result is None:
            unresolvable.append((pid, symbol))
            continue
        outcome, start_close, end_close = result
        resolved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        resolve_prediction(pid, outcome, resolved_at, start_close=start_close, end_close=end_close)
        resolved_count += 1

    return {"resolved": resolved_count, "unresolvable": unresolvable}


def resolve_past_due_log() -> Dict[str, Any]:
    """
    Resolve all past-due best_trade_log entries (end_date <= today, resolved_at IS NULL).
    Uses same compute_resolution_for_row as tracked_predictions. Called at startup and on Refresh.
    Returns {"resolved": n, "unresolvable": [(id, symbol), ...]}.
    """
    unresolved = list_past_due_unresolved_log()
    resolved_count = 0
    unresolvable: List[tuple] = []

    for p in unresolved:
        log_id = p["id"]
        symbol = (p.get("symbol") or "").strip().upper()
        df = get_cached_prices(symbol)
        result = compute_resolution_for_row(p, df)
        if result is None:
            unresolvable.append((log_id, symbol))
            continue
        outcome, start_close, end_close = result
        resolved_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        resolve_log_entry(log_id, outcome, resolved_at, start_close=start_close, end_close=end_close)
        resolved_count += 1

    return {"resolved": resolved_count, "unresolvable": unresolvable}


def recompute_resolved_outcomes() -> Dict[str, Any]:
    """
    For resolved predictions that have suggested_strike and end_close, recompute outcome
    from strike rules (call: end >= strike, put: end <= strike) and update if different.
    Fixes rows that were resolved with wrong outcome (e.g. direction-only when strike was missing).
    Returns {"updated": count}.
    """
    rows = list_resolved_with_strike()
    updated = 0
    for p in rows:
        pid = p["id"]
        recommendation = (p.get("recommendation") or "").lower()
        try:
            strike = float(p["suggested_strike"])
            end_close = float(p["end_close"])
        except (TypeError, ValueError):
            continue
        if strike <= 0:
            continue
        if recommendation == "call":
            correct_outcome = 1 if end_close >= strike else 0
        else:
            correct_outcome = 1 if end_close <= strike else 0
        current = p.get("outcome")
        if current is not None and int(current) != correct_outcome:
            update_prediction_outcome(pid, correct_outcome)
            updated += 1
    return {"updated": updated}


def backfill_strike_for_predictions(
    status_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    Recalculate starting_price and suggested_strike for all tracked predictions using
    only data on or before each prediction's creation date (point-in-time safe).
    Predictions that cannot be backfilled (no data, or no data on or before created_at)
    are left unchanged (display will show "-"). See HANDOFF-STRIKE.md.

    Returns:
        {"updated": count_updated, "errors": [(prediction_id, symbol, msg), ...]}
    """
    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    predictions = list_tracked_predictions()
    updated = 0
    errors: List[tuple] = []

    for p in predictions:
        pid = p["id"]
        symbol = (p.get("symbol") or "").strip().upper()
        created_at = (p.get("created_at") or "")[:10]
        if not created_at:
            errors.append((pid, symbol, "Missing created_at"))
            continue
        df = get_cached_prices(symbol)
        if df is None or df.empty:
            errors.append((pid, symbol, "No cached price data"))
            continue
        try:
            ts = pd.Timestamp(created_at)
            df_safe = df[df.index <= ts]
        except (TypeError, ValueError):
            errors.append((pid, symbol, "Invalid created_at"))
            continue
        if df_safe.empty:
            errors.append((pid, symbol, "No data on or before creation date"))
            continue
        starting_price = compute_starting_price(symbol, created_at, prices_df=df_safe)
        recommendation = (p.get("recommendation") or "call").lower()
        horizon = p.get("horizon") or "1mo"
        suggested_strike = (
            compute_predicted_strike(
                starting_price, recommendation, horizon, symbol, prices_df=df_safe
            )
            if starting_price
            else None
        )
        if suggested_strike is None and starting_price:
            suggested_strike = _round_strike_to_increment(starting_price)
        if starting_price is None or suggested_strike is None:
            errors.append((pid, symbol, "Could not compute strike"))
            continue
        report(f"Backfilling strike for {symbol}…")
        update_prediction_strike(pid, starting_price, suggested_strike)
        updated += 1

    return {"updated": updated, "errors": errors}


def backfill_predictions_for_missing_days(
    status_callback: Optional[Callable[[str], None]] = None,
) -> Dict[str, Any]:
    """
    For each tracked prediction, find calendar days between created_at and
    min(end_date, today) that have no snapshot, and backfill a point-in-time
    prediction for that day (using only data on or before that day).

    Returns:
        {"backfilled": total_snapshots_added, "skipped": count_skipped, "errors": [(prediction_id, day, msg), ...]}
    """
    def report(msg: str) -> None:
        if status_callback:
            status_callback(msg)

    today = date.today()
    predictions = list_tracked_predictions()
    backfilled = 0
    skipped = 0
    errors: List[tuple] = []

    for p in predictions:
        pid = p["id"]
        symbol = (p.get("symbol") or "").strip().upper()
        horizon = p.get("horizon") or "1mo"
        created_at = (p.get("created_at") or "")[:10]
        end_date_str = (p.get("end_date") or "")[:10]

        if not created_at:
            continue
        try:
            created_d = date.fromisoformat(created_at)
        except ValueError:
            continue
        end_d = today
        if end_date_str:
            try:
                end_d = min(today, date.fromisoformat(end_date_str))
            except ValueError:
                pass

        # Existing snapshot days for this prediction (from "by day" view)
        by_day = get_prediction_snapshots_by_day(pid)
        existing_days = {row["day"] for row in by_day}
        by_day_lookup = {row["day"]: row for row in by_day}

        # Calendar days from created_at through end_d
        day = created_d
        while day <= end_d:
            day_str = day.isoformat()
            if day_str in existing_days:
                # Day has a snapshot but may have null suggested_strike (causes chart gaps)
                row = by_day_lookup.get(day_str)
                if row is not None and row.get("suggested_strike") is None:
                    report(f"Backfilling strike for {symbol} {day_str}…")
                    result = get_prediction_as_of(
                        symbol,
                        horizon=horizon,
                        as_of_date=day_str,
                        status_callback=status_callback,
                    )
                    if result is not None and result.get("suggested_strike") is not None:
                        if update_snapshot_suggested_strike_for_day(
                            pid, day_str, float(result["suggested_strike"])
                        ):
                            backfilled += 1
                day += timedelta(days=1)
                continue
            report(f"Backfilling {symbol} for {day_str}…")
            result = get_prediction_as_of(
                symbol,
                horizon=horizon,
                as_of_date=day_str,
                status_callback=status_callback,
            )
            if result is None:
                errors.append((pid, day_str, "Insufficient data or prediction failed"))
                day += timedelta(days=1)
                continue
            # Store snapshot with timestamp at noon UTC so it groups to this day in most timezones
            ts = datetime(day.year, day.month, day.day, 12, 0, 0, tzinfo=timezone.utc)
            add_prediction_snapshot(
                pid,
                result["confidence"],
                result.get("direction") or "",
                features_dict=result.get("features"),
                feature_set_version=result.get("feature_set_version"),
                timestamp=ts,
                suggested_strike=result.get("suggested_strike"),
            )
            backfilled += 1
            existing_days.add(day_str)
            day += timedelta(days=1)

    return {"backfilled": backfilled, "skipped": skipped, "errors": errors}
