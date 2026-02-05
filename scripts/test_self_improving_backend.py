#!/usr/bin/env python3
"""
Quick script to verify the self-improving backend without the UI.

Run from project root:
    python scripts/test_self_improving_backend.py

Tests:
- add_tracked_prediction with features_dict + feature_set_version
- list_tracked_predictions returns only active and includes new columns
- archive_prediction moves a row out of active list
- list_archived_predictions returns the archived row
- get_tracked_prediction returns a row by id (active or archived)
"""

import json
import sys
from pathlib import Path

# Project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ai_trader.db import (
    ensure_db,
    add_tracked_prediction,
    list_tracked_predictions,
    list_archived_predictions,
    archive_prediction,
    get_tracked_prediction,
    delete_tracked_prediction,
)


def main():
    ensure_db()

    # 1. Add a prediction WITH features (simulating what create_prediction does)
    fake_features = {
        "return_5d": 0.0123,
        "return_10d": -0.0056,
        "return_20d": 0.0234,
        "volatility_20d": 0.015,
        "volume_ratio": 1.2,
        "volume_trend": 0.95,
        "ma_crossover": 0.001,
        "dist_ma20": -0.002,
        "rsi_14d": 55.0,
        "hl_range_20d": 0.02,
        "spy_return_20d": 0.01,
        "vix_level": 18.5,
        "relative_strength_20d": 0.013,
    }
    pid = add_tracked_prediction(
        "TEST",
        "call",
        65.0,
        horizon="1mo",
        features_dict=fake_features,
        feature_set_version="1",
    )
    print(f"1. Added prediction id={pid} with features and feature_set_version")

    # 2. List active — should include this row with features_json and feature_set_version
    active = list_tracked_predictions()
    found = next((p for p in active if p["id"] == pid), None)
    if not found:
        print("   FAIL: New prediction not in list_tracked_predictions()")
        return 1
    if not found.get("features_json"):
        print("   FAIL: features_json is empty")
        return 1
    parsed = json.loads(found["features_json"])
    if parsed.get("return_5d") != 0.0123:
        print("   FAIL: features_json content mismatch", parsed)
        return 1
    if found.get("feature_set_version") != "1":
        print("   FAIL: feature_set_version not '1'", found.get("feature_set_version"))
        return 1
    print("2. list_tracked_predictions() returned row with features_json and feature_set_version OK")

    # 3. Archive it
    archive_prediction(pid)
    print("3. archive_prediction(id) OK")

    # 4. Active list should no longer contain it
    active_after = list_tracked_predictions()
    if any(p["id"] == pid for p in active_after):
        print("   FAIL: Archived prediction still in list_tracked_predictions()")
        return 1
    print("4. list_tracked_predictions() no longer returns archived row OK")

    # 5. Archived list should contain it
    archived = list_archived_predictions()
    arch = next((p for p in archived if p["id"] == pid), None)
    if not arch:
        print("   FAIL: Archived prediction not in list_archived_predictions()")
        return 1
    if not arch.get("archived_at"):
        print("   FAIL: archived_at not set")
        return 1
    print("5. list_archived_predictions() returns archived row with archived_at OK")

    # 6. get_tracked_prediction(id) still returns it (by id, archived or not)
    one = get_tracked_prediction(pid)
    if not one or one["id"] != pid:
        print("   FAIL: get_tracked_prediction(id) did not return the row")
        return 1
    if one.get("features_json") is None:
        print("   FAIL: get_tracked_prediction did not return features_json")
        return 1
    print("6. get_tracked_prediction(id) returns row (including when archived) OK")

    # Clean up: delete the test row so it doesn't clutter the DB
    delete_tracked_prediction(pid)
    print("7. Deleted test prediction (cleanup)")

    print("\nAll checks passed. Self-improving backend is working.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
