# AI Trader — Tabs and Best Trade plan

**When to use this doc:** Implementing or planning the tabbed UI (Predictions | Best Trade), symbol watchlist, and Get Best Prediction (top 3). For full scope see [PLAN.md](PLAN.md); for UI handoff see [HANDOFF-UI.md](HANDOFF-UI.md); for run instructions see [README.md](../README.md).

---

## Implementation status (2025-02-10)

**Backend: done.** DB: `source` column (migration + backfill), `add_tracked_prediction(source=)` default `manual`, `get_accuracy_stats(source=...)`; symbol_watchlist table + list/add/remove, `has_best_trade_run_today()`, `get_last_best_trade_predictions()`, `count_best_trade_predictions()`. App logic: `create_prediction` sets `source='manual'`; `get_best_predictions(horizon)`. API: GET/POST/DELETE `/api/watchlist`, POST `/api/best-prediction`, GET `/api/best-prediction/latest` (rows + dashboard), GET `/api/analytics` returns `accuracy_best_trade` and `accuracy_all`. **Backward compatible:** Streamlit and existing callers work unchanged.

**Frontend: in place (shared TickerInput, bubble sections, order: Performance → Get Best → Latest Run → Watchlist).** Tab bar (Predictions | Best Trade), default tab Predictions. Best Trade tab: performance dashboard (total suggestions, % right, raw counts), watchlist (input + add, list with remove), Get Best Prediction (timeframe + button), latest run’s 3 cards (reuse `PredictionCard`). Analytics modal: “Best Trade only” block when `accuracy_best_trade` present, then “All predictions.” UI/UX fine-tuning is follow-up (e.g. in another agent).

---

## Purpose

Single reference for: (1) two-tab layout — **Predictions** (default) and **Best Trade** (future home); (2) **symbol watchlist** (DB-backed list of tickers on the Best Trade tab); (3) **Get Best Prediction** (timeframe → top 3 by confidence, add 3 to tracked predictions, show 3 cards on Best Trade tab). Predictions created from Best Trade appear on the Predictions tab as well.

---

## Tab structure

| Tab | Label | Default | Content |
|-----|--------|---------|---------|
| **Tab 1** | Predictions | Yes (for now) | Current single-page app: Create Prediction (manual ticker + timeframe), full PredictionCards list, Footer (Expand/Collapse, View Archived, Analytics, Refresh, Backfill). **No dashboards on page;** all metrics live in **Analytics** modal (Best Trade–only summary + All predictions). |
| **Tab 2** | Best Trade | No (future home) | **Performance** → **Get Best** → **Latest Run** → **Watchlist** (each in a bubble section). Shared TickerInput for watchlist add. |

- **Shared data:** All predictions live in `tracked_predictions`; each row has **source** (`best_trade` | `manual`) so we can filter. Best Trade tab shows only the **latest run’s top 3**; Predictions tab shows **all** (including those 3 and any from previous runs).

---

## Tab 1 — Predictions

- Unchanged from current app: Header, Create Prediction (ticker + timeframe + Get Prediction), PredictionCards (all predictions), Footer.
- **Done:** Current root content is in a tab panel; Predictions is the **default active** tab on load.

---

## Tab 2 — Best Trade

### Page layout (order)

Section order (top to bottom): **Performance** → **Get Best** → **Today's Best Trades** → **Watchlist**. Each section is in a bubble-style box (same as Create Prediction: `border-radius: 12px`, border, padding). Structure remains easy to change (component order in `BestTradeTab.tsx`).

- **Performance:** Dashboard (suggestions count, % right, raw counts in small text; Best Trade–sourced only).
- **Get Best:** Timeframe dropdown + Get Best Prediction button; hint to add symbols to watchlist first if empty.
- **Today's Best Trades:** Top 3 cards from latest run (API returns in **confidence order**: 1st = highest confidence), **centered** in section; **simplified** `PredictionCard`: rank badge **1st / 2nd / 3rd** (replaces pending −), label **"Prediction"** (not "Initial"); no Updated bubble; no action buttons—use Predictions tab for Advanced/Archive/Remove).
- **Watchlist:** Shared **TickerInput** (autocomplete) + Add button; symbols in an **expandable table** (vertically stacked rows, **collapsed by default**); remove per row. Hint when empty.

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
- **Done:** Reuse `PredictionCard` with **simplified mode**: `showUpdated={false}` (Initial only), `showActions={false}` (no Advanced/Archive/Remove). Users go to the **Predictions** tab for those actions. Same card styling and data shape.

---

## Backend summary

| Item | Description | Status |
|------|-------------|--------|
| **Source field** | `source` on `tracked_predictions`: `'best_trade'` \| `'manual'`. Set at insert; existing rows backfilled to `manual`. | Done |
| **Symbol watchlist table** | `symbol_watchlist` (symbol, created_at). list_watchlist_symbols, add_watchlist_symbol, remove_watchlist_symbol. | Done |
| **Watchlist API** | GET/POST/DELETE `/api/watchlist`. Validate symbol on add; 400 if invalid/duplicate. | Done |
| **Get Best Prediction** | POST `/api/best-prediction` { horizon }. 1 run/day (UTC); run predictions for watchlist, top 3 by confidence, add with source=best_trade; return rows + symbol_names. GET `/api/best-prediction/latest` = last 3 + dashboard (total, correct, wrong, pending, accuracy_pct). | Done |
| **Best Trade dashboard / Analytics** | get_accuracy_stats(source='best_trade'); analytics response includes accuracy_best_trade and accuracy_all. | Done |
| **Streamlit** | No code changes. create_prediction and add_tracked_prediction use default source=manual; Streamlit remains usable as-is. Best Trade tab in Streamlit is follow-up. | Backward compatible |

---

## Reuse (no new patterns)

- **Ticker input** — Shared **`TickerInput`** component (`frontend/src/TickerInput.tsx`): Predictions-style autocomplete (dropdown below input, focus/blur, debounced search). Used by Create Prediction and by Best Trade watchlist (add symbol).
- **ExpandableSection** — Reusable **`ExpandableSection`** (`frontend/src/ExpandableSection.tsx`): collapsible block with title, optional summary (e.g. "3 symbols"), chevron; default collapsed. Used for Best Trade watchlist table.
- **PredictionCard** — Same card component; optional **`showUpdated`**, **`showActions`**, **`rank`** (1–3 → "1st"/"2nd"/"3rd" badge), **`initialLabel`** (default "Initial"; use "Prediction" for Best Trade). Best Trade Today's Best Trades: `showUpdated={false}`, `showActions={false}`, `rank={1|2|3}`, `initialLabel="Prediction"`. Predictions tab uses full card with actions.
- **Timeframe options** — Same as Create Prediction (1w, 2w, 1mo, 2mo, 3mo); use `GET /api/horizons` or existing config.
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
| `frontend/src/BestTradeTab.tsx` | Best Trade tab: Performance, Get Best, Today's Best Trades (centered simplified cards), Watchlist (expandable table). |
| `frontend/src/TickerInput.tsx` | Shared ticker input with autocomplete (Create Prediction + Best Trade watchlist). |
| `frontend/src/ExpandableSection.tsx` | Reusable expandable/collapsible section (watchlist table wrapper). |
| `frontend/src/PredictionCard.tsx` | Card with optional `showUpdated` / `showActions` for simplified Best Trade view. |
| `frontend/src/App.css` | `.best-trade-section`, `.expandable-section`, `.watchlist-table`, `.visually-hidden`. |
| `api/main.py` | New routes: watchlist CRUD, POST best-prediction. |
| `ai_trader/db.py` | New table and helpers for symbol watchlist. |
| `ai_trader/app_logic.py` | Optional: `get_best_predictions(horizon, top_n=3)` or equivalent that uses watchlist + get_prediction + add. |

---

*Last updated: 2025-02-10 (Predictions: Manually Create Prediction narrow box, Predict button; Best Trade: Today's Best Trades, 1st/2nd/3rd rank, "Prediction" label, centered cards.)*
