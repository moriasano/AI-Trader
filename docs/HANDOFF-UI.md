# AI Trader — UI handoff

**When to use this doc:** UI work or onboarding. For full scope see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md). For ML see [HANDOFF-ML.md](HANDOFF-ML.md). For archive/log and self-improving pipeline see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md). For the card-based predictions layout see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md).

---

## Checkpoint

**Build order:** UI enhancement is done. Phase C (resolve past-due, ✓/✗ in table and Log) is done. **Planned after React migration:** Card display for predictions (see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md)). Next (UI): dynamic ticker input (TODO), options guidance. Then model optimization (see HANDOFF-ML.md).

---

## What's built

**Page layout (4 sections)**  
1. **Header** — Title "AI Trader" (menu bar may be added later).  
2. **Create Prediction** — Centered; **Ticker** text input (e.g. AAPL, MSFT), **Timeframe** dropdown (1 week, 2 weeks, 1 month, 2 months, 3 months), **Get Prediction** button. Invalid or empty ticker shows an error message; backend errors (e.g. no data for symbol) are shown after the request.  
3. **Predictions table** — No section label by default (`_SHOW_TABLE_SECTION_LABEL` in app.py to re-enable). **Expand all** checkbox above the table toggles all ticker expanders open/closed. Rows are grouped by symbol in expanders. Columns: **Prediction** (symbol and timeframe on first line, e.g. "AAPL 1mo" with timeframe in smaller/lighter font; date range on second line as "2/6/26 to 2/13/26"), Days left, Initial, Updated (bubble), **Result** (✓/✗ when resolved; "—" when past-due but unresolved; empty when not yet due), Action (📊 Advanced | 📦 Archive | 🗑️ Remove, icon buttons with tooltips). *Card display (row of cards per ticker) is planned for after React migration — see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md); when implemented, this section becomes rows of cards. Analytics and Log modals stay unchanged.*
4. **Footer** — **View Archived**, **Analytics**, **Refresh**, **Backfill** buttons (centered).

**Table and actions**  
- **Get Prediction** — Uses `create_prediction()` in ai_trader.app_logic (fetch if needed, run model, add to DB).  
- **Advanced** — Opens modal: price chart, OHLC, confidence-over-time line chart; **Features at prediction time** (stored feature vector and feature set version; "Not recorded" for old rows).  
- **Archive** — Moves the prediction to the Log (confirm when prediction has not yet expired).  
- **Remove** — Deletes the row and its snapshots (with confirmation).  
- **Refresh** — Re-fetches data and recalculates; table is built via `build_prediction_display_rows()`.  
- **View Archived** — Opens modal listing archived predictions (paginated); **Restore** (un-archive), **Delete** (with confirmation, permanent). Dates in log shown as short format (e.g. 2/6/26 to 2/13/26). Resolved predictions show ✓/✗ in the log.

**Bubbles (Updated column)**  
- Always relative to the **original** prediction (we never change it). Score on [-1, 1]: PUT = negative (e.g. -0.7), CALL = positive (e.g. 0.65). **Green** = updated is *more* confident in the original (alignment delta &gt; 0). **Red** = updated is *less* confident in the original, or direction flipped (PUT↔CALL). **White** = negligible change. Intensity by size of alignment delta.

**Modal state**  
- Closing the Advanced (or other) modal by clicking outside does not run the modal's "Close" button, so session state can still request that modal. To avoid the Advanced modal reopening when the user then interacts with the main page (e.g. toggles **Expand all**), we clear the detail dialog state when **Expand all** is toggled; the clear runs before reading `detail_symbol` so the UI does not show the modal again. See `expand_all_toggle` / `expand_all_toggle_prev` and `_clear_modals()` in app.py.

**Data**  
- **tracked_predictions:** symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version, archived, archived_at, resolved_at, outcome.  
- **prediction_snapshots:** per recalculation; daily agg for confidence graph.  
- **DB:** add_tracked_prediction (optional features_dict, feature_set_version), list_tracked_predictions (active), list_archived_predictions, archive_prediction, restore_prediction, get_tracked_prediction, delete_tracked_prediction, add_prediction_snapshot, get_prediction_snapshots_by_day, resolve_prediction, list_predictions_past_due_unresolved, get_accuracy_stats.  
- **Archive/Log and self-improving:** See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

---

## Future: React migration

We plan to **transition to React** (or a similar SPA) later for a more polished, product-grade UI. When doing UI or backend work:

- **Keep APIs good and encapsulated.** Business logic and data access live in `ai_trader` (app_logic, db, model, ui); `app.py` should remain a thin wiring layer. Use clear function signatures and structured return values (dicts, dataclasses) so a future REST or local API can expose the same surface to a React frontend without rewrites.
- **Avoid UI-specific logic in core modules.** Formatting for display (e.g. bubble_style, build_prediction_display_rows) can stay in ui/; core operations (create_prediction, list_tracked_predictions, resolve_past_due_predictions) should be callable from an API with no Streamlit dependency.

---

## Remaining work

1. **Card display (planned, after React):** Replace table-in-expanders with a row of cards per ticker; per-row horizontal scroll, fixed card size, Result (✓/✗ from display rows). See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). To be implemented after React migration. Analytics and Log modals stay the same; only the predictions listing switches to cards.
2. **Best Trade section (future):** We want to add a **Best Trade** section that will eventually become the home. It selects the best trade from a set list of symbols (scan), runs predictions across that list, ranks them, and shows the top pick(s). See [PLAN.md](PLAN.md) §5.1. The card layout is the watchlist view and may sit alongside or below Best Trade.
3. **Ticker input** — Simple text box with validation (empty, too long, or invalid characters show an error). Backend still returns errors for unknown symbols or no data. TODO: integrate `search_symbols()` for autocomplete (see [ai_trader/symbols.py](../ai_trader/symbols.py)).  
4. **Options guidance** — High-level text (+ maybe suggested expiry).  
5. **Model optimization** — See [HANDOFF-ML.md](HANDOFF-ML.md).

---

## Key files

| Path | Purpose |
|------|--------|
| [app.py](../app.py) | Thin Streamlit UI: 4 sections, wiring only; business logic in ai_trader. |
| [ai_trader/app_logic.py](../ai_trader/app_logic.py) | refresh_watchlist_cache, create_prediction, refresh_data_for_symbols. |
| [ai_trader/ui/](../ai_trader/ui/) | format_date_range, bubble_style, build_prediction_display_rows (table rows). |
| [ai_trader/db.py](../ai_trader/db.py) | SQLite: price_cache, tracked_predictions, prediction_snapshots; prediction and snapshot helpers. |
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | get_prediction() — used by app; model details in [HANDOFF-ML.md](HANDOFF-ML.md). |
| [ai_trader/data/](../ai_trader/data/) | fetch_historic_prices, get_cached_prices, cache_prices, ensure_db. |
| [ai_trader/symbols.py](../ai_trader/symbols.py) | search_symbols(query, limit) for ticker suggestions (for future autocomplete). |
