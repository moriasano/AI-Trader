# AI Trader — Card display handoff

**When to use this doc:** Implementing or updating the card-based predictions UI. The card layout is **implemented in the React app** (`frontend/src/`); this doc is the design spec and key files. For general UI and data see [HANDOFF-UI.md](HANDOFF-UI.md). For run instructions see [README.md](../README.md).

---

## Design: row of cards per ticker

- **One row per ticker symbol.** Each row is labeled by symbol (e.g. **AAPL**, **MSFT**).
- **Cards in a row go horizontally.** Each card represents one prediction for that ticker (same symbol, possibly different horizons/dates). **Order within a row:** by days until prediction date — sooner first (ascending days remaining / end_date).
- **Per-row horizontal scroll.** Cards have a fixed size; aim for 5–6 cards visible on a typical desktop screen. When a row has more cards than fit in the width, that row gets its own horizontal scrollbar; only that row scrolls. With a single prediction, there is no scroll (overflow behavior only when needed).
- **Action buttons at the bottom of each card.** Each card has a footer with the same actions as the current table: Advanced (📊), Archive (📦), Remove (🗑️). Confirmations for Archive (when not expired) and Remove unchanged.

---

## Card contents (top to bottom)

1. **Header:** Horizon and date range (e.g. "1 mo" and "2/6/26 to 3/7/26") — symbol is already the row label.
2. **Days remaining** (prominent).
3. **Initial prediction** (e.g. "CALL 72%").
4. **Updated prediction** (existing bubble: green/red/white/gray per [HANDOFF-UI.md](HANDOFF-UI.md) § Bubbles).
5. **Result** — Phase C is implemented. Use the **Result** field from `build_prediction_display_rows()`: ✓ (correct), ✗ (wrong), "—" (past-due but unresolved, e.g. missing data), or "" (not yet due).
6. **Actions** (footer): Advanced | Archive | Remove, with same behavior and confirmations as current table.

---

## Layout and styling

- **Target:** Optimized for **desktop web**. No requirement for mobile or narrow viewports in this handoff.
- **Row structure:** For each symbol, render a section: row label (symbol) then a horizontally scrollable container of cards. **Ticker collapse/expand:** Keep per-symbol collapse/expand (as with current expanders); **default: all rows expanded.**
- **Scroll container:** Use a div with `overflow-x: auto` so only that row scrolls when content overflows. (Implemented in React in `frontend/src/`; for Streamlit you could use a custom component or layout.) Cards have fixed width so they don’t shrink; multiple cards sit in a horizontal flex/grid row. With one card, no scrollbar.
- **Card size:** Fixed width (e.g. 280–320px) so ~5–6 cards fit on a typical desktop screen; overflow triggers the row scroll.
- **Spacing:** Margin/gap between cards in a row; margin between rows so ticker sections are clearly separated.

---

## Data and behavior (unchanged)

- Data still comes from `list_tracked_predictions()` and `build_prediction_display_rows()` in [ai_trader/ui/table.py](../ai_trader/ui/table.py). Row dicts already include: id, symbol, end_date, Days remaining, Prediction (HTML), Initial prediction, Updated prediction, Result, bubble_type, bubble_intensity.
- Grouping by symbol: same as current `df_display.groupby("symbol")`, but instead of an expander with a table, render one scrollable row of cards per symbol.
- **Modals (Detail, Analytics, Log) and footer buttons:** Unchanged. Analytics and Log are opened the same way from the card actions; only the way predictions are listed (cards vs table) changes. Create-prediction section unchanged.

---

## Key files

**Card layout is implemented in the React app** (`frontend/src/`: `PredictionCards.tsx`, `PredictionCard.tsx`, etc.). The design above describes the target behavior; the API returns display rows from `build_prediction_display_rows()` (including `horizon_label`, `date_range_short` for card headers).

| Path | Purpose |
|------|--------|
| [frontend/src/](../frontend/src/) | React: `PredictionCards`, `PredictionCard`, scroll containers, card content and actions. |
| [ai_trader/ui/table.py](../ai_trader/ui/table.py) | `build_prediction_display_rows()` — row dicts with horizon_label, date_range_short, Result, etc.; used by API and React (and Streamlit table). |
| [app.py](../app.py) | **Streamlit only:** To add cards to Streamlit, replace the table block with a loop over symbols and a scroll container per symbol; otherwise Streamlit keeps table-in-expanders. |
| [ai_trader/ui/formatting.py](../ai_trader/ui/formatting.py) | No change unless new bubble/badge styles are added. |

---

## “Expand all”

- **Keep for now (debugging).** With cards, “Expand all” still toggles all ticker rows open/closed. Default is all rows expanded; the checkbox is retained for debugging.

---

## Relationship to other features

- **Best Trade (future):** This card layout is the **predictions / watchlist view**. It may later sit alongside or below a Best Trade section when that becomes the home. Do not assume this is the only main content; design so the card section can coexist with a future Best Trade block.

---

## Out of scope for this handoff

- Summary strip (if any), Detail modal tabs, and theming are separate (see plan or HANDOFF-UI). Analytics/Log **behavior** is unchanged — only the predictions listing switches to cards. This doc is only for the card layout and per-row scroll behavior.
