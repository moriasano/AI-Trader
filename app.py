"""
AI Trader — Streamlit entry point. Run with:

    streamlit run app.py

Then open the URL (e.g. http://localhost:8501) in your browser.
Business logic lives in ai_trader (app_logic, ui).
"""

import pandas as pd
import streamlit as st

from ai_trader.data import ensure_db, get_cached_prices
from ai_trader.db import (
    delete_tracked_prediction,
    get_prediction_snapshots_by_day,
    list_tracked_predictions,
    ensure_db as db_ensure,
)
from ai_trader.symbols import search_symbols
from ai_trader.app_logic import refresh_watchlist_cache, create_prediction, refresh_data_for_symbols
from ai_trader.ui import bubble_style, build_prediction_display_rows

st.set_page_config(page_title="AI Trader", layout="wide")
ensure_db()
db_ensure()

# Startup: refresh cache for all watchlist symbols (once per session)
if "cache_refreshed" not in st.session_state:
    refresh_watchlist_cache()
    st.session_state["cache_refreshed"] = True

# ---------------------------------------------------------------------------
# 1. Header
# ---------------------------------------------------------------------------
st.title("AI Trader")
st.divider()

# ---------------------------------------------------------------------------
# 2. Create prediction section
# ---------------------------------------------------------------------------
st.session_state.setdefault("ticker_input", "")


def _on_select():
    st.session_state["ticker_input"] = st.session_state.get("ticker_select", "")


# Supported prediction horizons (value stored in DB and used by model)
HORIZON_OPTIONS = [
    ("1 week", "1w"),
    ("2 weeks", "2w"),
    ("1 month", "1mo"),
    ("2 months", "2mo"),
    ("3 months", "3mo"),
]

_with_l, col_center, _with_r = st.columns([1, 2, 1])
with col_center:
    st.subheader("Create Prediction")
    # TODO: Replace with a single dynamic textbox (integrated dropdown); streamlit-searchbox had install issues.
    _ticker_col, _sugg_col, _horizon_col, _btn_col = st.columns([1, 1, 1, 1])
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
    with _horizon_col:
        st.selectbox(
            "Timeframe",
            range(len(HORIZON_OPTIONS)),
            format_func=lambda i: HORIZON_OPTIONS[i][0],
            label_visibility="collapsed",
            key="horizon_select",
        )
    with _btn_col:
        get_clicked = st.button("Get Prediction")

# Resolve horizon from session (default index 2 = "1 month") so it's always defined when button is used
_horizon_idx = st.session_state.get("horizon_select", 2)
_horizon_idx = max(0, min(int(_horizon_idx), len(HORIZON_OPTIONS) - 1))
selected_horizon = HORIZON_OPTIONS[_horizon_idx][1]

selected = st.session_state.get("ticker_input", "")

# Show success message from previous run (after rerun following add)
_last_msg = st.session_state.pop("last_prediction_message", None)
if _last_msg:
    st.success(_last_msg)

symbol = (selected or "").strip().upper()

if symbol and get_clicked:
    with st.status("Prediction in progress", expanded=True) as status:
        step = st.empty()

        def report(msg: str) -> None:
            step.write(msg)

        out = create_prediction(symbol, horizon=selected_horizon, status_callback=report)
        if out["success"]:
            status.update(label="Done!", state="complete")
            step.write("")
            st.session_state["last_prediction_message"] = out["message"]
            st.rerun()
        else:
            status.update(label="Could not get prediction", state="error")
            step.write("")
            st.error(out["message"])

# ---------------------------------------------------------------------------
# 3. Predictions table
# ---------------------------------------------------------------------------
predictions = list_tracked_predictions()

if not predictions:
    st.info("No predictions yet. Enter a ticker above and click **Get prediction** to add one.")
    st.stop()

rows = build_prediction_display_rows(predictions)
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


st.markdown(
    """<style> [data-testid="column"] { padding-left: 0.25rem !important; padding-right: 0.25rem !important; } </style>""",
    unsafe_allow_html=True,
)
_SHOW_TABLE_SECTION_LABEL = False
if _SHOW_TABLE_SECTION_LABEL:
    st.subheader("Predictions")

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
st.markdown("<div style='margin-top:-1rem; margin-bottom:-0.25rem; line-height:0;'></div>", unsafe_allow_html=True)
st.divider()

for i, r in df_display.iterrows():
    row_id = r["id"]
    sym = r["symbol"]
    updated_text = r["Updated prediction"]
    bubble_css = bubble_style(r["bubble_type"], r["bubble_intensity"], updated_text)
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
# 4. Footer
# ---------------------------------------------------------------------------
st.markdown("<br>", unsafe_allow_html=True)
_foot_l, col_foot_center, _foot_r = st.columns([1, 1, 1])
with col_foot_center:
    _fl, _fc, _fr = st.columns([1, 1, 1])
    with _fc:
        if st.button("Refresh", key="refresh_predictions", help="Re-fetch data and recalculate Updated predictions"):
            symbols = list({p["symbol"] for p in predictions})
            with st.spinner("Refreshing data and recalculating…"):
                refresh_data_for_symbols(symbols)
            st.rerun()

if detail_symbol:
    detail_id = st.session_state.get("detail_id")
    show_detail(detail_symbol, detail_id)
