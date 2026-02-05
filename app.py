"""
AI Trader — single entry point. Run with:

    streamlit run app.py

Then open the URL (e.g. http://localhost:8501) in your browser.
"""

import streamlit as st
from ai_trader.data import fetch_historic_prices, get_cached_prices, cache_prices, ensure_db
from ai_trader.symbols import search_symbols
from ai_trader.model import get_prediction

st.set_page_config(page_title="AI Trader", layout="centered")
ensure_db()

st.title("AI Trader")
st.caption("Phase 2: data + prediction. Enter a ticker to fetch data and get put/call + confidence.")

# Single text field with dropdown autocomplete: type to filter, or pick a suggestion
st.session_state.setdefault("ticker_input", "")


def _on_select():
    st.session_state["ticker_input"] = st.session_state.get("ticker_select", "")


ticker_input = st.text_input(
    "Ticker symbol",
    placeholder="e.g. AAPL, TSLA — type to see suggestions",
    key="ticker_input",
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

symbol = (st.session_state.get("ticker_input", "") or "").strip().upper()
if not symbol:
    st.info("Enter a ticker above; suggestions appear as you type.")
    st.stop()

# --- Get prediction (Phase 2) ---
if st.button("Get prediction"):
    with st.status("Prediction in progress", expanded=True) as status:
        step = st.empty()
        def report(msg: str) -> None:
            step.write(msg)
        result = get_prediction(symbol, horizon="1mo", status_callback=report)
        if result:
            status.update(label="Done!", state="complete")
            step.write("")
            d = result["direction"]
            c = result["confidence"]
            st.success(f"**{d.upper()}** — {c}% confidence (1‑month horizon)")
        else:
            status.update(label="Could not get prediction", state="error")
            step.write("")
            st.error(
                f"Not enough data for {symbol}. Need at least 6 months of history. "
                "Click **Fetch data** first, then try again."
            )

st.divider()

if st.button("Fetch data"):
    with st.spinner("Fetching..."):
        df = fetch_historic_prices(symbol, period="2y")
    if df is None or df.empty:
        st.error(f"No data for {symbol}. Check the symbol and try again.")
    else:
        cache_prices(symbol, df)
        st.success(f"Fetched {len(df)} rows for {symbol}.")
        st.dataframe(df.tail(20), use_container_width=True)
        st.line_chart(df[["Close"]].tail(60) if "Close" in df.columns else df.iloc[:, 0])
else:
    cached = get_cached_prices(symbol)
    if cached is not None and not cached.empty:
        st.success(f"Cached data for {symbol} ({len(cached)} rows).")
        st.dataframe(cached.tail(20), use_container_width=True)
        close_col = "close" if "close" in cached.columns else "Close"
        if close_col in cached.columns:
            st.line_chart(cached[[close_col]].tail(60))
    else:
        st.info(f"No cached data for {symbol}. Click **Fetch data** to load.")
