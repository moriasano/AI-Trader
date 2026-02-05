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

# --- Compact ticker bar at top ---
# TODO: Replace with a single dynamic textbox — one input with integrated dropdown that updates
# in real time as the user types (not separate text_input + selectbox). streamlit-searchbox
# was tried but caused install issues; revisit or use a custom component later.
st.title("AI Trader")

st.session_state.setdefault("ticker_input", "")


def _on_select():
    st.session_state["ticker_input"] = st.session_state.get("ticker_select", "")


with st.container():
    col_ticker, _ = st.columns([1, 5])
    with col_ticker:
        st.text_input(
            "Ticker",
            placeholder="Type symbol (e.g. AAPL)",
            key="ticker_input",
            label_visibility="collapsed",
        )
        suggestions = search_symbols(st.session_state.get("ticker_input", ""), limit=12)
        if suggestions:
            st.selectbox(
                "Suggestions",
                options=suggestions,
                key="ticker_select",
                label_visibility="collapsed",
                on_change=_on_select,
            )
        selected = st.session_state.get("ticker_input", "")

symbol = (selected or "").strip().upper()

# --- Get prediction: fetch if needed, predict, auto-add to watchlist ---
if symbol and st.button("Get prediction"):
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

# --- Watchlist table ---
predictions = list_tracked_predictions()

if not predictions:
    st.info("No predictions yet. Enter a ticker above and click **Get prediction** to add one.")
    st.stop()

# Build display table: Symbol, End date, Days remaining, Initial prediction, Updated prediction
# Compute days_remaining and fetch updated prediction per row (can be slow; we show a spinner)
rows = []
with st.spinner("Loading watchlist…"):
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
        initial = f"{p['recommendation'].upper()} {p['confidence']}%"
        updated_result = get_prediction(p["symbol"], horizon=horizon or "1mo")
        if updated_result:
            updated = f"{updated_result['direction'].upper()} {updated_result['confidence']}%"
        else:
            updated = "—"
        rows.append({
            "id": p["id"],
            "symbol": p["symbol"],
            "End date": end_date,
            "Days remaining": days_remaining,
            "Initial prediction": initial,
            "Updated prediction": updated,
        })

df_display = pd.DataFrame(rows)
detail_symbol = st.session_state.get("detail_symbol")


@st.dialog("Prediction detail", width="large")
def show_detail(sym: str):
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
    if st.button("Close"):
        for key in ("detail_id", "detail_symbol"):
            st.session_state.pop(key, None)
        st.rerun()


# Render table: we need to show df_show but also have a way to click View per row
# Streamlit doesn't let us embed buttons inside dataframe. So: render rows manually with columns
st.subheader("Watchlist")
for i, r in df_display.iterrows():
    row_id = r["id"]
    sym = r["symbol"]
    with st.container():
        c1, c2, c3, c4, c5, c6 = st.columns([1, 1, 1, 2, 2, 1])
        with c1:
            st.write(f"**{sym}**")
        with c2:
            st.write(r["End date"])
        with c3:
            st.write(r["Days remaining"])
        with c4:
            st.write(r["Initial prediction"])
        with c5:
            st.write(r["Updated prediction"])
        with c6:
            if st.button("View", key=f"view_{row_id}", type="secondary"):
                st.session_state["detail_id"] = int(row_id)
                st.session_state["detail_symbol"] = sym
                st.rerun()
    st.divider()

if detail_symbol:
    show_detail(detail_symbol)
