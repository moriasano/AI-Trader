# Self-Improving Framework — Plan Proposal

> **Purpose:** Plan for (1) storing features/metadata with each prediction and exposing them in the UI, (2) archiving predictions into a log for training and for “completed prediction” history, and (3) using that history so **past accuracy becomes an optional model feature** and the system self-improves.  
> This doc extends [PLAN.md](PLAN.md) and [HANDOFF-ML.md](HANDOFF-ML.md). After review, decisions can be merged into PLAN.md and the changelog.

---

## 1. Your two core requirements (in scope)

### 1.1 Store all features and metadata with each prediction — visible on Advanced tab

- **What we store**
  - **At creation:** The exact feature vector used for the initial prediction (same columns as `FEATURE_NAMES`). Stored on the prediction row (e.g. `features_json` on `tracked_predictions`).
  - **At each refresh:** The feature vector at the time of each refresh/snapshot. Stored with the snapshot (e.g. add `features_json` to `prediction_snapshots`, or a parallel store keyed by prediction_id + timestamp). So we have “features at creation” and “features at each refresh” for comparison and logging.
  - **Metadata:** symbol, horizon, created_at, end_date, direction, confidence; plus a **feature set version** (or model version) stored with each prediction so we can backtest and compare runs (e.g. “this prediction was made with feature set v1”).
- **Where to store**
  - **Creation:** Add `features_json TEXT` to `tracked_predictions` (initial feature vector).
  - **Refresh:** Add `features_json TEXT` to `prediction_snapshots` (or equivalent) so each snapshot has the feature vector at that recalculation time.
- **Who fills it**
  - Creation: `get_prediction()` returns `result["features"]`; `add_tracked_prediction()` persists it.
  - Refresh: When we add a prediction snapshot (in table build or on Refresh), we also pass the current feature vector from `get_prediction()` (or from a separate feature build) and store it with the snapshot.
- **Float serialization:** Store feature values with a canonical rounding (e.g. 4 decimal places) for stable, readable JSON. *(Implementation choice.)*
- **Old features / feature set changes:** Stored features are for **logging and display only**. Training always uses the **current** feature set and current logic; we don’t retrain from old stored rows. We save a lot of data because we don’t know what will be important later.
- **Advanced tab**
  - Show “Features at creation” (from prediction row) and “Features at each refresh” (from snapshots, e.g. latest snapshot or a time series). If no features stored (old rows), show “Not recorded (prediction created before this was added).”

**Deliverables**
- DB: add `features_json` to `tracked_predictions` (creation) and to `prediction_snapshots` (per refresh); migration for existing DBs. *(Creation done; snapshots pending.)*
- `get_prediction()`: return `features` in the result dict (serializable dict from `X_latest`, rounded). **Done.**
- `add_tracked_prediction()`: accept optional `features_dict` and `feature_set_version`; persist on the prediction row. **Done.**
- When adding a snapshot: persist current feature vector with the snapshot. *Pending.*
- Advanced modal: show features at creation and (optionally) at latest refresh or over time. **Done.** (Features at refresh/snapshots not yet stored.)

---

### 1.2 Archive + Log: completed (and optional non-completed) predictions

- **No auto-archive.** Archiving is always a user choice.
- **When a prediction completes (end_date has passed)**
  - Resolve it (set `outcome`, `resolved_at`) when we have price data.
  - In the **table row:** show a clear **mark** that the prediction is completed, and indicate whether it was **accurate or not** (✓/✗ or equivalent).
  - The user then **chooses:** **Archive** or **Delete**. No automatic move to the log.
- **Archive action**
  - **Archive** button next to **Remove** on each prediction row.
  - **Effect:** Prediction moves out of the active watchlist into the **Log**. It no longer appears in the main table and is not included in Refresh. It remains stored for training and past-accuracy features.
  - **Confirmation:** Require confirmation only when archiving **before** the prediction has expired. After expiry (completed), Archive can be one-click (or minimal confirmation) since the user has already seen the outcome.
- **Remove / Delete**
  - **Remove** (active table): Permanently deletes the prediction. **Require confirmation** before delete.
  - **Delete from Log** (in Log modal): Permanently deletes the archived prediction. **Double confirmation:** user clicks Delete, then must click Confirm again. Once deleted from log, the prediction cannot be restored.
- **Where archived predictions live**
  - Same table `tracked_predictions`, add `archived INTEGER DEFAULT 0`. `list_tracked_predictions()` returns only `archived = 0`; `list_archived_predictions()` (or param) returns archived rows.
- **Log UI**
  - **Log** button next to **Refresh** in the footer. Opens a Log view (modal or section) listing **archived** predictions (newest first). Columns: Symbol, Horizon, Date range, Initial prediction, Resolved (outcome), Archived at. Optional: **Restore** to un-archive. **Delete** with double confirmation (click Delete → then Confirm).
  - **Log size:** No maximum; **paginate** if there are many archived predictions.

**Deliverables**
- DB: add `archived` (and optionally `archived_at`) to `tracked_predictions`; list active vs archived. **Done.** `list_tracked_predictions()` returns only active; `list_archived_predictions()`, `archive_prediction(id)`, `get_tracked_prediction(id)`.
- Table: show completed mark + accurate/not; Archive and Remove both available; confirmation for Remove; confirmation for Archive only when not yet expired. **Done.** (Completed mark/accurate not yet implemented — Phase C.)
- Footer: Log button; Log view with pagination, Restore, and Delete (confirm). **Done.**

---

## 2. Self-improving framework: using past accuracy as an optional feature

### 2.1 Goal

When we make a new prediction (e.g. AAPL, 1 week), we want the model to optionally use **how accurate we’ve been in the past** for that symbol, that horizon, or overall. So the model can learn to be more cautious when we’ve been wrong often on AAPL, or to lean into a direction when we’ve been right more often on “AAPL + 1 week.”

### 2.2 Where accuracy comes from

- **Resolved predictions** = predictions that have an outcome (right/wrong). We need:
  - **Resolve step:** When a prediction’s `end_date` has passed, compute “actual” using **trading days** (same convention as labels): forward return over the next N trading days from `created_at`, N = horizon (e.g. 21 for 1mo). Use same threshold as labels (e.g. `UP_THRESHOLD`): actual return &gt; threshold → “call”, else “put”. Compare to predicted direction → set `outcome` (1 = correct, 0 = wrong) and `resolved_at`.
  - **Missing price data at resolution:** If we don’t have enough price data (e.g. cache cleared, symbol delisted), do **not** invalidate the prediction. **Alert the user via a notification** (e.g. “Could not resolve prediction for SYMBOL: missing price data”). Leave the prediction unresolved (`outcome` and `resolved_at` remain NULL).
  - Resolve can happen on Refresh, when opening the Log for past-due archived rows, or via a “Resolve all past-due” button.
- **Archive is not required for resolution:** We resolve while the prediction is still active (show ✓/✗ in the table); user then chooses Archive or Delete.

### 2.3 How “past accuracy” becomes a feature

- **Aggregates we can compute from the log (archived + resolved) or from all resolved predictions**
  - **Per (symbol, horizon):** e.g. “For AAPL 1-week predictions, we’ve been right 7 out of 10 times” → accuracy = 0.7.
  - **Per symbol (any horizon):** e.g. “For AAPL, we’ve been right 12 out of 20” → 0.6.
  - **Global:** “Across all resolved predictions, 58% correct” → 0.58.
- **How to feed into the model**
  - When building features for a **new** prediction (e.g. AAPL, 1w), we:
    1. Query resolved predictions (from active table + archived) filtered by: (symbol, horizon) for “symbol-horizon accuracy”, by (symbol) for “symbol accuracy”, and all for “global accuracy”.
    2. Compute accuracy = correct / total (or 0.5 when no history, meaning “no prior info”).
    3. Add 1–3 optional feature columns, e.g. `accuracy_symbol`, `accuracy_symbol_horizon`, `accuracy_global`.
  - **build_features()** (or a wrapper) accepts optional kwargs for accuracy; if not provided, use 0.5 (neutral). In a future phase we will need **toggles** so features (including accuracy features) can be turned on/off for comparison; ignore for now.
  - **Training:** Use “current” accuracy first; “point-in-time” accuracy (as of historical date) later for strict backtesting. Feature set version on each prediction supports backtest and compare.
  - **Where to compute accuracy**
  - A small module or functions in `ai_trader/` (e.g. `accuracy.py` or under `model/`): `get_accuracy_for_symbol(symbol)`, `get_accuracy_for_symbol_horizon(symbol, horizon)`, `get_accuracy_global()`. They read from DB (resolved predictions, optionally only archived). Called from `predict.py` before `build_features()`, then pass the scalars into `build_features()` or into a thin wrapper that adds the accuracy columns to the feature matrix.

### 2.4 Clarifying “use previous accuracy as a feature”

- **AAPL 1-week example:** We create an AAPL 1-week prediction. After 1 week we resolve it (outcome = right/wrong) and store it. When we later make **any** new prediction (e.g. AAPL again, or AAPL 2-week, or even MSFT), we can use:
  - **accuracy_symbol_horizon:** “For this same symbol and same horizon (e.g. AAPL 1w), what fraction of past predictions were correct?” So the next AAPL 1w prediction’s feature vector includes that number.
  - **accuracy_symbol:** “For this symbol (any horizon), what fraction were correct?” So the next AAPL prediction (any horizon) gets that.
  - **accuracy_global:** “Overall accuracy across all symbols/horizons.” So every prediction gets this.
- So “previous accuracy” is not “the outcome of the last single prediction” but “aggregate accuracy over past resolved predictions” (per symbol, per symbol+horizon, or global). That way we have a stable, interpretable feature that the model can use to self-improve (e.g. down-weight when we’re often wrong on this symbol).

### 2.5 Implementation order for self-improving

1. **Resolve past-due predictions** — Implement logic to set `outcome` and `resolved_at` when `end_date` has passed (using price cache for actual return). Expose in UI (✓/✗) and optionally in Log.
2. **Accuracy module** — Implement `get_accuracy_*` from DB (resolved rows, optionally only archived). No UI yet.
3. **Optional accuracy features** — Add `accuracy_symbol`, `accuracy_symbol_horizon`, `accuracy_global` to the feature set when available; in `build_features()` or a wrapper, accept optional kwargs and append these columns (default 0.5 if no history).
4. **Wire into predict/train** — In `get_prediction()` and `train_model()`, call accuracy helpers and pass the scalars into feature building. Retrain so the model sees the new columns; cache key already includes feature set (FEATURE_NAMES), so we add the new names to FEATURE_NAMES and bump or extend cache.
5. **Use archived + resolved in accuracy** — Ensure archived resolved predictions are included in accuracy stats (so “Log” is the main source of truth for “completed prediction” used for future features).

---

## 3. Suggested build order (combined)

| Phase | What | Notes |
|-------|------|--------|
| **A** | Store features + metadata with each prediction | Features at creation (prediction row) + at each refresh (snapshots); Advanced tab shows both. Feature set version for backtest. |
| **B** | Archive + Log | archived flag, Archive button, list only non-archived in table, Log button + Log view. |
| **C** | Resolve past-due predictions | Trading-day window, same threshold; set resolved_at/outcome; mark completed row, show accurate/not; user chooses Archive or Delete. Missing data → notify user, leave unresolved. |
| **D** | Accuracy module + optional accuracy features | get_accuracy_* from DB; add accuracy_* to FEATURE_NAMES and build_features; wire into predict/train. |
| **E** | (Optional) Point-in-time accuracy | For strict backtest, compute accuracy as-of historical date; can come later. |

Phases A and B are your two explicit points; C and D complete the self-improving loop. Phase E is a refinement.

**Implementation status**

| Phase | Backend | UI |
|-------|---------|-----|
| **A** | **Done.** DB: `features_json`, `feature_set_version` on `tracked_predictions`; `get_prediction()` returns `features` (4 dp) + `feature_set_version`; `add_tracked_prediction()` persists them. Features at refresh (snapshots) not yet implemented. | **Done.** Advanced modal shows “Features at prediction time” (from prediction row) and feature set version; “Not recorded” for old rows. |
| **B** | **Done.** DB: `archived`, `archived_at`; `list_tracked_predictions()` returns only active; `list_archived_predictions()`, `archive_prediction(id)`, `restore_prediction(id)`, `get_tracked_prediction(id)`. | **Done.** Archive button (confirm when pre-expiry); Remove with confirm; Log button + Log modal (paginated, Restore, Delete with confirm). |
| **C** | Pending. | Pending. |
| **D** | Pending. | Pending. |

---

## 4. Summary

- **1. Features + metadata on Advanced tab:** Store the feature vector **at creation** (on the prediction row) and **at each refresh** (with each snapshot). Show “features at creation” and at refresh in the Advanced modal. Stored features are for logging/display only; training uses the current feature set. Store a feature set version per prediction for backtest/compare.
- **2. Archive + Log:** No auto-archive. When a prediction completes, mark the row and show accurate/not; user chooses **Archive** or **Delete**. Archive moves to the Log; Remove/Delete require confirmation (double confirm for Delete from Log; confirm for Archive only when not yet expired). Log is paginated; Delete from Log is permanent.
- **3. Self-improving:** Resolve past-due predictions (trading-day window, same threshold as labels). If price data is missing, alert the user and leave unresolved. Compute accuracy from **all** resolved predictions (correct and incorrect); keep incorrect ones in the pool so the accuracy feature is meaningful. Add optional accuracy features and a feature set version for backtesting.

If this matches your vision, next step is to implement in order A → B → C → D (and update PLAN.md / HANDOFF-ML / HANDOFF-UI as we go).

---

## 5. Decisions (locked)

| Topic | Decision |
|-------|----------|
| **Features at creation + refresh** | Store features at creation (on prediction row) and with each refresh (on each snapshot). |
| **Float serialization** | Use canonical rounding (e.g. 4 decimal places) for stored feature JSON. |
| **Old stored features** | Logging/display only; training always uses current feature set. Save a lot of data for future use. |
| **Auto-archive** | No. Archiving is always manual. |
| **Completed flow** | When prediction completes: mark row, show accurate/not; user chooses Archive or Delete. |
| **Delete from Log** | Yes. Log has a Delete option with **double confirmation** (click Delete → then Confirm). Delete is permanent; no restore after delete. |
| **Log size** | No max; paginate if needed. |
| **Confirmations** | **Remove** (active table): always confirm. **Archive**: confirm only when archiving **before** expiry; after expiry, no extra confirmation. **Delete from Log**: double confirm. |
| **Resolution threshold** | Use same threshold as labels (e.g. `UP_THRESHOLD`) for consistency. |
| **Missing price data** | Do not invalidate prediction. Alert user via notification; leave unresolved. |
| **Actual return window** | **Trading days** (same convention as labels). |
| **Feature set version** | Yes. Store with each prediction for backtest and compare. |
| **Feature toggles** | In future, features (including accuracy) should be optional/toggleable. Ignore for now. |
| **Export / Backup** | Not specified for v1; can add later. |

---

## 6. Do incorrect predictions help our accuracy?

**Theoretically: yes — we should keep incorrect predictions in the pool used for accuracy.**

- **Accuracy metric:** Accuracy = correct / total. If we removed incorrect predictions we’d only count correct ones and the fraction would be misleading (e.g. 100% with no information about how often we’re wrong). Incorrect predictions are **required** for the accuracy feature to be meaningful.
- **Model learning:** If we ever train on (features, outcome) pairs, the model learns from both correct and incorrect outcomes. Wrong predictions tell it what feature patterns led to mistakes.
- **In this app:** Users can still **delete** individual predictions (from the table or from the Log). That’s a choice to remove that row from the system; accuracy then recalculates without it. We should **not** encourage deleting predictions just because they were wrong — keeping them improves the quality of the past-accuracy feature and any future training. The doc assumes we **count both correct and incorrect** resolved predictions when computing accuracy.

---

## 7. Implementation changelog

| Date | Change |
|------|--------|
| 2025-02-05 | Backend for Phase A + B: DB columns `features_json`, `feature_set_version`, `archived`, `archived_at`; `get_prediction()` returns features (4 dp) + feature_set_version; `add_tracked_prediction()` accepts and persists them; `list_tracked_predictions()` filters to active only; `list_archived_predictions()`, `archive_prediction()`, `get_tracked_prediction()`. Features at refresh (snapshots) and all UI (Advanced, Archive, Log) pending. |
| 2025-02-05 | UI for Phase A + B: Advanced modal shows “Features at prediction time” and feature set version; Archive button (confirm when pre-expiry), Remove with confirm; Log button + Log modal (paginated, Restore, Delete with confirm). Added `restore_prediction()` in db. scripts/README.md for test_self_improving_backend.py. |

---

## 8. Remaining work (what the app still can't do)

*Use this list when resuming self-improvement work or planning the next sprint.*

| # | Capability | Phase | Notes |
|---|------------|--------|--------|
| 1 | **Store features at each refresh** (with each snapshot) | A | Add `features_json` to `prediction_snapshots`; when adding a snapshot in table build or on Refresh, persist current feature vector. |
| 2 | **Resolve past-due predictions** | C | When `end_date` has passed: compute actual return (trading-day window, same threshold as labels); set `outcome` (1=correct, 0=wrong) and `resolved_at`. |
| 3 | **Mark completed in the table** | C | When resolved or end_date passed: show a clear "completed" mark on the row (e.g. badge or styling). |
| 4 | **Show accurate / not (✓/✗)** on resolved predictions | C | In table and in Log: display outcome (correct vs wrong) once resolved. |
| 5 | **Handle missing price data at resolution** | C | If we can't compute outcome (no data, delisted): alert user via notification; leave prediction unresolved. |
| 6 | **Accuracy module** | D | Implement e.g. `get_accuracy_for_symbol(symbol)`, `get_accuracy_for_symbol_horizon(symbol, horizon)`, `get_accuracy_global()` from DB (resolved rows, active + archived). |
| 7 | **Past accuracy as model features** | D | Add `accuracy_symbol`, `accuracy_symbol_horizon`, `accuracy_global` to feature set; wire into `build_features()` and into `get_prediction()` / `train_model()`. |
| 8 | **Point-in-time accuracy** (for strict backtest) | E | Optional later: compute accuracy as of historical date when training/backtesting. |

**Order to implement:** Phase C (resolve + completed/accurate UI) then Phase D (accuracy module + wire into model). Phase A "features at refresh" can be done anytime. Phase E is optional.
