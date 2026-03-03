"""
CENTRAL: REST API entry; add new endpoints here. All business logic in ai_trader.
Run: uvicorn api.main:app --reload --port 8000 (or npm run dev:api).
See docs/CODEBASE-MAINTENANCE.md and docs/AGENTS.md.
"""

from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Any, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ai_trader.data import ensure_db, get_cached_prices
from ai_trader.db import (
    DB_PATH,
    HORIZON_DAYS,
    HORIZON_OPTIONS,
    add_watchlist_symbol,
    archive_prediction,
    count_best_trade_log,
    count_best_trade_predictions,
    delete_best_trade_log_entry,
    delete_tracked_prediction,
    get_accuracy_stats,
    get_accuracy_stats_log,
    get_accuracy_stats_strike,
    get_accuracy_series,
    get_accuracy_series_log,
    get_last_best_trade_predictions,
    get_prediction_snapshots_by_day,
    get_tracked_prediction,
    list_archived_predictions,
    list_archived_predictions_paginated,
    count_archived_predictions,
    list_archived_tickers,
    list_best_trade_log,
    list_best_trade_log_tickers,
    list_tracked_predictions,
    list_watchlist_symbols,
    remove_watchlist_symbol,
    restore_prediction,
    set_log_entry_excluded,
)
from ai_trader.app_logic import (
    aggregate_predictions_for_analytics,
    create_prediction,
    get_best_predictions_preview,
    refresh_data_for_symbols,
    refresh_watchlist_cache,
    resolve_past_due_log,
    resolve_past_due_predictions,
    recompute_resolved_outcomes,
    backfill_predictions_for_missing_days,
    backfill_strike_for_predictions,
    track_best_trade_prediction,
)
from ai_trader.symbols import search_symbols, validate_symbol, get_symbol_names
from ai_trader.ui.table import build_prediction_display_rows

# Store startup result for optional status endpoint
_startup_result: Optional[dict] = None


def _get_prediction_or_404(prediction_id: int):
    """Return prediction dict or raise 404. Use in endpoints that require an existing prediction."""
    pred = get_tracked_prediction(prediction_id)
    if pred is None:
        raise HTTPException(status_code=404, detail="Prediction not found")
    return pred


@asynccontextmanager
async def lifespan(app: FastAPI):
    """On startup: ensure DB, refresh cache, resolve past-due (same as Streamlit first load). Used by React when running npm run dev."""
    global _startup_result
    ensure_db()
    refresh_watchlist_cache()
    result = resolve_past_due_predictions()
    result_log = resolve_past_due_log()
    recompute = recompute_resolved_outcomes()
    _startup_result = {
        "resolved": result["resolved"],
        "unresolvable": len(result["unresolvable"]),
        "resolved_log": result_log["resolved"],
        "outcomes_updated": recompute["updated"],
    }
    yield
    _startup_result = None


app = FastAPI(title="AI Trader API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request/response models
# ---------------------------------------------------------------------------

class CreatePredictionRequest(BaseModel):
    symbol: str
    horizon: str = "1mo"


class WatchlistAddRequest(BaseModel):
    symbol: str


class BestPredictionRequest(BaseModel):
    horizon: str = "1mo"


class BestPredictionTrackRequest(BaseModel):
    """Payload to add one Best Trade suggestion to tracked_predictions (Track button)."""
    symbol: str
    recommendation: str  # "call" or "put"
    confidence: float
    horizon: str
    features: Optional[dict] = None
    feature_set_version: Optional[str] = None


# ---------------------------------------------------------------------------
# Horizons (for create-prediction form)
# ---------------------------------------------------------------------------

@app.get("/api/horizons")
def get_horizons():
    """Return horizon options for the create-prediction dropdown (from single source in db)."""
    return [{"label": label, "value": value} for label, value in HORIZON_OPTIONS]


@app.get("/api/symbols/search")
def get_symbol_search(q: str = "", limit: int = 15):
    """Return ticker symbols matching the query for autocomplete. Empty q returns common symbols."""
    return {"symbols": search_symbols(q or "", limit=min(limit, 25))}


@app.api_route("/api/startup-status", methods=["GET", "HEAD"])
def get_startup_status():
    """Optional: result of startup resolve_past_due; includes db_path. HEAD allowed for wait-on health checks."""
    out = {"db_path": str(DB_PATH)}
    if _startup_result is None:
        out["message"] = "Startup not run or unavailable."
    else:
        out.update(_startup_result)
    return out


# ---------------------------------------------------------------------------
# Predictions (display rows for cards/table)
# ---------------------------------------------------------------------------

@app.get("/api/predictions")
def list_predictions_display():
    """List active predictions as display rows (for cards). Returns rows and symbol_names for row labels."""
    predictions = list_tracked_predictions()
    rows = build_prediction_display_rows(predictions)
    symbols = list({(r.get("symbol") or "").strip().upper() for r in rows if r.get("symbol")})
    symbol_names = get_symbol_names(symbols)
    return {"rows": rows, "symbol_names": symbol_names}


@app.post("/api/predictions")
def post_create_prediction(body: CreatePredictionRequest):
    """Create a prediction; runs synchronously and returns when done."""
    try:
        result = create_prediction(
            (body.symbol or "").strip().upper(),
            horizon=body.horizon or "1mo",
            status_callback=None,
        )
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["message"])
        return {"success": True, "message": result["message"], "result": result.get("result")}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/predictions/{prediction_id}")
def get_prediction_detail(prediction_id: int):
    """Single prediction (for Advanced modal)."""
    return _serialize_prediction(_get_prediction_or_404(prediction_id))


def _serialize_prediction(p: dict) -> dict:
    """Ensure dict is JSON-serializable (dates etc. as strings)."""
    out = dict(p)
    for key in list(out.keys()):
        val = out[key]
        if hasattr(val, "isoformat"):
            out[key] = val.isoformat() if val is not None else None
    return out


@app.get("/api/predictions/{prediction_id}/snapshots")
def get_prediction_snapshots(prediction_id: int):
    """Confidence-over-time by day (Advanced chart) and features_json per day (Advanced Features tab)."""
    rows = get_prediction_snapshots_by_day(prediction_id)
    return rows


@app.post("/api/predictions/{prediction_id}/archive")
def post_archive_prediction(prediction_id: int):
    """Archive a prediction."""
    _get_prediction_or_404(prediction_id)
    archive_prediction(prediction_id)
    return {"ok": True}


@app.delete("/api/predictions/{prediction_id}")
def delete_prediction(prediction_id: int):
    """Remove a prediction (and its snapshots)."""
    _get_prediction_or_404(prediction_id)
    delete_tracked_prediction(prediction_id)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Prices (for Advanced modal chart)
# ---------------------------------------------------------------------------

@app.get("/api/prices/{symbol}")
def get_prices(symbol: str):
    """Cached OHLC for a symbol. Returns list of { date, open, high, low, close, volume }."""
    sym = (symbol or "").strip().upper()
    if not sym:
        raise HTTPException(status_code=400, detail="Symbol required")
    df = get_cached_prices(sym)
    if df is None or df.empty:
        return []
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    df["date"] = df.index.strftime("%Y-%m-%d")
    cols = ["date", "open", "high", "low", "close", "volume"]
    available = [c for c in cols if c in df.columns]
    records = df[available].to_dict(orient="records")
    # Ensure JSON-serializable (replace NaN with None)
    out = []
    for r in records:
        out.append({k: (None if pd.isna(v) else v) for k, v in r.items()})
    return out


# ---------------------------------------------------------------------------
# Archived (Log modal)
# ---------------------------------------------------------------------------

@app.get("/api/archived")
def list_archived(
    page: int = 0,
    page_size: int = 20,
    ticker: Optional[str] = None,
    direction: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_dir: Optional[str] = None,
):
    """List archived predictions with pagination. Sort: ticker, days_left, timeframe, confidence, date. Filter: ticker, direction. Returns tickers for dropdown."""
    offset = max(0, page * page_size)
    rows = list_archived_predictions_paginated(
        limit=page_size,
        offset=offset,
        symbol=ticker,
        direction=direction,
        sort_by=sort_by or "created_at",
        sort_dir=sort_dir or "desc",
    )
    total = count_archived_predictions(symbol=ticker, direction=direction)
    tickers = list_archived_tickers()
    return {
        "items": [_serialize_prediction(p) for p in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "tickers": tickers,
    }


@app.post("/api/archived/{prediction_id}/restore")
def post_restore_archived(prediction_id: int):
    """Restore an archived prediction to the watchlist."""
    _get_prediction_or_404(prediction_id)
    restore_prediction(prediction_id)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Watchlist (Best Trade tab)
# ---------------------------------------------------------------------------

@app.get("/api/watchlist")
def get_watchlist():
    """List symbols in the Best Trade watchlist."""
    symbols = list_watchlist_symbols()
    return {"symbols": symbols}


@app.post("/api/watchlist")
def post_watchlist_add(body: WatchlistAddRequest):
    """Add a symbol to the Best Trade watchlist. Validates symbol; 400 if invalid or duplicate."""
    symbol = (body.symbol or "").strip().upper()
    if not symbol:
        raise HTTPException(status_code=400, detail="Symbol is required.")
    valid, msg = validate_symbol(symbol)
    if not valid:
        raise HTTPException(status_code=400, detail=msg)
    try:
        add_watchlist_symbol(symbol)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, "symbol": symbol}


@app.delete("/api/watchlist/{symbol}")
def delete_watchlist_symbol(symbol: str):
    """Remove a symbol from the Best Trade watchlist. 404 if not in list."""
    removed = remove_watchlist_symbol(symbol)
    if not removed:
        raise HTTPException(status_code=404, detail="Symbol not in watchlist.")
    return {"ok": True}


# ---------------------------------------------------------------------------
# Best Prediction (Best Trade tab: preview per horizon, track one, dashboard)
# ---------------------------------------------------------------------------

# Active horizons for new predictions (2mo/3mo removed; legacy rows may still have them in DB).
ALLOWED_HORIZONS = {value for (_label, value) in HORIZON_OPTIONS}


@app.post("/api/best-prediction/preview")
def post_best_prediction_preview(body: BestPredictionRequest):
    """Return top 3 suggestions for one horizon without writing to DB. Frontend calls once per horizon (1d, 1w, 2w, 1mo) for progressive load."""
    result = get_best_predictions_preview(
        horizon=body.horizon or "1mo",
        top_n=3,
        status_callback=None,
    )
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    rows = result["rows"]
    symbols = list({(r.get("symbol") or "").strip().upper() for r in rows if r.get("symbol")})
    symbol_names = get_symbol_names(symbols)
    return {"rows": rows, "symbol_names": symbol_names}


@app.post("/api/best-prediction/track")
def post_best_prediction_track(body: BestPredictionTrackRequest):
    """Add or update one Best Trade suggestion (Track button). Returns id, display row, and updated (true if existing row was updated)."""
    symbol = (body.symbol or "").strip().upper()
    if not symbol:
        raise HTTPException(status_code=400, detail="Symbol is required.")
    rec = (body.recommendation or "").lower()
    if rec not in ("call", "put"):
        raise HTTPException(status_code=400, detail="recommendation must be 'call' or 'put'.")
    if body.horizon not in ALLOWED_HORIZONS:
        raise HTTPException(status_code=400, detail=f"horizon must be one of: {sorted(ALLOWED_HORIZONS)}.")
    try:
        pid, updated = track_best_trade_prediction(
            symbol,
            rec,
            body.confidence,
            horizon=body.horizon,
            features_dict=body.features,
            feature_set_version=body.feature_set_version,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    pred = get_tracked_prediction(pid)
    rows = build_prediction_display_rows([pred]) if pred else []
    row = rows[0] if rows else None
    return {"id": pid, "row": row, "updated": updated}


@app.get("/api/best-prediction/latest")
def get_best_prediction_latest():
    """Return dashboard for Best Trade Performance (all suggestions from log, excluding excluded). Cards come from sessionStorage + preview."""
    total = count_best_trade_log(include_excluded=False)
    acc = get_accuracy_stats_log(exclude_excluded=True)
    resolved = acc["total_resolved"]
    correct = acc["correct"]
    wrong = resolved - correct
    pending = total - resolved
    dashboard = {
        "total": total,
        "correct": correct,
        "wrong": wrong,
        "pending": pending,
        "accuracy_pct": acc["accuracy_pct"],
    }
    return {"rows": [], "symbol_names": {}, "dashboard": dashboard}


# ---------------------------------------------------------------------------
# Best Trade full log (PROPOSAL-BEST-TRADE-FULL-LOG.md)
# ---------------------------------------------------------------------------

@app.get("/api/best-trade-log")
def get_best_trade_log(
    limit: int = 20,
    offset: int = 0,
    include_excluded: bool = True,
    ticker: Optional[str] = None,
    timeframe: Optional[str] = None,
    direction: Optional[str] = None,
    sort_by: Optional[str] = None,
    sort_dir: Optional[str] = None,
):
    """Paginated list of best_trade_log entries for the View log modal. Sort: ticker, days_left, timeframe, confidence. Filter: ticker, direction. Returns tickers for dropdown."""
    rows = list_best_trade_log(
        limit=limit,
        offset=offset,
        include_excluded=include_excluded,
        symbol=ticker,
        horizon=timeframe,
        direction=direction,
        sort_by=sort_by or "created_at",
        sort_dir=sort_dir or "desc",
    )
    total = count_best_trade_log(
        include_excluded=include_excluded,
        symbol=ticker,
        horizon=timeframe,
        direction=direction,
    )
    tickers = list_best_trade_log_tickers(include_excluded=include_excluded)
    return {"rows": rows, "total": total, "tickers": tickers}


class BestTradeLogExcludeRequest(BaseModel):
    id: int
    excluded: bool


@app.post("/api/best-trade-log/exclude")
def post_best_trade_log_exclude(body: BestTradeLogExcludeRequest):
    """Set excluded_from_training for a log entry (exclude from training / include again)."""
    set_log_entry_excluded(body.id, body.excluded)
    return {"ok": True}


@app.delete("/api/best-trade-log/{log_id}")
def delete_best_trade_log(log_id: int):
    """Permanently remove a best_trade_log entry (same as Delete on Archive modal)."""
    delete_best_trade_log_entry(log_id)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@app.get("/api/analytics")
def get_analytics():
    """Metrics, distribution, accuracy (for Analytics modal). Includes Best Trade–only and All."""
    active = list_tracked_predictions()
    archived = list_archived_predictions()
    all_preds = active + archived
    agg = aggregate_predictions_for_analytics(all_preds)
    accuracy_all = get_accuracy_stats()
    accuracy_best_trade = get_accuracy_stats(source="best_trade")
    accuracy_best_trade_log = get_accuracy_stats_log(exclude_excluded=True)
    accuracy_strike = get_accuracy_stats_strike()
    return {
        "active_count": len(active),
        "archived_count": len(archived),
        "accuracy": accuracy_all,
        "accuracy_all": accuracy_all,
        "accuracy_best_trade": accuracy_best_trade,
        "accuracy_best_trade_log": accuracy_best_trade_log,
        "accuracy_strike": accuracy_strike,
        "by_symbol": agg["by_symbol"],
        "by_horizon": agg["by_horizon"],
        "confidences": agg["confidences"],
    }


@app.get("/api/analytics/accuracy-over-time")
def get_accuracy_over_time(days: int = 90, source: Optional[str] = None):
    """
    Time series of cumulative accuracy for the accuracy-over-time chart.
    Each point = accuracy as of that date (only resolved predictions with end_date < date).
    See ACCURACY-OVER-TIME-PLAN.md.
    """
    if days < 1 or days > 365:
        raise HTTPException(status_code=400, detail="days must be between 1 and 365")
    source_param = None
    use_log = False
    if source is not None:
        if source not in ("all", "best_trade", "best_trade_log"):
            raise HTTPException(status_code=400, detail="source must be 'all', 'best_trade', or 'best_trade_log'")
        if source == "best_trade":
            source_param = "best_trade"
        elif source == "best_trade_log":
            use_log = True
            source_param = None
    end_d = date.today()
    start_d = end_d - timedelta(days=int(days))
    start_str = start_d.strftime("%Y-%m-%d")
    end_str = end_d.strftime("%Y-%m-%d")
    points = get_accuracy_series_log(start_str, end_str) if use_log else get_accuracy_series(start_str, end_str, source=source_param)
    return {"points": points}


# ---------------------------------------------------------------------------
# Refresh & Backfill
# ---------------------------------------------------------------------------

@app.post("/api/refresh")
def post_refresh():
    """Re-fetch data for active symbols, resolve past-due predictions and log entries, and recompute resolved outcomes."""
    predictions = list_tracked_predictions()
    symbols = list({p["symbol"] for p in predictions})
    refresh_data_for_symbols(symbols)
    result = resolve_past_due_predictions()
    result_log = resolve_past_due_log()
    recompute = recompute_resolved_outcomes()
    return {
        "ok": True,
        "resolved": result["resolved"],
        "unresolvable": len(result["unresolvable"]),
        "resolved_log": result_log["resolved"],
        "outcomes_updated": recompute["updated"],
    }


@app.post("/api/backfill")
def post_backfill():
    """Backfill strike (point-in-time), missing snapshot days, then recompute resolved outcomes."""
    strike_result = backfill_strike_for_predictions(status_callback=None)
    result = backfill_predictions_for_missing_days(status_callback=None)
    recompute = recompute_resolved_outcomes()
    return {
        "ok": True,
        "strike_updated": strike_result["updated"],
        "strike_errors": strike_result["errors"],
        "backfilled": result["backfilled"],
        "errors": result["errors"],
        "outcomes_updated": recompute["updated"],
    }
