# AI Trader — UI handoff

**When to use this doc:** UI work or onboarding. For full scope see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md). For **centralized patterns and maintenance** see [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md); for **design tokens and CSS conventions** see [STYLE-GUIDE.md](STYLE-GUIDE.md). For ML see [HANDOFF-ML.md](HANDOFF-ML.md). For archive/log and self-improving pipeline see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md). For the card-based predictions layout see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). For tabs and Best Trade see [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md).

---

## Checkpoint

**Current state:** React is the primary UI (`npm run dev` → http://localhost:5173). Streamlit (`streamlit run app.py`) is legacy/debug. **Strike price (chunks 1–8) done:** Entry and predicted strike on cards; resolution strike-aware; backfill; Analytics Strike hit %. **Updated** = today’s prediction (new information); display strike is entry-relative (CALL above entry, PUT below). See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md). **Next work:** Experiments (registry, backtest, tab) then UI polish. See [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md), [PLAN.md](PLAN.md) §5. Design tokens and styling: [STYLE-GUIDE.md](STYLE-GUIDE.md). **Accuracy over time done:** unified PerformanceWidget at top of Predictions and Best Trade; "Performance" title (larger font) and "Accuracy x% (x of y)" on one line; 90-day chart; Predictions: Archive + Analytics buttons in widget, centered; Best Trade: View log + Analytics at bottom, centered. Chart x-axis dates short format (e.g. 3/4/26). Predictions sort/filter in-card; Expand/Collapse only in sort/filter; Footer is Refresh, Backfill only. Best Trade: Performance → Today's Predictions (4 rows × 3 cards: 1d, 1w, 2w, 1mo; Track) → Watchlist. **Advanced modal:** Chart (price, strike, confidence overlaid; legend toggles in chart area); Details, Data (OHLC + Features), Resolution (when resolved); at-a-glance header strip; fixed size; backdrop blur; source and Hit/Miss badges. See § Advanced modal below.

---

## What's built

**Primary UI: React app** (`frontend/`, run with `npm run dev`; open http://localhost:5173). **Two tabs:** **Predictions** and **Best Trade** (default). Tab 1 (Predictions): Header (tab bar); **Performance widget** (centered card: "Performance" title larger, "Accuracy x% (x of y)" on same line; accuracy-over-time chart; **Archive** and **Analytics** buttons side by side, centered); **Card container** (predictions-pane) with **Sort & filter** at top (no border), then **Cards** (grouped by chosen sort, row per group, 272px cards — ResolvedPredictionCard 240px — per-row scroll); **Manual Prediction** (single-row widget: label left, ticker + timeframe dropdown (1 day, 1 wk, 2 wk, 1 mo) + Predict right; extra space above from cards); **Footer** (Refresh, Backfill). Expand/Collapse is in the sort/filter pane only. Filters: Result (All / Pending / Resolved / Correct ✓ / Wrong ✗), Source, Direction (implemented); date range optional later. each card = status circle (pending − or outcome ✓/✗), **days left** or **Resolved**, symbol+horizon, then either (active) **Entry**, **Initial**, **Updated** (bubble), date range, or (resolved) **Results** section: Entry/Close, price chart with strike overlay, outcome message in green/red bubble at bottom; actions 📊 📦 🗑️. See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) § Resolved predictions; Footer (Refresh, Backfill). View Archived is in the Performance widget as "Archive"; Analytics is in the Performance widget; no footer Analytics button. **Strike:** Entry and predicted strike; Updated = today’s prediction, strike relative to entry. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) and [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). Analytics: Strike hit %; Advanced: Strike tab, Resolution tab (resolved only). Modals: Advanced, Log, Analytics.

**Legacy UI: Streamlit** (`app.py`, run with `streamlit run app.py`). Same four sections; predictions are shown as a **table in expanders** (not cards).  
1. **Header** — Title "AI Trader".  
2. **Create Prediction** — Centered; Ticker, Timeframe dropdown, Get Prediction.  
3. **Predictions table** — No section label by default (`_SHOW_TABLE_SECTION_LABEL` in app.py to re-enable). **Expand all** checkbox; rows grouped by symbol in expanders. Columns: Prediction (symbol + timeframe + date range), Days left, Initial, Updated (bubble), **Result** (✓/✗/—), Action (📊 Advanced | 📦 Archive | 🗑️ Remove).  
4. **Footer** — View Archived, Analytics, Refresh, Backfill.

**Table and actions**  
- **Get Prediction** — Uses `create_prediction()` in ai_trader.app_logic. Symbol is validated first via `validate_symbol()` (quick yfinance check); invalid symbols return a clear error message (toast). Then fetch if needed, run model, add to DB.  
- **Advanced** — Opens modal: price chart, OHLC, confidence-over-time line chart; **Features at prediction time** (stored feature vector and feature set version; "Not recorded" for old rows).  
- **Archive** — Moves the prediction to the Log (confirm when prediction has not yet expired).  
- **Remove** — Deletes the row and its snapshots (with confirmation).  
- **Refresh** — Re-fetches data and recalculates; table is built via `build_prediction_display_rows()`.  
- **View Archived** — Opens **Log — Archived predictions** modal (paginated). **Sort & filter** (no border; same options as Best Trade log): Sort by Ticker, Days left, Timeframe, Confidence, Date; Filter by Ticker (dropdown of symbols in archive), Direction (All / CALL / PUT). **📊 Advanced** (opens detail modal for that prediction, then closes Log), **Restore** (un-archive), **Delete** (with confirmation, permanent). Dates in log shown as short format (e.g. 2/6/26 to 2/13/26). Resolved predictions show ✓/✗ in the log.

**Bubbles (Updated column)**  
- Always relative to the **original** prediction (we never change it). Score on [-1, 1]: PUT = negative (e.g. -0.7), CALL = positive (e.g. 0.65). **Green** = updated is *more* confident in the original (alignment delta &gt; 0). **Red** = updated is *less* confident in the original, or direction flipped (PUT↔CALL). **White** = negligible change. Intensity by size of alignment delta.  
- **Strike-based confidence:** With [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md), confidence = P(hit strike). Red/green may need redefinition (e.g. green = more confident we hit strike). If not trivial, **defer** and keep current logic; see HANDOFF-STRIKE.

**Modal state (Streamlit only)**  
- Closing the Advanced (or other) modal by clicking outside does not run the modal's "Close" button, so session state can still request that modal. To avoid the Advanced modal reopening when the user then interacts with the main page (e.g. toggles **Expand all**), we clear the detail dialog state when **Expand all** is toggled; the clear runs before reading `detail_symbol` so the UI does not show the modal again. See `expand_all_toggle` / `expand_all_toggle_prev` and `_clear_modals()` in app.py. (React handles modals in-component; no session-state caveat.)

**Data**  
- **tracked_predictions:** symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version, archived, archived_at, resolved_at, outcome, **source** (`best_trade` | `manual`; set when adding; used for Best Trade dashboard and Analytics filter), **starting_price**, **suggested_strike**, period_high, period_low, **start_close**, **end_close** (start_close/end_close stored at resolution for ML and Resolution detail in Advanced; optional).  
- **prediction_snapshots:** per recalculation; daily agg for confidence graph; features_json and **suggested_strike** per day (suggested_strike for Strike-over-time chart in Advanced); features_json per day for Advanced Features tab (version dropdown).  
- **DB:** add_tracked_prediction (optional features_dict, feature_set_version, **source** default `manual`), list_tracked_predictions (active), list_archived_predictions, archive_prediction, restore_prediction, get_tracked_prediction, delete_tracked_prediction, add_prediction_snapshot (optional **suggested_strike**), get_prediction_snapshots_by_day (returns suggested_strike per day), resolve_prediction (optional **start_close**, **end_close**), list_predictions_past_due_unresolved, get_accuracy_stats (**source** filter), **get_accuracy_series** and **get_accuracy_series_log** (accuracy-over-time chart; Best Trade uses log). Analytics API returns **accuracy_best_trade_log** for Best Trade widget. Symbol watchlist: list_watchlist_symbols, add_watchlist_symbol, remove_watchlist_symbol; has_best_trade_run_today, get_last_best_trade_predictions, count_best_trade_predictions.  
- **Archive/Log and self-improving:** See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

---

## React app (frontend/)

The React app (Vite + TypeScript in `frontend/`) provides the same flows as Streamlit:

- **Performance widget** — At top of Predictions and Best Trade. One header line: **"Performance"** (larger font) and **Accuracy x% (x of y)** (body font); no "Resolved" or "Correctness" label. **Predictions:** "Archive" and "Analytics" at bottom, centered. **Best Trade:** "View log" and "Analytics" at bottom, centered. 90-day accuracy-over-time chart; x-axis dates short format (e.g. 3/4/26). Predictions = all tracked; Best Trade = **all suggestions from log**. Width 2/3 viewport. See [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md).
- **Refresh** — Calls API to re-fetch data and resolve past-due, then refetches predictions in the background; the card list stays visible and updates when the request completes (no full-screen loading, no page reload).
- **Card actions** — Each card has a single row of icon-only buttons (📊 Advanced, 📦 Archive, 🗑️ Remove) centered at the bottom; Remove uses secondary (grey) style, not red. Tooltips on hover.
- **Card styling** — Entry at top (centered); Initial and Updated each have a label + small bubble (same size); date range centered. Initial = white fill, blue outline; Updated = green/red/white/gray per § Bubbles. See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md).
- **Advanced modal** — Fixed size (700×580px, max 100vw × 90vh), backdrop blur on overlay. **Tabs:** **Chart** (price, strike, and confidence overlaid; legend/toggles in chart area; connectNulls; distinct colors); **Details** (symbol, source, created/end dates, horizon, days elapsed/remaining, initial prediction, strike vs last close); **Data** (OHLC table then Features by date with version dropdown); **Resolution** (resolved only: Strike, End close, Outcome). Tab order: Chart → Details → Data → Resolution (when resolved). Header: symbol + source badge (Manual | Best Trade) + Hit/Miss badge when resolved + × close. **Header strip** (one line): strike, CALL/PUT, latest confidence %, “Ends in N days” / “Ended N days ago”. Chart colors: `--chart-price`, `--chart-strike`, `--chart-confidence`. Tooltips on chart, OHLC. Empty states with short hints (e.g. “No cached data… Refresh or backfill”). Shared table style `.modal-detail-table` for Details, Resolution, Data. **Deferred (documented in TODO-INDEX):** focus trap, Escape to close, arrow-key tab switch, focus on open/close.
- **Best Trade log modal** — Same look/feel as Archive (Predictions): list layout (not table), one row per entry with symbol, horizon, date range, direction + confidence %, **result as icon** (✓ correct, ✗ wrong, — pending). **Sort & filter** (no border around the pane): **Sort by** Ticker, Days left, Timeframe, Confidence, **Date**; **Filter by** Ticker, Direction (All / CALL / PUT). Trash icon removes entry: confirm “Permanently remove … from the log? This cannot be undone.” then **permanent delete** (DELETE `/api/best-trade-log/{id}`). No “Training” column; tooltip on trash: “Permanently remove this entry from the log.”
- **Modals** — All modals use a header row (title left, × close right). Close uses `data-tooltip="Close"` and class `tooltip-below`.
- **Tooltips** — All buttons use `data-tooltip`; CSS in `index.css` shows tooltips on hover (Chrome-friendly). No reliance on native `title`.
- **Row scrollbar** — Horizontal scrollbar for card rows appears only when hovering that row (`.symbol-row:hover .card-row-scroll`).
- **Live updates** — All actions (Create Prediction, Archive, Remove, Refresh, Backfill, Restore) refetch predictions in the background (no full-screen “Loading predictions…”); the list stays visible and updates when the refetch completes. No full page reload.
- **Notifications (toast) — messaging standard** — All errors and non-empty feedback in the React app go through the **toast notification system**. Do not use inline error text, `window.alert`, or other one-off messaging for user feedback. Toasts are small popup bubbles fixed at the top-right: **success** = yellow/amber, **error** = red. Each toast auto-dismisses after **3 seconds**. Covered: initial load failure, Create Prediction (success/error), Archive, Remove, Refresh, Backfill, Restore, Log — Restore/Delete (success/error) and archived-list load error, Analytics load error, Advanced (detail) modal load error. Implementation: `frontend/src/Toast.tsx`, `notify(type, text)` in App (passed to CreatePrediction and all modals), CSS `.toast-container` / `.toast-bubble--success` / `.toast-bubble--error` in App.css. **Going forward:** any new success or error message should use `notify()`, not inline copy or alerts.

See [REACT-MIGRATION-PLAN.md](REACT-MIGRATION-PLAN.md) and README for run instructions.

---

## Typography, color, and spacing (React)

All typography, color, and spacing use **CSS custom properties** in `frontend/src/index.css` (`:root`). Use the **semantic aliases** and **utility classes** so intent is clear. **Future agents:** see [STYLE-GUIDE.md](STYLE-GUIDE.md) for the full token list and conventions; use `var(--...)` and the shared classes instead of hardcoded values.

**Typography:** Scale `--font-size-xs` … `--font-size-h1`; weights `--font-weight-normal` … `--font-weight-bold`. Semantic: `--font-size-header`, `--font-size-title`, `--font-size-section-title`, `--font-size-caption`, `--font-size-meta`, `--font-size-tooltip`. Base: `--font-family` (global), `--font-size-base`, `--line-height-base`. Cards: `--font-family-card` (General Sans) for ticker, horizon, days left only; font loaded in `frontend/index.html`.

**Color:** `--color-text`, `--color-muted`, `--color-border`, `--color-bg`, `--color-surface`, `--color-primary`, `--color-success*`, `--color-error*`, `--color-warning*`, etc. See [STYLE-GUIDE.md](STYLE-GUIDE.md).

**Spacing:** `--space-xs` (0.25rem) through `--space-xl` (2rem). Use for padding, margin, gap.

**Utility classes:** `.text-muted`, `.text-caption`, `.text-caption-sm`, `.empty-state--error`, `.empty-state-hint`. Prefer these over inline styles for muted/caption text.

---

## Backend / API (for both UIs)

When doing UI or backend work:

- **Keep APIs good and encapsulated.** Business logic and data access live in `ai_trader` (app_logic, db, model, ui); `app.py` (Streamlit) and `api/main.py` (FastAPI) are thin wiring layers. Core operations are callable from both UIs with no UI-specific logic in ai_trader. See [ARCHITECTURE.md](ARCHITECTURE.md) for the full picture.
- **Avoid UI-specific logic in core modules.** Formatting for display (e.g. bubble_style, build_prediction_display_rows) can stay in ui/; core operations (create_prediction, list_tracked_predictions, resolve_past_due_predictions) should be callable from an API with no Streamlit dependency.

---

## Remaining work

**Done:** Tabs + Best Trade, ticker autocomplete, Analytics modal (Best Trade–only + All), strike price (chunks 1–8). See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md), [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

**TODOs (from PLAN.md §5):** Advanced tab (show relevant data for current semantics); Analytics tab (show useful data). Duplicate/similar: **Best Trade Track done** (re-Track updates existing row); Manual add has no de-dup (optional future). Options guidance (high-level text). Model optimization ([HANDOFF-ML.md](HANDOFF-ML.md)). Strike chunk 9 (red/green bubble) deferred. Streamlit Best Trade tab is an optional follow-up.

---

## Advanced modal

Opened from the 📊 button on prediction cards (Predictions and Best Trade). **Layout:** Fixed size 700×580px (max 100vw × 90vh), scrollable body; overlay uses `backdrop-filter: blur(4px)` (all modals share `.modal-overlay`). **Header:** Symbol, source badge (Manual | Best Trade), Hit/Miss badge when resolved, × close. **Header strip:** One line — strike, CALL/PUT, latest confidence %, “Ends in N days” or “Ended N days ago”. **Tabs:** Chart (price, strike, confidence overlaid; x-axis dates short format e.g. 3/4/26; legend/toggles in chart area; connectNulls; distinct colors); Details (symbol, source, created/end, horizon, days elapsed/remaining, initial prediction, strike vs last close); Data (OHLC table, then Features by date with version dropdown); Resolution (when resolved: Strike, End close, Outcome). Chart colors: `--chart-price`, `--chart-strike`, `--chart-confidence` in `index.css`. Shared table class: `.modal-detail-table`. Empty states use `.empty-state-hint`. **Deferred (see TODO-INDEX):** focus trap, Escape to close, arrow-key tab switch, focus on open/close.

---

## Key files

| Path | Purpose |
|------|--------|
| [frontend/](../frontend/) | **Primary UI** — React app (Vite + TS): tabs (Predictions \| Best Trade), PerformanceWidget at top of both tabs, card layout, BestTradeTab, modals, live refresh; design tokens in `index.css` (:root); centralized API in `api.ts`, error helper in `utils.ts`. See [STYLE-GUIDE.md](STYLE-GUIDE.md), [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md), [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md), [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md). |
| [api/main.py](../api/main.py) | REST API for the React app; same business logic as Streamlit. Watchlist: GET/POST/DELETE /api/watchlist. Best Trade: POST /api/best-prediction/preview, POST /api/best-prediction/track, GET /api/best-prediction/latest. Analytics: GET /api/analytics (accuracy_best_trade, accuracy_all, accuracy_strike), GET /api/analytics/accuracy-over-time (time series for widget chart). |
| [app.py](../app.py) | **Legacy UI** — Streamlit: 4 sections, table-in-expanders; business logic in ai_trader. |
| [ai_trader/app_logic.py](../ai_trader/app_logic.py) | refresh_watchlist_cache, create_prediction, get_best_predictions_preview, track_best_trade_prediction, refresh_data_for_symbols, resolve_past_due_predictions (strike-aware), backfill_strike_for_predictions. |
| [ai_trader/ui/](../ai_trader/ui/) | format_date_range, bubble_style, build_prediction_display_rows, build_synthetic_display_row (Best Trade preview). |
| [ai_trader/db.py](../ai_trader/db.py) | SQLite: price_cache, tracked_predictions (incl. source, starting_price, suggested_strike, period_high, period_low, start_close, end_close), prediction_snapshots (incl. suggested_strike); get_accuracy_stats, get_accuracy_stats_strike, get_accuracy_series (accuracy-over-time); resolve_prediction(..., start_close, end_close). |
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | get_prediction() — used by app; model details in [HANDOFF-ML.md](HANDOFF-ML.md). |
| [ai_trader/data/](../ai_trader/data/) | fetch_historic_prices, get_cached_prices, cache_prices, ensure_db. |
| [ai_trader/symbols.py](../ai_trader/symbols.py) | search_symbols(query, limit) for ticker autocomplete; validate_symbol(symbol) for Get prediction and (later) Best Trade watchlist; used via GET /api/symbols/search and create_prediction. |
