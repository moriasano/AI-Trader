# AI Trader — Strike price handoff

**When to use this doc:** Implementing or updating strike price functionality (suggested strike, display, backfill, model, resolution). For card layout see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md); for ML see [HANDOFF-ML.md](HANDOFF-ML.md); for scope see [PLAN.md](PLAN.md).

---

## Summary of decisions (locked)

| Topic | Decision |
|-------|----------|
| **Target price** | Focus on **end price** for now. End ≤ peak by definition (safer bet). **Peak** is coming soon — add DB columns for peak (e.g. period_high, period_low) now so we can support peak-based metrics without schema churn later. |
| **Backfill** | A **Backfill** (or equivalent) action recalculates **strike** (not "end price" of the prediction window) for predictions that need it. Show **"-"** when there is an error or missing data. **Critical:** Do not backfill using future data — only use data on or before the prediction’s creation date (and within the prediction window) so backfill is point-in-time safe. |
| **Card display** | **Strike on its own line** on cards. Because we update predicted price each day, show **Initial** and **Updated** on the **Predictions** page. Format: `Initial: $600 PUT 75%` and `Updated: $600 PUT 75%`. On the **Best Trade** tab, show **Initial** only (same format: e.g. `$600 PUT 75%`). |
| **Strike source v1** | **Rule-based** for v1 (e.g. ATM at creation, standard increments). **Options chain** (e.g. yfinance) later; document as follow-up. |
| **Expiry** | **Defer** storing/displaying a separate expiry field. Document. For now, the selectable **horizon** (1w, 2w, 1mo, 2mo, 3mo) is the de facto "expiry"; we can swap in real options expiry later. |
| **Model** | Model **suggests the strike** — for now that is the **price at expiry** (model output). |
| **Resolution (✓/✗)** | **End only:** "Did it end at or better than the predicted price?" No peak in resolution logic for now. |
| **Backtest / metrics** | Add **visual metrics** in v1 (e.g. strike hit % or similar in Analytics). |
| **Card layout** | Strike gets its **own line** on cards. |
| **Streamlit** | **React only** for strike display; no requirement to show strike in Streamlit for this feature. |
| **Best Trade vs manual** | **Same logic** for both: both use the "best" strike price. "Best" is still defined by **confidence** — confidence that we hit that strike price. |
| **Strike format** | **Standard increments** (e.g. $0.50 or $1 by symbol/price tier) for storage and display. |
| **Starting price + strike** | Implement **both together**: one "price at creation" used for display and for strike/ATM logic. |
| **Confidence meaning** | **Single confidence = probability we hit the suggested strike** (Option B). So "Call @ $150, 75%" means 75% chance close ≥ $150. One score; direction + strike + confidence tell one story. Model (or later phase) should be trained/derived to predict "hit strike" (or we derive from current model and document). |
| **Red/green bubble (Updated)** | Current logic is "more/less confident in *original* direction." With strike-based confidence, redefining red/green (e.g. green = more confident we hit strike, red = less) may be needed. **If this cannot be done super easily, make a note and defer** to a later change. |

---

## Scope for implementation

- **DB:** Add optional columns to `tracked_predictions`: e.g. `suggested_strike` (REAL), and columns for **peak** (e.g. `period_high`, `period_low` or equivalent) for future use. No backfill of strike with inferred values that use future data; backfill action only recalculates strike using point-in-time-safe data, shows "-" on error/missing.
- **Starting price:** Store and display **price at creation** (starting price) on cards; use it for ATM/strike rule where needed. Same source for "Initial" strike and display.
- **Model:** Model outputs suggested strike (price at expiry for now) and single confidence = P(hit strike). Training/labels may need to change to "hit strike" (e.g. close ≥ strike for call, close ≤ for put) or a derived layer; document in HANDOFF-ML.
- **Display:** Predictions page cards: own line for strike; Initial line `$X PUT/CALL N%`, Updated line same format. Best Trade cards: Initial only, same format. React only for strike UI.
- **Resolution:** Keep end-only: correct if close at end_date is at or better than predicted (vs suggested strike / direction). No peak in resolution yet.
- **Analytics:** Add visual metrics (e.g. strike hit % or equivalent) in v1.
- **Red/green:** Defer redefinition if not trivial; document in HANDOFF-UI or here.

---

## Out of scope / later

- **Peak in resolution:** Use peak only for future "strike hit" or backtest metrics; not for ✓/✗ resolution in this phase.
- **Options chain:** Real strikes/expiries from yfinance (or similar) as a follow-up; update docs when added.
- **Separate expiry field:** Deferred; horizon is de facto expiry.
- **Streamlit strike display:** Not required for this feature.
- **Two confidence scores:** We use one (strike-hit confidence); no separate "direction" confidence in UI.

---

## Key files (to update when implementing)

| Area | Files |
|------|--------|
| DB | `ai_trader/db.py` — migrations for suggested_strike, period_high, period_low (or equivalent) |
| App logic | `ai_trader/app_logic.py` — create_prediction / track: compute and store strike; backfill with no future data |
| Display rows | `ai_trader/ui/table.py` — include strike, initial/updated in format $X PUT/CALL N% |
| API | `api/main.py` — display row shape includes strike and new format |
| React cards | `frontend/src/PredictionCard.tsx`, types — strike line; Initial/Updated format; Best Trade initial only |
| Analytics | `frontend/src/ModalAnalytics.tsx` (or equivalent) — visual strike metrics |
| ML | `ai_trader/model/` — labels/train/predict: strike output, confidence = hit strike; see HANDOFF-ML |

---

## References

- [PLAN.md](PLAN.md) §5 Next — Strike price functionality
- [HANDOFF-ML.md](HANDOFF-ML.md) — Model, labels, strike/options chain
- [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) — Card layout, Initial/Updated, strike line
- [HANDOFF-UI.md](HANDOFF-UI.md) — Bubbles (red/green defer note)
