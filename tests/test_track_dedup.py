"""Tests for Best Trade Track dedupe: one active Best Trade row per (symbol, horizon); re-Track updates that row."""

import pytest
from ai_trader.db import (
    ensure_db,
    get_active_best_trade_prediction,
    list_tracked_predictions,
    add_tracked_prediction,
    update_tracked_prediction,
)
from ai_trader.app_logic import track_best_trade_prediction


def test_get_active_best_trade_prediction_and_update(temp_db):
    """DB layer: get_active_best_trade_prediction finds only active best_trade rows; update_tracked_prediction updates them."""
    ensure_db()
    # No row yet
    assert get_active_best_trade_prediction("AAPL", "1d") is None

    rid = add_tracked_prediction("AAPL", "call", 70.0, "1d", source="best_trade")
    assert rid is not None
    row = get_active_best_trade_prediction("AAPL", "1d")
    assert row is not None
    assert row["id"] == rid
    assert row["recommendation"] == "call"
    assert row["confidence"] == 70.0

    update_tracked_prediction(
        rid,
        recommendation="put",
        confidence=65.0,
        created_at="2025-02-19",
        end_date="2025-02-20",
        features_json=None,
        feature_set_version=None,
        starting_price=100.0,
        suggested_strike=98.0,
    )
    row2 = get_active_best_trade_prediction("AAPL", "1d")
    assert row2["recommendation"] == "put"
    assert row2["confidence"] == 65.0
    assert row2["starting_price"] == 100.0
    assert row2["suggested_strike"] == 98.0


def test_track_best_trade_prediction_dedupes_by_symbol_horizon(temp_db):
    """Re-Tracking same (symbol, horizon) from Best Trade updates the existing row and returns (id, True)."""
    ensure_db()
    pid1, updated1 = track_best_trade_prediction("AAPL", "call", 70.0, "1d")
    assert pid1 > 0
    assert updated1 is False

    rows = list_tracked_predictions()
    assert len(rows) == 1
    assert rows[0]["symbol"] == "AAPL"
    assert rows[0]["horizon"] == "1d"
    assert rows[0]["source"] == "best_trade"
    assert rows[0]["recommendation"] == "call"
    assert rows[0]["confidence"] == 70.0

    # Second Track for same symbol+horizon: update, same id
    pid2, updated2 = track_best_trade_prediction("AAPL", "put", 65.0, "1d")
    assert pid2 == pid1
    assert updated2 is True

    rows2 = list_tracked_predictions()
    assert len(rows2) == 1
    assert rows2[0]["recommendation"] == "put"
    assert rows2[0]["confidence"] == 65.0
    assert rows2[0]["id"] == pid1


def test_track_best_trade_prediction_allows_different_symbols_and_manual(temp_db):
    """Different (symbol, horizon) add new rows; Manual same symbol+horizon does not get overwritten."""
    ensure_db()
    track_best_trade_prediction("AAPL", "call", 70.0, "1d")
    track_best_trade_prediction("MSFT", "call", 72.0, "1d")
    rows = list_tracked_predictions()
    assert len(rows) == 2

    add_tracked_prediction("AAPL", "put", 60.0, "1d", source="manual")
    rows2 = list_tracked_predictions()
    assert len(rows2) == 3

    # Re-Track AAPL 1d from Best Trade: should update only the Best Trade row, not the Manual one
    pid, updated = track_best_trade_prediction("AAPL", "call", 75.0, "1d")
    assert updated is True
    rows3 = list_tracked_predictions()
    assert len(rows3) == 3
    best_trade_aapl = [r for r in rows3 if r["symbol"] == "AAPL" and r["source"] == "best_trade"]
    manual_aapl = [r for r in rows3 if r["symbol"] == "AAPL" and r["source"] == "manual"]
    assert len(best_trade_aapl) == 1
    assert len(manual_aapl) == 1
    assert best_trade_aapl[0]["recommendation"] == "call"
    assert best_trade_aapl[0]["confidence"] == 75.0
    assert manual_aapl[0]["recommendation"] == "put"
    assert manual_aapl[0]["confidence"] == 60.0
