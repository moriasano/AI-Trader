"""
AI Trader — single entry point. Run with:

    streamlit run app.py

Then open the URL (e.g. http://localhost:8501) in your browser.
"""

import streamlit as st
from ai_trader.data import fetch_historic_prices, get_cached_prices, cache_prices, ensure_db
from ai_trader.symbols import COMMON_SYMBOLS, search_symbols

st.set_page_config(page_title="AI Trader", layout="centered")
ensure_db()

st.title("AI Trader")
st.caption("Phase 1: data layer. Enter a ticker to fetch and view historic prices.")

# Ticker: text input + optional pick from list
col1, col2 = st.columns([2, 1])
with col1:
    ticker_input = st.text_input("Ticker symbol", placeholder="e.g. AAPL, TSLA", key="ticker")
with col2:
    picked = st.selectbox("Or pick", options=[""] + sorted(COMMON_SYMBOLS), key="pick")

symbol = (picked if picked else ticker_input or "").strip().upper()
if not symbol:
    st.info("Enter a ticker above or pick one from the list.")
    st.stop()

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
