"""Tests for Best Trade full log: best_trade_log table, upsert, list, exclude, resolve, stats."""

import json
import pytest
from ai_trader.db import (
    ensure_schema,
    get_connection,
    delete_best_trade_log_entry,
    list_best_trade_log,
    count_best_trade_log,
    upsert_best_trade_log_row,
    set_log_entry_excluded,
    list_past_due_unresolved_log,
    resolve_log_entry,
    get_accuracy_stats_log,
    list_resolved_from_log_for_training,
)


def test_ensure_schema_creates_best_trade_log(temp_db):
    ensure_schema(get_connection())
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name = 'best_trade_log'")
    assert cur.fetchone() is not None
    conn.close()


def test_upsert_best_trade_log_row_insert_and_replace(temp_db):
    ensure_schema(get_connection())
    created = "2025-02-18T12:00:00Z"
    end_date = "2025-03-20"
    features = json.dumps({"return_5d": 0.01})
    upsert_best_trade_log_row(
        symbol="AAPL",
        horizon="1mo",
        created_at=created,
        recommendation="call",
        confidence=70.0,
        end_date=end_date,
        features_json=features,
        feature_set_version="2",
        starting_price=150.0,
        suggested_strike=155.0,
    )
    rows = list_best_trade_log(limit=10, offset=0)
    assert len(rows) == 1
    assert rows[0]["symbol"] == "AAPL"
    assert rows[0]["recommendation"] == "call"
    assert rows[0]["excluded_from_training"] == 0

    # Replace same (symbol, horizon, date): update row
    upsert_best_trade_log_row(
        symbol="AAPL",
        horizon="1mo",
        created_at=created,
        recommendation="put",
        confidence=60.0,
        end_date=end_date,
        features_json=features,
        feature_set_version="2",
        starting_price=150.0,
        suggested_strike=148.0,
    )
    rows2 = list_best_trade_log(limit=10, offset=0)
    assert len(rows2) == 1
    assert rows2[0]["recommendation"] == "put"
    assert rows2[0]["confidence"] == 60.0
    assert rows2[0]["id"] == rows[0]["id"]


def test_list_best_trade_log_pagination(temp_db):
    ensure_schema(get_connection())
    for i in range(5):
        upsert_best_trade_log_row(
            symbol=f"SYM{i}",
            horizon="1w",
            created_at=f"2025-02-1{i}T10:00:00Z",
            recommendation="call",
            confidence=50.0 + i,
            end_date="2025-02-28",
            features_json="{}",
            feature_set_version="2",
            starting_price=100.0,
            suggested_strike=101.0,
        )
    total = count_best_trade_log(include_excluded=True)
    assert total == 5
    page1 = list_best_trade_log(limit=2, offset=0)
    assert len(page1) == 2
    page2 = list_best_trade_log(limit=2, offset=2)
    assert len(page2) == 2
    page3 = list_best_trade_log(limit=2, offset=4)
    assert len(page3) == 1


def test_set_log_entry_excluded(temp_db):
    ensure_schema(get_connection())
    upsert_best_trade_log_row(
        symbol="MSFT",
        horizon="1mo",
        created_at="2025-02-18T12:00:00Z",
        recommendation="call",
        confidence=65.0,
        end_date="2025-03-20",
        features_json="{}",
        feature_set_version="2",
        starting_price=400.0,
        suggested_strike=410.0,
    )
    rows = list_best_trade_log(limit=1, offset=0)
    assert len(rows) == 1
    log_id = rows[0]["id"]
    set_log_entry_excluded(log_id, True)
    rows_after = list_best_trade_log(limit=1, offset=0)
    assert rows_after[0]["excluded_from_training"] == 1
    set_log_entry_excluded(log_id, False)
    rows_after2 = list_best_trade_log(limit=1, offset=0)
    assert rows_after2[0]["excluded_from_training"] == 0


def test_delete_best_trade_log_entry(temp_db):
    ensure_schema(get_connection())
    upsert_best_trade_log_row(
        symbol="DEL",
        horizon="1w",
        recommendation="call",
        confidence=65.0,
        created_at="2025-01-10T10:00:00Z",
        end_date="2025-01-17",
        features_json="{}",
        feature_set_version="1",
        starting_price=100.0,
        suggested_strike=102.0,
    )
    rows = list_best_trade_log(limit=100, offset=0)
    del_rows = [r for r in rows if r["symbol"] == "DEL"]
    assert len(del_rows) >= 1
    log_id = del_rows[0]["id"]
    delete_best_trade_log_entry(log_id)
    rows_after = list_best_trade_log(limit=100, offset=0)
    ids_after = [r["id"] for r in rows_after]
    assert log_id not in ids_after


def test_get_accuracy_stats_log(temp_db):
    ensure_schema(get_connection())
    # Empty log -> 0 resolved
    acc = get_accuracy_stats_log(exclude_excluded=True)
    assert acc["total_resolved"] == 0
    assert acc["correct"] == 0
    assert acc["accuracy_pct"] == 0

    # Insert resolved row
    conn = get_connection()
    conn.execute(
        """INSERT INTO best_trade_log
           (symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version,
            starting_price, suggested_strike, resolved_at, outcome, start_close, end_close, excluded_from_training)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
        ("AAPL", "call", 70.0, "2025-01-01T10:00:00Z", "2025-02-01", "1mo", "{}", "2", 100.0, 105.0, "2025-02-02T00:00:00Z", 1, 100.0, 106.0),
    )
    conn.commit()
    conn.close()
    acc2 = get_accuracy_stats_log(exclude_excluded=True)
    assert acc2["total_resolved"] == 1
    assert acc2["correct"] == 1
    assert acc2["accuracy_pct"] == 100.0


def test_list_resolved_from_log_for_training_excludes_excluded(temp_db):
    ensure_schema(get_connection())
    conn = get_connection()
    conn.execute(
        """INSERT INTO best_trade_log
           (symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version,
            starting_price, suggested_strike, resolved_at, outcome, start_close, end_close, excluded_from_training)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        ("X", "put", 60.0, "2025-01-01T10:00:00Z", "2025-02-01", "1mo", "{}", "2", 50.0, 49.0, "2025-02-02T00:00:00Z", 1, 50.0, 48.0, 0),
    )
    conn.execute(
        """INSERT INTO best_trade_log
           (symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version,
            starting_price, suggested_strike, resolved_at, outcome, start_close, end_close, excluded_from_training)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        ("Y", "call", 55.0, "2025-01-02T10:00:00Z", "2025-02-02", "1mo", "{}", "2", 20.0, 21.0, "2025-02-03T00:00:00Z", 0, 20.0, 19.0, 1),
    )
    conn.commit()
    conn.close()
    rows = list_resolved_from_log_for_training(feature_set_version=None)
    assert len(rows) == 1
    assert rows[0]["symbol"] == "X"
