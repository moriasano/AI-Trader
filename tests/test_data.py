"""
Bare-bones tests for fetch and store. Fetch test may hit the network.
"""

import pandas as pd
import pytest
from ai_trader.data import fetch_historic_prices, get_cached_prices, cache_prices, ensure_db


def test_fetch_returns_none_for_empty_symbol():
    assert fetch_historic_prices("") is None
    assert fetch_historic_prices("   ") is None


def test_fetch_returns_dataframe_for_valid_symbol():
    df = fetch_historic_prices("AAPL", period="5d")
    if df is None:
        pytest.skip("Network or Yahoo unavailable")
    assert isinstance(df, pd.DataFrame)
    assert not df.empty
    assert "Close" in df.columns or "close" in df.columns


def test_get_cached_empty_returns_none(temp_db):
    ensure_db()
    assert get_cached_prices("NONEXISTENT") is None
    assert get_cached_prices("") is None


def test_cache_and_get(temp_db):
    ensure_db()
    df = pd.DataFrame(
        {"open": [100], "high": [101], "low": [99], "close": [100.5], "volume": [1_000_000]},
        index=pd.DatetimeIndex(["2024-01-15"]),
    )
    df["symbol"] = "TEST"
    df["date"] = "2024-01-15"
    cache_prices("TEST", df)
    cached = get_cached_prices("TEST")
    assert cached is not None
    assert not cached.empty
    assert "close" in cached.columns or "Close" in cached.columns
