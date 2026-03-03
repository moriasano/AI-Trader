# AI Trader — Self-improving handoff

**When to use this doc:** When working on archive/log, resolve, accuracy-as-feature, or the self-improving pipeline. For UI layout see [HANDOFF-UI.md](HANDOFF-UI.md); for model/features see [HANDOFF-ML.md](HANDOFF-ML.md); for scope see [PLAN.md](PLAN.md); for tabs and Best Trade see [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md); for run instructions see [README.md](../README.md).

---

## Checkpoint

**Date:** 2025-02-18  
**Next work:** **Best Trade full log** ([PROPOSAL-BEST-TRADE-FULL-LOG.md](PROPOSAL-BEST-TRADE-FULL-LOG.md)) — record every suggestion, log modal, Phase D+ training from log + dedupe. See **Remaining work** below.

**Current state:** React is primary UI; Streamlit legacy/debug. Phases A + B + C **done:** features at creation/refresh, Archive/Log, resolve past-due (strike-aware), ✓/✗ in table and Log, Analytics (Best Trade–only + All). **Strike:** Entry and predicted strike at creation; Updated = today’s prediction, strike relative to entry. **Phase D and D+ done:** accuracy as model features, point-in-time, resolved rows as training data. See Remaining work and Decisions below.

**Quick commands:**
```bash
npm run dev                    # React + API (primary)
streamlit run app.py           # Streamlit (legacy/debug)
python scripts/test_self_improving_backend.py
```

---

## What's built

### Core requirements (in scope)

**Store features and metadata with each prediction — visible in Advanced**

- **At creation:** Feature vector (same columns as `FEATURE_NAMES`) on prediction row (`features_json`, `feature_set_version`). **Done.**
- **At each refresh:** Feature vector with each snapshot. **Done** (`features_json`, `feature_set_version` on `prediction_snapshots`; persisted when adding snapshot). Snapshots store the **Updated** run (today’s prediction) and entry-relative strike for display and charts; resolution and Phase D/D+ use stored features at creation and outcome.
- **Advanced modal:** Shows "Features at prediction time" and feature set version; "Not recorded" for old rows. **Done.**
- Stored features are for logging/display only; training always uses current feature set. Float serialization: 4 decimal places.

**Archive + Log**

- **No auto-archive.** User chooses Archive or Delete after completion.
- **Archive:** Moves prediction to Log (confirm when pre-expiry). **Done.**
- **Remove** (active table): Confirm before delete. **Done.**
- **View Archived:** Button in footer; modal with paginated list, Restore, Delete (confirm). **Done.**
- **DB:** `archived`, `archived_at`; `list_tracked_predictions()` = active only; `list_archived_predictions()`, `archive_prediction(id)`, `restore_prediction(id)`, `get_tracked_prediction(id)`. **Done.**

### Self-improving: past accuracy as optional feature (goal)

- **Goal:** When making a new prediction (e.g. AAPL, 1w), optionally use **aggregate accuracy** (per symbol, per symbol+horizon, or global) from resolved predictions so the model can self-improve.
- **Resolve step (Phase C):** When `end_date` has passed, compute outcome (options-style: start close vs end close). Resolution is **strike-aware** when `suggested_strike` is set: correct if (call and end_close ≥ strike) or (put and end_close ≤ strike); otherwise fallback to direction vs threshold. Set `outcome` and `resolved_at`; **start_close** and **end_close** are now stored on the prediction row at resolution for ML and Resolution detail in Advanced. If price data missing, leave unresolved. See [PHASE-C-PLAN.md](PHASE-C-PLAN.md) and [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).
- **Accuracy module (Phase D):** **Done.** `get_accuracy_global(as_of_date=..., source=...)`, `get_accuracy_for_symbol(symbol, ...)`, `get_accuracy_for_symbol_horizon(symbol, horizon, ...)` in db.py. Four features: accuracy_global, accuracy_best_trade, accuracy_symbol, accuracy_symbol_horizon. Wired into `build_features()`, get_prediction, get_prediction_as_of, train_model. Default 0.5 when no history. Point-in-time: when `as_of_date` is set, only resolved rows with `end_date < as_of_date` count.
- **Incorrect predictions:** Keep in the pool; accuracy = correct/total. Deleting wrong predictions is a user choice; we do not encourage it for model quality.

**Design principles (how we want the feedback loop to work)**

- **Use only past info.** When we feed accuracy into the model (for training or for a new prediction), we must only use resolutions that have already happened by that date. Never use future outcomes. So when building features for a given date, accuracy is computed only from predictions whose `end_date` is before that date (point-in-time). This keeps the loop honest and avoids lookahead.
- **Actually learn from each outcome.** In addition to feeding aggregate accuracy as features, we use each resolved prediction as a direct lesson: the stored feature vector at creation time plus the actual outcome (right/wrong or actual direction). Those become extra training examples so the model learns from individual results, not just from a summary like “we’ve been right 60% of the time.” Only use resolved rows whose `feature_set_version` matches the current feature set so columns align.

### Build order (phases)

| Phase | What | Status |
|-------|------|--------|
| **A** | Store features + metadata at creation (and at refresh with snapshots) | **Done.** Creation and refresh both persist features_json + feature_set_version. |
| **B** | Archive + Log | **Done.** |
| **C** | Resolve past-due predictions; mark completed; show ✓/✗ | **Done.** Resolution at start and Refresh; ✓/✗ in table, Log, cards; Analytics shows accuracy. |
| **D** | Accuracy module + optional accuracy features in model | **Done.** get_accuracy_* with as_of_date/source; four accuracy features; wire in predict/train. |
| **D+** | Use only past info (point-in-time accuracy); learn from each outcome (resolved rows as training data) | **Done.** Point-in-time in all accuracy calls; list_resolved_for_training + list_resolved_from_log_for_training; _build_resolved_XY merges and dedupes (prefer tracked); concatenate in train_model (equal weight). |
| **E** | (Optional) Point-in-time accuracy for backtest | Later. |

---

## Remaining work

Phases A, B, C, D, and D+ are **done**. **Best Trade full log done:** best_trade_log table, write on preview, resolve_past_due_log, Performance from log, View log modal, Phase D+ from log + tracked with dedupe. **Next:** Phase E (backtest) optional.

| # | Capability | Phase | Notes |
|---|------------|--------|--------|
| 1–5 | Store features at refresh; resolve past-due; completed mark; ✓/✗ in table/cards/Log; missing-data message | A, C | **Done.** See [PHASE-C-PLAN.md](PHASE-C-PLAN.md) and current app/API. |
| 6 | Accuracy module | D | **Done.** get_accuracy_global, get_accuracy_for_symbol, get_accuracy_for_symbol_horizon (as_of_date, source). |
| 7 | Past accuracy as model features | D | **Done.** accuracy_global, accuracy_best_trade, accuracy_symbol, accuracy_symbol_horizon in FEATURE_NAMES; build_features; predict/train. |
| 8 | Use only past info (point-in-time accuracy) | D+ | **Done.** as_of_date in all get_accuracy_*; train uses per-row date for accuracy columns. |
| 9 | Learn from each outcome | D+ | **Done.** list_resolved_for_training; _build_resolved_XY (backfill accuracy for old version); concat in train_model. |
| 10 | Point-in-time accuracy (backtest) | E | Covered by **Experiments** feature: backtest evaluates current model on historical data; see [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md). |

---

## Data semantics and training (no need to delete predictions)

**What Phase D and D+ use for training**

- **Phase D (accuracy as features):** Accuracy is computed from **resolved** rows only: `resolved_at`, `outcome`, `symbol`, `horizon` on `tracked_predictions` (and best_trade_log). These are **aggregated** (correct/total, optionally by source/symbol/horizon) into four numbers fed into both the per-symbol and generalized models. No snapshot data is used.
- **Phase D+ (learn from each outcome):** Training examples are **creation-time** data plus **outcome**: each resolved row’s `features_json` and `feature_set_version` (stored at creation) and `outcome` (set at resolution). Resolved rows come from **tracked_predictions** and **best_trade_log** (excluded_from_training=0), deduped by (symbol, horizon, date); tracked preferred when duplicate. The per-symbol model gets price-history rows plus these extra rows; the generalized model is trained **only** on these resolved rows. No data from `prediction_snapshots` is used for training. See [HANDOFF-ML.md](HANDOFF-ML.md) § Two models and how right/wrong predictions are used.

**What changed (display/snapshots only)**

- We changed how **Updated** is computed (today’s prediction vs as-of creation) and how the **Updated strike** is derived (entry-relative). That affects only what is **displayed** and what gets written to **prediction_snapshots** on each Refresh. Snapshot rows added before the change may have different semantics (e.g. “as-of that day”) than rows added after (“today’s prediction”). That only affects the **Advanced** modal charts (confidence over time, strike over time), not resolution or creation-time fields.

**Conclusion**

- **tracked_predictions:** Creation-time fields (`recommendation`, `confidence`, `features_json`, `feature_set_version`, `starting_price`, `suggested_strike`) and resolution fields (`outcome`, `resolved_at`, `start_close`, `end_close`) have **not** changed in meaning. They are what training will use, and they are consistent.
- **prediction_snapshots:** Have a one-time semantics shift (when we switched Updated to “today” and strike to entry-relative). That does **not** corrupt training, because training does not use snapshots.
- **You do not need to remove predictions** to avoid “corrupt” training data. Deleting predictions would only throw away good creation and resolution data. If you want uniform snapshot semantics going forward, you could optionally clear only **snapshots** (e.g. delete from `prediction_snapshots`) and let Refresh repopulate; that is optional and for display/charts only.

---

## Preemptive considerations (Best Trade / watchlist / metrics)

With the new requirements (watchlist, performance dashboard, **source** on predictions, Best Trade–only vs All metrics), the following will make the self-improving loop easier later. No need to implement all up front; design and APIs so we don’t block Phase D/D+.

| Consideration | Why it helps self-improving | Action |
|---------------|-----------------------------|--------|
| **Source field** | Lets us compute Best Trade–only accuracy and, in Phase D, choose which accuracy to feed into the model (global vs Best Trade–only). | Already planned. Set on every add (Best Trade → `best_trade`, Create Prediction → `manual`). |
| **Phase D: which accuracy to feed?** | When we add accuracy as a model feature, we can use **global** (all predictions), **Best Trade–only** (suggestion quality we care about), or **both**. Best Trade–only may better reflect “how good are our top-3 suggestions.” | **Open decision.** Document when implementing Phase D. See “Decisions” below. |
| **Accuracy API: source + by_horizon** | When adding `get_accuracy_stats(source=...)` for the dashboard, also return **by_horizon** for `source=best_trade`. Then we see “1mo Best Trade: 70%, 1w: 55%” and can later use per-horizon Best Trade accuracy as a feature (e.g. `accuracy_1mo_best_trade`). | Extend get_accuracy_stats (or new helper) with optional `source` filter; when `source=best_trade`, include by_horizon in the response. |
| **Point-in-time (as_of_date)** | Phase D+ requires “use only past info”: when building features for date D, accuracy must use only resolutions with `end_date` &lt; D. | When implementing the accuracy module (Phase D), have `get_accuracy_*` accept an optional **as_of_date** (or equivalent) so Phase D+ can call it without rework. get_accuracy_stats for the UI can ignore it (current behavior). |
| **Optional: run_id / batch_id** | The 3 predictions from one “Get Best Prediction” run could share a **run_id**. Then we can say “this run: 2/3 right” and later use run-level metrics (e.g. “recent run success rate”) as a feature. | **Optional.** For v1 we can derive “runs today” from `source=best_trade` + `created_at` date. If we add a best_trade_runs table or run_id column later, we can backfill or start fresh. |
| **Phase D+: weight Best Trade outcomes?** | When we use resolved rows as extra training examples (Phase D+), we could weight Best Trade outcomes more (since that’s the product) or treat all equally. | **Open question.** Decide when implementing Phase D+; document in Decisions. |
| **Watchlist** | Later we could suggest symbols to add to the watchlist based on “where we’ve been right most” or “where we have enough history.” | No schema change now. Keep in mind for post–Phase D. |

**Decisions (set as of Phase D/D+ implementation)**

- **Accuracy source for model features (Phase D):** We use **all four:** accuracy_global (source=None), accuracy_best_trade (source="best_trade"), accuracy_symbol, accuracy_symbol_horizon. Default 0.5 when no history.
- **Training weight by source (Phase D+):** **Equal weight** for all resolved rows (no source-based weighting). Can add optional weight by source later if desired.

---

## Key files

| Path | Purpose |
|------|--------|
| [ai_trader/db.py](../ai_trader/db.py) | tracked_predictions; prediction_snapshots; **best_trade_log** (Best Trade full log: upsert_best_trade_log_row, list_best_trade_log, set_log_entry_excluded, resolve_log_entry, get_accuracy_stats_log, list_resolved_from_log_for_training). **Phase D/D+:** get_accuracy_*; list_resolved_for_training + list_resolved_from_log_for_training (Hybrid Option A and ticker training). |
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | Returns features (4 dp) + feature_set_version; add_tracked_prediction persists at creation; table.py passes them and suggested_strike to add_prediction_snapshot at refresh. **Hybrid Option A:** blend with generalized model in get_prediction and get_prediction_as_of. |
| [scripts/test_self_improving_backend.py](../scripts/test_self_improving_backend.py) | Test backend without UI. See [scripts/README.md](../scripts/README.md). |

---

## Decisions

| Topic | Decision |
|-------|----------|
| Features at creation + refresh | Store on prediction row and with each snapshot. |
| Float serialization | 4 decimal places for stored feature JSON. |
| Old stored features | Logging/display only; training uses current feature set. Resolved rows with older feature_set_version get accuracy columns backfilled when used as training examples. |
| Auto-archive | No. Archiving is always manual. |
| Completed flow | Mark row, show accurate/not; user chooses Archive or Delete. |
| Delete from Log | Double confirmation; permanent. |
| Log size | No max; paginate. |
| Resolution | Same threshold as labels; **by end date** (options-style, not trading-day count). Missing data → notify user, leave unresolved. See [PHASE-C-PLAN.md](PHASE-C-PLAN.md). |
| Accuracy source for model (Phase D) | **Done.** Four features: accuracy_global, accuracy_best_trade, accuracy_symbol, accuracy_symbol_horizon. Default 0.5 when no history. |
| Training weight by source (Phase D+) | **Done.** Equal weight for all resolved rows. |

---

## Implementation changelog

| Date | Change |
|------|--------|
| 2025-02-05 | Phase A + B backend: features_json, feature_set_version, archived, archived_at; get_prediction returns features; add_tracked_prediction persists; list active/archived, archive, get_tracked_prediction. |
| 2025-02-05 | Phase A + B UI: Advanced shows features at prediction time; Archive (confirm when pre-expiry), Remove with confirm; Log modal (paginated, Restore, Delete with confirm). restore_prediction(). scripts/README. |
| 2025-02-06 | Phase A complete: prediction_snapshots has features_json, feature_set_version; add_prediction_snapshot accepts and persists them; table.py passes features from get_prediction when adding snapshot. |
| 2025-02-06 | Design principles added: (1) Use only past info — point-in-time accuracy, no future outcomes. (2) Actually learn from each outcome — resolved rows as extra training examples. Phase D+ and remaining work #8–9. |
| 2025-02-09 | Phase C complete: resolve_past_due_predictions at start and Refresh; ✓/✗ in table, Log, and React cards; get_accuracy_stats in Analytics. Remaining work table updated: A and C marked done; only D, D+, E remain. |
| 2025-02-09 | **Preemptive considerations** added (§ Best Trade / watchlist / metrics): source field, Phase D accuracy source (global vs Best Trade–only), accuracy API with source + by_horizon, as_of_date for point-in-time, optional run_id, Phase D+ weighting by source, watchlist future. Decisions table: accuracy source and training weight by source (open; recommendations given). |
| 2025-02-11 | **Resolution prices and strike in snapshots:** tracked_predictions.start_close, end_close stored at resolution (resolve_prediction(..., start_close, end_close)); prediction_snapshots.suggested_strike (add_prediction_snapshot, get_prediction_snapshots_by_day returns it). Enables Phase D+ (stored end_close for training) and Advanced Strike + Resolution tabs. |
| 2025-02-18 | **Best Trade full log.** best_trade_log table; upsert on preview; compute_resolution_for_row shared; resolve_past_due_log; get_accuracy_stats_log; list_resolved_from_log_for_training. _build_resolved_XY merges tracked + log with dedupe (prefer tracked). Performance (all suggestions) from log; View log modal. See PROPOSAL-BEST-TRADE-FULL-LOG.md. |
| 2025-02-18 | **Phase D and D+:** Accuracy module in db.py (_accuracy_ratio, get_accuracy_global, get_accuracy_for_symbol, get_accuracy_for_symbol_horizon with as_of_date and source). FEATURE_NAMES + four accuracy features; FEATURE_SET_VERSION bumped to "2". build_features accepts accuracy_* kwargs; predict and get_prediction_as_of pass point-in-time accuracy. train_model: point-in-time accuracy per row; list_resolved_for_training + _build_resolved_XY (backfill for old feature_set_version); concat resolved rows into training (equal weight). Analytics modal: short line that accuracy is used as model input. ensure_schema in _accuracy_ratio and list_resolved_for_training for temp DB (tests). |
