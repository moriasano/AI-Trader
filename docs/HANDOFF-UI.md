# AI Trader — UI and docs handoff

**Build order (from PLAN.md):** UI enhancement is done. Next: dynamic ticker input (TODO), prediction tracking (outcome), options guidance, then model optimization.

---

## What we've accomplished

**Repo:** AI Trader. Single entry point: `streamlit run app.py`. App in [app.py](../app.py); backend in [ai_trader/](../ai_trader/). See [PLAN.md](../PLAN.md) and [README.md](../README.md).

**Page layout (4 sections)**
1. **Header** — Title "AI Trader" (menu bar may be added later).
2. **Create prediction** — Centered: ticker input + suggestions, Get prediction button.
3. **Predictions table** — (see below).
4. **Footer** — Centered Refresh button only (other actions may be added later).

**Predictions table**
- Compact **ticker** in Create prediction section: text input + suggestions (type symbol; pick or type then Get prediction).
- **Get prediction** — Fetches 2y data if missing, runs model, **auto-adds** row to table. One action, no separate “Fetch data.”
- Table columns: **Prediction** (symbol large, date range below in smaller font), **Days left**, **Initial**, **Updated** (green/red/white bubble by agreement and change size), **Action** (View | Remove).
- **View** opens a **modal**: price chart, OHLC in expander, **confidence-over-time** line chart (avg confidence per day from recalculations).
- **Refresh** (in footer): re-fetches data for all symbols, recalculates Updated predictions and records new snapshots.
- **Remove** deletes the row and its snapshots.

**Data and persistence**
- **tracked_predictions:** id, symbol, recommendation, confidence, created_at, end_date, horizon, resolved_at, outcome.
- **prediction_snapshots:** prediction_id, timestamp, confidence, direction — one row per recalculation; aggregated by day for the graph.
- **DB helpers:** add_tracked_prediction, list_tracked_predictions, delete_tracked_prediction, add_prediction_snapshot, get_prediction_snapshots_by_day.

**Bubbles**
- **White:** negligible change (same direction, &lt;1% confidence change).
- **Green:** same direction; intensity by size of change (e.g. 5% change = visible green).
- **Red:** opposite direction; intensity by how confident the initial prediction was.

---

## What's left to do

1. **Dynamic ticker input** — Single text field with integrated dropdown that updates as you type (TODO in app.py; streamlit-searchbox had install issues; revisit or custom component).
2. **Prediction tracking** — At end date, compare actual outcome to prediction; show right/wrong indicator in UI.
3. **Options guidance** — High-level text (+ maybe suggested expiry); no options chain yet.
4. **Model optimization** — After the above, improve model (features, horizon, tuning).

---

## Key files

| Path | Purpose |
|------|--------|
| [app.py](../app.py) | Streamlit UI: ticker bar, Get prediction, Predictions table, View modal (chart + OHLC + confidence-over-time), Refresh, Remove. |
| [ai_trader/db.py](../ai_trader/db.py) | SQLite: price_cache, tracked_predictions, prediction_snapshots; add/list/delete predictions, add_snapshot, get_snapshots_by_day. |
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | get_prediction(symbol, horizon, status_callback) → direction + confidence. |
| [ai_trader/data/](../ai_trader/data/) | fetch_historic_prices, get_cached_prices, cache_prices, ensure_db. |
| [ai_trader/symbols.py](../ai_trader/symbols.py) | search_symbols(query, limit) for ticker suggestions. |
