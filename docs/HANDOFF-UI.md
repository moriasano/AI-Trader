# AI Trader — UI handoff

**When to use this doc:** UI work or onboarding. For full scope see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md). **For ML / prediction optimization see [HANDOFF-ML.md](HANDOFF-ML.md).**

**Build order:** UI enhancement is done. Next (UI): dynamic ticker input (TODO), prediction tracking (outcome), options guidance. Then model optimization (see HANDOFF-ML.md).

---

## Current UI (what’s built)

**Page layout (4 sections)**  
1. **Header** — Title "AI Trader" (menu bar may be added later).  
2. **Create Prediction** — Centered; one row: ticker input, suggestions dropdown, **Timeframe** dropdown (1 week, 2 weeks, 1 month, 2 months, 3 months), **Get Prediction** button (inline to save space).  
3. **Predictions table** — No section label by default (`_SHOW_TABLE_SECTION_LABEL` in app.py to re-enable). Columns: Prediction (symbol + date range · horizon), Days left, Initial, Updated (bubble), Action (Advanced | Remove).  
4. **Footer** — **Log** button (view archived predictions) and **Refresh** button.

**Table and actions**  
- **Get Prediction** — Uses `create_prediction()` in ai_trader.app_logic (fetch if needed, run model, add to DB).  
- **Advanced** — Opens modal: price chart, OHLC, confidence-over-time line chart; **Features at prediction time** (stored feature vector and feature set version; “Not recorded” for old rows).  
- **Archive** — Moves the prediction to the Log (confirm when prediction has not yet expired).  
- **Remove** — Deletes the row and its snapshots (with confirmation).  
- **Refresh** — Re-fetches data and recalculates; table is built via `build_prediction_display_rows()`.  
- **Log** — Opens modal listing archived predictions (paginated); **Restore** (un-archive), **Delete** (with confirmation, permanent).

**Bubbles (Updated column)**  
- Always relative to the **original** prediction (we never change it). Score on [-1, 1]: PUT = negative (e.g. -0.7), CALL = positive (e.g. 0.65). **Green** = updated is *more* confident in the original (alignment delta &gt; 0). **Red** = updated is *less* confident in the original, or direction flipped (PUT↔CALL). **White** = negligible change. Intensity by size of alignment delta.

**Data**  
- **tracked_predictions:** symbol, recommendation, confidence, created_at, end_date, horizon, resolved_at, outcome, features_json, feature_set_version, archived, archived_at.  
- **prediction_snapshots:** one row per recalculation; aggregated by day for the graph.  
- **DB:** add_tracked_prediction (accepts optional features_dict, feature_set_version), list_tracked_predictions (active only), list_archived_predictions, archive_prediction(id), restore_prediction(id), get_tracked_prediction(id), delete_tracked_prediction, add_prediction_snapshot, get_prediction_snapshots_by_day.  
- **Self-improving (Phase A + B):** Backend and UI done: features at creation, Advanced modal features display, Archive/Remove with confirmations, Log modal (paginated, Restore, Delete). See [SELF-IMPROVING-PLAN.md](SELF-IMPROVING-PLAN.md) implementation status.

---

## What’s left (UI / product)

1. **Dynamic ticker input** — Single field with integrated autocomplete (TODO in app.py; streamlit-searchbox had install issues).  
2. **Prediction tracking** — At end date, compare outcome to prediction; show right/wrong in UI.  
3. **Options guidance** — High-level text (+ maybe suggested expiry).  
4. **Model optimization** — See [HANDOFF-ML.md](HANDOFF-ML.md).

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
| [ai_trader/symbols.py](../ai_trader/symbols.py) | search_symbols(query, limit) for ticker suggestions. |
