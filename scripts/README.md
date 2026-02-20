# Scripts

Helper scripts for development and testing. Run from the **project root**. For self-improving context see [docs/HANDOFF-SELF-IMPROVING.md](../docs/HANDOFF-SELF-IMPROVING.md). For tabs and Best Trade (watchlist, Get Best Prediction) see [docs/TABS-BEST-TRADE-PLAN.md](../docs/TABS-BEST-TRADE-PLAN.md).

## backup_and_clear_db.py

Backs up the local SQLite DB and clears **only** prediction data (`tracked_predictions` and `prediction_snapshots`). Watchlist (`symbol_watchlist`) and `price_cache` are left intact. Use after schema or data changes (e.g. strike price) to avoid corruption.

**Run:**
```bash
python scripts/backup_and_clear_db.py
```

**What it does:**
- Copies `ai_trader_local.db` to `ai_trader_local_backup_YYYY-MM-DD_HHMMSS.db` in the project root
- Deletes all rows from `prediction_snapshots` and `tracked_predictions`, then runs VACUUM
- Does not touch `symbol_watchlist` or `price_cache`

**Requires:** Project root so the script can resolve the DB path (same as `ai_trader/db.py`).

---

## run_api.py

Starts the FastAPI server (same as `npm run dev:api`). Sets project root as cwd and on `sys.path` so the API uses the same `ai_trader` package and DB as the rest of the app. Used by the root `npm run dev` to launch the API before the React dev server.

**Run:** `python scripts/run_api.py` (or `npm run dev:api` from project root).

---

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

---

## inspect_best_trade_log.py

Prints a summary of `best_trade_log`: total count (excluding excluded), count by calendar date, and the latest 15 entries. Log dates are **UTC** (one-per-day rule uses UTC). See [docs/PROPOSAL-BEST-TRADE-FULL-LOG.md](docs/PROPOSAL-BEST-TRADE-FULL-LOG.md) § Timezone.

**Run:**
```bash
python scripts/inspect_best_trade_log.py
```
