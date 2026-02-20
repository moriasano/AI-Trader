# Proposal: Best Trade Full Log and Self-Improving Training

**Status:** Implemented (Best Trade full log: table, write on preview, resolve, Performance from log, View log modal, Phase D+ from log + dedupe).  
**When to use this doc:** Planning or implementing the Best Trade “full log” (record every suggestion, log modal, exclude-from-training), shared resolution helper, and split performance metrics. See also [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md), [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md), and the Cursor plan that references this proposal.

---

## 1. Goal

- **Record every Best Trade suggestion** (12 per run: 4 horizons × 3 cards) so we accumulate large training volume.
- **Best Trade “full log”** — a list (e.g. in a modal on the Best Trade page) of all suggestions that ever appeared, with the ability to **exclude** entries from training (row stays visible, marked “Excluded”).
- **Two performance surfaces:** Best Trade = metrics over all log entries (excluding excluded); Predictions = metrics over tracked + manual, as today.
- **Track unchanged:** User still clicks Track to add a suggestion to the Predictions tab; only that adds to `tracked_predictions`.
- **Self-improving:** Phase D+ training uses resolved rows from both `tracked_predictions` and the new log (with dedupe and excluding excluded log rows).

---

## 2. Current state (brief)

| Area | Current behavior |
|------|------------------|
| Get Best | 4 × preview per horizon, 3 cards each; **no DB write**. |
| Persistence | Grid + tracked keys in **sessionStorage** only. |
| Track | Adds one row to `tracked_predictions` with `source='best_trade'`. |
| Best Trade metrics | Only **tracked** rows (`get_accuracy_stats(source='best_trade')`, `count_best_trade_predictions()`). |
| Resolution | `resolve_past_due_predictions()` and `resolve_past_due_log()` at startup and Refresh; shared `compute_resolution_for_row()`. |
| Training (Phase D+) | `_build_resolved_XY()` merges resolved rows from `tracked_predictions` and `best_trade_log` (excluded=0), deduped; prefer tracked. |

---

## 3. Design decisions (locked)

| Topic | Decision |
|-------|----------|
| **Storage** | New table **`best_trade_log`** (separate from `tracked_predictions`). |
| **One-per-day rule** | At most one log entry per **(symbol, horizon, created_at date)**. When inserting the 12 from a run: if an entry for (symbol, horizon, today) exists, **replace** it; otherwise insert. Avoids bloat from repeated Get Best in one day. |
| **Timezone** | All dates for the log (and for this rule) use **UTC**. `created_at` is set from server UTC; the “day” in one-per-day is `date(created_at)` in UTC. So evening in US time may already be “tomorrow” in the log. We stay consistent: no user timezone; same rule for training dedupe and log. See also [scripts/inspect_best_trade_log.py](../scripts/inspect_best_trade_log.py). |
| **Resolution** | Shared helper that, given a row + price data, computes outcome and start/end close (strike-aware). Used for both `tracked_predictions` and `best_trade_log`. Resolution for log runs at startup and on Refresh (same as today). |
| **Delete from log** | **Exclude from training only.** Set `excluded_from_training = 1`. Row stays in the list, marked (e.g. “Excluded” badge); training and Best Trade metrics ignore it. |
| **Best Trade Performance** | No toggle. Always “all log entries” (excluding excluded). Label clearly, e.g. **“Performance (all suggestions)”** — expect many more predictions here than on Predictions. |
| **Snapshots** | Log rows do **not** get `prediction_snapshots`; no daily refresh. Saves compute; resolution only needs creation-time data + `end_date`. |
| **Training dedupe** | When building Phase D+ training data from both tables, **dedupe** by (symbol, horizon, created_at date, recommendation); keep one (e.g. prefer `tracked_predictions`). |

---

## 4. Data model: `best_trade_log`

- **Columns:** id, symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version, starting_price, suggested_strike, resolved_at, outcome, start_close, end_close, **excluded_from_training** (integer 0/1, default 0).
- **Get Best flow:** After building the 12 preview rows (backend), write to `best_trade_log` applying the one-per-(symbol, horizon, date) rule (replace if exists for today).
- **Track:** Unchanged — only inserts into `tracked_predictions` with `source='best_trade'`. A suggestion can exist in both: once in the log (for “all that ever showed” + training), once in tracked_predictions (for Predictions list and Predictions metrics).

---

## 5. API and UI

- **Backend:**  
  - Extend preview flow to write the 12 rows to `best_trade_log` (with one-per-day rule).  
  - `list_best_trade_log(limit, offset, include_excluded?)` (or equivalent) for the modal.  
  - `set_log_entry_excluded(id, excluded)` for “exclude from training.”  
  - `list_past_due_unresolved_log()` + resolve log entries (using shared resolution helper).  
  - `get_accuracy_stats_log(exclude_excluded=True)` for Best Trade Performance.  
- **Frontend:**  
  - Best Trade: Performance widget labeled “Performance (all suggestions),” fed from log stats.  
  - “View log” (or similar) opens a modal with paginated list of all log entries; each row has an “Exclude from training” action (and badge when excluded).  

---

## 6. Resolution and training

- **Shared helper:** Extract from current `resolve_past_due_predictions()` a function that takes a row (dict with symbol, recommendation, horizon, suggested_strike, starting_price, created_at, end_date, …) and price DataFrame, and returns (outcome, start_close, end_close). Use it for both `tracked_predictions` and `best_trade_log` resolution.
- **Training (Phase D+):** Collect resolved rows from `tracked_predictions` and from `best_trade_log` where `excluded_from_training = 0`. Dedupe by (symbol, horizon, created_at date, recommendation); then use as training examples (features + outcome). Prefer `tracked_predictions` when the same prediction exists in both.

---

## 7. References

- **Plan (Cursor):** The plan that led to this proposal is in `.cursor/plans/` and references this doc as the implementation spec.
- **Tabs / Best Trade:** [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md) — update when this feature is implemented (Performance data source, Get Best writes to log, new modal).
- **Self-improving:** [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md) — Phase D+ will consume both tables with dedupe.
- **Scope:** [PLAN.md](PLAN.md) — add this as a TODO / next-work item and link here.
