# AI Trader — Strike price handoff

**When to use this doc:** Implementing or updating strike price functionality (suggested strike, display, backfill, model, resolution). For card layout see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md); for ML see [HANDOFF-ML.md](HANDOFF-ML.md); for scope see [PLAN.md](PLAN.md).

---

## Summary of decisions (locked)

| Topic | Decision |
|-------|----------|
| **Target price** | Focus on **end price** for now. End ≤ peak by definition (safer bet). **Peak** is coming soon — add DB columns for peak (e.g. period_high, period_low) now so we can support peak-based metrics without schema churn later. |
| **Backfill** | A **Backfill** (or equivalent) action recalculates **strike** (not "end price" of the prediction window) for predictions that need it. Show **"-"** when there is an error or missing data. **Critical:** Do not backfill using future data — only use data on or before the prediction’s creation date (and within the prediction window) so backfill is point-in-time safe. |
| **Card display** | **Strike on its own line** on cards. Because we update predicted price each day, show **Initial** and **Updated** on the **Predictions** page. Format: `Initial: $600 PUT 75%` and `Updated: $600 PUT 75%`. On the **Best Trade** tab, show **Initial** only (same format: e.g. `$600 PUT 75%`). |
| **Strike source v1** | **Predicted price at expiry** (not ATM at creation). App logic derives strike from entry + direction + vol-based expected move; rounded to standard increments. Model still returns ATM for compatibility; caller (app_logic) uses `compute_predicted_strike()`. **Options chain** (e.g. yfinance) later; document as follow-up. |
| **Expiry** | **Defer** storing/displaying a separate expiry field. Document. For now, the selectable **horizon** (1w, 2w, 1mo, 2mo, 3mo) is the de facto "expiry"; we can swap in real options expiry later. |
| **Model** | Model **suggests the strike** — for now that is the **price at expiry** (model output). |
| **Resolution (✓/✗)** | **End only:** "Did it end at or better than the predicted price?" No peak in resolution logic for now. |
| **Backtest / metrics** | Add **visual metrics** in v1 (e.g. strike hit % or similar in Analytics). |
| **Card layout** | Strike gets its **own line** on cards. |
| **Streamlit** | **React only** for strike display; no requirement to show strike in Streamlit for this feature. |
| **Best Trade vs manual** | **Same logic** for both: both use the "best" strike price. "Best" is still defined by **confidence** — confidence that we hit that strike price. |
| **Strike format** | **Standard increments** (e.g. $0.50 or $1 by symbol/price tier) for storage and display. |
| **Starting price + strike** | **Entry** = price at creation (last close on or before created_at). **Strike** = predicted price at end of horizon (where we think price will be). Both stored and displayed; strike derived from entry + direction + expected move (vol-based). |
| **Confidence meaning** | **Single confidence = probability we hit the suggested strike** (Option B). So "Call @ $150, 75%" means 75% chance close ≥ $150. One score; direction + strike + confidence tell one story. Model (or later phase) should be trained/derived to predict "hit strike" (or we derive from current model and document). |
| **Red/green bubble (Updated)** | Current logic is "more/less confident in *original* direction." With strike-based confidence, redefining red/green (e.g. green = more confident we hit strike, red = less) may be needed. **If this cannot be done super easily, make a note and defer** to a later change. |

---

## Scope for implementation

*(Chunks 1–8 implemented; see Implementation status. Remaining: TODO (later) below.)*

- **DB:** Optional columns `suggested_strike`, `period_high`, `period_low`, `starting_price` on `tracked_predictions`; backfill point-in-time safe. **Done.**
- **Starting price / strike at creation:** Entry (starting_price) and strike (suggested_strike) stored; strike = predicted price at expiry (vol-based), not ATM. **Done.**
- **Model:** get_prediction returns suggested_strike (rule-based ATM); app_logic uses `compute_predicted_strike(entry, direction, horizon, symbol)` for stored/display strike. build_labels_hit_strike for future P(hit strike). **Done.** Confidence remains P(direction) until hit-strike training.
- **Display:** Strike on own line; Initial/Updated as `$X PUT/CALL N%`. **Best Trade cards:** title = ticker + strike + CALL/PUT; Accuracy line (% only); Entry line (price at creation, 2 decimals). **Done.**
- **Resolution:** End-only; strike-aware when suggested_strike set; fallback direction-only. **Done.**
- **Analytics:** Strike hit % in modal. **Done.**
- **Red/green:** Deferred; see TODO (later).

---

## Out of scope / later

- **Peak in resolution:** Use peak only for future "strike hit" or backtest metrics; not for ✓/✗ resolution in this phase.
- **Options chain:** Real strikes/expiries from yfinance (or similar) as a follow-up; update docs when added.
- **Separate expiry field:** Deferred; horizon is de facto expiry.
- **Streamlit strike display:** Not required for this feature.
- **Two confidence scores:** We use one (strike-hit confidence); no separate "direction" confidence in UI.

---

## Implementation status

- **Chunk 1 (Schema) — Done:** `tracked_predictions` has optional `starting_price`, `suggested_strike`, `period_high`, `period_low`. Migrations in `ai_trader/db.py`; `add_tracked_prediction` accepts and persists them.
- **Chunk 2 (Strike at creation) — Done:** **Entry** = `compute_starting_price(symbol, created_at)` (last close on or before created_at). **Strike** = `compute_predicted_strike(entry, direction, horizon, symbol)` — predicted price at expiry (historical vol scaled to horizon, direction applied; fallback 2% move; rounded to $0.50/$1). `create_prediction`, `track_best_trade_prediction`, and `get_best_predictions_preview` use both. Legacy `compute_starting_price_and_strike()` still exists (returns entry + ATM) for backward compatibility where needed.
- **Chunk 3 (Backfill) — Done:** `backfill_strike_for_predictions()` recalculates starting_price and suggested_strike using only data on or before each prediction's creation date (point-in-time safe). Uses `compute_starting_price(..., prices_df=df_safe)` and `compute_predicted_strike(..., prices_df=df_safe)` with each prediction's recommendation and horizon. `update_prediction_strike()` in db.py. POST /api/backfill runs strike backfill then snapshot backfill; response includes `strike_updated`, `strike_errors`.
- **Chunk 4 (Display pipeline) — Done:** `build_prediction_display_rows()` and `build_synthetic_display_row()` in `table.py` add `strike_display`, `starting_price_display` (Entry, 2 decimals), and format Initial/Updated as `$X PUT/CALL N%`. API returns same shape; frontend `DisplayRow` includes `strike_display`, optional `starting_price_display`, `recommendation`.
- **Chunk 5 (React cards) — Done:** **Predictions tab:** strike on own line ("Strike: $X" / —). **Best Trade cards:** title line = ticker + strike + CALL/PUT (no "Strike:" label); **Entry** line (e.g. "Entry: $422.56"); **Accuracy** line (bubble with % only). `get_best_predictions_preview` uses `compute_starting_price` + `compute_predicted_strike`; `build_synthetic_display_row(..., starting_price=..., suggested_strike=...)`. `.card-strike`, `.card-strike-inline`, `.card-direction-inline`, `.card-entry` in index.css.
- **Chunk 6 (Model) — Done:** get_prediction() and get_prediction_as_of() return **suggested_strike** (rule-based ATM at last close). Stored/display strike comes from app_logic's `compute_predicted_strike`, not the model. labels.py: **build_labels_hit_strike()** for future P(hit strike) training. Confidence remains P(direction); P(hit strike) training is future work. See HANDOFF-ML.
- **Chunk 7 (Resolution) — Done:** resolve_past_due_predictions() is strike-aware (end only): when suggested_strike is present, outcome = correct if (call and end_close ≥ strike) or (put and end_close ≤ strike). When suggested_strike is missing, fall back to direction-only (return vs UP_THRESHOLD).
- **Chunk 8 (Analytics) — Done:** get_accuracy_stats_strike() in db.py; API analytics includes accuracy_strike; ModalAnalytics shows "Strike hit %" (resolved predictions that had suggested_strike).
- **Chunk 9 (Red/green bubble) — TODO (later):** Redefine Updated bubble so green = more confident we hit strike, red = less. If not trivial, keep current logic; see HANDOFF-UI § Bubbles.

---

## TODO (later)

- **Red/green bubble (chunk 9):** Consider redefining the Updated prediction bubble: green = more confident we hit the suggested strike, red = less. Current behaviour (green = more confident in *original* direction) is kept until this is done. See HANDOFF-UI § Bubbles.

---

## Key files (to update when implementing)

| Area | Files |
|------|--------|
| DB | `ai_trader/db.py` — migrations for suggested_strike, period_high, period_low, **starting_price** (done). |
| App logic | `ai_trader/app_logic.py` — **compute_starting_price()** (entry), **compute_predicted_strike()** (predicted price at expiry). **create_prediction / track_best_trade_prediction / get_best_predictions_preview** use both. **backfill_strike_for_predictions** point-in-time backfill (done). |
| Display rows | `ai_trader/ui/table.py` — **strike_display**, Initial/Updated format $X PUT/CALL N% (done). |
| API | `api/main.py` — display row shape includes strike_display (done). |
| React cards | `frontend/src/PredictionCard.tsx` — Predictions: strike line (Strike: $X / —), Initial/Updated. Best Trade: title = ticker + strike + CALL/PUT, Entry line, Accuracy bubble (% only) (done). |
| Analytics | `frontend/src/ModalAnalytics.tsx` — **Strike hit %** metric (done). db: get_accuracy_stats_strike(). |
| ML | `ai_trader/model/` — **predict**: suggested_strike in return (rule-based). **labels**: build_labels_hit_strike for future P(hit strike). See HANDOFF-ML. |

---

## References

- [PLAN.md](PLAN.md) §5 — Strike (chunks 1–8 done; TODOs)
- [HANDOFF-ML.md](HANDOFF-ML.md) — Model, labels, strike/options chain
- [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) — Card layout, Initial/Updated, strike line
- [HANDOFF-UI.md](HANDOFF-UI.md) — Bubbles (red/green defer note)
