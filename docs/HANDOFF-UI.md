# AI Trader — handoff for UI work

**Build order (from PLAN.md):** After we enhance the UI, we will work on optimizing the model. This handoff describes the UI work to do next.

---

**Repo:** AI Trader. Single entry point: `streamlit run app.py`. Streamlit app in [app.py](../app.py); backend in [ai_trader/](../ai_trader/). See [PLAN.md](../PLAN.md) for full scope and [README.md](../README.md) for run instructions.

**Current capabilities:**
- One page: ticker input (text + suggestions from [ai_trader/symbols.py](../ai_trader/symbols.py)), "Get prediction" button, "Fetch data" button.
- Get prediction: calls `get_prediction(symbol, horizon="1mo", status_callback)`; shows "CALL" or "PUT" + confidence % (1‑month horizon). Needs ≥6 months of cached or fetched data.
- Fetch data: `fetch_historic_prices(symbol, period="2y")` then `cache_prices(symbol, df)`. Below: cached dataframe + line_chart for that symbol.
- Data/API: `get_cached_prices(symbol)`, `fetch_historic_prices(symbol, period)`, `cache_prices(symbol, df)`, `ensure_db()`, `search_symbols(query, limit)`.

**Current limitations:**
- No tabs or sections. No watchlist; predictions are not saved. DB has `tracked_predictions` table (schema in [ai_trader/db.py](../ai_trader/db.py)) but no code inserts or reads it.
- No prediction tracking (no resolution, no right/wrong indicator). Chart only in the fetch/cache block.
- Target (from PLAN.md): tab/section to enter stock and get prediction; prediction added to watchlist; second tab/section = watchlist with stock graph and correctness indicator.

**What to do next (UI focus):**
- Introduce tabs or sections: e.g. "Predict" (current flow) and "Watchlist."
- When user gets a prediction, add option to "Add to watchlist" and persist to `tracked_predictions` (id, symbol, recommendation, confidence, created_at; resolved_at, outcome can stay NULL for now).
- Watchlist view: list saved predictions; show stock graph (use `get_cached_prices(symbol)` and same line_chart pattern). Correctness indicator: later phase when tracking/resolution is implemented; for now show "Pending" or hide column.
- Keep existing behavior: same ticker input, get prediction, fetch data, and cache display; reuse existing APIs.

**After UI:** Optimize the model (see PLAN.md §5).
