"""
Bare-bones tests for DB schema and connection.
"""

import pytest
from ai_trader.db import get_connection, ensure_schema, ensure_db


def test_ensure_db_creates_schema(temp_db):
    ensure_db()
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('price_cache', 'tracked_predictions')")
    tables = [r[0] for r in cur.fetchall()]
    conn.close()
    assert "price_cache" in tables
    assert "tracked_predictions" in tables
