"""
Build display rows for the predictions table from tracked predictions.
Uses model and DB; no Streamlit dependency.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List

from ai_trader.db import HORIZON_DAYS, add_prediction_snapshot
from ai_trader.model import get_prediction
from ai_trader.ui.formatting import format_date_range

# Short labels for horizon in table (must match model/db horizons)
HORIZON_DISPLAY = {"1w": "1 wk", "2w": "2 wk", "1mo": "1 mo", "2mo": "2 mo", "3mo": "3 mo"}


def build_prediction_display_rows(predictions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Build a list of row dicts for the Streamlit predictions table.

    For each tracked prediction: resolves end_date, days remaining, fetches
    updated prediction (and records snapshot), computes bubble type/intensity,
    and returns a row dict with display fields.

    Args:
        predictions: List of dicts from list_tracked_predictions() (id, symbol,
            recommendation, confidence, created_at, end_date, horizon, ...).

    Returns:
        List of dicts with keys: id, symbol, Prediction (HTML), Days remaining,
        Initial prediction, Updated prediction, bubble_type, bubble_intensity.
    """
    rows = []
    today = datetime.utcnow().strftime("%Y-%m-%d")

    for p in predictions:
        created = p.get("created_at") or ""
        end_date = p.get("end_date")
        horizon = p.get("horizon") or "1mo"
        if not end_date and created:
            try:
                dt = datetime.strptime(created[:10], "%Y-%m-%d")
                days = HORIZON_DAYS.get(horizon, 30)
                end_dt = dt + timedelta(days=days)
                end_date = end_dt.strftime("%Y-%m-%d")
            except Exception:
                end_date = "—"
        if not end_date:
            end_date = "—"

        try:
            days_remaining = max(
                0,
                (datetime.strptime(end_date, "%Y-%m-%d") - datetime.strptime(today, "%Y-%m-%d")).days,
            )
        except Exception:
            days_remaining = "—"

        date_range_str = (
            format_date_range(created, end_date) if (created and end_date != "—") else "—"
        )
        horizon_label = HORIZON_DISPLAY.get(horizon, horizon)
        prediction_label = (
            f'<div style="font-size: 1.35em; font-weight: 700;">{p["symbol"]}</div>'
            f'<div style="font-size: 0.9em; color: #6c757d;">{date_range_str} · {horizon_label}</div>'
        )
        initial_dir = (p.get("recommendation") or "").lower()
        initial_conf = float(p.get("confidence") or 0)
        initial = f"{p['recommendation'].upper()} {p['confidence']}%"

        updated_result = get_prediction(p["symbol"], horizon=horizon or "1mo")
        if updated_result:
            updated = f"{updated_result['direction'].upper()} {updated_result['confidence']}%"
            updated_dir = (updated_result.get("direction") or "").lower()
            updated_conf = float(updated_result.get("confidence") or 0)
            add_prediction_snapshot(
                p["id"], updated_conf, updated_result.get("direction") or ""
            )
        else:
            updated = "—"
            updated_dir = None
            updated_conf = None

        same_direction = (
            (updated_dir is not None and updated_dir == initial_dir) if initial_dir else None
        )
        delta_pct = abs(updated_conf - initial_conf) if updated_conf is not None else 0

        if updated_dir is None:
            bubble_type, bubble_intensity = "gray", 0.0
        elif same_direction:
            if delta_pct < 1:
                bubble_type, bubble_intensity = "white", 0.0
            else:
                bubble_type = "green"
                bubble_intensity = 0.35 + 0.65 * min(1.0, delta_pct / 12.0)
        else:
            bubble_type, bubble_intensity = "red", 0.3 + 0.7 * (initial_conf / 100.0)

        rows.append({
            "id": p["id"],
            "symbol": p["symbol"],
            "Prediction": prediction_label,
            "Days remaining": days_remaining,
            "Initial prediction": initial,
            "Updated prediction": updated,
            "bubble_type": bubble_type,
            "bubble_intensity": bubble_intensity,
        })

    return rows
