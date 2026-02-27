# AI Trader — Experiments handoff

**When to use this doc:** When working on the experiment registry, backtest, Experiments tab, or model-iteration workflow. For scope see [PLAN.md](PLAN.md); for ML/model see [HANDOFF-ML.md](HANDOFF-ML.md); for accuracy data see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md); for accuracy over time (separate feature) see [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md).

---

## Checkpoint

**Status:** Not started. Build **after** Accuracy over time (see PLAN.md §5).

**Purpose:** Record each model iteration as an "experiment" (model history) so we can compare backtest and live accuracy across versions and ensure changes are improving. **Only the agent** creates experiments (automatically when iterating on the model); no "Register current model" button in the UI. User sees the Experiments tab to compare experiments and run backtest for the current model.

---

## What we're building

### Experiments = model history

- An **experiment** is a named snapshot of "what the model was" at a point in time (e.g. feature_set_version, optional hyperparams).
- **Predictions and Best Trade tabs** always show results from **one model** — the current code (active = current `FEATURE_SET_VERSION`). There is no in-app "switch model"; experiments are for **comparison and history**.
- When the **agent** iterates on the model (e.g. changes features, hyperparameters), the **previous** model is saved as an experiment **automatically** (see "How experiments get created" below). So we have a history of iterations and can backtest or compare live accuracy.

### How experiments get created (agent-only, automatic)

- **No "Register current model" button** in the UI. Experiments are created **automatically** when the agent iterates.
- **Mechanism:** Before changing model code, the agent runs a script or API to "save current model as experiment" (e.g. `python scripts/register_experiment.py --name "v2_baseline"` or `POST /api/experiments` with `{ "name": "v2_baseline", "notes": "..." }`). The script/API reads current `FEATURE_SET_VERSION` (and any exposed config), writes one row to the `experiments` table. So the **current** model at that moment becomes a recorded experiment (the "old" one before the agent's next edit).
- **Naming:** Agent supplies a meaningful name (and optional notes) when running the script or calling the API. No automatic naming required for v1; agent chooses names like "v2_baseline", "v3_rolling_accuracy".

### Backtest

- **Purpose:** For the **current** model, compute accuracy on **historical** resolved data (simulate "what would the current model have predicted at each past date?" and compare to actual outcomes). Result is stored so we can compare experiments (backtest accuracy and live accuracy).
- **Does not interfere with backfill:** Backtest only **reads** resolved rows from `tracked_predictions` and `best_trade_log`. It **writes** only to the experiment/backtest store (e.g. `backtest_runs` table). It does not write to `tracked_predictions`, `prediction_snapshots`, or any table that backfill uses. Backfill and backtest share only `get_prediction_as_of()` — backfill uses it to **create** snapshot rows; backtest uses it to **evaluate** (with `save_to_cache=False` so no model cache overwrite). See "Backtest vs backfill" below.
- **Trigger:** **Button in the UI** ("Run backtest") that calls an API (e.g. `POST /api/backtest`). Not script-only; not automatic. Optional: run backtest automatically (e.g. nightly) later if desired.
- **Result:** Stored per experiment (e.g. backtest_runs: experiment_id, accuracy_pct, total_resolved, correct, run_at). Current model is identified by matching `FEATURE_SET_VERSION` to an experiment row (create experiment row for current config on first backtest if needed).

### Experiments tab

- **New top-level tab:** Predictions | Best Trade | **Experiments**.
- **Content:** List of experiments (name, config summary, created_at, **backtest accuracy** from last run, **live accuracy** from resolved predictions with that `feature_set_version`, N resolved). **Run backtest** button to run backtest for the current model and attach result to the current-config experiment.
- **Comparison:** Show both **backtest accuracy** and **live accuracy** per experiment so we can see which iterations improved and how they behaved in production.

---

## Backtest vs backfill (no interference)

| Concern | Backfill | Backtest |
|---------|----------|----------|
| **What it does** | Fills in missing data for **existing** predictions: strike (starting_price, suggested_strike), missing snapshot days, then recompute resolved outcomes. | Evaluates **current** model on historical resolved data; compares predicted vs actual outcome; writes result to experiment/backtest store. |
| **Reads** | tracked_predictions, prediction_snapshots, price cache. | Resolved rows (tracked_predictions, best_trade_log); price cache for get_prediction_as_of. |
| **Writes** | tracked_predictions (strike columns), prediction_snapshots (new rows), outcome fields. | **Only** experiments + backtest_runs (or equivalent). Does not touch predictions or snapshots. |
| **Model cache** | Uses get_prediction_as_of (which uses train_model(..., save_to_cache=False) for as-of dates). | Same; backtest calls get_prediction_as_of per row with save_to_cache=False. No production cache overwrite. |

Conclusion: Backtest and backfill do not conflict. Run backtest anytime; it will not affect Refresh or Backfill.

---

## Schema (to implement)

- **experiments:** id (PK), name, config_json (e.g. feature_set_version, optional hyperparams), created_at, notes (optional).
- **backtest_runs:** id (PK), experiment_id (FK), accuracy_pct, total_resolved, correct, run_at (and optional by_symbol/by_horizon breakdown).
- **Linking predictions to experiments:** Use existing `feature_set_version` on `tracked_predictions` (and best_trade_log) to compute "live accuracy" per experiment (filter resolved rows where feature_set_version = experiment's config). Optionally add `experiment_id` on predictions later for a stable ID.

---

## API (to implement)

- `GET /api/experiments` — list experiments with optional last backtest and live accuracy summary.
- `POST /api/experiments` — create experiment (name, notes); config read from current app state (FEATURE_SET_VERSION, etc.). Used by the agent (script calls this or equivalent DB insert).
- `POST /api/backtest` — run backtest for current model; write result to backtest_runs; return result. UI "Run backtest" button calls this.

---

## Agent workflow (when iterating on the model)

1. **Before** changing features or train code: run `python scripts/register_experiment.py --name "v2_baseline"` (or call POST /api/experiments). That saves the **current** model as an experiment.
2. Make code changes (e.g. new features, bump FEATURE_SET_VERSION).
3. User (or agent) can **Run backtest** in the app for the new "current" model; result is stored on the experiment that matches current config (auto-create that experiment row if needed).
4. In Experiments tab, compare v2_baseline (backtest + live) vs new version (backtest + live) to confirm improvement.

---

## Key files (when implemented)

| Area | Path |
|------|------|
| DB schema + experiment CRUD | `ai_trader/db.py` — experiments, backtest_runs tables; list/create experiments; write backtest result |
| Backtest logic | New function or script: resolve list from DB, loop get_prediction_as_of, compare, write backtest_runs |
| API | `api/main.py` — GET /api/experiments, POST /api/experiments, POST /api/backtest |
| Register script | `scripts/register_experiment.py` — reads current config, calls API or DB to create experiment |
| Frontend | New Experiments tab; list + Run backtest button; types and api.ts |

---

## Out of scope (this handoff)

- Accuracy-over-time chart and unified widget (see [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md)).
- User-visible "Register current model" button (agent-only creation).

---

*Last updated: 2025-02-27. See PLAN.md §5 and TODO-INDEX.md for order.*
