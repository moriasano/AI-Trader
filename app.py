"""
AI Trader — single entry point. Run with:

    streamlit run app.py

Then open the URL (e.g. http://localhost:8501) in your browser.
"""

from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from ai_trader.data import (
    fetch_historic_prices,
    get_cached_prices,
    cache_prices,
    ensure_db,
)
from ai_trader.symbols import search_symbols
from ai_trader.model import get_prediction
from ai_trader.db import (
    HORIZON_DAYS,
    add_tracked_prediction,
    add_prediction_snapshot,
    delete_tracked_prediction,
    get_prediction_snapshots_by_day,
    list_tracked_predictions,
    ensure_db as db_ensure,
)

st.set_page_config(page_title="AI Trader", layout="wide")
ensure_db()
db_ensure()

# --- Startup: refresh cache for all watchlist symbols (once per session) ---
if "cache_refreshed" not in st.session_state:
    predictions = list_tracked_predictions()
    symbols = list({p["symbol"] for p in predictions})
    for sym in symbols:
        df = fetch_historic_prices(sym, period="2y")
        if df is not None and not df.empty:
            cache_prices(sym, df)
    st.session_state["cache_refreshed"] = True

# ---------------------------------------------------------------------------
# 1. Header (menu bar may go here later)
# ---------------------------------------------------------------------------
st.title("AI Trader")
st.divider()

# ---------------------------------------------------------------------------
# 2. Create prediction section (centered, one row: ticker + dropdown + button)
# ---------------------------------------------------------------------------
st.session_state.setdefault("ticker_input", "")


def _on_select():
    st.session_state["ticker_input"] = st.session_state.get("ticker_select", "")


_with_l, col_center, _with_r = st.columns([1, 2, 1])
with col_center:
    st.subheader("Create Prediction")
    # Ticker, suggestions, and button inline to save vertical space (fields are short).
    # TODO: Replace with a single dynamic textbox (integrated dropdown); streamlit-searchbox had install issues.
    _ticker_col, _sugg_col, _btn_col = st.columns([1, 1, 1])
    with _ticker_col:
        st.text_input(
            "Ticker",
            placeholder="e.g. AAPL",
            key="ticker_input",
            label_visibility="collapsed",
        )
    with _sugg_col:
        suggestions = search_symbols(st.session_state.get("ticker_input", ""), limit=12)
        if suggestions:
            st.selectbox(
                "Suggestions",
                options=suggestions,
                key="ticker_select",
                label_visibility="collapsed",
                on_change=_on_select,
            )
    with _btn_col:
        get_clicked = st.button("Get Prediction")
    selected = st.session_state.get("ticker_input", "")

symbol = (selected or "").strip().upper()

if symbol and get_clicked:
    with st.status("Prediction in progress", expanded=True) as status:
        step = st.empty()

        def report(msg: str) -> None:
            step.write(msg)

        # Ensure we have data (fetch if missing)
        cached = get_cached_prices(symbol)
        if cached is None or cached.empty or len(cached) < 180:
            report("Fetching historic data…")
            df = fetch_historic_prices(symbol, period="2y")
            if df is not None and not df.empty:
                cache_prices(symbol, df)
            else:
                status.update(label="Could not fetch data", state="error")
                st.error(f"No data for {symbol}. Check the symbol and try again.")
                st.stop()

        result = get_prediction(symbol, horizon="1mo", status_callback=report)
        if result:
            status.update(label="Done!", state="complete")
            step.write("")
            d = result["direction"]
            c = result["confidence"]
            add_tracked_prediction(symbol, d, c, horizon="1mo")
            st.success(f"**{d.upper()}** — {c}% confidence. Added to watchlist.")
        else:
            status.update(label="Could not get prediction", state="error")
            step.write("")
            st.error(
                f"Not enough data for {symbol}. Need at least 6 months of history."
            )

# --- Predictions table ---
predictions = list_tracked_predictions()

if not predictions:
    st.info("No predictions yet. Enter a ticker above and click **Get prediction** to add one.")
    st.stop()

def _format_date_range(start_iso: str, end_iso: str) -> str:
    """Format as 'Feb 5 2026 to Mar 7 2026'."""
    try:
        start = datetime.strptime(start_iso[:10], "%Y-%m-%d")
        end = datetime.strptime(end_iso[:10], "%Y-%m-%d")
        return f"{start:%b} {start.day} {start:%Y} to {end:%b} {end.day} {end:%Y}"
    except Exception:
        return f"{start_iso} to {end_iso}"


def _bubble_style(bubble_type: str, intensity: float, text: str) -> str:
    """Return CSS for bubble: white (no change), green or red by intensity (0.3–1.0), or gray."""
    pad = "4px 10px"
    radius = "12px"
    if bubble_type == "white":
        return f"background-color: #ffffff; color: #212529; padding: {pad}; border-radius: {radius}; border: 1px solid #dee2e6;"
    if bubble_type == "green":
        # Light green to bright green; dark text on light, white on bright
        t = max(0, min(1, (intensity - 0.3) / 0.7)) if intensity else 0
        r = int(0x0d + (0xd4 - 0x0d) * (1 - t))
        g = int(0x6b + (0xed - 0x6b) * (1 - t))
        b = int(0x0d + (0xda - 0x0d) * (1 - t))
        bg = f"#{r:02x}{g:02x}{b:02x}"
        fg = "#fff" if t > 0.5 else "#155724"
        return f"background-color: {bg}; color: {fg}; padding: {pad}; border-radius: {radius};"
    if bubble_type == "red":
        # Light red to bright red; dark text on light, white on bright
        t = max(0, min(1, (intensity - 0.3) / 0.7)) if intensity else 0
        r = int(0xb7 + (0xf8 - 0xb7) * (1 - t))
        g = int(0x1c + (0xd7 - 0x1c) * (1 - t))
        b = int(0x1c + (0xda - 0x1c) * (1 - t))
        bg = f"#{r:02x}{g:02x}{b:02x}"
        fg = "#fff" if t > 0.5 else "#721c24"
        return f"background-color: {bg}; color: {fg}; padding: {pad}; border-radius: {radius};"
    # gray: no updated prediction
    return f"background-color: #e9ecef; color: #495057; padding: {pad}; border-radius: {radius};"


# Build display table: Prediction (symbol + date range), Days remaining, Initial, Updated (bubble), Action
rows = []
with st.spinner("Loading predictions…"):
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
        today = datetime.utcnow().strftime("%Y-%m-%d")
        try:
            days_remaining = max(0, (datetime.strptime(end_date, "%Y-%m-%d") - datetime.strptime(today, "%Y-%m-%d")).days)
        except Exception:
            days_remaining = "—"
        date_range_str = _format_date_range(created, end_date) if (created and end_date != "—") else "—"
        prediction_label = (
            f'<div style="font-size: 1.35em; font-weight: 700;">{p["symbol"]}</div>'
            f'<div style="font-size: 0.9em; color: #6c757d;">{date_range_str}</div>'
        )
        initial_dir = (p.get("recommendation") or "").lower()
        initial_conf = float(p.get("confidence") or 0)
        initial = f"{p['recommendation'].upper()} {p['confidence']}%"
        updated_result = get_prediction(p["symbol"], horizon=horizon or "1mo")
        if updated_result:
            updated = f"{updated_result['direction'].upper()} {updated_result['confidence']}%"
            updated_dir = (updated_result.get("direction") or "").lower()
            updated_conf = float(updated_result.get("confidence") or 0)
            add_prediction_snapshot(p["id"], updated_conf, updated_result.get("direction") or "")
        else:
            updated = "—"
            updated_dir = None
            updated_conf = None
        same_direction = (updated_dir is not None and updated_dir == initial_dir) if initial_dir else None
        delta_pct = abs(updated_conf - initial_conf) if updated_conf is not None else 0
        # Bubble: white = negligible change (<1%), green = same direction (intensity by size of change), red = opposite
        if updated_dir is None:
            bubble_type, bubble_intensity = "gray", 0.0
        elif same_direction:
            if delta_pct < 1:
                bubble_type, bubble_intensity = "white", 0.0
            else:
                # 5% change = subtle green; ~12%+ = bright green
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

df_display = pd.DataFrame(rows)
detail_symbol = st.session_state.get("detail_symbol")


@st.dialog("Prediction detail", width="large")
def show_detail(sym: str, prediction_id: int = None):
    st.subheader(sym)
    cached = get_cached_prices(sym)
    if cached is not None and not cached.empty:
        close_col = "close" if "close" in cached.columns else "Close"
        if close_col in cached.columns:
            st.line_chart(cached[[close_col]].tail(120))
        with st.expander("OHLC data"):
            st.dataframe(cached.tail(60), use_container_width=True)
    else:
        st.info("No cached data for this symbol.")
    # Confidence over time: avg confidence per day (from each time we recalculated)
    if prediction_id is not None:
        by_day = get_prediction_snapshots_by_day(prediction_id)
        if by_day:
            df_conf = pd.DataFrame(by_day)
            df_conf["day"] = pd.to_datetime(df_conf["day"])
            df_conf = df_conf.set_index("day").sort_index()
            st.subheader("Updated prediction over time")
            st.caption("Average confidence per day (each time you refresh or load the page).")
            st.line_chart(df_conf[["avg_confidence"]].rename(columns={"avg_confidence": "Avg confidence %"}))
        else:
            st.caption("No history yet. Refresh or load the page to record confidence over time.")
    if st.button("Close"):
        for key in ("detail_id", "detail_symbol"):
            st.session_state.pop(key, None)
        st.rerun()


# ---------------------------------------------------------------------------
# 3. Predictions table
# ---------------------------------------------------------------------------
# Slightly reduce column gap so Action buttons (Advanced | Remove) sit next to each other.
st.markdown(
    """<style> [data-testid="column"] { padding-left: 0.25rem !important; padding-right: 0.25rem !important; } </style>""",
    unsafe_allow_html=True,
)
# Set to True to show a "Predictions" section label above the table (uses vertical space).
_SHOW_TABLE_SECTION_LABEL = False
if _SHOW_TABLE_SECTION_LABEL:
    st.subheader("Predictions")

# Header row: Prediction (symbol + date range), Days remaining, Initial, Updated (bubble), Action
_h1, _h2, _h3, _h4, _h5 = st.columns([2.5, 0.8, 1.5, 1.5, 1.2])
with _h1:
    st.markdown("**Prediction**")
with _h2:
    st.markdown("**Days left**")
with _h3:
    st.markdown("**Initial**")
with _h4:
    st.markdown("**Updated**")
with _h5:
    st.markdown("**Action**")
# Reduce gap between header labels and the divider (Streamlit adds large block spacing by default).
st.markdown("<div style='margin-top:-1rem; margin-bottom:-0.25rem; line-height:0;'></div>", unsafe_allow_html=True)
st.divider()
for i, r in df_display.iterrows():
    row_id = r["id"]
    sym = r["symbol"]
    updated_text = r["Updated prediction"]
    bubble_css = _bubble_style(r["bubble_type"], r["bubble_intensity"], updated_text)
    with st.container():
        c1, c2, c3, c4, c5 = st.columns([2.5, 0.8, 1.5, 1.5, 1.2])
        with c1:
            st.markdown(r["Prediction"], unsafe_allow_html=True)
        with c2:
            st.write(r["Days remaining"])
        with c3:
            st.write(r["Initial prediction"])
        with c4:
            st.markdown(f'<span style="{bubble_css}">{updated_text}</span>', unsafe_allow_html=True)
        with c5:
            # Buttons adjacent (minimal gap); use narrow columns so they sit next to each other
            _adv_col, _rem_col = st.columns([1, 1])
            with _adv_col:
                if st.button("Advanced", key=f"view_{row_id}", type="secondary"):
                    st.session_state["detail_id"] = int(row_id)
                    st.session_state["detail_symbol"] = sym
                    st.rerun()
            with _rem_col:
                if st.button("Remove", key=f"remove_{row_id}", type="secondary"):
                    delete_tracked_prediction(int(row_id))
                    st.rerun()
    st.divider()

# ---------------------------------------------------------------------------
# 4. Footer (centered Refresh button; menu/other actions may go here later)
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
_foot_l, col_foot_center, _foot_r = st.columns([1, 1, 1])
with col_foot_center:
    # Nested columns so the button is centered within the middle third of the page
    _fl, _fc, _fr = st.columns([1, 1, 1])
    with _fc:
        if st.button("Refresh", key="refresh_predictions", help="Re-fetch data and recalculate Updated predictions"):
            symbols = list({p["symbol"] for p in predictions})
            with st.spinner("Refreshing data and recalculating…"):
                for sym in symbols:
                    df = fetch_historic_prices(sym, period="2y")
                    if df is not None and not df.empty:
                        cache_prices(sym, df)
            st.rerun()

if detail_symbol:
    detail_id = st.session_state.get("detail_id")
    show_detail(detail_symbol, detail_id)
