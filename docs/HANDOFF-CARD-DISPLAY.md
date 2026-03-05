# AI Trader — Card display handoff

**When to use this doc:** Implementing or updating the card-based predictions UI. The card layout is **implemented in the React app** (`frontend/src/`); this doc is the design spec and key files. For general UI and data see [HANDOFF-UI.md](HANDOFF-UI.md). For run instructions see [README.md](../README.md).

---

## Design: row of cards per group

- **One row per group.** Default sort is by **ticker**: each row is one symbol, labeled by **full company name (SYMBOL)** (e.g. **Apple Inc. (AAPL)**); names from API `symbol_names`. When Sort by is Days left, Timeframe, or Confidence, each row is one bucket (e.g. "0–7 days", "1 wk", "90–100%"). See § Sort and filter.
- **Cards in a row go horizontally.** Each card represents one prediction for that ticker (same symbol, possibly different horizons/dates). **Order within a row:** by effective days left (ascending) then confidence (descending). Resolved predictions (✓/✗) count as 0 days and appear first.
- **Per-row horizontal scroll.** Cards have a fixed size; aim for 5–6 cards visible. When a row overflows, that row has its own horizontal scrollbar; **scrollbar is shown only when hovering that row** (CSS). With one card, no scrollbar.
- **Action buttons at the bottom of each card.** Each card has a footer with the same actions as the current table: Advanced (📊), Archive (📦), Remove (🗑️). Confirmations for Archive (when not expired) and Remove unchanged.

---

## Card contents (top to bottom)

### Predictions tab

1. **Status circle (top right)** — Pending = white circle with −; completed correct = green circle with ✓; completed wrong = red circle with ✗. Derived from `Result` (✓/✗/—). This is the only place the outcome is shown on the card.
2. **Days left / Resolved** — Small grey text. Active: **"X days left"** (e.g. "5 days left") or **"1 day left"** when one. Resolved (✓/✗): **"Resolved"** instead of "0 days left". All day counts are **trading days** (business days). Font `--font-family-card`, `--font-size-md`, `--color-muted`.
3. **Card title** — Single line: **SYMBOL $strike DIRECTION** (e.g. **AAPL $261 PUT**) in `.card-title-main`; horizon (e.g. **1 wk**) in smaller grey (`.card-title-horizon`) to the right.
4. **Date range** — Directly under the card title (part of the header); format **2/5/26 → 2/12/26** (arrow, no "to"); same font as days left; tight spacing below title, clear space above meta block.
5. **Meta block** — Small grey (`.card-meta-block`). Two rows: **Entry** (label left, value centered in row); **Confidence** (label left, value centered). Values use grid so they sit in the middle of each row.
6. **Today's Update** — Section label **"Today's Update"** centered. Under it: **Updated** prediction as a single centered bubble (green/red/white/gray per [HANDOFF-UI.md](HANDOFF-UI.md) § Bubbles); then **Price Target Δ** and **Confidence Δ** (label left, value right). Price delta shows sign (e.g. **+$5**, **-$3**); confidence delta e.g. **+3.8%**.
7. **Actions** — Centered at bottom: Advanced (📊), Archive (📦), Remove (🗑️); divider above. Same behavior and confirmations as table.

**Resolved predictions (dedicated card)** — When `Result` is ✓ or ✗, the list renders **ResolvedPredictionCard** instead. Layout: status circle, "Resolved", title (SYMBOL $strike DIRECTION + horizon), date range. Then **Results** section (border-top separator): **Results** label; **Entry** and **Close** (e.g. "Entry: $275.65", "Close: $275.50") centered; **price chart** over the prediction period (created_at → end_date) with strike as a horizontal dashed line, no axis labels; chart stretches to fill space with side padding. **Outcome message** in a bubble at the bottom (green = hit, red = miss): "Closed $X above strike" or "Closed $X below strike". Actions (Advanced, Archive, Remove) below. Backend sends `suggested_strike`, `end_close`, `outcome` on display rows for resolved predictions; chart data from `GET /api/prices/{symbol}` filtered to the prediction date range.

### Best Trade tab

1. **Status circle (top right)** — When `rank` is 1–3, shows **1st** / **2nd** / **3rd** in a fixed-size circle with gold / silver / bronze styling.
2. **Days left** — Same as Predictions (X days left / 1 day left).
3. **Card title** — **SYMBOL $strike DIRECTION** (e.g. **AMZN $214 CALL**); same style as Predictions title (`.card-title-header`, `.card-title-main`). No prediction pill below.
4. **Date range** — Under title when available (same format as Predictions; part of header).
5. **Meta block** — Three rows: **Entry**, **Price Δ**, **Confidence** (labels left, values right, edge-to-edge; `.card-meta-block--edges`). Small grey; tighter margin above the divider.
6. **Track button** — Centered; becomes **Tracked** (green, disabled) after use. No Advanced/Archive/Remove.
7. **Card styling** — Best Trade cards use `.prediction-card--best-trade` with a **3px left border** accent (default grey); when ranked, left border uses rank color (gold/silver/bronze via `.prediction-card--rank-1` etc.).

**Entry vs strike** — **Entry** = price at creation. **Strike** = predicted price at end of horizon. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

---

## Layout and styling

- **Target:** Optimized for **desktop web**. No requirement for mobile or narrow viewports in this handoff.
- **Row structure:** For each symbol, a section: row label (full name + ticker) then a **toggle button** (▶/▼) then the scrollable card row. Per-symbol collapse/expand; default all expanded. **Expand all / Collapse all** lives in the footer (single button, label toggles).
- **Scroll container:** `overflow-x: auto`; scrollbar hidden by default, shown on `.symbol-row:hover`. Cards fixed width; multiple cards in a horizontal flex row.
- **Card size:** Fixed width **272px** (`.prediction-card` in `frontend/src/index.css`); ResolvedPredictionCard uses 240px. Overflow triggers the row scroll.
- **Bubbles:** Today's Update bubble (Predictions) is centered (`.card-changes-pill-wrap`). Delta rows use label left, value right.
- **Card font:** Ticker symbol, horizon (e.g. 1wk/2wk), and days left use `--font-family-card` (General Sans); rest of app uses `--font-family` (system). See [STYLE-GUIDE.md](STYLE-GUIDE.md) § Typography.
- **Card actions:** Inset divider line above the action buttons (does not touch card edges).
- **Spacing:** Gap between cards in a row; margin between symbol rows.

---

## Data and behavior (unchanged)

- Data still comes from `list_tracked_predictions()` and `build_prediction_display_rows()` in [ai_trader/ui/table.py](../ai_trader/ui/table.py). Row dicts include: id, symbol, end_date, **Days remaining** (trading days), **updated_confidence**, **horizon**, **created_at**, **source**, strike_display, Initial/Updated prediction, Result, bubble_type, bubble_intensity. For **resolved** rows the backend also includes **suggested_strike**, **end_close**, **outcome** so ResolvedPredictionCard can show Results (Entry/Close, chart, message). Chart uses `GET /api/prices/{symbol}`; frontend filters to prediction date range. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).
- Grouping is by the chosen sort dimension (ticker, days-left buckets, timeframe, confidence buckets); one scrollable row of cards per group.
- **Modals (Advanced, Analytics, Log) and footer buttons:** Advanced (📊) opens the detail modal: Price, Confidence, Strike (strike + confidence over time), OHLC, Features; for resolved predictions, a Resolution tab shows Strike, End close, Outcome. Analytics and Log are opened the same way from the card actions. Create-prediction section unchanged.

---

## Key files

**Card layout is implemented in the React app** (`frontend/src/`: `PredictionCards.tsx`, `PredictionCard.tsx`, etc.). The design above describes the target behavior; the API returns display rows from `build_prediction_display_rows()` (including `horizon_label`, `date_range_short` for card headers).

| Path | Purpose |
|------|--------|
| [frontend/src/PredictionCard.tsx](../frontend/src/PredictionCard.tsx) | Single card for **active** predictions. Predictions: days left, title, date range (header), meta (Entry, Confidence), Today's Update (bubble + deltas), actions. Best Trade: same header/meta, Track button; `.prediction-card--best-trade` + rank left border. Uses shared components from CardShared. |
| [frontend/src/ResolvedPredictionCard.tsx](../frontend/src/ResolvedPredictionCard.tsx) | Dedicated card for **resolved** predictions (Result ✓/✗). Title, then Results: label, Entry/Close, price chart (period prices + strike overlay), outcome message in green/red bubble at bottom. Chart stretches; message rooted to bottom. Uses CardShared. |
| [frontend/src/CardShared.tsx](../frontend/src/CardShared.tsx) | Shared presentational pieces: CardStatus, CardDaysLeft, CardDateRange, CardTitleHeader, CardMetaBlock, CardActionsPredictions. Used by PredictionCard and ResolvedPredictionCard. |
| [frontend/src/PredictionCards.tsx](../frontend/src/PredictionCards.tsx) | Grouping by chosen sort; renders **ResolvedPredictionCard** when Result is ✓/✗, else **PredictionCard**. Expand-all; scrollable row of cards per group; within-group order days left ↑ then confidence ↓. |
| [frontend/src/PredictionsSortFilter.tsx](../frontend/src/PredictionsSortFilter.tsx) | Sort by dropdown + filters: Result, Source, Direction (dropdowns in same pane). Used inside predictions-pane with `inCard` (no border). |
| [frontend/src/predictionSortUtils.ts](../frontend/src/predictionSortUtils.ts) | getGroupKey, getGroupKeys, compareWithinGroup for sort/group logic; getEffectiveDaysRemaining(row) treats resolved (✓/✗) as 0 days so they sort first. |
| [frontend/src/predictionFilterUtils.ts](../frontend/src/predictionFilterUtils.ts) | PredictionsFilters type, applyPredictionsFilters(rows, filters) for Result/Source/Direction. |
| [frontend/src/index.css](../frontend/src/index.css) | Typography and vars in `:root`. Card: **.card-title-header**, **.card-title-main**, **.card-title-horizon**; **.card-date-under-days** (tight under title, margin below for separation from meta); **.card-meta-block**, **.card-meta-line**; **.card-changes**, **.card-changes-pill-wrap**; **.prediction-card--best-trade**, **.prediction-card--rank-1/2/3**; `.card-status` / rank; divider above `.card-actions`. **Resolved card:** `.card-results`, etc.; flex layout so chart stretches and message bubble stays at bottom; `[data-tooltip]`. |
| [frontend/src/Toast.tsx](../frontend/src/Toast.tsx) | Toast notification bar and bubbles; success (yellow) / error (red), 3s auto-dismiss. See HANDOFF-UI.md § Notifications. |
| [frontend/src/App.css](../frontend/src/App.css) | `.create-section` (single-row widget, label left; outline/border; extra margin-top from cards), `.create-section-title` (inline with form); `.toast-container` / `.toast-bubble--*`; Best Trade: `.card-track-btn` / `.card-tracked`, `.best-trade-get-best-footer`, `.best-trade-watchlist`. |
| [ai_trader/ui/table.py](../ai_trader/ui/table.py) | `build_prediction_display_rows()` — row dicts with horizon_label, date_range_short, Result, etc.; **Days remaining** = trading days (0 for resolved so they sort first); used by API and React. |
| [app.py](../app.py) | **Streamlit only:** Table-in-expanders; no cards in Streamlit. |

---

## Sort and filter

**Layout:** Predictions tab: the **card container** (predictions-pane) contains **Sort & filter** at the top (above the first row of cards), with no border; then **Cards** (grouped by chosen sort). Below the pane: **Manual Prediction** (single-row widget: label left, ticker + timeframe + Predict; extra margin above) → **Footer**.

**Sort (one active):** "Sort by" controls how cards are grouped. The chosen dimension becomes the **collapsible section headers**: **Ticker** (one section per symbol), **Days left** (buckets: 0–7, 8–14, 15–30, 31+ **trading** days), **Timeframe** (1 d, 1 wk, 2 wk, 1 mo, 2 mo, 3 mo), **Confidence** (10% buckets high-first: 90–100%, 80–90%, …). Within each group: order by **effective** trading days left ↑ then confidence ↓. **Resolved** predictions (✓/✗) count as **0 trading days left** for grouping and ordering so they appear first; backend sends `Days remaining = 0` for resolved, and frontend `getEffectiveDaysRemaining()` treats Result ✓/✗ as 0. Default sort = Ticker.

**Filters:** Result (All / Pending / Resolved / Correct ✓ / Wrong ✗), Source (All / Manual / Best Trade), Direction (All / CALL / PUT). Resolved = all finished predictions (✓ or ✗). Multiple filters combine (AND). Display rows include `recommendation`, `source`, and `Result` for filtering. Optional date range filter can be added later.

---

## Expand all / Collapse all

- Single button in the footer; label is “Expand all” or “Collapse all” depending on state. Toggles all group rows open/closed (groups = current sort dimension). Default is all rows expanded.

---

## Relationship to other features

- **Best Trade (future):** This card layout is used on **both** tabs. **Tab 1 (Predictions)** shows all prediction cards. **Tab 2 (Best Trade)** shows **3 cards** (the latest run's top 3 by confidence; same `PredictionCard` component). Those 3 predictions are also in the shared list, so they appear on the Predictions tab. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). Do not assume the card section is the only main content; design so it can coexist with the Best Trade tab.

---

## Out of scope for this handoff

- Summary strip (if any), Detail modal tabs, and theming are separate (see plan or HANDOFF-UI). Analytics/Log **behavior** is unchanged — only the predictions listing switches to cards. This doc is only for the card layout and per-row scroll behavior.
