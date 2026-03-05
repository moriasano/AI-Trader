# AI Trader — Living Plan

> **Purpose:** This document is the single source of truth for the project. It evolves as we build. Other agents and contributors should reference and update it.

---

## 1. Project overview

### Goal
Build a **local** research tool that suggests options-oriented direction (put/call) and confidence. The user executes any trades elsewhere. Over time the system should: (1) track every prediction vs outcome and keep historical accuracy, (2) use that accuracy as a model input so suggestions improve from past performance, and (3) eventually scan the options chain and surface the most promising ideas (and optionally rank by opportunity size). No order execution in the app.

**What makes this useful (product lens):** The app is built so that (1) you get a **direction and strike** to choose options that pay if you're right, (2) **accuracy is tracked** so you can see whether the system is reliable, and (3) we aim to **rank by opportunity size** (confidence × payoff) so you can focus on trades that can make meaningful money—not just the most likely outcome.

### Non-goals (for now)
- Real brokerage integration or order execution
- High-frequency or real-time trading
- Supporting a large universe of symbols at once

---

## 2. Core features

| Feature | Description | Status |
|--------|-------------|--------|
| **Predictions table / cards** | Tracked predictions: React app shows **cards** (row per ticker, per [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md)); Streamlit shows table-in-expanders. Symbol + timeframe, date range, initial/updated, Result ✓/✗, icon actions Advanced | Archive | Remove. Get prediction auto-adds; View/Advanced = modal with chart, OHLC, confidence-over-time. | **Done** |
| **Data** | Fetch historic prices (Yahoo Finance); store/cache locally; refresh on startup and via Refresh button. | **Done** |
| **Predictions** | Per-symbol put/call + confidence (1-month horizon); Get prediction fetches if needed then adds to table. | **Done** |
| **Confidence over time** | Recalculations stored in prediction_snapshots; daily avg as line chart in View modal. | **Done** |
| **Updated vs initial** | **Updated** = today’s prediction (new information); strike shown relative to entry (CALL above, PUT below). Green = more confident in *original* direction; red = less or flipped. Score [-1,1] (PUT negative, CALL positive); always relative to original. | **Done** |
| **Options guidance** | High-level: put vs call; maybe suggested expiry. Not super specific to start. | Planned |
| **Prediction tracking** | At end date, compare outcome to prediction; show right/wrong (✓/✗) in table and Log. Phase C done. | **Done** |
| **Dynamic ticker input** | Single field with autocomplete: suggestions appear after typing 1 character (React Create Prediction; GET /api/symbols/search). | **Done** |
| **Archive + Log** | Archive predictions to Log; paginated Log modal with Restore/Delete. | **Done** |
| **Self-improving (Phases A+B+C+D+D+)** | Features at creation/refresh, Advanced shows them; archive/log; Phase C: resolve past-due, ✓/✗, accuracy in Analytics. **Phase D and D+ done:** accuracy module, four accuracy features in model, point-in-time, resolved rows as training examples. See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md). | **Done** |
| **Tabs** | React app: **Predictions**, **Best Trade** (default; watchlist + Get Best + Track). See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). | Done |
| **Symbol watchlist** | DB-backed list on Best Trade tab; add/remove via TickerInput. | Done |
| **Best Trade** | Tab 2: watchlist (DB) + Get Best (single button; 3 suggestions per timeframe 1d–1mo, progressive load). User clicks **Track** on a card to add to Predictions (source=best_trade). Grid + tracked state in sessionStorage. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). | Done |
| **Best Trade performance dashboard** | At top of Best Trade tab: **tracked** suggestions count, % right (only predictions user chose to track), raw counts. Data: source=best_trade only. | Done |
| **Get Best / Track** | No run limit. Get Best loads preview only (no DB write). Only Track adds to Predictions; dashboard counts tracked only. | Done |
| **Analytics: Best Trade + All** | **Performance widget** at top of Predictions and Best Trade (summary + accuracy-over-time chart); **Analytics** button opens Analytics modal. Analytics shows (1) Best Trade–only (tracked) and (2) All predictions, by symbol/horizon, strike hit %. | Done |
| **Sort & filter (Predictions)** | Predictions tab: Sort pane at top (Sort by: Ticker, Days left, Timeframe, Confidence); chosen sort = group headers (collapsible). Within each group: order by days left ↑ then confidence ↓. Manual Prediction moved below cards, above footer. Sort preference persisted in sessionStorage. Filters: Result (Pending/✓/✗), Source (Manual/Best Trade), Direction (CALL/PUT); date range optional later. See [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) § Sort and filter. | Done |
| **Accuracy over time** | Unified performance widget at top of Predictions and Best Trade (summary + accuracy-over-time chart); detail in modal. See [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md). | Done |
| **Experiments** | Experiment registry (model history); backtest for current model; Experiments tab (list, backtest + live accuracy, Run backtest button). Experiments created automatically by agent when iterating (no UI "Register" button). Build **after** Accuracy over time. See [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md). | Planned |

---

## 3. Decisions & open questions

*When we're not ~90% sure, we ask. When there are several good options, we list them and ask.*

### 3.1 Tech stack — **DECIDED**

- **Language:** Python (data, ML, Yahoo Finance).
- **UI:** **React** (Vite + TypeScript in `frontend/`) is the **primary UI**; run with `npm run dev`, open http://localhost:5173. REST API in `api/main.py` (FastAPI) wraps `ai_trader`; same business logic for both UIs.
  - **Streamlit** (`app.py`) is kept for debugging; run with `streamlit run app.py`.
  - Backend logic and data access stay in **ai_trader** (app_logic, db, model, ui); both React and Streamlit call the same logic.

### 3.2 Data & API

- **Source:** Yahoo Finance (e.g. `yfinance`) for historic OHLCV.
- **Storage:** Local cache/DB for history and predictions. Exact choice (SQLite, etc.) at implementation.

### 3.3 ML / predictions — **DECIDED**

- **Approach:** Start simple (trend + lightweight model), then iterate.
- **Options guidance:** **High-level** for v1: put vs call + confidence. **Maybe** a suggested expiry (e.g. "2–4 weeks") but not super specific (no exact strike/expiry yet).
- **Time frame:** The **app** picks the prediction horizon (we're predicting "best options to buy," so the model/logic chooses the timeframe; we'll define what "best" means when we build it, e.g. a typical holding period).

### 3.4 Options display in UI — **DECIDED**

- **v1:** Direction, confidence, and **suggested strike** (e.g. $X PUT/CALL N% on cards); horizon as de facto expiry. Done. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).
- **Later:** **Options chain** (real strikes/expiries from Yahoo or similar) as a follow-up feature.

### 3.5 UI flow & requirements — **DECIDED**

- **Flow:** One tab/section where you **enter a stock** → app returns **put or call + confidence** → that **prediction is added** to an in-app **watchlist** (tracked predictions).
- **Watchlist** = list of predictions we're monitoring; each has stock, recommendation, confidence, and (once resolved) **indicator if the prediction was right or not**.
- **Stock graph:** UI must show the **stock price chart** (historic; and we can show the prediction point / outcome later).
- **Correctness:** Some clear **indicator** (e.g. ✓/✗ or color) showing whether each tracked prediction came true.

---

## 4. High-level architecture

**See [ARCHITECTURE.md](ARCHITECTURE.md)** for the big picture: layer diagram, request flows, directory map, data stores, and runtime. That doc is the single place for architecture; agents and contributors should use it for orientation.

- All components run **locally**. No auth for v1. Primary run: `npm run dev` (API + React).
- **Strike:** Entry = price at creation; stored strike = predicted price at expiry (vol-based). **Updated** = today’s prediction; display strike is entry-relative (CALL above, PUT below). See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

---

## 5. Phases (order we build)

**Build order:** We enhance the **UI first** (tabs, watchlist, add-to-watchlist, persistence). **After** the UI is in place, we work on **optimizing the model**.

**Completed**
- **Phase 1 — Scaffold + data:** Project setup (Python, Streamlit, yfinance), fetch/store historic data for symbols. *(We may revisit later.)*
- **Phase 2 — First prediction model:** Per-symbol classifier (sklearn RandomForest); put vs call + 0–100% confidence; 1‑month horizon; 6 months min data; model cache with retrain when new data; Streamlit "Get prediction" with status feedback.

**Completed (UI + self-improving A/B)**  
- Predictions table (ticker, Timeframe, Get prediction; table: symbol + timeframe + short date range, icon actions 📊 Advanced | 📦 Archive | 🗑️ Remove, Updated bubble). View modal: chart, OHLC, confidence-over-time, features at prediction time. Footer: View Archived + Refresh (centered). Archive/View Archived with confirmations. See [HANDOFF-UI.md](HANDOFF-UI.md) and [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

**Done (recent)**
- **Card display** — React app: row of cards per ticker, per-row scroll, Result ✓/✗; see [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md). Streamlit still uses table-in-expanders.
- **Prediction tracking (Phase C)** — Resolve past-due at start and Refresh; ✓/✗ in table, Log, and cards; accuracy stats in Analytics modal.
- **Accuracy stats** — Shown in Analytics modal (overall, by symbol, by horizon). Optional later: footer summary.
- **Expiration duration dropdown** — Timeframe dropdown (1d, 1w, 2w, 1mo); horizon in DB and table/cards. 2mo/3mo removed for now; may return later.
- **Training window** — Min 1 year (MIN_TRAINING_DAYS=252); when more data is available we use up to 2 years (MAX_TRAINING_DAYS=504). Fetch uses period=2y; train slices to last 504 rows when applicable.
- **Notification / messaging** — React: toast system (`notify()`); all success/error via toasts. See HANDOFF-UI.md § Notifications.
- **Symbol validation** — Before Get prediction, validate symbol via quick yfinance check (`validate_symbol()` in ai_trader/symbols.py); invalid symbols return clear error (toast). Reuse for Best Trade watchlist when adding symbols.

**Completed (Tabs + Best Trade):** React has two tabs **Predictions** | **Best Trade** (default = Best Trade). Best Trade: Performance (tracked only) → Get Best → Suggestions by timeframe (4 rows: 1d, 1w, 2w, 1mo × 3 cards, Track) → Watchlist. `source` (`best_trade` | `manual`) on tracked_predictions; Analytics modal: Best Trade–only + All. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). Streamlit: legacy/debug; Best Trade tab is an optional follow-up.

**Strike price (chunks 1–8 done)** — Implemented per [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md): schema, creation/backfill, display, cards, model suggested_strike, resolution strike-aware, Analytics Strike hit %. Remaining: see TODOs below.

**Phase D and D+ (self-improving) done** — Accuracy module (get_accuracy_global, get_accuracy_for_symbol, get_accuracy_for_symbol_horizon with as_of_date, source); four accuracy features in model; point-in-time in predict and train; list_resolved_for_training + resolved rows as extra training examples (backfill for old feature_set_version). See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

**Accuracy over time done** — Unified performance widget at top of Predictions (scope=all) and Best Trade (scope=best_trade): summary (resolved count, accuracy %) + 90-day accuracy-over-time chart; Analytics button opens Analytics modal. Backend: `get_accuracy_series()` in db.py, GET `/api/analytics/accuracy-over-time`. See [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md).

**Next work (priority)**  
- **Experiments (first):** Experiment registry, backtest, Experiments tab; agent-only experiment creation. See [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md).
- **UI polish (next):** Align UI with recent functionality (Best Trade full log, Performance “all suggestions,” View log modal, Hybrid Option A, Phase D+ from log). Polish: Advanced modal (features at creation, snapshots, strike/confidence over time, resolution); Analytics modal (accuracy by symbol/horizon, strike hit %, Best Trade vs All); Best Trade log modal styling; any layout/copy tweaks so labels and flows match current behavior.
- **Hybrid model Option B (when enough resolved):** Option A done (generalized model + blend in predict). When we have enough resolved predictions (e.g. 300+), add **Option B** (meta-model: small model on p_ticker, p_generalized, and regime features → final probability). See [HANDOFF-ML.md](HANDOFF-ML.md).

**TODOs (remaining work)**
- **Strike chunk 9 (deferred):** Red/green bubble — current colors match expected behavior; not yet optimized for latest Updated semantics. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) § TODO (later).
- **Options guidance:** High-level text (+ maybe suggested expiry); no options chain yet.
- **UI layout cleanup:** Main page: 3 stacked sections — (1) Make a prediction, (2) Watchlist, (3) Footer. React already has this; Streamlit could be aligned.
- **Non-blocking refresh with per-row progress:** Spinner or progress per row when refreshing many predictions.
- **Model optimization:** Improve prediction quality, features, or horizon; tune or replace model based on tracked outcomes (see [HANDOFF-ML.md](HANDOFF-ML.md)). **Hybrid model:** Option A done (generalized + blend); Option B (meta-model) when enough resolved predictions.
- **Advanced tab (TODO):** Update Advanced modal to show relevant data based on recent data/semantic changes. Decide what is "relevant" (e.g. features at creation, snapshots, strike/confidence over time, resolution detail; align with Updated = today’s prediction and entry-relative strike).
- **Analytics / Performance widget:** **Done.** Accuracy over time implemented (unified widget + chart at top of both tabs; Best Trade uses all log suggestions). **TODO (improve):** Refetch after Refresh/Backfill; optional date-range selector; rolling/trend view; clearer empty state. See [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md) § TODO.
- **Deleted/archived and future predictions:** When a prediction is **deleted** (from active or permanently removed from archive), the row is removed from the DB, so it already does **not** influence accuracy or future training. No TODO needed.
- **Export watchlist (TODO):** Export predictions table to CSV or copy to clipboard.
- **View modal: date range on chart (TODO):** Draw prediction date range (created_at → end_date) on the price chart.
- **Best Trade ranking (TODO):** Use price delta alongside confidence so "best" can mean more than "most likely to happen" — surface trades that combine high probability with meaningful profit potential (expected value: e.g. confidence × |price delta|). Price delta is already shown on Best Trade cards; ranking or scoring by it is future work.
- **Duplicate / similar prediction protection:** **Best Trade Track done.** When user Tracks from Best Trade, if an active Best Trade prediction already exists for the same (symbol, horizon), we update that row instead of adding a second (one Best Trade row per symbol+horizon; re-Track after Refresh overwrites). Predictions tab has no de-dup; Manual add has no de-dup (optional future: warn or block duplicate Manual same symbol+horizon). See [TODO-INDEX.md](TODO-INDEX.md).
- **Best Trade full log:** **Done.** Record every Best Trade suggestion (12 per run, one per symbol+horizon+day), full log modal with “exclude from training,” Performance from log (“all suggestions”), shared resolution helper, Phase D+ training from log + tracked_predictions with dedupe. See [PROPOSAL-BEST-TRADE-FULL-LOG.md](PROPOSAL-BEST-TRADE-FULL-LOG.md).
- **Predictions filters:** **Done.** Result (All / Pending / Resolved / Correct / Wrong), Source (All / Manual / Best Trade), Direction (All / CALL / PUT). Optional date range filter can be added later.

---

### 5.1 Future / later (notes only)

- **Best Trade tab:** **Done.** See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md). Streamlit Best Trade tab is an optional follow-up.
- **Strike price:** **Done (chunks 1–8).** Entry and predicted strike at creation; backfill; resolution strike-aware; Analytics Strike hit %. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) and [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md).
- **Self-improving (Phase D/D+):** See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md) for accuracy module, point-in-time accuracy, and using resolved rows as training data. Preemptive considerations (source filter, as_of_date, run_id) documented there.
- **Hybrid model:** Option A done (generalized model on resolved predictions + blend in predict). Option B = meta-model when we have enough resolved predictions. See [HANDOFF-ML.md](HANDOFF-ML.md).
- **Train model with live news (later):** Single “good/bad press” style feature as extra input. Way later.
- **News / sentiment (later):** Optional model input from text; no commitment to when or how.
- **Options chain (later):** Real strikes/expiries from Yahoo or similar as follow-up to rule-based strike. See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

**Stretch goals**
- **Live prices on cards (stretch):** Show live or latest price on prediction cards. Purely aesthetic; would not change predictions.
- **Sort prediction cards:** **Done.** Sort by Ticker, Days left (buckets), Timeframe, Confidence (10% buckets); see HANDOFF-CARD-DISPLAY § Sort and filter.

---

## 6. Documentation

**Requirement:** Every component, feature, and non-trivial module must be **well documented**. This helps future agents (and you) understand what is happening and how pieces connect.

**For agents:** Start with this plan and the doc guide below; open the HANDOFF that matches the area you're editing (UI, strike, ML, self-improving, etc.).

**Doc guide (which to use when)**

| When you need… | Use |
|----------------|-----|
| Scope, roadmap, next work | **PLAN.md** (this file) |
| Big picture, layers, request flow, directory map | **ARCHITECTURE.md** |
| UI layout, modals, tokens, key files | **HANDOFF-UI.md** |
| Card layout (Predictions / Best Trade) | **HANDOFF-CARD-DISPLAY.md** |
| Strike price, backfill, Updated semantics | **HANDOFF-STRIKE.md** |
| Archive, resolve, Phase D/D+ | **HANDOFF-SELF-IMPROVING.md** |
| Tabs, watchlist, Get Best, Track | **TABS-BEST-TRADE-PLAN.md** |
| Best Trade full log (proposal) | **PROPOSAL-BEST-TRADE-FULL-LOG.md** — record every suggestion, log modal, split metrics, Phase D+ training from log + dedupe. |
| Model, features, labels | **HANDOFF-ML.md** |
| Accuracy over time (widget, chart) | **ACCURACY-OVER-TIME-PLAN.md** — unified widget, chart, build first. |
| Experiments (registry, backtest, tab) | **HANDOFF-EXPERIMENTS.md** — model history, backtest, agent-only creation; build after accuracy over time. |
| API surface, React structure | **REACT-MIGRATION-PLAN.md** (reference; migration complete) |
| Resolution logic (how Phase C works) | **PHASE-C-PLAN.md** (reference; Phase C done) |
| Bugs we've fixed (root cause, context) | **BUGS-FIXED.md** |
| Big-ticket and code TODOs (by category) | **TODO-INDEX.md** |
| Agent onboarding (first stop for AI) | **AGENTS.md** |
| Centralized patterns, toast, API | **CODEBASE-MAINTENANCE.md** |
| Design tokens, CSS | **STYLE-GUIDE.md** |
| Glossary (put, call, strike, etc.) | **GLOSSARY.md** |

We keep handoffs separate by concern (UI, strike, self-improving, etc.) so each stays focused. No need to merge them.

- **Code:** Docstrings for modules, classes, and public functions; inline comments for non-obvious logic.
- **Features:** When adding a feature, document it briefly (README or docs/): what it does, how it fits in, how to use it from the UI.
- **Living plan:** When scope or decisions change, update PLAN.md and the changelog (§7).

Agents starting development should follow this from Phase 1 so the codebase stays understandable as it grows.

---

## 7. Plan updates (changelog)

| Date | Change |
|------|--------|
| 2025-02-27 | **Accuracy over time (done).** Unified performance widget at top of Predictions (scope=all) and Best Trade (scope=best_trade): summary (resolved count, accuracy %) + 90-day accuracy-over-time chart; Analytics button opens Analytics modal. Backend: `get_accuracy_series()` in ai_trader/db.py, GET `/api/analytics/accuracy-over-time?days=90&source=all|best_trade`. Frontend: PerformanceWidget.tsx, getAccuracyOverTime() in api.ts. Best Trade Performance section now uses widget + "View log" button. PLAN §2 Accuracy over time = Done; §5 next work updated; ACCURACY-OVER-TIME-PLAN, HANDOFF-UI, TODO-INDEX updated. |
| 2025-02-27 | **Two models + aggregation (docs).** HANDOFF-ML: new § "Two models and how right/wrong predictions are used" — ticker model (1–2 yr price data + aggregated accuracy + resolved rows as extra examples) vs generalized (only resolved right/wrong); aggregation = four accuracy features; individual = each resolved row one (X,y). HANDOFF-SELF-IMPROVING: Phase D/D+ bullets updated to reference aggregation vs individual; cross-ref to HANDOFF-ML. predict.py: live path now passes point-in-time accuracy into build_features (self-improving loop complete at inference). |
| 2025-02-27 | **Accuracy over time + Experiments (planned).** Two separate features: (1) **Accuracy over time** first — unified performance widget at top of Predictions and Best Trade (summary + accuracy-over-time chart), detail in modal; see [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md). (2) **Experiments** second — experiment registry (model history), backtest (no interference with backfill), Experiments tab; experiments created automatically by agent when iterating (no "Register" button in UI); see [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md). §2 features, §5 next work, §6 doc guide updated; TODO-INDEX and AGENTS updated. |
| 2025-02-25 | **Best Trade Track de-dupe by day.** De-dupe was one row per (symbol, horizon) so next-day Track updated yesterday's row and showed "Updated existing...". Now one row per (symbol, horizon, UTC day): get_active_best_trade_prediction(symbol, horizon, created_date=today_utc); next-day Track inserts and shows "Tracking...". See [BUGS-FIXED.md](BUGS-FIXED.md) #2. |
| 2025-02-19 | **Duplicate prediction protection (Best Trade Track).** When user Tracks from Best Trade, if an active Best Trade prediction exists for same (symbol, horizon), update that row instead of inserting (one Best Trade row per symbol+horizon; re-Track after Refresh overwrites). db: get_active_best_trade_prediction, update_tracked_prediction; app_logic returns (id, updated); API returns updated; frontend toast "Updated existing..." vs "Tracking...". No de-dup on Predictions tab or Manual add. Tests: test_track_dedup.py. PLAN §5, TODO-INDEX, HANDOFF-UI updated. |
| 2025-02-18 | **Next: UI polish.** Note added: align UI with recent functionality (Best Trade full log, Performance “all suggestions,” View log modal, Hybrid Option A, Phase D+); polish Advanced/Analytics/Best Trade log modals and layout. See §5 Next work and TODO-INDEX. |
| 2025-02-18 | **Best Trade full log.** New table best_trade_log; write 3 rows per preview call (one-per-day per symbol, horizon); shared compute_resolution_for_row; resolve_past_due_log at startup and Refresh; GET/POST best-trade-log API; Performance (all suggestions) from log; View log modal with pagination and exclude from training; Phase D+ _build_resolved_XY merges tracked + log with dedupe. PROPOSAL-BEST-TRADE-FULL-LOG, TABS-BEST-TRADE-PLAN, HANDOFF-SELF-IMPROVING updated. |
| 2025-02-18 | **Hybrid model Option A.** Generalized model in ai_trader/model/generalized.py trained only on resolved predictions (same X,y as _build_resolved_XY); cache .model_cache/generalized_model.joblib (invalid when resolved count or FEATURE_NAMES change). Blend p_final = (1−α)*p_ticker + α*p_generalized in get_prediction and get_prediction_as_of; α configurable (HYBRID_BLEND_ALPHA=0.2), α=0 when resolved &lt; 20. Tests: blend behavior, generalized trains when resolved exist, no crash when zero resolved. HANDOFF-ML updated. |
| 2025-02-18 | **Phase D and D+ (self-improving).** Accuracy module in db.py (get_accuracy_global, get_accuracy_for_symbol, get_accuracy_for_symbol_horizon with as_of_date, source). Four accuracy features in FEATURE_NAMES; FEATURE_SET_VERSION "2". build_features accepts accuracy_*; predict and get_prediction_as_of pass point-in-time accuracy; train_model adds point-in-time accuracy per row and concatenates resolved rows from list_resolved_for_training (backfill for old feature_set_version). Analytics modal: short line that accuracy is used as model input. See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md). |
| 2025-02-18 | **Resolution recompute.** When suggested_strike was missing at resolution, outcome used direction-only fallback and could be wrong. Now we derive strike at resolution when possible and run `recompute_resolved_outcomes()` on startup, Refresh, and Backfill. Resolved card derives hit/message from end_close vs strike so display is correct even before recompute. See [BUGS-FIXED.md](BUGS-FIXED.md) #1. |
| 2025-02-18 | **Doc audit.** Default tab (Best Trade), card widths (272px / 240px), timeframe copy (1d–1mo), BUGS-FIXED date, HANDOFF-ML Constraints merge; docs/README.md and doc map in AGENTS.md. |
| 2025-02-18 | **Horizons, training window, hybrid model.** Removed 2mo/3mo from active horizons (backend: db.py HORIZON_OPTIONS, labels.py; API ALLOWED_HORIZONS; frontend DEFAULT_HORIZONS, predictionSortUtils). Legacy DB rows with 2mo/3mo still display. Training: use up to 2 years when available (MAX_TRAINING_DAYS=504, fetch period=2y, train slices to last 504 rows); min remains 252. **Hybrid model** added to plan: Option A = weighted blend of ticker model + generalized model (trained on resolved predictions); Option B = meta-model when enough resolved predictions. All docs updated (PLAN, HANDOFF-ML, HANDOFF-STRIKE, HANDOFF-SELF-IMPROVING, TABS-BEST-TRADE-PLAN, ARCHITECTURE, CODEBASE-MAINTENANCE, GLOSSARY). |
| 2025-02-18 | **Architecture doc.** Added docs/ARCHITECTURE.md: big picture, layer diagram (Mermaid), request-flow examples, directory map, data stores, runtime. PLAN §4 now points to it; §6 doc guide + AGENTS.md + README + CODEBASE-MAINTENANCE updated so agents reference ARCHITECTURE for orientation. |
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
| (React) | **Done:** Toast notification system is the single messaging channel; all errors and success feedback use `notify()`. See HANDOFF-UI.md § Notifications. |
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
| 2025-02-09 | **React card styling:** HANDOFF-CARD-DISPLAY and HANDOFF-UI updated with current card design — days left, symbol+horizon, date range; Initial (white fill, blue outline/text) and Updated (green/red/white/gray) bubbles centered with labels left; Result only when present; 240px cards; Remove button not red. Key files table in HANDOFF-CARD-DISPLAY updated. |
| 2025-02-09 | **Doc audit:** Phase C and React migration marked complete across all docs. PLAN §2 Self-improving = Phases A+B+C done, D pending. §5 Next reorganized: Done (card display, prediction tracking, accuracy stats, dropdowns, toasts) vs Next (ticker autocomplete, options guidance, layout, non-blocking refresh, model optimization). §5.1: removed obsolete Resolution/Accuracy stats TODOs. HANDOFF-SELF-IMPROVING: Phase C Done; remaining work table updated. PHASE-C-PLAN, README, HANDOFF-ML, REACT-MIGRATION aligned. |
| 2025-02-09 | **Ticker autocomplete done.** React Create Prediction: suggestions dropdown below ticker input after typing ≥1 character; `GET /api/symbols/search` + `search_symbols()`. §2 Dynamic ticker input = Done; §5 Next updated; HANDOFF-UI, REACT-MIGRATION-PLAN updated. |
| 2025-02-09 | **Tabs + Best Trade plan.** Tab 1 = **Predictions** (default), Tab 2 = **Best Trade** (future home). Symbol watchlist in DB; Get Best Prediction → top 3; 3 cards on Best Trade tab (latest run only); each run adds 3 to predictions list. New [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md); §2 features (Tabs, Symbol watchlist, Best Trade), §4 architecture, §5 Next, §5.1, §6 docs; all handoffs and README updated. Streamlit equivalent documented as follow-up. |
| 2025-02-09 | **Symbol validation done.** `validate_symbol(symbol)` in ai_trader/symbols.py (quick yfinance 5d check); used in create_prediction before fetch/model. Invalid → clear message in toast. §5.1 Symbol validation TODO removed; §5 Done list and changelog updated. Reuse for Best Trade watchlist. |
| 2025-02-09 | **Best Trade performance dashboard and metrics.** Dashboard at top of Best Trade tab (suggestions count, % right, raw counts small text; Best Trade–only). Then Predict section; layout easy to change later. 1 run per day for Get Best Prediction; toast error if exceeded; TODO: decide final behavior (§5.1). Source field on predictions: `source=best_trade` | `manual`. No dashboards on Predictions page; Analytics modal holds Best Trade–only summary (smaller, same style) + All predictions metrics; percent prominent, raw counts in small text. §2 features, §4 tracking, §5 Next, §5.1 TODO; TABS-BEST-TRADE-PLAN and HANDOFF-UI updated. |
| 2025-02-09 | **Self-improving preemptive.** HANDOFF-SELF-IMPROVING § Preemptive considerations: accuracy API (source + by_horizon), as_of_date for point-in-time, optional run_id; open decisions (accuracy source for model, training weight by source). §5.1 pointer added. |
| 2025-02-09 | **Strike / options chain (later).** §5.1: when we add strike, store suggested strike (and optionally expiry) at creation for backtest/improvement; no preemptive schema change. HANDOFF-ML and HANDOFF-UI updated. |
| 2025-02-10 | **Best Trade implementation plan approved.** Tabs, watchlist, Get Best Prediction (1 run/day UTC), source field, dashboard, Analytics two-block. Build order: backend (DB source + watchlist, get_best_predictions, API) then frontend (tabs, BestTradeTab, Analytics). Features table §2: Tabs, Symbol watchlist, Best Trade, dashboard, limit, Analytics = In progress. |
| 2025-02-10 | **Best Trade backend done.** DB: `source` column (migration + backfill), `add_tracked_prediction(source=)` default `manual`, `get_accuracy_stats(source=...)`; symbol_watchlist table + list/add/remove, `has_best_trade_run_today()`, `get_last_best_trade_predictions()`, `count_best_trade_predictions()`. App logic: `create_prediction` sets `source='manual'`; `get_best_predictions(horizon)`. API: GET/POST/DELETE watchlist, POST best-prediction, GET best-prediction/latest (with dashboard), analytics returns `accuracy_best_trade` and `accuracy_all`. **Backward compatible:** Streamlit and existing callers unchanged; no Streamlit code changes required. |
| 2025-02-10 | **Best Trade frontend (barebones).** React: tab bar Predictions \| Best Trade (default Predictions), BestTradeTab (dashboard, watchlist add/remove, Get Best Prediction + 3 cards via PredictionCard), ModalAnalytics shows Best Trade–only block when present then All. UI/UX fine-tuning left for follow-up. |
| 2025-02-10 | **Best Trade Track UX.** Get Best = single button; no timeframe dropdown. Loads 3 suggestions per timeframe (1w, 2w, 1mo, 2mo, 3mo) progressively via POST /api/best-prediction/preview; nothing written to DB. Each card has **Track** button; POST /api/best-prediction/track adds one to Predictions (source=best_trade). Performance dashboard = tracked only. Grid + tracked state in sessionStorage. Removed 1 run/day limit. See TABS-BEST-TRADE-PLAN.md. |
| 2025-02-10 | **Typography constants.** React: all font sizes and weights use CSS custom properties in `frontend/src/index.css` (:root). Scale (rem): xs–h1; weights 400–700; semantic aliases (--font-size-header, --font-size-title, etc.). Tabs and body text unified to --font-size-body. HANDOFF-UI § Typography and Key files updated. |
| 2025-02-10 | **Design tokens and maintenance.** React: added **color tokens** (--color-text, --color-muted, --color-border, --color-primary, --color-success/error/warning, etc.) and **spacing scale** (--space-xs … --space-xl) in index.css :root. Replaced hex/spacing in CSS with vars; added utility classes (.text-muted, .text-caption, .empty-state--error). **Centralized:** getErrorMessage(e, fallback) in frontend/src/utils.ts (all catch→toast use it); horizon options from getHorizons() + DEFAULT_HORIZONS in api.ts (single source); CENTRAL comments in api.ts, utils.ts, index.css, App.tsx. New docs: CODEBASE-MAINTENANCE.md (centralized patterns, for future agents), STYLE-GUIDE.md (tokens, conventions). HANDOFF-UI, PLAN §6, README updated. |
| 2025-02-10 | **Doc audit (TODOs and README).** REACT-MIGRATION-PLAN: Tabs/Best Trade marked done (was "Next (TODO)"). PLAN §5: Tabs + Best Trade moved to "Completed"; Next renumbered (Options guidance, layout cleanup, non-blocking refresh, model optimization). HANDOFF-SELF-IMPROVING: checkpoint updated (Best Trade done; Phase D TODO kept). app.py Analytics docstring: Phase D reference instead of TODO. README: "has two tabs", tabs complete; feature bullets. CODEBASE-MAINTENANCE + CENTRAL comments clarified for future agents (grep for CENTRAL:). types.ts and app_logic.py docstrings improved. |
| 2025-02-10 | **Next priority: strike price.** §5 Next: added **Strike price functionality** as item 1; note that we need to define exactly what it means (suggested strike, UI display, store for backtest, options chain source) before implementing. See HANDOFF-ML § Strike / options chain and §5.1. |
| 2025-02-11 | **Strike price spec locked.** Added [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md): decisions (end price, backfill no future data, Initial/Updated format, strike on own line, confidence = P(hit strike), model suggests strike, standard increments, starting price + strike together, React only, red/green defer). §5 Next and §6 updated to reference HANDOFF-STRIKE. |
| 2025-02-11 | **Strike chunks 1+2 done.** DB: added columns `starting_price`, `suggested_strike`, `period_high`, `period_low` to tracked_predictions (migrations in db.py). App logic: rule-based strike (ATM at creation, $0.50 / $1 increments); `compute_starting_price_and_strike(symbol, created_at)`; `create_prediction` and `track_best_trade_prediction` store both; API Track uses `track_best_trade_prediction`. See HANDOFF-STRIKE § Implementation status. |
| 2025-02-11 | **Strike chunk 3 (Backfill) done.** `backfill_strike_for_predictions()` point-in-time recalc of starting_price/suggested_strike; `update_prediction_strike()` in db; `compute_starting_price_and_strike(..., prices_df=...)` for safe backfill. POST /api/backfill runs strike then snapshot backfill; React and Streamlit show both results. |
| 2025-02-11 | **Strike chunk 4 (Display pipeline) done.** table.py: strike_display ($X or —), Initial/Updated as $X PUT/CALL N%; build_synthetic_display_row same; frontend DisplayRow type has strike_display. API returns new shape. |
| 2025-02-11 | **Strike chunk 5 (React cards) done.** PredictionCard shows strike on own line (Strike: $X / —); .card-strike in index.css. Predictions and Best Trade tabs both show strike line. |
| 2025-02-11 | **Strike chunk 6 (Model) done.** get_prediction/get_prediction_as_of return suggested_strike (rule-based). build_labels_hit_strike() in labels.py for future P(hit strike). HANDOFF-ML updated. |
| 2025-02-11 | **Strike chunk 7 (Resolution) done.** resolve_past_due_predictions() strike-aware (end only): correct when end_close vs suggested_strike; fallback to direction-only when strike missing. |
| 2025-02-11 | **Strike chunk 8 (Analytics) done.** get_accuracy_stats_strike() in db; API returns accuracy_strike; ModalAnalytics shows Strike hit %. Chunk 9 (red/green bubble) left as TODO. |
| 2025-02-11 | **Doc audit.** §5 Next: strike (chunks 1–8) marked done; remaining work consolidated into TODOs (chunk 9, options, layout, refresh, model, Phase D, export, chart). HANDOFF-STRIKE scope note; HANDOFF-ML/HANDOFF-SELF-IMPROVING/PHASE-C cross-refs updated. HANDOFF-UI: strike item 4 → done (chunks 1–8), Key files (api/db/app_logic) updated for strike. HANDOFF-STRIKE References → §5. |
| 2025-02-11 | **Strike = predicted price at expiry.** Entry = price at creation; strike = where we think price will be at end of horizon (not ATM). app_logic: `compute_starting_price()`, `compute_predicted_strike(entry, direction, horizon, symbol)` (vol-based expected move; fallback 2%). create_prediction, track_best_trade_prediction, get_best_predictions_preview, backfill_strike_for_predictions all use predicted strike. |
| 2025-02-11 | **Best Trade card UI polish.** Card title = ticker + strike + CALL/PUT (no "Strike:"); Accuracy line (bubble shows % only); Entry line (price at creation, 2 decimals). starting_price_display in synthetic row; DisplayRow optional recommendation, starting_price_display. HANDOFF-STRIKE, HANDOFF-CARD-DISPLAY, HANDOFF-ML updated. |
| 2025-02-11 | **Prediction card layout polish.** Predictions tab: Strike line removed, Entry line only; Initial = single centered bubble (no label, larger font .bubble-initial--lg); Entry + date range centered; Updated moved to last line. Best Trade: Suggested bubble centered (no label), Confidence/Entry grid. Default tab = Best Trade. HANDOFF-CARD-DISPLAY updated. |
| 2025-02-11 | **Data spot-check implementation.** Strike in snapshots: prediction_snapshots.suggested_strike (migration), add_prediction_snapshot persists it, table.py passes it, get_prediction_snapshots_by_day returns it. Resolution prices: tracked_predictions.start_close, end_close (migrations), resolve_prediction(..., start_close, end_close), resolve_past_due_predictions passes closes. Advanced: **Strike** tab (strike + confidence over time), **Resolution** tab (Strike, End close, Outcome) for resolved predictions. HANDOFF-STRIKE, HANDOFF-UI, HANDOFF-SELF-IMPROVING updated. |
| 2025-02-11 | **TODOs added.** Advanced tab: update to show relevant data (decide what is relevant). Analytics tab: update to show useful data (decide what is useful). Performance widget: finish so we can measure accuracy over time. Note: deleted predictions (and those permanently removed from archive) already do not influence future predictions (row removed from DB). Stretch goals: live prices on cards (aesthetic only); sort cards by days left, start/end date, confidence (e.g. in 10% groups). |
| 2025-02-11 | **Doc cleanup.** PLAN: §2 Self-improving = Done (A+B+C); D/D+ next. §4 architecture: removed (draft); added strike/Updated one-liner. §5: removed duplicate Phase D from TODOs. §5.1: shortened Future/later; strike and Best Trade marked done. §6: added Doc guide table (which doc when); no merge of handoffs. HANDOFF-UI: checkpoint and What's built aligned with current card layout and strike semantics; Remaining work consolidated. REACT-MIGRATION-PLAN: title "React app (reference)"; migration complete, doc reference only. PHASE-C-PLAN: "Later work" → Tabs/Best Trade done. TABS-BEST-TRADE-PLAN: Today's Predictions card description aligned with HANDOFF-CARD-DISPLAY. HANDOFF-ML, HANDOFF-SELF-IMPROVING: checkpoint/current state mention strike and Phase D/D+ next. README: direction (strike, next Phase D/D+); docs list and pointer to PLAN §6. |
| 2025-02-11 | **Card layout redesign.** Predictions: single title (SYMBOL $strike DIRECTION + horizon); date under days left (arrow format); meta block Entry/Confidence (labels left, values centered); Today's Update section (centered bubble + Price Target Δ, Confidence Δ; negative price delta shows minus). Best Trade: same title format and meta block; date under days when available; no prediction pill; 3px left border accent (rank gold/silver/bronze). HANDOFF-CARD-DISPLAY updated to match. |
| 2025-02-11 | **Sort & filter (Predictions).** Layout: Sort pane at top, cards, Manual Prediction below cards (above footer). Sort by: Ticker, Days left (buckets), Timeframe, Confidence (10% high-first). Chosen sort = group headers (collapsible); within group: days left ↑ then confidence ↓. Backend: display row + updated_confidence, horizon, created_at, source, recommendation. Frontend: PredictionsSortFilter, predictionSortUtils, PredictionCards refactor; sort preference in sessionStorage. Filters (Result, Source, Direction) implemented; date range optional later. PLAN §2 feature done; HANDOFF-CARD-DISPLAY § Sort and filter. |
| 2025-02-11 | **Predictions filters implemented.** Result (All / Pending / Correct / Wrong), Source (All / Manual / Best Trade), Direction (All / CALL / PUT). Backend: recommendation on display row. predictionFilterUtils.applyPredictionsFilters; empty state when no rows match. PLAN TODO removed; HANDOFF-CARD-DISPLAY and HANDOFF-UI updated. |
| 2025-02-11 | **Manual Prediction layout.** Single-row widget (label left, ticker + timeframe + Predict right); extra margin above from cards. HANDOFF-UI, HANDOFF-CARD-DISPLAY, REACT-MIGRATION-PLAN updated. |
| 2025-02-11 | **Resolved card display and sort.** Resolved predictions: show **"Resolved"** instead of "X days left"; remove duplicate ✓/✗ from bottom of card (status circle only). Backend: `Days remaining = 0` for resolved in build_prediction_display_rows. Frontend: getEffectiveDaysRemaining() treats ✓/✗ as 0 so resolved cards sort first within groups. HANDOFF-CARD-DISPLAY, HANDOFF-UI updated. |
| 2025-02-11 | **Resolved card (dedicated component).** ResolvedPredictionCard with Results: label, Entry/Close, price chart (period + strike overlay), outcome message in green/red bubble at bottom. Chart stretches; message rooted to bottom; side padding on chart. Shared CardShared (CardStatus, CardDaysLeft, CardTitleHeader, CardMetaBlock, CardActionsPredictions). Backend: suggested_strike, end_close, outcome on display row. Resolution: end_date <= today so last-day predictions resolve. HANDOFF-CARD-DISPLAY updated. |
| 2025-02-11 | **UI and backend tweaks.** Result filter: added **Resolved** option (all finished ✓/✗). View Archived: **Advanced (📊)** button per row opens detail modal then closes Log. Manual Prediction: **1 day** horizon option (db + labels + frontend fallback) for faster debug. Duplicate/similar prediction protection: TODO in PLAN §5 and in app_logic at add_tracked_prediction call sites. HANDOFF-UI, HANDOFF-CARD-DISPLAY, PLAN updated. |
| 2025-02-11 | **Today's Update = new prediction from today for same expiry.** Strike from **today's close** + vol scaled to **remaining trading days** (exact). Direction/confidence from model at **nearest supported horizon** (Option B: no model per integer day). **0 trading days left** = skip update (no more runs). All "days" = **trading days**; UI: "X trading days left" / "1 trading day left". Helpers: `trading_days_remaining()`, `remaining_trading_days_to_horizon()`, `compute_predicted_strike(..., forward_days=...)`. Docs: HANDOFF-STRIKE, HANDOFF-ML, HANDOFF-CARD-DISPLAY updated; TODO for improving horizon mapping later. |
| 2025-02-11 | **Repo maintenance (docs + agents + refactor).** Docs: backup script comments fixed; direction vs recommendation in CODEBASE-MAINTENANCE; HANDOFF-SELF-IMPROVING checkpoint 2025-02-11; scripts/README for backup_and_clear_db; PLAN §6 "For agents" + doc guide row for AGENTS.md and GLOSSARY.md. Agents: docs/AGENTS.md added; CENTRAL comments in db.py and app_logic.py; backend horizon row in CODEBASE-MAINTENANCE. Consistency: horizon list 1d everywhere (TABS-BEST-TRADE, HANDOFF-ML, api). Refactors: _run_predictions_for_watchlist() shared by get_best_predictions and get_best_predictions_preview; predict.py uses round_strike_to_increment from strike.py; HANDOFF-STRIKE note on snapshot backfill and suggested_strike. Impact: Best Trade ranking by expected value documented (HANDOFF-ML, TABS-BEST-TRADE). Finance: docs/GLOSSARY.md (put, call, strike, etc.); PLAN §1 "What makes this useful"; HANDOFF-ML "When to trust the model" (Analytics). Optional: README agents pointer to AGENTS.md, tests/README.md, PLAN doc guide Agent onboarding. |
| 2025-02-11 | **Repo maintenance (pass 2).** CENTRAL: api/main.py, frontend/src/types.ts, ai_trader/data/__init__.py. CODEBASE-MAINTENANCE: API response types row, "Adding a new API endpoint" section, Markers for api/main, data, types.ts; Related docs AGENTS + GLOSSARY. AGENTS.md: key entry points (types.ts, data/, tests/), §5 Adding a new API endpoint, §7 Updating these docs. README: project layout (app_logic description, scripts/, docs list, tests/README). Consistency: HORIZON_ORDER in predictionSortUtils includes 1d. Model __init__ docstring references HANDOFF-ML. scripts/README: run_api.py documented. |

---

## 8. How to use this plan

- **Before building a feature:** Check docs/PLAN.md for current scope and decisions.
- **When building tabs or Best Trade:** Use docs/TABS-BEST-TRADE-PLAN.md for TODOs (watchlist DB, API, top 3, 3 cards, Streamlit follow-up).
- **When something is decided:** Update the relevant section and add a short line to §7 (changelog).
- **When in doubt:** Prefer asking in chat and then updating the plan with the answer.
- **Other agents:** Use this file as the canonical reference; keep it in sync with code and docs. For UI see docs/HANDOFF-UI.md; for centralized patterns see docs/CODEBASE-MAINTENANCE.md; for design tokens and CSS see docs/STYLE-GUIDE.md; for card display see docs/HANDOFF-CARD-DISPLAY.md; for ML see docs/HANDOFF-ML.md; for strike price see docs/HANDOFF-STRIKE.md; for self-improving (archive, resolve, accuracy) see docs/HANDOFF-SELF-IMPROVING.md; for tabs and Best Trade see docs/TABS-BEST-TRADE-PLAN.md.
- **Resuming work:** See docs/HANDOFF-SELF-IMPROVING.md § Checkpoint and Remaining work; strike TODOs in docs/HANDOFF-STRIKE.md § TODO (later).

---

*Last updated: 2025-02-27 (accuracy over time done, two models + aggregation docs).*
