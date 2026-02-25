# Bugs fixed — log

**Purpose:** Record bugs we fix, root cause, and context so similar issues are easier to diagnose and avoid. Add new entries when fixing non-trivial bugs.

**Format per entry:** Title, date, symptom, root cause, fix, and pointers to code/docs.

---

## 1. Resolved PUT marked correct when close was above strike (strike-aware resolution + message)

**Date:** 2025-02-18

**Symptom:** A resolved prediction card showed:
- SPY $673 PUT, Entry $681.27, Close $681.75
- Marked as **correct** (green ✓) with message **"Closed $-8.75 below strike"**

Close ($681.75) is **above** the strike ($673), so for a PUT the prediction should be **wrong** (we want price at or below strike). The negative dollar amount in "below strike" was also confusing.

**Root cause:**

1. **Wrong outcome in DB:** At resolution time, `suggested_strike` was missing for this prediction (e.g. created before backfill or strike not yet stored). Resolution then used **direction-only** fallback: compare actual return vs `UP_THRESHOLD` and match to call/put. Entry→Close return was ~0, so "put" matched "no big up move" → outcome stored as correct (1). Strike-based rule (put correct only when `end_close <= strike`) was never applied.
2. **Message from stored outcome:** The card showed the "hit" message and used `belowDollar = (strike - endClose).toFixed(2)` for a PUT hit. When close > strike that’s negative ("$-8.75"), so the UI showed "Closed $-8.75 below strike" — wrong wording and confusing sign.

**Fix:**

1. **Resolution (app_logic):** When `suggested_strike` is missing at resolution time, **derive** it from `starting_price` using `compute_predicted_strike(..., prices_df=df_safe)` (point-in-time) so strike-aware logic is used when possible instead of direction-only. See `resolve_past_due_predictions()` in `ai_trader/app_logic.py`.
2. **Recompute stored outcomes:** Added `recompute_resolved_outcomes()` (app_logic) and `list_resolved_with_strike()` / `update_prediction_outcome()` (db). For every resolved row that has `suggested_strike` and `end_close`, recompute outcome from rules (call: end ≥ strike, put: end ≤ strike) and update DB if different. Run on **startup**, **Refresh**, and **Backfill** so existing wrong rows get corrected.
3. **Card display (frontend):** In `ResolvedPredictionCard`, derive **hit** and **message** from actual `end_close` vs `suggested_strike` (and recommendation), not from stored `outcome`. Use `Math.abs()` for the dollar amount and choose "above" vs "below" from the sign of the difference so we never show a negative amount with "below". Status circle (✓/✗) and bubble color also use this derived hit so the card is correct even before recompute runs. See `buildResultsPrimaryLine()` in `frontend/src/ResolvedPredictionCard.tsx`.

**Pointers:** Resolution logic — `ai_trader/app_logic.py` (`resolve_past_due_predictions`, `recompute_resolved_outcomes`). Strike rules — [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) (Chunk 7). Resolved card — [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md), `frontend/src/ResolvedPredictionCard.tsx`.

**Takeaway:** When resolution has a fallback (e.g. direction-only when strike is missing), prefer deriving the missing field at resolution time so the primary rule applies. For already-resolved rows, recompute and update outcome when we have the data. In the UI, derive display (message and ✓/✗) from actual data (close vs strike) so the card is correct even if stored outcome was wrong.

---

## 2. Best Trade Track de-dupe ignored calendar day (next-day Track updated instead of inserted)

**Date:** 2025-02-25

**Symptom:** User tracks a Best Trade suggestion one day (e.g. noon). Next morning (e.g. 8am California) they track the same symbol+horizon again from Best Predictions. The app showed **"Updated existing prediction"** instead of treating it as a new day’s prediction. UX was confusing: the user expected "Tracking …" for a new day.

**Root cause:** De-dupe for Best Trade Track was defined as **one active row per (symbol, horizon)** with no notion of "day". `get_active_best_trade_prediction(symbol, horizon)` returned any non-archived Best Trade row for that pair. So the previous day’s row (still active, not past due) was found and **updated** instead of inserting a new row. This was a design oversight: "same prediction" should mean same (symbol, horizon) **and** same calendar day.

**Fix:**

1. **DB:** `get_active_best_trade_prediction(symbol, horizon, created_date=None)` — added optional `created_date` (YYYY-MM-DD). When provided, the query only returns a row whose `created_at` equals that date (UTC). So we can have one Best Trade row per **(symbol, horizon, day)**.
2. **App logic:** In `track_best_trade_prediction`, when deciding update vs insert, we now look for an existing row **only for today (UTC)**: `get_active_best_trade_prediction(symbol, horizon, created_date=today_utc)`. If found → update ("Updated existing …"). If not (e.g. last row was yesterday) → insert ("Tracking …").
3. **Tests:** Added `test_track_best_trade_prediction_next_day_creates_new_row` in `tests/test_track_dedup.py`; updated module docstring to describe per-day dedupe.

**Pointers:** `ai_trader/db.py` (`get_active_best_trade_prediction`), `ai_trader/app_logic.py` (`track_best_trade_prediction`). Best Trade behavior — [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). Dedupe tests — `tests/test_track_dedup.py`.

**Takeaway:** When de-duping user-initiated records (e.g. "one per symbol+horizon"), consider whether **calendar day** (or another time boundary) should be part of the key. Otherwise "next day" actions can incorrectly overwrite the previous day’s record. Use UTC consistently for "today" unless product explicitly requires a user timezone.
