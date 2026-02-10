"""
AI Trader REST API. Run with: uvicorn api.main:app --reload --port 8000
All business logic lives in ai_trader; this module is a thin HTTP layer.
"""

from contextlib import asynccontextmanager
from typing import Any, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ai_trader.data import ensure_db, get_cached_prices
from ai_trader.db import (
    DB_PATH,
    HORIZON_OPTIONS,
    archive_prediction,
    delete_tracked_prediction,
    get_accuracy_stats,
    get_prediction_snapshots_by_day,
    get_tracked_prediction,
    list_archived_predictions,
    list_tracked_predictions,
    restore_prediction,
)
from ai_trader.app_logic import (
    aggregate_predictions_for_analytics,
    refresh_watchlist_cache,
    create_prediction,
    refresh_data_for_symbols,
    resolve_past_due_predictions,
    backfill_predictions_for_missing_days,
)
from ai_trader.symbols import search_symbols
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
    _startup_result = {"resolved": result["resolved"], "unresolvable": len(result["unresolvable"])}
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
    from ai_trader.symbols import get_symbol_names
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
    """Confidence-over-time by day (for Advanced modal chart)."""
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
def list_archived(page: int = 0, page_size: int = 20):
    """List archived predictions with pagination."""
    all_archived = list_archived_predictions()
    total = len(all_archived)
    start = max(0, page * page_size)
    chunk = all_archived[start : start + page_size]
    return {
        "items": [_serialize_prediction(p) for p in chunk],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.post("/api/archived/{prediction_id}/restore")
def post_restore_archived(prediction_id: int):
    """Restore an archived prediction to the watchlist."""
    _get_prediction_or_404(prediction_id)
    restore_prediction(prediction_id)
    return {"ok": True}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@app.get("/api/analytics")
def get_analytics():
    """Metrics, distribution, accuracy (for Analytics modal)."""
    active = list_tracked_predictions()
    archived = list_archived_predictions()
    all_preds = active + archived
    agg = aggregate_predictions_for_analytics(all_preds)
    return {
        "active_count": len(active),
        "archived_count": len(archived),
        "accuracy": get_accuracy_stats(),
        "by_symbol": agg["by_symbol"],
        "by_horizon": agg["by_horizon"],
        "confidences": agg["confidences"],
    }


# ---------------------------------------------------------------------------
# Refresh & Backfill
# ---------------------------------------------------------------------------

@app.post("/api/refresh")
def post_refresh():
    """Re-fetch data for active symbols and resolve past-due predictions."""
    predictions = list_tracked_predictions()
    symbols = list({p["symbol"] for p in predictions})
    refresh_data_for_symbols(symbols)
    result = resolve_past_due_predictions()
    return {"ok": True, "resolved": result["resolved"], "unresolvable": len(result["unresolvable"])}


@app.post("/api/backfill")
def post_backfill():
    """Backfill missing snapshot days for all tracked predictions."""
    result = backfill_predictions_for_missing_days(status_callback=None)
    return {
        "ok": True,
        "backfilled": result["backfilled"],
        "errors": result["errors"],
    }
