# AI Trader — Living Plan

> **Purpose:** This document is the single source of truth for the project. It evolves as we build. Other agents and contributors should reference and update it.

---

## 1. Project overview

### Goal
Build a **local** AI/ML app that:
- Predicts stock price direction (and optionally options guidance) for a small watchlist
- Uses historic data (e.g. Yahoo Finance)
- Tracks predictions vs actual outcomes
- Does **not** execute trades

### Non-goals (for now)
- Real brokerage integration or order execution
- High-frequency or real-time trading
- Supporting a large universe of symbols at once

---

## 2. Core features

| Feature | Description | Status |
|--------|-------------|--------|
| **Watchlist** | In-app list of **tracked predictions** (stock + put/call + confidence). Each time you get a prediction, it’s added here so the app can monitor outcome. | Planned |
| **Data** | Fetch historic prices (e.g. Yahoo Finance); store/cache locally | Planned |
| **Predictions** | For a given stock: **put or call** + **confidence**. App chooses the time frame (for “best options to buy”). | Planned |
| **Options guidance** | High-level: put vs call; maybe suggested expiry. Not super specific to start. | Planned |
| **Prediction tracking** | For each prediction on the watchlist: did it come true? Show indicator (right/wrong) in UI. | Planned |
| **UI** | Tab/section: enter stock → get put/call + confidence → prediction added to watchlist. Stock graph + correctness indicator. | Planned |

---

## 3. Decisions & open questions

*When we're not ~90% sure, we ask. When there are several good options, we list them and ask.*

### 3.1 Tech stack — **DECIDED**

- **Language:** Python (data, ML, Yahoo Finance).
- **UI:** **Streamlit** for v1.
  - *What is Streamlit?* A Python library that turns scripts into web apps (run in browser at `localhost`). You write Python; it gives you widgets, charts, tabs. Very fast for dashboards and data apps; no separate React frontend or API layer to maintain. Good fit for vibe coding and iterating on ML + graphs.
  - **Choice:** Use Streamlit so we can ship the best results quickly. We can add a React frontend later if we want more control over look/feel.

### 3.2 Data & API

- **Source:** Yahoo Finance (e.g. `yfinance`) for historic OHLCV.
- **Storage:** Local cache/DB for history and predictions. Exact choice (SQLite, etc.) at implementation.

### 3.3 ML / predictions — **DECIDED**

- **Approach:** Start simple (trend + lightweight model), then iterate.
- **Options guidance:** **High-level** for v1: put vs call + confidence. **Maybe** a suggested expiry (e.g. “2–4 weeks”) but not super specific (no exact strike/expiry yet).
- **Time frame:** The **app** picks the prediction horizon (we’re predicting “best options to buy,” so the model/logic chooses the timeframe; we’ll define what “best” means when we build it, e.g. a typical holding period).

### 3.4 Options display in UI — **DECIDED**

- **v1:** Simple **text description** only (e.g. “Call, ~70% confidence, consider ~2–4 week expiry”).
- **Later:** Add **options chain** (strikes/expiries from Yahoo or similar) as a follow-up feature.

### 3.5 UI flow & requirements — **DECIDED**

- **Flow:** One tab/section where you **enter a stock** → app returns **put or call + confidence** → that **prediction is added** to an in-app **watchlist** (tracked predictions).
- **Watchlist** = list of predictions we’re monitoring; each has stock, recommendation, confidence, and (once resolved) **indicator if the prediction was right or not**.
- **Stock graph:** UI must show the **stock price chart** (historic; and we can show the prediction point / outcome later).
- **Correctness:** Some clear **indicator** (e.g. ✓/✗ or color) showing whether each tracked prediction came true.

---

## 4. Proposed high-level architecture (draft)

```
[Data layer]     ← Yahoo Finance (yfinance) → local cache/DB
[ML / prediction] ← Features from history → model(s) → put/call + confidence (+ maybe expiry)
[Tracking]      ← Store each prediction on watchlist → later compare to actual → right/wrong indicator
[UI — Streamlit] ← Tab 1: Enter stock → get put/call + confidence → add to watchlist. Tab 2 (or section): Watchlist = tracked predictions + stock graph + correctness indicator
```

- All components run **locally**.
- No auth required for v1 (Streamlit = single Python app; no separate API for v1).

---

## 5. Phases (order we build)

**Build order:** We enhance the **UI first** (tabs, watchlist, add-to-watchlist, persistence). **After** the UI is in place, we work on **optimizing the model**.

**Completed**
- **Phase 1 — Scaffold + data:** Project setup (Python, Streamlit, yfinance), fetch/store historic data for symbols. *(We may revisit later.)*
- **Phase 2 — First prediction model:** Per-symbol classifier (sklearn RandomForest); put vs call + 0–100% confidence; 1‑month horizon; 6 months min data; model cache with retrain when new data; Streamlit "Get prediction" with status feedback.

**Next (UI first)**
1. **UI enhancement** — Tabs/sections (e.g. "Predict" and "Watchlist"); add prediction to watchlist with persistence to `tracked_predictions`; watchlist view with stock graph and correctness placeholder (e.g. "Pending" until resolution exists).
2. **Options guidance** — High-level text (+ maybe suggested expiry); no options chain yet.
3. **Prediction tracking** — For each watchlist item: compare outcome to prediction; compute right/wrong; show indicator in UI.

**After UI: model optimization**
4. **Model optimization** — Improve prediction quality, features, or horizon; tune or replace model based on tracked outcomes.

Phases can overlap within each group; UI work comes before model optimization.

---

### 5.1 Future / later (notes only)

- **News / sentiment as model input (TODO, way later):** Use news (or other text) to help the ML make predictions, not just past prices. E.g. generate a “good/bad publicity” score as a percent and feed it into the prediction model. No commitment to when or how; keep in mind for later.

---

## 6. Documentation

**Requirement:** Every component, feature, and non-trivial module must be **well documented**. This helps future agents (and you) understand what is happening and how pieces connect.

- **Code:** Docstrings for modules, classes, and public functions (what they do, main args, return value). Inline comments for non-obvious logic.
- **Structure:** A README (or `docs/`) that describes the project layout, how to run the app, and where to find data vs ML vs UI code.
- **Features:** When adding a feature, document it briefly (e.g. in README or a `docs/` file): what it does, how it fits in, and how to use it from the UI.
- **Living plan:** When scope or decisions change, update PLAN.md and the changelog (§7).

Agents starting development should follow this from Phase 1 so the codebase stays understandable as it grows.

---

## 7. Plan updates (changelog)

| Date | Change |
|------|--------|
| 2025-02-05 | Initial living plan created. Captured goal, features, open questions (tech stack, UI, options depth, time spans, options chain display). |
| 2025-02-05 | **Decisions:** Streamlit for UI (with brief explanation). Options = high-level + maybe suggested expiry. App picks time frame for “best options to buy.” UI = text-only for now; options chain later. **Watchlist** = in-app list of tracked predictions (add when user gets a prediction). **UI flow:** enter stock → put/call + confidence → add to watchlist; show stock graph + indicator if prediction was right. Phases and architecture updated. |
| 2025-02-05 | **Documentation:** Added §6 — every component/feature must be well documented (docstrings, README/docs, feature docs, PLAN.md updates). Helps future agents and human understanding. §8: handoff note for dev agents (start Phase 1, document as you go). |
| 2025-02-05 | **Future note (§5.1):** News/sentiment as model input (good/bad publicity as %) — way later; TODO to keep in mind. UI: single ticker field with dropdown autocomplete (no separate text + dropdown). |
| 2025-02-05 | **Phase 1 marked done.** §5: added “Completed” list (Phase 1 — Scaffold + data); remaining phases renumbered as planned. |
| 2025-02-05 | **Phase 2 done.** First prediction model: per-symbol RandomForest, put/call + confidence (0–100%), 1-month horizon, 6mo min data, model cache (.model_cache), retrain when new data. Streamlit "Get prediction" with st.status() feedback. Features: returns, volatility, volume ratio, MA crossover. Labels: forward 1-month return, 1% threshold. |
| 2025-02-05 | **Build order:** UI first, then model optimization. §5 reordered: next = UI enhancement (tabs, watchlist, add-to-watchlist, persistence); after UI in place, work on model optimization. |

---

## 8. How to use this plan

- **Before building a feature:** Check PLAN.md for current scope and decisions.
- **When something is decided:** Update the relevant section and add a short line to §7 (changelog).
- **When in doubt:** Prefer asking in chat and then updating the plan with the answer.
- **Other agents:** Use this file as the canonical reference; keep it in sync with code and docs. **Start development with Phase 1** (Scaffold + data) and document as you go (§6).

---

*Last updated: 2025-02-05*

