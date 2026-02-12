"""
Build display rows for the predictions table from tracked predictions.
Uses model and DB; no Streamlit dependency.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from ai_trader.data import get_cached_prices
from ai_trader.db import HORIZON_DAYS, HORIZON_DISPLAY_SHORT, add_prediction_snapshot
from ai_trader.model import get_prediction
from ai_trader.dates import trading_days_remaining
from ai_trader.model.labels import remaining_trading_days_to_horizon
from ai_trader.strike import compute_predicted_strike
from ai_trader.ui.formatting import format_date_range

# Short labels from single source (ai_trader.db)
HORIZON_DISPLAY = HORIZON_DISPLAY_SHORT


def _format_strike_display(suggested_strike: Optional[float]) -> str:
    """Format suggested_strike for display: '$150' or '$150.5'; '—' when missing. See HANDOFF-STRIKE."""
    if suggested_strike is None:
        return "—"
    s = float(suggested_strike)
    if s != s:  # NaN
        return "—"
    return f"${int(s)}" if s == int(s) else f"${s:.2f}"


def _format_starting_price_display(price: Optional[float]) -> str:
    """Format raw price at prediction time for Entry line: always 2 decimals (e.g. $203.73, $204.00)."""
    if price is None:
        return "—"
    s = float(price)
    if s != s or s <= 0:  # NaN or invalid
        return "—"
    return f"${s:.2f}"


def _format_strike_direction_confidence(strike_display: str, direction: str, confidence: float) -> str:
    """Format as '$X PUT/CALL N%' for Initial/Updated line. strike_display is from _format_strike_display."""
    dir_upper = (direction or "call").upper()
    return f"{strike_display} {dir_upper} {confidence}%"


def build_prediction_display_rows(predictions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Build a list of row dicts for the predictions table (Streamlit) or card list (API/React).

    For each tracked prediction: resolves end_date, days remaining, fetches
    updated prediction (and records snapshot), computes bubble type/intensity,
    and returns a row dict with display fields.

    Args:
        predictions: List of dicts from list_tracked_predictions() (id, symbol,
            recommendation, confidence, created_at, end_date, horizon, ...).

    Returns:
        List of dicts with keys: id, symbol, Prediction (HTML), Days remaining,
        strike_display ($X or —), Initial prediction, Updated prediction (format $X PUT/CALL N%),
        Result (✓/✗/—/""), bubble_type, bubble_intensity.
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
            days_remaining = (
                trading_days_remaining(today, end_date)
                if end_date != "—"
                else 0
            )
        except Exception:
            days_remaining = 0
        # Resolved predictions always show 0 trading days left (frontend will display "Resolved")
        if p.get("resolved_at") and p.get("outcome") is not None:
            days_remaining = 0

        date_range_str = (
            format_date_range(created, end_date) if (created and end_date != "—") else "—"
        )
        horizon_label = HORIZON_DISPLAY.get(horizon, horizon)
        prediction_label = (
            f'<div>'
            f'<span style="font-size: 1.35em; font-weight: 700;">{p["symbol"]}</span>'
            f'<span style="font-size: 0.9em; color: #6c757d; margin-left: 0.35em;">{horizon_label}</span>'
            f'</div>'
            f'<div style="font-size: 0.9em; color: #6c757d;">{date_range_str}</div>'
        )
        initial_dir = (p.get("recommendation") or "").lower()
        initial_conf = float(p.get("confidence") or 0)
        strike_display = _format_strike_display(p.get("suggested_strike"))
        initial = _format_strike_direction_confidence(
            strike_display, p.get("recommendation") or "call", initial_conf
        )
        starting_price_display = _format_starting_price_display(p.get("starting_price"))

        # Today's Update = new prediction from TODAY for the same expiry (remaining trading days).
        # Strike from today's close; direction/confidence from model at nearest supported horizon (Option B).
        # When 0 trading days left we skip update (effectively resolved / no more runs).
        updated_result = None
        if days_remaining > 0:
            mapped_horizon = remaining_trading_days_to_horizon(days_remaining)
            updated_result = get_prediction(p["symbol"], horizon=mapped_horizon)
        if updated_result:
            updated_dir = (updated_result.get("direction") or "call").lower()
            updated_conf = float(updated_result.get("confidence") or 0)
            # Today's close as anchor for updated strike (same expiry, shorter horizon)
            today_close = None
            df = get_cached_prices((p.get("symbol") or "").strip().upper())
            if df is not None and not df.empty:
                close_col = "close" if "close" in df.columns else "Close"
                if close_col in df.columns:
                    today_close = float(df.iloc[-1][close_col])
            updated_strike = None
            if today_close is not None and today_close > 0:
                try:
                    updated_strike = compute_predicted_strike(
                        today_close,
                        updated_dir,
                        mapped_horizon,
                        p["symbol"],
                        prices_df=None,
                        forward_days=days_remaining,
                    )
                except (TypeError, ValueError):
                    pass
            if updated_strike is None:
                updated_strike = updated_result.get("suggested_strike")
            updated_strike_display = _format_strike_display(updated_strike)
            updated = _format_strike_direction_confidence(
                updated_strike_display,
                updated_result.get("direction") or "call",
                updated_conf,
            )
            add_prediction_snapshot(
                p["id"],
                updated_conf,
                updated_result.get("direction") or "",
                features_dict=updated_result.get("features"),
                feature_set_version=updated_result.get("feature_set_version"),
                suggested_strike=updated_strike,
            )
        else:
            updated = "—"
            updated_dir = None
            updated_conf = None

        # Score on [-1, 1]: PUT = negative (e.g. -0.7), CALL = positive (e.g. 0.65).
        # Green = more confident in *original* prediction. Red = less confident, or flip.
        # We never change the original; color is always relative to it.
        if updated_dir is None or updated_conf is None:
            bubble_type, bubble_intensity = "gray", 0.0
        else:
            sign = 1 if (initial_dir or "").lower() == "call" else -1
            initial_score = (initial_conf / 100.0) * sign  # call: +, put: -
            updated_sign = 1 if (updated_dir or "").lower() == "call" else -1
            updated_score = (updated_conf / 100.0) * updated_sign
            # Positive = moved further in direction of original (more confident in original).
            alignment_delta = (updated_score - initial_score) * sign
            if abs(alignment_delta) < 0.01:
                bubble_type, bubble_intensity = "white", 0.0
            elif alignment_delta > 0:
                bubble_type = "green"  # more confident in original
                bubble_intensity = 0.35 + 0.65 * min(1.0, alignment_delta / 0.5)
            else:
                bubble_type = "red"  # less confident in original, or flipped
                bubble_intensity = 0.35 + 0.65 * min(1.0, abs(alignment_delta) / 0.5)

        # Result: ✓/✗ when resolved; "—" when end_date passed but unresolved; else ""
        if p.get("resolved_at") is not None and p.get("outcome") is not None:
            result_display = "✓" if p["outcome"] == 1 else "✗"
        elif end_date != "—" and end_date < today:
            result_display = "—"  # past due but not resolved (e.g. missing data)
        else:
            result_display = ""

        # suggested_strike (numeric), end_close, outcome for ResolvedPredictionCard; null for active.
        try:
            suggested_strike_num = float(p["suggested_strike"]) if p.get("suggested_strike") is not None else None
        except (TypeError, ValueError):
            suggested_strike_num = None
        try:
            end_close_num = float(p["end_close"]) if p.get("end_close") is not None else None
        except (TypeError, ValueError):
            end_close_num = None
        rows.append({
            "id": p["id"],
            "symbol": p["symbol"],
            "end_date": end_date,
            "Days remaining": days_remaining,
            "horizon_label": horizon_label,
            "date_range_short": date_range_str,
            "Prediction": prediction_label,
            "strike_display": strike_display,
            "starting_price_display": starting_price_display,
            "Initial prediction": initial,
            "Updated prediction": updated,
            "Result": result_display,
            "bubble_type": bubble_type,
            "bubble_intensity": bubble_intensity,
            "updated_confidence": updated_conf if updated_conf is not None else None,
            "horizon": horizon,
            "created_at": (created[:10] if created else None),
            "source": p.get("source") or "manual",
            "recommendation": (p.get("recommendation") or "call").lower(),
            "suggested_strike": suggested_strike_num,
            "end_close": end_close_num,
            "outcome": p.get("outcome"),
        })

    return rows


def build_synthetic_display_row(
    symbol: str,
    recommendation: str,
    confidence: float,
    horizon: str,
    features: Optional[Dict[str, Any]] = None,
    feature_set_version: Optional[str] = None,
    suggested_strike: Optional[float] = None,
    starting_price: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Build a single display row for a Best Trade preview (no DB row, no updated prediction).

    Used when returning top-3 suggestions per horizon without adding to tracked_predictions.
    Caller can attach the same recommendation/horizon/confidence/features/feature_set_version
    for the Track API. Returns display shape compatible with PredictionCard plus those fields.
    When suggested_strike is provided (e.g. from compute_starting_price_and_strike at preview time),
    strike line and Initial use that value; otherwise "—" / "$— PUT/CALL N%".

    Args:
        symbol: Ticker symbol.
        recommendation: "call" or "put" (direction from get_prediction).
        confidence: Confidence 0–100.
        horizon: e.g. "1w", "1mo".
        features: Optional feature dict for Track.
        feature_set_version: Optional version for Track.
        suggested_strike: Optional strike for display (e.g. computed at preview with today's price).

    Returns:
        Dict with id=0, display fields (strike_display, end_date, Days remaining, horizon_label,
        date_range_short, Initial prediction, Updated prediction "—", Result "", bubble white), and
        recommendation, horizon, confidence, features, feature_set_version for Track.
    """
    today = datetime.utcnow().strftime("%Y-%m-%d")
    days = HORIZON_DAYS.get(horizon, 30)
    end_dt = datetime.utcnow() + timedelta(days=days)
    end_date = end_dt.strftime("%Y-%m-%d")
    created = today
    try:
        days_remaining = trading_days_remaining(today, end_date)
    except Exception:
        days_remaining = 0
    date_range_str = format_date_range(created, end_date)
    horizon_label = HORIZON_DISPLAY.get(horizon, horizon)
    strike_display = _format_strike_display(suggested_strike)
    starting_price_display = _format_starting_price_display(starting_price)
    initial = _format_strike_direction_confidence(
        strike_display, recommendation or "call", float(confidence)
    )
    return {
        "id": 0,
        "symbol": symbol,
        "end_date": end_date,
        "Days remaining": days_remaining,
        "horizon_label": horizon_label,
        "date_range_short": date_range_str,
        "strike_display": strike_display,
        "starting_price_display": starting_price_display,
        "Initial prediction": initial,
        "Updated prediction": "—",
        "Result": "",
        "bubble_type": "white",
        "bubble_intensity": 0.0,
        "recommendation": (recommendation or "call").lower(),
        "horizon": horizon,
        "confidence": float(confidence),
        "features": features,
        "feature_set_version": feature_set_version,
        "updated_confidence": float(confidence),
        "created_at": created,
        "source": "best_trade",
        "starting_price": starting_price,
        "suggested_strike": suggested_strike,
    }
