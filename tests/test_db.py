"""
Bare-bones tests for DB schema and connection.
"""

import pytest
from ai_trader.db import (
    get_connection,
    ensure_schema,
    ensure_db,
    add_tracked_prediction,
    list_tracked_predictions,
)


def test_ensure_db_creates_schema(temp_db):
    ensure_db()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('price_cache', 'tracked_predictions')")
    tables = [r[0] for r in cur.fetchall()]
    conn.close()
    assert "price_cache" in tables
    assert "tracked_predictions" in tables


def test_add_and_list_tracked_predictions(temp_db):
    ensure_db()
    rid = add_tracked_prediction("AAPL", "call", 72.5, "1mo")
    assert rid is not None
    rows = list_tracked_predictions()
    assert len(rows) == 1
    r = rows[0]
    assert r["symbol"] == "AAPL"
    assert r["recommendation"] == "call"
    assert r["confidence"] == 72.5
    assert r["horizon"] == "1mo"
    assert r["created_at"] and r["end_date"]
