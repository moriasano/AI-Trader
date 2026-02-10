# AI Trader — Self-improving handoff

**When to use this doc:** When working on archive/log, resolve, accuracy-as-feature, or the self-improving pipeline. For UI layout see [HANDOFF-UI.md](HANDOFF-UI.md); for model/features see [HANDOFF-ML.md](HANDOFF-ML.md); for scope see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md).

---

## Checkpoint

**Date:** 2025-02-06  
**Next focus:** Hook resolved/accuracy data into the self-improvement system (Phase D). See **Remaining work** below.

**Current state:** App runs via **React** (`npm run dev`, open http://localhost:5173) or **Streamlit** (`streamlit run app.py`) for debugging. Create prediction, cards/table (📊 Advanced | 📦 Archive | 🗑️ Remove), Refresh, **View Archived**, **Analytics** (modal). Phases A + B + C done: features at creation/refresh, Archive/Log, **resolve past-due** (options-style), Result ✓/✗ in table and Log, Analytics modal (counts, distribution, accuracy). **TODO — Self-improvement:** Resolved outcomes and accuracy stats are computed and shown in Analytics but **not yet wired into training or prediction**. Phase D (accuracy module + accuracy as features in the model) must be implemented later to complete the feedback loop.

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
- **At each refresh:** Feature vector with each snapshot. **Done** (`features_json`, `feature_set_version` on `prediction_snapshots`; persisted when adding snapshot).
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
- **Resolve step (Phase C):** When `end_date` has passed, compute actual return **by end date** (options-style: start close vs end close, same threshold as labels). Set `outcome` (1=correct, 0=wrong) and `resolved_at`. If price data missing, notify user and leave unresolved. See [PHASE-C-PLAN.md](PHASE-C-PLAN.md) for details.
- **Accuracy module (Phase D):** `get_accuracy_for_symbol(symbol)`, `get_accuracy_for_symbol_horizon(symbol, horizon)`, `get_accuracy_global()` from DB (resolved rows). Add `accuracy_symbol`, `accuracy_symbol_horizon`, `accuracy_global` to feature set; wire into `build_features()` and predict/train. Default 0.5 when no history.
- **Incorrect predictions:** Keep in the pool; accuracy = correct/total. Deleting wrong predictions is a user choice; we do not encourage it for model quality.

**Design principles (how we want the feedback loop to work)**

- **Use only past info.** When we feed accuracy into the model (for training or for a new prediction), we must only use resolutions that have already happened by that date. Never use future outcomes. So when building features for a given date, accuracy is computed only from predictions whose `end_date` is before that date (point-in-time). This keeps the loop honest and avoids lookahead.
- **Actually learn from each outcome.** In addition to feeding aggregate accuracy as features, we use each resolved prediction as a direct lesson: the stored feature vector at creation time plus the actual outcome (right/wrong or actual direction). Those become extra training examples so the model learns from individual results, not just from a summary like “we’ve been right 60% of the time.” Only use resolved rows whose `feature_set_version` matches the current feature set so columns align.

### Build order (phases)

| Phase | What | Status |
|-------|------|--------|
| **A** | Store features + metadata at creation (and at refresh with snapshots) | **Done.** Creation and refresh both persist features_json + feature_set_version. |
| **B** | Archive + Log | **Done.** |
| **C** | Resolve past-due predictions; mark completed; show ✓/✗ | Pending. |
| **D** | Accuracy module + optional accuracy features in model | Pending. |
| **D+** | Use only past info (point-in-time accuracy); learn from each outcome (resolved rows as training data) | Pending. See design principles above. |
| **E** | (Optional) Point-in-time accuracy for backtest | Later. |

---

## Remaining work

| # | Capability | Phase | Notes |
|---|------------|--------|--------|
| 1 | Store features at each refresh (with each snapshot) | A | **Done.** prediction_snapshots has features_json, feature_set_version; add_prediction_snapshot persists them. |
| 2 | Resolve past-due predictions | C | end_date passed → compute actual return by end date (options-style), same threshold; set outcome, resolved_at. See [PHASE-C-PLAN.md](PHASE-C-PLAN.md). |
| 3 | Mark completed in table | C | Show "completed" mark on row when resolved or end_date passed. If UI is cards, card has Result placeholder — Phase C fills with ✓/✗. See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). |
| 4 | Show accurate/not (✓/✗) on resolved | C | In table (or card Result slot) and Log. |
| 5 | Handle missing price data at resolution | C | Notify user; leave unresolved. |
| 6 | Accuracy module | D | get_accuracy_for_symbol, get_accuracy_for_symbol_horizon, get_accuracy_global from DB. |
| 7 | Past accuracy as model features | D | Add accuracy_* to feature set; wire into build_features, get_prediction, train_model. |
| 8 | Use only past info (point-in-time accuracy) | D+ | When computing accuracy for training or prediction, use only resolutions with end_date before the date we're building features for. No future info. |
| 9 | Learn from each outcome | D+ | Use resolved predictions (stored features + actual outcome) as extra training examples; only rows with matching feature_set_version. |
| 10 | Point-in-time accuracy (backtest) | E | Optional later. |

**Order:** Phase C (resolve + completed/accurate UI) then Phase D (accuracy module + wire into model). Phase D+ (use only past info, learn from each outcome) with or right after D. Phase A "features at refresh" anytime. Phase E optional.

---

## Key files

| Path | Purpose |
|------|--------|
| [ai_trader/db.py](../ai_trader/db.py) | tracked_predictions (features_json, feature_set_version, archived, archived_at, outcome, resolved_at); prediction_snapshots (features_json, feature_set_version); add_prediction_snapshot persists features at refresh; list_tracked_predictions (active), list_archived_predictions, archive_prediction, restore_prediction, get_tracked_prediction. |
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | Returns features (4 dp) + feature_set_version; add_tracked_prediction persists at creation; table.py passes them to add_prediction_snapshot at refresh. |
| [scripts/test_self_improving_backend.py](../scripts/test_self_improving_backend.py) | Test backend without UI. See [scripts/README.md](../scripts/README.md). |

---

## Decisions

| Topic | Decision |
|-------|----------|
| Features at creation + refresh | Store on prediction row and with each snapshot. |
| Float serialization | 4 decimal places for stored feature JSON. |
| Old stored features | Logging/display only; training uses current feature set. |
| Auto-archive | No. Archiving is always manual. |
| Completed flow | Mark row, show accurate/not; user chooses Archive or Delete. |
| Delete from Log | Double confirmation; permanent. |
| Log size | No max; paginate. |
| Resolution | Same threshold as labels; **by end date** (options-style, not trading-day count). Missing data → notify user, leave unresolved. See [PHASE-C-PLAN.md](PHASE-C-PLAN.md). |

---

## Implementation changelog

| Date | Change |
|------|--------|
| 2025-02-05 | Phase A + B backend: features_json, feature_set_version, archived, archived_at; get_prediction returns features; add_tracked_prediction persists; list active/archived, archive, get_tracked_prediction. |
| 2025-02-05 | Phase A + B UI: Advanced shows features at prediction time; Archive (confirm when pre-expiry), Remove with confirm; Log modal (paginated, Restore, Delete with confirm). restore_prediction(). scripts/README. |
| 2025-02-06 | Phase A complete: prediction_snapshots has features_json, feature_set_version; add_prediction_snapshot accepts and persists them; table.py passes features from get_prediction when adding snapshot. |
| 2025-02-06 | Design principles added: (1) Use only past info — point-in-time accuracy, no future outcomes. (2) Actually learn from each outcome — resolved rows as extra training examples. Phase D+ and remaining work #8–9. |
