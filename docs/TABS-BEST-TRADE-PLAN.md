# AI Trader — Tabs and Best Trade plan

**When to use this doc:** Implementing or planning the tabbed UI (Predictions | Best Trade), symbol watchlist, and Get Best (preview + Track). For full scope see [PLAN.md](PLAN.md); for UI handoff see [HANDOFF-UI.md](HANDOFF-UI.md); for run instructions see [README.md](../README.md).

---

## Implementation status (2025-02-10)

**Backend: done.** DB: `source` column, `add_tracked_prediction(source=)` default `manual`, `get_accuracy_stats(source=...)`; symbol_watchlist + list/add/remove; `get_best_predictions_preview(horizon)` (writes to best_trade_log); POST `/api/best-prediction/preview`, POST `/api/best-prediction/track`, GET `/api/best-prediction/latest` (dashboard from log). Performance dashboard uses all suggestions from best_trade_log (get_accuracy_stats_log). No 1 run/day limit: user can run Get Best as often as they like; nothing is added to Predictions until they click Track on a card.

**Frontend: done.** Best Trade tab: Performance (all suggestions from log) → **Today's Predictions** (4 rows: 1 day, 1 week, 2 weeks, 1 month; 3 cards per row, progressive load; rank badges 1st/2nd/3rd in gold/silver/bronze; **Get Best** / **Refresh** button at bottom of pane) → Watchlist (narrow, ~2 cards width, centered). Each card has **Track** / **Tracked** button (fixed width); only on Track is the suggestion added. Grid + tracked state in sessionStorage (`bestTradeSuggestions`). Analytics modal: Best Trade–only block when present, then All.

---

## Purpose

Single reference for: (1) two-tab layout — **Predictions** and **Best Trade** (default); (2) **symbol watchlist** (DB-backed list on the Best Trade tab); (3) **Get Best** — one button loads 3 suggestions per timeframe (1d, 1w, 2w, 1mo), writing each run to best_trade_log; (4) **Track** — user clicks Track on a card to add that suggestion to the Predictions tab (source=best_trade). Performance dashboard shows all suggestions from the log (not only tracked).

---

## Tab structure

| Tab | Label | Default | Content |
|-----|--------|---------|---------|
| **Tab 1** | Predictions | No | Create Prediction (manual ticker + timeframe), full PredictionCards list, Footer (Expand/Collapse, View Archived, Analytics, Refresh, Backfill). No dashboards on page; metrics in Analytics modal (Best Trade–only + All). |
| **Tab 2** | Best Trade | Yes | **Performance** → **Today's Predictions** (4 rows × 3 cards: 1d, 1w, 2w, 1mo; Get Best/Refresh at bottom) → **Watchlist** (narrow, centered). Track on each card adds to Predictions. |

- **Shared data:** All predictions live in `tracked_predictions` with **source** (`best_trade` | `manual`). Only rows added via Track have source=best_trade. Best Trade tab grid comes from sessionStorage + preview API (not from DB).

---

## Tab 2 — Best Trade

### Page layout (order)

Section order: **Performance** → **Today's Predictions** → **Watchlist**. Each section in a bubble-style box.

- **Performance:** Dashboard labeled **"Performance (all suggestions)"**. Data: `get_accuracy_stats_log(exclude_excluded=True)` and `count_best_trade_log(include_excluded=False)` — all log entries (excluding excluded). "View log" button opens full log modal.
- **Today's Predictions:** Four rows (1 day, 1 week, 2 weeks, 1 month). Each row: long label then 3 cards (1st / 2nd / 3rd choice). Rank badges: **gold** (1st), **silver** (2nd), **bronze** (3rd). Each card: title = ticker + strike + CALL/PUT; Entry line; Initial (confidence); **Track** / **Tracked** button (fixed width). No Updated bubble; no Advanced/Archive/Remove (use Predictions tab). See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). **Get Best** / **Refresh** at bottom of pane; on Get Best: clear grid and tracked state; for each horizon call `POST /api/best-prediction/preview`; append rows; persist to sessionStorage.
- **Watchlist:** Narrow (~2 cards width), centered. TickerInput + Add; expandable table of symbols with remove. Hint when empty.

### Performance dashboard

- **Metrics:** All suggestions from the log (every Get Best run): how many resolved, how many right → percent score. Raw counts: right, wrong, pending. "View log" opens full log modal.
- **Data:** `get_accuracy_stats_log()` and `get_accuracy_series_log()` (best_trade_log). Analytics modal still has a Best Trade–only (tracked) block plus All.

### Get Best (preview, no DB write)

- **Input:** None (single button). Horizons fixed: 1d, 1w, 2w, 1mo.
- **Behavior:** For each horizon in order, frontend calls `POST /api/best-prediction/preview` with `{ horizon }`. Backend: run predictions for watchlist, sort by confidence, take top 3, **write the 3 rows to `best_trade_log`** (one-per-day per symbol, horizon), do not call `add_tracked_prediction`. Return synthetic display rows (same shape as cards) plus track payload. No 1 run/day check.
- **API:** `POST /api/best-prediction/preview` body `{ "horizon": "1w" }` (or 1d, 2w, 1mo). Returns `{ "rows": [ ... ], "symbol_names": { ... } }`.

### Track (add one to Predictions)

- **Trigger:** User clicks **Track** on a card.
- **Behavior:** Frontend calls `POST /api/best-prediction/track` with body `{ symbol, recommendation, confidence, horizon, features?, feature_set_version? }`. Backend: if an active Best Trade prediction already exists for same (symbol, horizon), **update** that row; otherwise `add_tracked_prediction(..., source='best_trade')`. Return id, display row, and `updated` (true when existing row was updated). Frontend marks card as tracked, persists tracked key to sessionStorage, refetches predictions list and dashboard; toast shows "Updated existing prediction for X (Y)." when `updated`, else "Tracking X (Y)."
- **API:** `POST /api/best-prediction/track`. Validation: symbol, recommendation (call/put), confidence, horizon in allowed list (1d, 1w, 2w, 1mo).

### SessionStorage persistence

- **Key:** `bestTradeSuggestions`.
- **Value:** `{ grid: [ { horizon, label, rows } ], tracked: string[] }`. Each tracked key is e.g. `"1w|AAPL|1"` (horizon|symbol|rank).
- On load, if sessionStorage has valid data, restore grid and tracked set so the UI shows the last run and which cards were tracked. Dashboard still loaded from GET `/api/best-prediction/latest` (dashboard only).

### Best Trade cards

- **Layout:** 4 rows (one per timeframe: 1d, 1w, 2w, 1mo), 3 cards per row. Card: rank badge 1st/2nd/3rd (gold/silver/bronze, fixed-size circle), symbol, horizon label, date range, meta block (Entry, Price Δ, Confidence — labels left, values right, edge-to-edge), Track / Tracked button (fixed min-width).
- **Component:** `PredictionCard` with `showUpdated={false}`, `showActions={false}`, `rank`, `initialLabel="Prediction"`, `trackPayload`, `onTrack`, `tracked`.

---

## Backend summary

| Item | Description | Status |
|------|-------------|--------|
| **Source field** | `source` on `tracked_predictions`: `'best_trade'` \| `'manual'`. Set at insert. | Done |
| **Symbol watchlist** | list_watchlist_symbols, add_watchlist_symbol, remove_watchlist_symbol. | Done |
| **Watchlist API** | GET/POST/DELETE `/api/watchlist`. | Done |
| **Preview** | POST `/api/best-prediction/preview` { horizon }. Top 3 per horizon, no DB write; returns rows with display + track payload. | Done |
| **Track** | POST `/api/best-prediction/track` { symbol, recommendation, confidence, horizon, ... }. Update existing Best Trade row if same (symbol, horizon), else add_tracked_prediction(..., source='best_trade'). Returns id, row, updated. | Done |
| **Latest (dashboard only)** | GET `/api/best-prediction/latest` returns dashboard from **log** (total, correct, wrong, pending, accuracy_pct); rows always []. | Done |
| **Performance / Analytics** | Best Trade Performance = get_accuracy_stats_log (all suggestions, excluding excluded). Analytics still has accuracy_best_trade (tracked). | Done |
| **Best Trade full log** | GET `/api/best-trade-log`, POST `/api/best-trade-log/exclude`; View log modal with pagination and exclude from training. | Done |

---

## Future

- **Best Trade full log:** **Done.** Record every suggestion (12 per run, one per symbol+horizon+day), full log in a modal with “exclude from training,” Performance widget from log (“all suggestions”), Phase D+ from log + tracked with dedupe. Full spec: [PROPOSAL-BEST-TRADE-FULL-LOG.md](PROPOSAL-BEST-TRADE-FULL-LOG.md).
- **Ranking by expected value:** Right now "best" = top 3 by confidence. A useful improvement is to rank by **expected value** (e.g. confidence × |price delta|) so we surface trades that combine probability with meaningful profit potential. Price delta is already on Best Trade cards; scoring/ranking by it is future work. See PLAN.md §5 and HANDOFF-ML.md.

---

## Reuse

- **TickerInput** — Create Prediction + Best Trade watchlist.
- **ExpandableSection** — Watchlist table.
- **PredictionCard** — Full card on Predictions tab; simplified + Track on Best Trade (trackPayload, onTrack, tracked).
- **Toasts** — notify() for success/error.

---

## Streamlit

- **Follow-up:** Equivalent Best Trade tab in Streamlit (two tabs or sections, same watchlist, preview + track flow). React first; document as follow-up.

---

## Key files

| Path | Purpose |
|------|--------|
| `frontend/src/BestTradeTab.tsx` | Performance, Get Best button, grid by timeframe, sessionStorage, Track handler. |
| `frontend/src/PredictionCard.tsx` | Card + optional Track button / Tracked state. |
| `frontend/src/api.ts` | postBestPredictionPreview(horizon), postBestPredictionTrack(payload), getBestPredictionLatest(). |
| `frontend/src/types.ts` | BestTradeSuggestionRow, BestTradeTrackPayload. |
| `api/main.py` | POST /api/best-prediction/preview, POST /api/best-prediction/track, GET /api/best-prediction/latest (dashboard only). |
| `ai_trader/app_logic.py` | get_best_predictions_preview(horizon). |
| `ai_trader/ui/table.py` | build_synthetic_display_row() for preview rows. |
| `ai_trader/db.py` | add_tracked_prediction, get_accuracy_stats, count_best_trade_predictions. |

---

*Last updated: 2025-02-10 (Today's Predictions, Get Best/Refresh at bottom, gold/silver/bronze ranks, narrow centered Watchlist, Manual Prediction, Advanced source badge and tab order.)*
