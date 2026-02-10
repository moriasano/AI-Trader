# Scripts

Helper scripts for development and testing. Run from the **project root**. For self-improving context see [docs/HANDOFF-SELF-IMPROVING.md](../docs/HANDOFF-SELF-IMPROVING.md). For tabs and Best Trade (watchlist, Get Best Prediction) see [docs/TABS-BEST-TRADE-PLAN.md](../docs/TABS-BEST-TRADE-PLAN.md).

## test_self_improving_backend.py

Verifies the self-improving backend (features storage, archive/list) **without the UI**.

**Run:**
```bash
python scripts/test_self_improving_backend.py
```

**What it does:**
- Adds a prediction with `features_dict` and `feature_set_version`
- Checks that `list_tracked_predictions()` returns the row with `features_json` and `feature_set_version`
- Archives the prediction and checks it disappears from the active list
- Checks that `list_archived_predictions()` returns the archived row with `archived_at`
- Checks that `get_tracked_prediction(id)` returns the row when archived
- Deletes the test prediction (cleanup)

**Exit code:** `0` if all checks pass, `1` otherwise.

**Requires:** Project dependencies (ai_trader on path). Uses the same DB as the app (`ai_trader_local.db`); the test row is removed at the end.
