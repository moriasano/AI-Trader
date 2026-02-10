# AI Trader — Tabs and Best Trade plan

**When to use this doc:** Implementing or planning the tabbed UI (Predictions | Best Trade), symbol watchlist, and Get Best Prediction (top 3). For full scope see [PLAN.md](PLAN.md); for UI handoff see [HANDOFF-UI.md](HANDOFF-UI.md); for run instructions see [README.md](../README.md).

---

## Purpose

Single reference for: (1) two-tab layout — **Predictions** (default) and **Best Trade** (future home); (2) **symbol watchlist** (DB-backed list of tickers on the Best Trade tab); (3) **Get Best Prediction** (timeframe → top 3 by confidence, add 3 to tracked predictions, show 3 cards on Best Trade tab). Predictions created from Best Trade appear on the Predictions tab as well.

---

## Tab structure

| Tab | Label | Default | Content |
|-----|--------|---------|---------|
| **Tab 1** | Predictions | Yes (for now) | Current single-page app: Create Prediction (manual ticker + timeframe), full PredictionCards list, Footer (Expand/Collapse, View Archived, Analytics, Refresh, Backfill). **No dashboards on page;** all metrics live in **Analytics** modal (Best Trade–only summary + All predictions). |
| **Tab 2** | Best Trade | No (future home) | **Performance dashboard at top** (suggestions count, % right, raw counts in small text; Best Trade–sourced only). Then **Predict section** (Add to Watchlist, Get Best Prediction, 3 cards). Layout structured so order can change later. |

- **Shared data:** All predictions live in `tracked_predictions`; each row has **source** (`best_trade` | `manual`) so we can filter. Best Trade tab shows only the **latest run’s top 3**; Predictions tab shows **all** (including those 3 and any from previous runs).

---

## Tab 1 — Predictions

- Unchanged from current app: Header, Create Prediction (ticker + timeframe + Get Prediction), PredictionCards (all predictions), Footer.
- **TODO:** Wrap current root content in a tab panel; ensure this tab is the **default active** tab on load.

---

## Tab 2 — Best Trade

### Page layout (order)

- **Top:** Performance dashboard (suggestions count, % right, raw counts in small text; metrics are **Best Trade–sourced only**). Structure the page so this order is easy to change later (e.g. config or component order).
- **Below:** Predict section (Add to Watchlist, display watchlist, Get Best Prediction button + timeframe, then 3 cards).

### Performance dashboard

- **Metrics:** Number of suggestions (3 per run; for now we count/show runs or total from Best Trade), how many ended up right → **percent score** (only resolved Best Trade predictions). **Raw counts in small text** (e.g. "8 right, 4 wrong, 5 pending").
- **Data:** Filter `tracked_predictions` by `source = 'best_trade'`; use existing resolution/outcome for ✓/✗. Same accuracy logic as Analytics but scoped to Best Trade only.
- **TODO:** Add API or extend get_accuracy_stats to return Best Trade–only stats (or filter client-side if list is small). See Analytics modal for similar display (smaller copy of this dashboard).

### Get Best Prediction: 1 run per day

- **For now:** Allow only **1 run per day** (per user/device; no auth so use same-day as limit). If user clicks Get Best Prediction again the same day, return an error and show **toast notification** (e.g. "You can only run Get Best Prediction once per day.").
- **TODO:** Decide final behavior (keep 1/day, allow N per day, or remove limit); update plan when decided. See PLAN.md §5.1.

### Add to Watchlist

- **Symbol watchlist:** A persisted list of **ticker symbols** (e.g. AAPL, MSFT). Stored in a **new DB table** (not localStorage). Used only on this tab.
- **TODO:** Add backend: new table (e.g. `symbol_watchlist` or `best_trade_watchlist`) with columns such as `symbol` (unique), optional `created_at`. CRUD: list symbols, add symbol, remove symbol.
- **TODO:** Add API: `GET /api/watchlist` (or similar), `POST /api/watchlist` (body `{ "symbol": "AAPL" }`), `DELETE /api/watchlist/:symbol` (or by id).
- **TODO:** Reuse existing ticker input (with autocomplete) to add symbols; use `validate_symbol()` in [ai_trader/symbols.py](../ai_trader/symbols.py) for invalid symbols; normalize (uppercase, strip). Show clear error if duplicate or invalid.
- **TODO:** Display all watchlist symbols somewhere on the tab (list or chips) with remove control per symbol.

### Get Best Prediction

- **Input:** User selects a **timeframe** (same options: 1w, 2w, 1mo, 2mo, 3mo).
- **Behavior:** For each symbol in the symbol watchlist, run `get_prediction(symbol, horizon)`. Rank results by confidence; take **top 3**. For each of the 3, call `add_tracked_prediction(..., source='best_trade')` so they are stored in `tracked_predictions` with **source = best_trade**. Return the 3 as display rows (same shape as existing prediction rows for cards). **Before running:** check 1 run per day; if already run today, return error and do not run (API returns 429 or 400; frontend shows toast).
- **TODO:** Add backend: function that takes `horizon`, reads watchlist symbols, checks "last run today" (e.g. last best_trade prediction created_at is today → reject), runs predictions, sorts by confidence, takes top 3, adds each to DB with `source='best_trade'`, returns 3 display rows (e.g. via `build_prediction_display_rows` for the new ids).
- **TODO:** Add API: e.g. `POST /api/best-prediction` with body `{ "horizon": "1mo" }`; returns `{ "rows": [ ... ], "symbol_names": { ... } }` or similar for the 3 cards.
- **TODO:** Handle edge cases: empty watchlist (return 400 or empty rows + message); fewer than 3 symbols (return up to 3); failed predictions for some symbols (skip or surface error per symbol as needed).
- **TODO:** UI: Timeframe dropdown + “Get Best Prediction” button. On success, show the 3 cards (reuse `PredictionCard` or same card component). Each run **replaces** the 3 cards shown on this tab and **adds** 3 new rows to the Predictions tab. Refetch predictions list after run so Predictions tab is up to date.

### Best Trade cards (3)

- Show exactly **3 cards** on this tab — the result of the **latest** “Get Best Prediction” run. Re-running replaces these 3 with the new top 3.
- **TODO:** Reuse `PredictionCard` (or same component) so styling and actions (Advanced, Archive, Remove) stay consistent. Data comes from the best-prediction API response (same display row shape as `GET /api/predictions`).

---

## Backend summary (planned)

| Item | Description |
|------|-------------|
| **Source field** | Add `source` to `tracked_predictions`: `'best_trade'` \| `'manual'`. Set when adding: Best Trade flow → `best_trade`; Create Prediction (Predictions tab) → `manual`. Existing rows: treat as `manual` or backfill. Used for dashboard (Best Trade–only) and Analytics (filter + All). |
| **Symbol watchlist table** | New DB table for ticker symbols (Best Trade tab only). Persists across restarts. |
| **Watchlist API** | List, add, remove symbols. |
| **Get Best Prediction** | Input: horizon. Check 1 run per day (e.g. any `tracked_predictions` with source=best_trade and created_at today → reject with message). Run predictions for all watchlist symbols; take top 3 by confidence; add 3 to `tracked_predictions` with **source=best_trade**; return 3 display rows. |
| **Best Trade dashboard / Analytics** | API for Best Trade–only accuracy stats (count suggestions, resolved, correct, %; or extend get_accuracy_stats with optional source filter). Analytics modal: show Best Trade–only block (same style, smaller) + All predictions block; percent prominent, raw counts in small text. |
| **Reuse** | `get_prediction`, `add_tracked_prediction` (add source param), `build_prediction_display_rows`, horizon options from db. |

---

## Reuse (no new patterns)

- **Ticker input** — Same component as Create Prediction (with autocomplete). Used to add to symbol watchlist.
- **Timeframe options** — Same as Create Prediction (1w, 2w, 1mo, 2mo, 3mo); use `GET /api/horizons` or existing config.
- **PredictionCard** — Same card component for the 3 best-trade cards (same actions: Advanced, Archive, Remove).
- **Toasts** — Use `notify()` for success/error (e.g. “Added to watchlist”, “Get Best Prediction failed”, “Watchlist is empty”).

---

## Streamlit

- **TODO (follow-up):** Plan equivalent flow in Streamlit: two tabs or two main sections (Predictions | Best Trade), same symbol watchlist (same DB table), same “Get Best Prediction” behavior (top 3, add to predictions). Implement **React first**; document Streamlit as follow-up in this doc and in [PLAN.md](PLAN.md) / [HANDOFF-UI.md](HANDOFF-UI.md).

---

## Out of scope (for this plan)

- Making Best Trade the **default** tab (later product decision).
- Changing the model or features for “best” (we use existing `get_prediction` and confidence; no new ranking beyond top 3 by confidence).
- Options chain or opportunity-size ranking (future).

---

## Key files (to create or extend)

| Path | Purpose |
|------|--------|
| `frontend/src/App.tsx` | Tab bar (Predictions \| Best Trade); render current page vs Best Trade page. |
| `frontend/src/` | New or shared components: Best Trade tab content (watchlist UI, Get Best Prediction button, 3 cards). |
| `api/main.py` | New routes: watchlist CRUD, POST best-prediction. |
| `ai_trader/db.py` | New table and helpers for symbol watchlist. |
| `ai_trader/app_logic.py` | Optional: `get_best_predictions(horizon, top_n=3)` or equivalent that uses watchlist + get_prediction + add. |

---

*Last updated: 2025-02-09 (Performance dashboard at top, 1 run/day, source field, Analytics Best Trade + All; layout easy to change).*
