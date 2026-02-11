# Phase C: Resolve past-due predictions + completed/accurate UI

**Status:** **Done.** All deliverables (C1–C6) are implemented: resolution at app start and on Refresh, ✓/✗ in table and Log and React cards, inline message for unresolvable (missing price data), `get_accuracy_stats` in Analytics modal. **Resolution is now strike-aware** when a prediction has `suggested_strike` set (end-only: call = end ≥ strike, put = end ≤ strike); see [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

**Purpose:** When a prediction’s `end_date` has passed, compute whether it was correct (actual return vs threshold), store `outcome` and `resolved_at`, and show completed/✓✗ in the table and Log. Enables Phase D (accuracy as features) and accuracy stats in the UI.

**Reference:** [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md) §2, §7 items 2–5.

**Reference:** Tabs and Best Trade are **done**; see [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). This doc describes how Phase C (resolution) was specified and implemented; use it when working on resolve logic or outcome semantics.

---

## 1. Breakdown (what to build)

| # | Deliverable | Description |
|---|-------------|-------------|
| **C1** | **Resolution logic** | When `end_date` has passed: compute actual return **by end date** (options-style). Price at start (created_at or first trading day on/after) vs price at end (last trading day on or before `end_date`). Return = (close_end - close_start) / close_start. Same **threshold** as labels (e.g. 1% = “up”): actual_return > UP_THRESHOLD ⇒ call (1), else put (0). Set `outcome` (1 = correct, 0 = wrong) and `resolved_at`. |
| **C2** | **When resolution runs** | **App start and Refresh only.** Check “do we need to resolve?” by date: find rows with `end_date < today` and `resolved_at IS NULL`; run resolution for those. No “Resolve all” button. |
| **C3** | **Missing price data** | If we can’t get start or end close (e.g. symbol delisted, data gap), leave unresolved. Show a **small inline message** (error case, low-key so it’s not annoying), e.g. “Could not resolve 2 predictions (insufficient price data).” |
| **C4** | **Completed mark in table** | Rows where `resolved_at` is set OR `end_date` has passed get a “completed” indicator (e.g. badge or column). |
| **C5** | **✓ / ✗ in table and Log** | For resolved rows only: show ✓ (correct) or ✗ (wrong) based on `outcome`. Same in View Archived / Log modal. If the predictions UI is cards (see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md)), fill the card’s Result slot (currently a placeholder) with ✓/✗. |
| **C6** | **DB** | `tracked_predictions` already has `resolved_at`, `outcome`. Add `resolve_prediction(prediction_id, outcome, resolved_at)` and `list_predictions_past_due_unresolved()` for “end_date < today AND resolved_at IS NULL”. |

---

## 2. General plan (implementation order)

1. **DB**  
   - Confirm `resolved_at` (TEXT) and `outcome` (INTEGER, 0/1) exist on `tracked_predictions` (already in handoff).  
   - Add `resolve_prediction(prediction_id: int, outcome: int, resolved_at: str) -> None`. (Implemented; now also accepts optional `start_close`, `end_close` and stores them on the row — see [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) and [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).)  
   - Optional: `list_predictions_past_due_unresolved() -> List[dict]` to find rows with `end_date < today` and `resolved_at IS NULL`.

2. **Resolution engine (options-style: by end date)**  
   - Use `UP_THRESHOLD` from `labels.py` (e.g. 1% = "up").  
   - For a prediction: `created_at`, `end_date`, `recommendation` (call/put).  
   - Load price series. **Start:** close on `created_at` (or first trading day on or after). **End:** close on last trading day on or before `end_date` (weekends/holidays use previous close).  
   - Actual return = (close_end - close_start) / close_start. actual_return > UP_THRESHOLD ⇒ call (1), else put (0).  
   - Correct if (prediction call and actual 1) or (prediction put and actual 0) ⇒ outcome=1; else outcome=0.  
   - If start or end close is missing, leave unresolved and report in the inline message.

3. **Where to call resolution**  
   - **App start and Refresh only.** Call `resolve_past_due_predictions()` from the same place that loads the table or runs Refresh: (a) list unresolved past-due (`end_date < today`, `resolved_at IS NULL`), (b) for each, compute outcome and call `resolve_prediction(...)`, or collect for the inline message if unresolvable. No "Resolve all" button.

4. **UI**  
   - **Table (or cards):** Add a column or badge for “Completed” (resolved or end_date passed). For resolved rows, show ✓ (outcome=1) or ✗ (outcome=0). If the main predictions view is cards ([HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md)), the card already has a Result placeholder — Phase C fills it with ✓/✗.  
   - **Log (View Archived):** Same ✓/✗ for archived resolved predictions.  
   - **Missing-data message:** Small **inline** line/section only (e.g. “2 predictions could not be resolved (insufficient price data).”) — error case, keep it low-key.

5. **Tests**  
   - Unit test: given price series and created_at/end_date/horizon, compute expected outcome; test resolve logic in isolation (mocked DB and price data).  
   - Integration: add a prediction with past end_date, run resolve, assert outcome and resolved_at set.

---

## 3. Considerations (decisions locked)

- **Options-style: end date only**  
  Resolution uses the **calendar end_date** (like option expiry). Return = (close at end − close at start) / close at start. Start = created_at (or first trading day on/after); end = last trading day on or before `end_date`. Same `UP_THRESHOLD` (e.g. 1%) to decide "up" vs "down". We do **not** use trading-day count for resolution.

- **When to run**  
  App start and Refresh only. Check for rows with `end_date < today` and `resolved_at IS NULL`; run resolution for those. No "Resolve all" button.

- **Timezone / "today"**  
  Use same "today" as elsewhere (e.g. `datetime.utcnow().strftime("%Y-%m-%d")`).

- **Idempotency**  
  Only resolve when `resolved_at IS NULL` and `end_date < today`. Never overwrite an existing resolution.

- **Display**  
  ✓/✗ only when resolved. When end_date passed but unresolved (e.g. missing data), show "Completed" or "Pending" without ✓/✗; missing-data message is a small inline line.
