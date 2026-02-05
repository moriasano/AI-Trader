"""
Fetch historic OHLCV data from Yahoo Finance via yfinance.
"""

import pandas as pd
import yfinance as yf
from typing import Optional


def fetch_historic_prices(
    symbol: str,
    period: str = "2y",
) -> Optional[pd.DataFrame]:
    """
    Download historic price data for a single ticker from Yahoo Finance.

    Args:
        symbol: Ticker symbol (e.g. AAPL, MSFT).
        period: yfinance period: 1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y.

    Returns:
        DataFrame with columns Open, High, Low, Close, Volume and DatetimeIndex,
        or None if symbol invalid or fetch failed.
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None
    try:
        ticker = yf.Ticker(symbol)
        df = ticker.history(period=period)
        if df is None or df.empty:
            return None
        return df
    except Exception:
        return None
