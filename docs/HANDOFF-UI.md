# AI Trader — UI handoff

**When to use this doc:** UI work or onboarding. For full scope see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md). For **centralized patterns and maintenance** see [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md); for **design tokens and CSS conventions** see [STYLE-GUIDE.md](STYLE-GUIDE.md). For ML see [HANDOFF-ML.md](HANDOFF-ML.md). For archive/log and self-improving pipeline see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md). For the card-based predictions layout see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). For tabs and Best Trade see [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md).

---

## Checkpoint

**Build order:** UI enhancement is done. Phase C (resolve past-due, ✓/✗ in table and Log) is done. **UI polish (design tokens, motion, elevated palette):** Design tokens for radius, shadows, and motion are in `frontend/src/index.css`; cards use layered shadows and a subtle hover lift; modals have a short entrance animation; color palette is elevated (deeper primary, softer neutrals). See [STYLE-GUIDE.md](STYLE-GUIDE.md) for tokens and conventions. **React app** is implemented with card display (see [REACT-MIGRATION-PLAN.md](REACT-MIGRATION-PLAN.md)); run with `npm run dev`, open http://localhost:5173. Streamlit (`streamlit run app.py`) remains for debugging; **backend is backward compatible** — no Streamlit code changes were required for Best Trade (create_prediction uses source=manual by default). **Best Trade (2025-02-10):** Get Best = single button; loads 3 suggestions per timeframe (1w, 2w, 1mo, 2mo, 3mo) progressively; nothing added to Predictions until user clicks **Track** on a card. Best Trade tab: Performance (tracked only) → **Today's Predictions** (5 rows × 3 cards, rank badges gold/silver/bronze, Track button; Get Best / Refresh at bottom of pane) → Watchlist (narrow, centered). Grid + tracked state in sessionStorage. API: POST `/api/best-prediction/preview`, POST `/api/best-prediction/track`, GET `/api/best-prediction/latest` (dashboard only). Analytics modal: Best Trade–only block + All. **Predictions tab:** Create section titled **Manual Prediction**. **Advanced modal:** Source badge (Manual | Best Trade); tab order Confidence → Price → OHLC → Features. Streamlit Best Trade tab is follow-up. Then options guidance; then model optimization (see HANDOFF-ML.md).

---

## What's built

**Primary UI: React app** (`frontend/`, run with `npm run dev`; open http://localhost:5173). **Two tabs:** **Predictions** (default) and **Best Trade**. Tab 1 (Predictions): four sections — Header (with tab bar); **Manual Prediction** (narrow floating box: ticker input with autocomplete—timeframe + **Predict** button); **Predictions as cards** (row per ticker, label = full company name + (SYMBOL); 240px cards, per-row horizontal scroll—scrollbar only on row hover; each card: status circle top-right (pending −, correct ✓ green, wrong ✗ red), days left, symbol+horizon, date range, Initial/Updated bubbles, Result when present, actions 📊 📦 🗑️); Footer (Expand all / Collapse all, View Archived, Analytics, Refresh, Backfill). Modals: Advanced, Log, Analytics (each with × close in header row). See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) and [REACT-MIGRATION-PLAN.md](REACT-MIGRATION-PLAN.md).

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
- **View Archived** — Opens modal listing archived predictions (paginated); **Restore** (un-archive), **Delete** (with confirmation, permanent). Dates in log shown as short format (e.g. 2/6/26 to 2/13/26). Resolved predictions show ✓/✗ in the log.

**Bubbles (Updated column)**  
- Always relative to the **original** prediction (we never change it). Score on [-1, 1]: PUT = negative (e.g. -0.7), CALL = positive (e.g. 0.65). **Green** = updated is *more* confident in the original (alignment delta &gt; 0). **Red** = updated is *less* confident in the original, or direction flipped (PUT↔CALL). **White** = negligible change. Intensity by size of alignment delta.  
- **Strike-based confidence:** With [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md), confidence = P(hit strike). Red/green may need redefinition (e.g. green = more confident we hit strike). If not trivial, **defer** and keep current logic; see HANDOFF-STRIKE.

**Modal state (Streamlit only)**  
- Closing the Advanced (or other) modal by clicking outside does not run the modal's "Close" button, so session state can still request that modal. To avoid the Advanced modal reopening when the user then interacts with the main page (e.g. toggles **Expand all**), we clear the detail dialog state when **Expand all** is toggled; the clear runs before reading `detail_symbol` so the UI does not show the modal again. See `expand_all_toggle` / `expand_all_toggle_prev` and `_clear_modals()` in app.py. (React handles modals in-component; no session-state caveat.)

**Data**  
- **tracked_predictions:** symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version, archived, archived_at, resolved_at, outcome, **source** (`best_trade` | `manual`; set when adding; used for Best Trade dashboard and Analytics filter), **starting_price**, **suggested_strike**, period_high, period_low (strike/starting price from HANDOFF-STRIKE; optional).  
- **prediction_snapshots:** per recalculation; daily agg for confidence graph; features_json per day for Advanced Features tab (version dropdown).  
- **DB:** add_tracked_prediction (optional features_dict, feature_set_version, **source** default `manual`), list_tracked_predictions (active), list_archived_predictions, archive_prediction, restore_prediction, get_tracked_prediction, delete_tracked_prediction, add_prediction_snapshot, get_prediction_snapshots_by_day, resolve_prediction, list_predictions_past_due_unresolved, get_accuracy_stats (**source** filter for Best Trade–only). Symbol watchlist: list_watchlist_symbols, add_watchlist_symbol, remove_watchlist_symbol; has_best_trade_run_today, get_last_best_trade_predictions, count_best_trade_predictions.  
- **Archive/Log and self-improving:** See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

---

## React app (frontend/)

The React app (Vite + TypeScript in `frontend/`) provides the same flows as Streamlit:

- **Refresh** — Calls API to re-fetch data and resolve past-due, then refetches predictions; the card list updates in place (no page reload).
- **Card actions** — Each card has a single row of icon-only buttons (📊 Advanced, 📦 Archive, 🗑️ Remove) centered at the bottom; Remove uses secondary (grey) style, not red. Tooltips on hover.
- **Card styling** — Days left and date range in small grey; symbol + horizon (horizon smaller grey); Initial bubble = white fill, blue outline and text; Updated bubble = green/red/white/gray per § Bubbles; bubbles smaller and centered in card. See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md).
- **Advanced modal** — Recharts line charts: **Price** tab first (prediction-period chart, then last 120 days); **Confidence** over time; **OHLC** table (prediction period). **Features by date:** feature vector at prediction time and per refresh day; Version dropdown (1, 2, 3…) at bottom; date as table title. Tab order: Price → Confidence → OHLC → Features (default Price). Modal header: symbol title + **source badge** (Manual | Best Trade) + × close. Brief description (`.modal-section-desc`) under each tab.
- **Modals** — All modals use a header row (title left, × close right). Close uses `data-tooltip="Close"` and class `tooltip-below`.
- **Tooltips** — All buttons use `data-tooltip`; CSS in `index.css` shows tooltips on hover (Chrome-friendly). No reliance on native `title`.
- **Row scrollbar** — Horizontal scrollbar for card rows appears only when hovering that row (`.symbol-row:hover .card-row-scroll`).
- **Live updates** — All actions (Create Prediction, Archive, Remove, Refresh, Backfill, Restore) update the UI via React state and API refetch only; there is no full page reload.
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

- **Keep APIs good and encapsulated.** Business logic and data access live in `ai_trader` (app_logic, db, model, ui); `app.py` (Streamlit) and `api/main.py` (FastAPI) are thin wiring layers. Core operations are callable from both UIs with no UI-specific logic in ai_trader.
- **Avoid UI-specific logic in core modules.** Formatting for display (e.g. bubble_style, build_prediction_display_rows) can stay in ui/; core operations (create_prediction, list_tracked_predictions, resolve_past_due_predictions) should be callable from an API with no Streamlit dependency.

---

## Remaining work

1. **Tabs + Best Trade:** **Done.** Two tabs (Predictions \| Best Trade). Predictions: **Manual Prediction** (narrow box, Predict button). Best Trade: Performance (tracked only) → **Today's Predictions** (5 rows × 3 cards, time label left/cards centered; gold/silver/bronze rank badges, Track button; Get Best/Refresh at bottom; grid in sessionStorage) → Watchlist (narrow, centered); Analytics two-block. Advanced modal: source badge (Manual | Best Trade), tab order Price → Confidence → OHLC → Features (default Price); Features by date with Version dropdown. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). **Streamlit:** equivalent Best Trade tab planned as follow-up.
2. **Ticker input** — **Done.** Text box with validation (empty, too long, invalid chars). **Autocomplete:** suggestions appear in a dropdown below the input after typing at least one character; powered by `GET /api/symbols/search` and `search_symbols()` in [ai_trader/symbols.py](../ai_trader/symbols.py). User can still type any symbol.
3. **Analytics:** **Done.** Modal shows Best Trade–only block (when present) then All predictions. No dashboards on Predictions page.
4. **Strike price (next priority)** — Spec in [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md): suggested strike (model = price at expiry), confidence = P(hit strike), Initial/Updated format, strike on own line, Best Trade initial only, backfill no future data, visual metrics, React only. See [PLAN.md](PLAN.md) §5 Next and [HANDOFF-ML.md](HANDOFF-ML.md).
5. **Options guidance** — High-level text (+ maybe suggested expiry). **Later:** full options chain (strikes/expiries); when we add strike, store suggested strike (and optionally expiry) at creation for backtest—see [PLAN.md](PLAN.md) §5.1.
6. **Model optimization** — See [HANDOFF-ML.md](HANDOFF-ML.md).
7. **Starting price on cards** — Implemented with strike; see [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) and [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md).

---

## Key files

| Path | Purpose |
|------|--------|
| [frontend/](../frontend/) | **Primary UI** — React app (Vite + TS): tabs (Predictions \| Best Trade), card layout, BestTradeTab, modals, live refresh; design tokens (typography, color, spacing) in `index.css` (:root); centralized API in `api.ts`, error helper in `utils.ts`. See [STYLE-GUIDE.md](STYLE-GUIDE.md), [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md), [REACT-MIGRATION-PLAN.md](REACT-MIGRATION-PLAN.md), [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). |
| [api/main.py](../api/main.py) | REST API for the React app; same business logic as Streamlit. Watchlist: GET/POST/DELETE /api/watchlist. Best Trade: POST /api/best-prediction/preview, POST /api/best-prediction/track, GET /api/best-prediction/latest (dashboard only). Analytics includes accuracy_best_trade and accuracy_all. |
| [app.py](../app.py) | **Legacy UI** — Streamlit: 4 sections, table-in-expanders; business logic in ai_trader. |
| [ai_trader/app_logic.py](../ai_trader/app_logic.py) | refresh_watchlist_cache, create_prediction, get_best_predictions_preview, refresh_data_for_symbols. |
| [ai_trader/ui/](../ai_trader/ui/) | format_date_range, bubble_style, build_prediction_display_rows, build_synthetic_display_row (Best Trade preview). |
| [ai_trader/db.py](../ai_trader/db.py) | SQLite: price_cache, tracked_predictions (incl. **source** = best_trade \| manual), prediction_snapshots; prediction and snapshot helpers; get_accuracy_stats (extend with optional source filter for Best Trade–only). |
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | get_prediction() — used by app; model details in [HANDOFF-ML.md](HANDOFF-ML.md). |
| [ai_trader/data/](../ai_trader/data/) | fetch_historic_prices, get_cached_prices, cache_prices, ensure_db. |
| [ai_trader/symbols.py](../ai_trader/symbols.py) | search_symbols(query, limit) for ticker autocomplete; validate_symbol(symbol) for Get prediction and (later) Best Trade watchlist; used via GET /api/symbols/search and create_prediction. |
