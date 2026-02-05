"""
Local storage: SQLite cache for price data and schema for tracked predictions.
"""

import sqlite3
from typing import Optional

import pandas as pd

from ai_trader.db import get_connection, ensure_schema, ensure_db

# yfinance-style column names -> lowercase for DB/code
OHLCV_COLUMN_RENAME = {"Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"}


def ensure_db() -> None:
    """Ensure the local DB file and schema exist. Idempotent."""
    from ai_trader.db import ensure_db as _ensure_db
    _ensure_db()


def get_cached_prices(symbol: str) -> Optional[pd.DataFrame]:
    """
    Read cached historic prices for a symbol from local SQLite.
    Returns DataFrame with DatetimeIndex and OHLCV columns, or None if not cached.
    """
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return None
    conn = get_connection()
    try:
        df = pd.read_sql(
            "SELECT date, open, high, low, close, volume FROM price_cache WHERE symbol = ? ORDER BY date",
            conn,
            params=(symbol,),
            index_col="date",
            parse_dates=["date"],
        )
        if df.empty:
            return None
        return df
    finally:
        conn.close()


def _save_prices(symbol: str, df: pd.DataFrame) -> None:
    """Write a DataFrame of OHLCV into price_cache. Uses INSERT OR REPLACE for idempotent cache updates."""
    if df is None or df.empty:
        return
    sym = symbol.strip().upper()
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    df["date"] = df.index.strftime("%Y-%m-%d")
    df["symbol"] = sym
    df = df.rename(columns=OHLCV_COLUMN_RENAME)
    cols = ["symbol", "date", "open", "high", "low", "close", "volume"]
    available = [c for c in cols if c in df.columns]
    if not available:
        return
    conn = get_connection()
    try:
        ensure_schema(conn)
        cur = conn.cursor()
        for _, row in df[available].iterrows():
            cur.execute(
                "INSERT OR REPLACE INTO price_cache (symbol, date, open, high, low, close, volume) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (row["symbol"], row["date"], row.get("open"), row.get("high"), row.get("low"), row.get("close"), row.get("volume")),
            )
        conn.commit()
    finally:
        conn.close()


def cache_prices(symbol: str, df: pd.DataFrame) -> None:
    """
    Cache historic prices for a symbol into local SQLite.
    Idempotent: appends rows; duplicate (symbol, date) may conflict (handled).
    """
    if df is None or df.empty:
        return
    _save_prices(symbol, df)
