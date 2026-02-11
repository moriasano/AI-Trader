# AI Trader — Card display handoff

**When to use this doc:** Implementing or updating the card-based predictions UI. The card layout is **implemented in the React app** (`frontend/src/`); this doc is the design spec and key files. For general UI and data see [HANDOFF-UI.md](HANDOFF-UI.md). For run instructions see [README.md](../README.md).

---

## Design: row of cards per ticker

- **One row per ticker symbol.** Each row is labeled by **full company name (SYMBOL)** (e.g. **Apple Inc. (AAPL)**); names from API `symbol_names`.
- **Cards in a row go horizontally.** Each card represents one prediction for that ticker (same symbol, possibly different horizons/dates). **Order within a row:** by days until prediction date — sooner first (ascending days remaining / end_date).
- **Per-row horizontal scroll.** Cards have a fixed size; aim for 5–6 cards visible. When a row overflows, that row has its own horizontal scrollbar; **scrollbar is shown only when hovering that row** (CSS). With one card, no scrollbar.
- **Action buttons at the bottom of each card.** Each card has a footer with the same actions as the current table: Advanced (📊), Archive (📦), Remove (🗑️). Confirmations for Archive (when not expired) and Remove unchanged.

---

## Card contents (top to bottom)

1. **Status circle (top right)** — Pending = white circle with −; completed correct = green circle with ✓; completed wrong = red circle with ✗. Derived from `Result` (✓/✗/—). **Best Trade variant:** When `rank` is 1–3, shows **1st** / **2nd** / **3rd** in a fixed-size circle with gold / silver / bronze styling instead of status.
2. **Days left** — Small grey text (e.g. "12 days left").
3. **Symbol + horizon** — Symbol in bold; horizon (e.g. "1 wk") in smaller grey to the right.
4. **Entry (Predictions tab)** — One line directly under the header: "Entry: $X.XX" (price at creation). **Centered** (`.card-entry-row`). See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md). **Best Trade cards:** ticker + direction arrow; no separate Strike line (strike is in the Suggested bubble).
5. **Initial (Predictions tab)** — Label **"Initial"** to the left; bubble to the right. Format: **$600 PUT 75%** (strike + direction + confidence). Bubble: white fill, blue outline; **same size as Updated** (`.bubble-sm`).
6. **Updated (Predictions tab)** — Label "Updated" to the left; bubble to the right. Same format as Initial. Bubble: green/red/white/gray per [HANDOFF-UI.md](HANDOFF-UI.md) § Bubbles; size `.bubble-sm`. **Best Trade tab:** no Updated row; shows Suggested (centered bubble), Confidence, Entry in a grid.
7. **Date range** — *(Predictions tab only.)* Start and end date, smaller and grey; shown **centered** below Initial/Updated (`.card-date-range--footer`).
8. **Result** — Shown only when present (✓, ✗, or —). Not shown for active predictions with no result yet.
9. **Actions** — Centered at bottom: Advanced (📊), Archive (📦), Remove (🗑️); all have `data-tooltip`. Remove uses secondary style (not red). Same behavior and confirmations as table. **Best Trade variant:** No Advanced/Archive/Remove; instead a **Track** button (lighter blue) that becomes **Tracked** (green, disabled) after use; fixed min-width so the button doesn’t resize.

**Entry vs strike** — **Entry** = price at creation (displayed on Best Trade cards as "Entry: $X.XX"). **Strike** = predicted price at end of horizon (where we think price will be). See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

---

## Layout and styling

- **Target:** Optimized for **desktop web**. No requirement for mobile or narrow viewports in this handoff.
- **Row structure:** For each symbol, a section: row label (full name + ticker) then a **toggle button** (▶/▼) then the scrollable card row. Per-symbol collapse/expand; default all expanded. **Expand all / Collapse all** lives in the footer (single button, label toggles).
- **Scroll container:** `overflow-x: auto`; scrollbar hidden by default, shown on `.symbol-row:hover`. Cards fixed width; multiple cards in a horizontal flex row.
- **Card size:** Fixed width **240px** in React (`.prediction-card` in `frontend/src/index.css`); overflow triggers the row scroll.
- **Bubbles:** Initial and Updated (Predictions) both use `.bubble-sm` (label to the left, bubble to the right). Best Trade Suggested bubble is centered (`.card-suggested-wrap`).
- **Card font:** Ticker symbol, horizon (e.g. 1wk/2wk), and days left use `--font-family-card` (General Sans); rest of app uses `--font-family` (system). See [STYLE-GUIDE.md](STYLE-GUIDE.md) § Typography.
- **Card actions:** Inset divider line above the action buttons (does not touch card edges).
- **Spacing:** Gap between cards in a row; margin between symbol rows.

---

## Data and behavior (unchanged)

- Data still comes from `list_tracked_predictions()` and `build_prediction_display_rows()` in [ai_trader/ui/table.py](../ai_trader/ui/table.py). Row dicts include: id, symbol, end_date, Days remaining, Prediction (HTML), **strike_display** ($X or —), Initial prediction, Updated prediction (format $X PUT/CALL N%), Result, bubble_type, bubble_intensity. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).
- Grouping by symbol: same as current `df_display.groupby("symbol")`, but instead of an expander with a table, render one scrollable row of cards per symbol.
- **Modals (Advanced, Analytics, Log) and footer buttons:** Advanced (📊) opens the detail modal: Price, Confidence, Strike (strike + confidence over time), OHLC, Features; for resolved predictions, a Resolution tab shows Strike, End close, Outcome. Analytics and Log are opened the same way from the card actions. Create-prediction section unchanged.

---

## Key files

**Card layout is implemented in the React app** (`frontend/src/`: `PredictionCards.tsx`, `PredictionCard.tsx`, etc.). The design above describes the target behavior; the API returns display rows from `build_prediction_display_rows()` (including `horizon_label`, `date_range_short` for card headers).

| Path | Purpose |
|------|--------|
| [frontend/src/PredictionCard.tsx](../frontend/src/PredictionCard.tsx) | React: single card — days left, symbol+horizon. **Predictions:** Entry at top (centered); Initial (label + bubble), Updated (label + bubble), same size; date range centered below; Result, actions. **Best Trade:** arrow + ticker, centered Suggested bubble, Confidence/Entry grid, Track button. |
| [frontend/src/PredictionCards.tsx](../frontend/src/PredictionCards.tsx) | React: grouping by symbol, expand-all, scrollable row of cards per symbol. |
| [frontend/src/index.css](../frontend/src/index.css) | Typography and vars in `:root`. Card styles: **.card-entry-row** (Entry under header); **.card-initial-row**, **.card-updated-row** (label + bubble, `.bubble-sm`); **.card-date-range--footer** (centered); **.card-suggested-wrap**, **.card-best-trade-meta** (Best Trade); divider above `.card-actions`; `.card-status` / rank; `[data-tooltip]`. |
| [frontend/src/Toast.tsx](../frontend/src/Toast.tsx) | Toast notification bar and bubbles; success (yellow) / error (red), 3s auto-dismiss. See HANDOFF-UI.md § Notifications. |
| [frontend/src/App.css](../frontend/src/App.css) | `.create-section` (outline/border), `.toast-container` / `.toast-bubble--success` / `.toast-bubble--error`; Best Trade: `.card-track-btn` / `.card-tracked` (Track button styling), `.best-trade-get-best-footer`, `.best-trade-watchlist` (narrow, centered). |
| [ai_trader/ui/table.py](../ai_trader/ui/table.py) | `build_prediction_display_rows()` — row dicts with horizon_label, date_range_short, Result, etc.; used by API and React. |
| [app.py](../app.py) | **Streamlit only:** Table-in-expanders; no cards in Streamlit. |

---

## Expand all / Collapse all

- Single button in the footer; label is “Expand all” or “Collapse all” depending on state. Toggles all ticker rows open/closed. Default is all rows expanded.

---

## Relationship to other features

- **Best Trade (future):** This card layout is used on **both** tabs. **Tab 1 (Predictions)** shows all prediction cards. **Tab 2 (Best Trade)** shows **3 cards** (the latest run's top 3 by confidence; same `PredictionCard` component). Those 3 predictions are also in the shared list, so they appear on the Predictions tab. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). Do not assume the card section is the only main content; design so it can coexist with the Best Trade tab.

---

## Out of scope for this handoff

- Summary strip (if any), Detail modal tabs, and theming are separate (see plan or HANDOFF-UI). Analytics/Log **behavior** is unchanged — only the predictions listing switches to cards. This doc is only for the card layout and per-row scroll behavior.
