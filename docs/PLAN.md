# AI Trader — Living Plan

> **Purpose:** This document is the single source of truth for the project. It evolves as we build. Other agents and contributors should reference and update it.

---

## 1. Project overview

### Goal
Build a **local** research tool that suggests options-oriented direction (put/call) and confidence. The user executes any trades elsewhere. Over time the system should: (1) track every prediction vs outcome and keep historical accuracy, (2) use that accuracy as a model input so suggestions improve from past performance, and (3) eventually scan the options chain and surface the most promising ideas (and optionally rank by opportunity size). No order execution in the app.

### Non-goals (for now)
- Real brokerage integration or order execution
- High-frequency or real-time trading
- Supporting a large universe of symbols at once

---

## 2. Core features

| Feature | Description | Status |
|--------|-------------|--------|
| **Predictions table** | Tracked predictions (symbol + timeframe on one line, date range below as 2/6/26 to 2/13/26; initial/updated; icon actions Advanced | Archive | Remove). Get prediction auto-adds; View = modal with chart, OHLC, confidence-over-time. Card display (row of cards per ticker) planned for after React — see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). | **Done** |
| **Data** | Fetch historic prices (Yahoo Finance); store/cache locally; refresh on startup and via Refresh button. | **Done** |
| **Predictions** | Per-symbol put/call + confidence (1-month horizon); Get prediction fetches if needed then adds to table. | **Done** |
| **Confidence over time** | Recalculations stored in prediction_snapshots; daily avg as line chart in View modal. | **Done** |
| **Updated vs initial** | Green = more confident in *original* prediction; red = less confident or direction flipped. Score [-1,1] (PUT negative, CALL positive); always relative to original. | **Done** |
| **Options guidance** | High-level: put vs call; maybe suggested expiry. Not super specific to start. | Planned |
| **Prediction tracking** | At end date, compare outcome to prediction; show right/wrong indicator. | Planned |
| **Dynamic ticker input** | Single field with integrated autocomplete (TODO in app.py). | TODO |
| **Archive + Log** | Archive predictions to Log; paginated Log modal with Restore/Delete. | **Done** |
| **Self-improving (Phases A+B)** | Features at creation, Advanced shows them; archive/log. Phase C/D (resolve, accuracy as feature) see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md). | Partial |
| **Best Trade** | Section that shows the single best options trade right now (or top picks), chosen from a set list of symbols. Intended to become the home / primary view. See §5.1. | Planned |

---

## 3. Decisions & open questions

*When we're not ~90% sure, we ask. When there are several good options, we list them and ask.*

### 3.1 Tech stack — **DECIDED**

- **Language:** Python (data, ML, Yahoo Finance).
- **UI:** **Streamlit** for v1.
  - *What is Streamlit?* A Python library that turns scripts into web apps (run in browser at `localhost`). You write Python; it gives you widgets, charts, tabs. Very fast for dashboards and data apps; no separate React frontend or API layer to maintain. Good fit for vibe coding and iterating on ML + graphs.
  - **Choice:** Use Streamlit so we can ship the best results quickly.
  - **Future transition:** We expect to move to **React** (or similar SPA) eventually for a more polished, product-grade UI. To make that migration easy, **keep backend logic and data access well encapsulated**: app.py (or a future API layer) should be a thin caller; business logic lives in ai_trader (app_logic, db, model, ui helpers). Prefer clear function APIs and structured return values so a future REST or local API can expose the same surface to a React frontend without rewrites.

### 3.2 Data & API

- **Source:** Yahoo Finance (e.g. `yfinance`) for historic OHLCV.
- **Storage:** Local cache/DB for history and predictions. Exact choice (SQLite, etc.) at implementation.

### 3.3 ML / predictions — **DECIDED**

- **Approach:** Start simple (trend + lightweight model), then iterate.
- **Options guidance:** **High-level** for v1: put vs call + confidence. **Maybe** a suggested expiry (e.g. "2–4 weeks") but not super specific (no exact strike/expiry yet).
- **Time frame:** The **app** picks the prediction horizon (we're predicting "best options to buy," so the model/logic chooses the timeframe; we'll define what "best" means when we build it, e.g. a typical holding period).

### 3.4 Options display in UI — **DECIDED**

- **v1:** Simple **text description** only (e.g. "Call, ~70% confidence, consider ~2–4 week expiry").
- **Later:** Add **options chain** (strikes/expiries from Yahoo or similar) as a follow-up feature.

### 3.5 UI flow & requirements — **DECIDED**

- **Flow:** One tab/section where you **enter a stock** → app returns **put or call + confidence** → that **prediction is added** to an in-app **watchlist** (tracked predictions).
- **Watchlist** = list of predictions we're monitoring; each has stock, recommendation, confidence, and (once resolved) **indicator if the prediction was right or not**.
- **Stock graph:** UI must show the **stock price chart** (historic; and we can show the prediction point / outcome later).
- **Correctness:** Some clear **indicator** (e.g. ✓/✗ or color) showing whether each tracked prediction came true.

---

## 4. Proposed high-level architecture (draft)

```
[Data layer]        ← Yahoo Finance (yfinance) → local cache/DB (price_cache)
[ML / prediction]   ← Features from history → model(s) → put/call + confidence
[Tracking]         ← tracked_predictions (watchlist) + prediction_snapshots (confidence over time)
[UI — Streamlit]   ← app.py (thin entry point); business logic in ai_trader (app_logic, ui).
```

- All components run **locally**.
- No auth required for v1 (Streamlit = single Python app; no separate API for v1).
- **React migration:** Plan for an eventual transition to a React (or similar) frontend for a more polished UI. Keep APIs in ai_trader clean and encapsulated so a future REST/local API can sit in front of the same logic with minimal changes.

---

## 5. Phases (order we build)

**Build order:** We enhance the **UI first** (tabs, watchlist, add-to-watchlist, persistence). **After** the UI is in place, we work on **optimizing the model**.

**Completed**
- **Phase 1 — Scaffold + data:** Project setup (Python, Streamlit, yfinance), fetch/store historic data for symbols. *(We may revisit later.)*
- **Phase 2 — First prediction model:** Per-symbol classifier (sklearn RandomForest); put vs call + 0–100% confidence; 1‑month horizon; 6 months min data; model cache with retrain when new data; Streamlit "Get prediction" with status feedback.

**Completed (UI + self-improving A/B)**  
- Predictions table (ticker, Timeframe, Get prediction; table: symbol + timeframe + short date range, icon actions 📊 Advanced | 📦 Archive | 🗑️ Remove, Updated bubble). View modal: chart, OHLC, confidence-over-time, features at prediction time. Footer: View Archived + Refresh (centered). Archive/View Archived with confirmations. See [HANDOFF-UI.md](HANDOFF-UI.md) and [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

**Next**
1. **Card display (after React)** — Row of cards per ticker; per-row horizontal scroll; fixed card size; order by days until prediction (sooner first); Result from Phase C ✓/✗; default all rows expanded; desktop-optimized. See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). Implement after React migration; predictions section becomes cards; Best Trade may sit alongside later.
2. **Dynamic ticker input** — Single field with integrated autocomplete dropdown (TODO in app.py; streamlit-searchbox was tried, install issues; revisit or custom component).
3. **Prediction tracking** — At end date, compare outcome to prediction; compute right/wrong; show indicator in UI.
4. **Accuracy stats (TODO)** — Once prediction tracking exists, show e.g. "X% correct (N resolved)" in footer or a small section.
5. **Options guidance** — High-level text (+ maybe suggested expiry); no options chain yet.
6. **UI layout cleanup (TODO)** — Main page: 3 stacked sections — (1) Make a prediction, (2) Watchlist, (3) Footer with Refresh centered.
7. **Expiration duration dropdown** — Done. Create Prediction has Timeframe dropdown (1 week, 2 weeks, 1 month, 2 months, 3 months); horizon stored in DB and shown in table.
8. **Default training window 1 year** — Done. MIN_TRAINING_DAYS=252; app_logic MIN_CACHED_DAYS and messaging updated.
9. **Non-blocking refresh with per-row progress (TODO)** — When refreshing many predictions (or with 1-year training), don't block the whole page. Render the page first, then show a spinner or progress bar on each row while that row's prediction is updating (so long runs don't freeze the UI).
10. **Notification popup cleanup (TODO)** — Success/error messages (e.g. after Get prediction) should appear as a popup on top of the page content, not inline in the middle of the layout, so they don't shift or move the page content.

**After that: model optimization**
11. **Model optimization** — Improve prediction quality, features, or horizon; tune or replace model based on tracked outcomes.

---

### 5.1 Future / later (notes only)

- **Best Trade section (TODO):** At some point we want to add a **Best Trade** section that will eventually become the home. It works by selecting the best trade from among a **set list of symbols** (configurable or fixed). Run predictions across that list, rank by confidence (and later optionally by opportunity size), and show the top pick(s). This covers the “scan” part. The section can start as a dedicated block and later become the main landing view.
- **Train model with live news (TODO):** Use live news to train the prediction model. Even a single number (e.g. good press / bad press as a percent) as an extra feature would help. Way later; keep in mind.
- **Use predictions-over-time to improve accuracy (TODO):** See [docs/HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md): resolve past-due, then accuracy module + optional accuracy features in model. We want two principles: (1) **use only past info** — when feeding accuracy into the model, use only resolutions that have already happened by that date (point-in-time; no future outcomes). (2) **actually learn from each outcome** — use each resolved prediction (stored features + actual outcome) as extra training examples so the model learns from individual right/wrong results, not just aggregate accuracy.
- **News / sentiment as model input (TODO, way later):** Use news (or other text) to help the ML make predictions, not just past prices. E.g. generate a "good/bad publicity" score as a percent and feed it into the prediction model. No commitment to when or how; keep in mind for later.
- **Options chain:** Display strikes/expiries from Yahoo or similar as a follow-up to high-level options guidance.
- **Export watchlist (TODO):** Export predictions table to CSV (or copy to clipboard) for records.
- **Accuracy stats (TODO):** Once prediction tracking exists, show e.g. "X% correct (N resolved)" in footer or a small section.
- **View modal: show date range on chart (TODO):** Draw the prediction's date range (created_at → end_date) on the price chart in the View modal.
- **Symbol validation (TODO):** Before Get prediction, validate symbol (e.g. quick yfinance check); show clear error if invalid instead of generic fetch failure.
- **Resolution at start/Refresh (TODO):** When Phase C (prediction tracking) is implemented, resolution runs at app start and on Refresh only—no separate "Resolve all" button. Optional later: one-time backfill for existing past-due rows when first deploying Phase C.

---

## 6. Documentation

**Requirement:** Every component, feature, and non-trivial module must be **well documented**. This helps future agents (and you) understand what is happening and how pieces connect.

- **Code:** Docstrings for modules, classes, and public functions (what they do, main args, return value). Inline comments for non-obvious logic.
- **Structure:** README describes layout and how to run. **Handoff docs:** docs/HANDOFF-UI.md (UI), docs/HANDOFF-CARD-DISPLAY.md (card layout for predictions), docs/HANDOFF-ML.md (ML), docs/HANDOFF-SELF-IMPROVING.md (archive/log, resolve, accuracy-as-feature); use them to avoid duplicating detail in README or PLAN.
- **Features:** When adding a feature, document it briefly (e.g. in README or a `docs/` file): what it does, how it fits in, and how to use it from the UI.
- **Living plan:** When scope or decisions change, update docs/PLAN.md and the changelog (§7).

Agents starting development should follow this from Phase 1 so the codebase stays understandable as it grows.

---

## 7. Plan updates (changelog)

| Date | Change |
|------|--------|
| 2025-02-05 | Initial living plan created. Captured goal, features, open questions (tech stack, UI, options depth, time spans, options chain display). |
| 2025-02-05 | **Decisions:** Streamlit for UI (with brief explanation). Options = high-level + maybe suggested expiry. App picks time frame for "best options to buy." UI = text-only for now; options chain later. **Watchlist** = in-app list of tracked predictions (add when user gets a prediction). **UI flow:** enter stock → put/call + confidence → add to watchlist; show stock graph + indicator if prediction was right. Phases and architecture updated. |
| 2025-02-05 | **Documentation:** Added §6 — every component/feature must be well documented (docstrings, README/docs, feature docs, PLAN updates). Helps future agents and human understanding. §8: handoff note for dev agents (start Phase 1, document as you go). |
| 2025-02-05 | **Future note (§5.1):** News/sentiment as model input (good/bad publicity as %) — way later; TODO to keep in mind. UI: single ticker field with dropdown autocomplete (no separate text + dropdown). |
| 2025-02-05 | **Phase 1 marked done.** §5: added "Completed" list (Phase 1 — Scaffold + data); remaining phases renumbered as planned. |
| 2025-02-05 | **Phase 2 done.** First prediction model: per-symbol RandomForest, put/call + confidence (0–100%), 1-month horizon, 6mo min data, model cache (.model_cache), retrain when new data. Streamlit "Get prediction" with st.status() feedback. Features: returns, volatility, volume ratio, MA crossover. Labels: forward 1-month return, 1% threshold. |
| 2025-02-05 | **Build order:** UI first, then model optimization. §5 reordered: next = UI enhancement (tabs, watchlist, add-to-watchlist, persistence); after UI in place, work on model optimization. |
| 2025-02-05 | **UI enhancement done.** Predictions table as main page (symbol+date range column, days left, initial, updated with green/red/white bubble, View \| Remove). Get prediction auto-adds; View modal = price chart + OHLC + confidence-over-time graph. prediction_snapshots table + add_prediction_snapshot, get_prediction_snapshots_by_day; Refresh button at bottom. §2 features table and §4 architecture updated. Next: dynamic ticker input (TODO), prediction tracking (outcome), options guidance, then model optimization. |
| 2025-02-05 | **Docs updated.** README: current flow (ticker bar, Get prediction, Predictions table, View modal, Refresh); project layout (db.py snapshots). HANDOFF-UI: rewritten for accomplished vs remaining. PLAN §5.1: Options chain added to future. |
| 2025-02-05 | **TODOs added.** Next: UI layout cleanup (3 stacked sections — Make a prediction, Watchlist, Footer with Refresh centered); expiration duration dropdown in Make a prediction (1 week, 1 month, 3 months, etc.; no options chain yet). Future: train model with live news (good/bad press as percent); use predictions-over-time table to improve accuracy (approach TBD). |
| 2025-02-05 | **Page layout:** 4 sections — (1) Header (title; menu later), (2) Create prediction (centered), (3) Predictions table, (4) Footer (centered Refresh). README, HANDOFF-UI, §4 updated. |
| 2025-02-05 | **TODOs:** Default training 1 year (not 6 months); non-blocking refresh with spinner/progress per row. Future: export watchlist, accuracy stats, date range on View chart, symbol validation, backfill resolve. |
| 2025-02-05 | **Refactor:** PLAN.md moved to docs/PLAN.md. app.py split: business logic moved to ai_trader (app_logic, ui.formatting, ui.table). §4 architecture updated. |
| 2025-02-05 | **TODO:** Notification popup cleanup — show success/error as popup on top of page content so it doesn't move the layout. |
| 2025-02-05 | **HANDOFF-ML:** Added docs/HANDOFF-ML.md for ML/prediction optimization (model, features, labels, tuning, key files). README and HANDOFF-UI updated to point to handoff docs and reduce duplication; PLAN §6/§8 reference handoffs. |
| 2025-02-05 | **Multiple horizons:** Added 5 timeframes (1w, 2w, 1mo, 2mo, 3mo). labels.py: HORIZON_TO_FORWARD_DAYS; db.py: HORIZON_DAYS for end_date; predict/train use mapping. UI: Timeframe dropdown in Create Prediction; table shows horizon in Prediction column (e.g. date range · 1 mo). DB already had horizon column. |
| 2025-02-05 | **Bubble logic (Updated column):** Green = more confident in *original* prediction; red = less confident or direction flipped. Score on [-1,1] (PUT negative, CALL positive); color always relative to original. §2, §5, HANDOFF-UI updated. |
| 2025-02-05 | **Mission/vision:** README and PLAN §1 updated with shared goal: local options-suggestion tool; track predictions vs outcomes; use historical accuracy so model self-improves; future: options-chain scan and opportunity ranking. HANDOFF-ML objective aligned. |
| 2025-02-05 | **External features:** Added 3 non–stock-derived features: SPY 20d return (market), VIX level, relative strength vs market (stock 20d − SPY 20d). predict.py fetches/caches SPY and ^VIX via Yahoo; build_features/train_model accept optional market_close, vix_close; if missing, features are 0. HANDOFF-ML and tests updated. |
| 2025-02-05 | **Training tweaks:** MIN_TRAINING_DAYS=252 (1 year); RandomForest n_estimators=100, max_depth=7, class_weight='balanced'; MIN_CACHED_DAYS and “1 year” messaging in app_logic/predict; HANDOFF-ML and test_model updated. |
| 2025-02-05 | **Self-improving framework proposal:** Added docs/SELF-IMPROVING-PLAN.md — store features per prediction (Advanced tab), Archive + Log, optional accuracy features. |
| 2025-02-05 | **Self-improving backend (Phase A + B):** DB: features_json, feature_set_version, archived, archived_at on tracked_predictions; get_prediction returns features (4 dp) + feature_set_version; add_tracked_prediction persists them; list_tracked_predictions returns only active; list_archived_predictions, archive_prediction, get_tracked_prediction. See SELF-IMPROVING-PLAN §7 and implementation status table. |
| 2025-02-05 | **Self-improving UI (Phase A + B):** Advanced modal shows Features at prediction time + feature set version; Archive button (confirm when pre-expiry), Remove with confirm; Log button + Log modal (paginated, Restore, Delete with confirm). db: restore_prediction(). scripts/README.md added. |
| 2025-02-05 | **Checkpoint:** docs/CHECKPOINT.md for resuming (current state, next = front-end/visual tweaks). SELF-IMPROVING-PLAN.md §8: remaining work (what app still can't do) documented. |
| 2025-02-05 | **Doc cleanup:** CHECKPOINT merged into self-improving doc. SELF-IMPROVING-PLAN renamed to HANDOFF-SELF-IMPROVING.md (handoff format); CHECKPOINT.md removed. PLAN §2/§6/§8 and README/HANDOFF-UI/HANDOFF-ML updated; dedup and consistent handoff links. |
| 2025-02-06 | **Self-improving principles:** Use only past info (point-in-time accuracy); actually learn from each outcome (resolved rows as training data). Added to §5.1 and to HANDOFF-SELF-IMPROVING.md as design principles and Phase D+ (remaining work #8–9). |
| 2025-02-06 | **Best Trade section:** Added to §2 core features (Planned) and §5.1 Future: Best Trade section selects best trade from a set list of symbols (scan), will eventually become the home. HANDOFF-UI.md remaining work updated. |
| 2025-02-09 | **Card display:** Added HANDOFF-CARD-DISPLAY.md; decisions: row of cards per ticker, order by days until prediction (sooner first), fixed card size / per-row scroll, Result placeholder for Phase C ✓/✗, desktop-optimized, Expand all kept for debugging, ticker collapse default expanded, Analytics/Log unchanged, Best Trade note. §2 Predictions table and §5 Next updated; HANDOFF-UI, PHASE-C-PLAN, HANDOFF-SELF-IMPROVING updated for card/Result. |
| 2025-02-09 | **Future React migration:** Documented that we plan to transition to React for a more polished UI. §3.1 and §4: keep APIs encapsulated (thin app/API layer, logic in ai_trader) for easy migration. HANDOFF-UI: new "Future: React migration" section with same guidance. |
| 2025-02-09 | **Card display code reverted:** All card-display code removed from app.py and table.py; branch now has docs only. HANDOFF-CARD-DISPLAY.md kept as spec for implementing cards after React migration. PLAN/HANDOFF-UI updated to say card display is planned after React, not in progress. |

---

## 8. How to use this plan

- **Before building a feature:** Check docs/PLAN.md for current scope and decisions.
- **When something is decided:** Update the relevant section and add a short line to §7 (changelog).
- **When in doubt:** Prefer asking in chat and then updating the plan with the answer.
- **Other agents:** Use this file as the canonical reference; keep it in sync with code and docs. For UI see docs/HANDOFF-UI.md; for card display see docs/HANDOFF-CARD-DISPLAY.md; for ML see docs/HANDOFF-ML.md; for self-improving (archive, resolve, accuracy) see docs/HANDOFF-SELF-IMPROVING.md.
- **Resuming work:** See docs/HANDOFF-SELF-IMPROVING.md § Checkpoint for current state and §7 Remaining work.

---

*Last updated: 2025-02-09 (card display handoff and doc updates)*
