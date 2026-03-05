# AI Trader — Architecture

**Purpose:** Big-picture view of the system for new agents and contributors. Use this to see how layers and components fit together. For scope and roadmap see [PLAN.md](PLAN.md); for area-specific detail use the [doc guide](PLAN.md#6-documentation) (e.g. HANDOFF-UI, HANDOFF-ML).

---

## 1. What the app does

AI Trader is a **local** research tool: you run it, it suggests **put/call + confidence (+ strike)** for symbols you care about, and tracks every prediction vs outcome so accuracy can improve over time. There is no brokerage integration; you execute trades elsewhere.

- **Predictions tab:** Create predictions (ticker + horizon), see cards with Entry/Initial/Updated/Result (✓/✗), Advanced/Archive/Remove, Refresh, View Archived, Analytics.
- **Best Trade tab:** Watchlist (DB), Get Best → top 3 per timeframe, Track to add to Predictions; performance dashboard for tracked-only.
- **Under the hood:** Data (Yahoo → cache), ML (per-symbol model + generalized model blend → direction + confidence), strike (predicted price at expiry), resolution (compare outcome to prediction), accuracy in Analytics. Two models: ticker (1–2 yr price data + aggregated accuracy + resolved rows as examples) and generalized (trained only on resolved right/wrong); see [HANDOFF-ML.md](HANDOFF-ML.md) § Two models. Phase D/D+ and Hybrid Option A done.

---

## 2. High-level layers

All components run **locally**. Primary run: `npm run dev` (API + React). No auth in v1.

*To see the diagrams as **drawn charts**: view this file in your repo on GitHub (Mermaid renders there), or in VS Code/Cursor install **"Markdown Preview Mermaid Support"** and use the Markdown preview.*

```mermaid
flowchart TB
    subgraph UI["UI layer"]
        React["React (frontend/) — primary"]
        Streamlit["Streamlit (app.py) — legacy/debug"]
    end

    subgraph API["API layer"]
        FastAPI["api/main.py — thin HTTP"]
    end

    subgraph Backend["ai_trader (shared backend)"]
        AppLogic["app_logic — create_prediction, refresh, resolve, backfill, Best Trade"]
        Data["data — fetch (yfinance), cache (SQLite)"]
        Model["model — features, train, predict (put/call + confidence)"]
        DB["db — schema, horizons, predictions, snapshots"]
        Strike["strike — predicted strike at expiry"]
        UIHelpers["ui — display rows, formatting"]
        Symbols["symbols — search, validate"]
    end

    subgraph External["External"]
        Yahoo["Yahoo Finance (yfinance)"]
    end

    React --> FastAPI
    Streamlit --> AppLogic
    FastAPI --> AppLogic
    AppLogic --> Data
    AppLogic --> Model
    AppLogic --> DB
    AppLogic --> Strike
    AppLogic --> UIHelpers
    AppLogic --> Symbols
    Data --> Yahoo
    Data --> DB
    Model --> Data
```

**Layer roles:**

| Layer | Role | Key paths |
|-------|------|-----------|
| **UI** | React is primary (two tabs: Predictions \| Best Trade). Streamlit is legacy/debug. | `frontend/`, `app.py` |
| **API** | Thin HTTP; all business logic in `ai_trader`. | `api/main.py` |
| **Business logic** | Create prediction, refresh cache, resolve past-due, backfill, Best Trade preview/track. | `ai_trader/app_logic.py` |
| **Data** | Fetch historic prices (yfinance), cache in SQLite. | `ai_trader/data/` |
| **Model** | Per-symbol classifier + generalized model (resolved-only) blend → direction + confidence; strike from rules (entry + vol). | `ai_trader/model/` (predict, train, generalized) |
| **Persistence** | SQLite: price_cache, tracked_predictions, prediction_snapshots, symbol_watchlist, best_trade_log; horizons. Planned: experiments, backtest_runs (see [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md)). | `ai_trader/db.py` |
| **Strike** | Predicted price at expiry (vol-based); resolution compares end_close to strike. | `ai_trader/strike.py` |

---

## 3. Request flow (examples)

**Create prediction (manual):**

```mermaid
sequenceDiagram
    participant User
    participant React
    participant API
    participant AppLogic
    participant Data
    participant Model
    participant DB

    User->>React: Ticker + Horizon, Get prediction
    React->>API: POST /api/predictions
    API->>AppLogic: create_prediction(symbol, horizon)
    AppLogic->>AppLogic: validate_symbol(symbol)
    AppLogic->>Data: fetch_historic_prices / get_cached_prices
    Data-->>AppLogic: prices DataFrame
    AppLogic->>Model: get_prediction(symbol, horizon)
    Model->>Data: get_cached_prices (features)
    Model-->>AppLogic: direction, confidence
    AppLogic->>AppLogic: compute_predicted_strike(...)
    AppLogic->>DB: add_tracked_prediction(...)
    AppLogic-->>API: { success, result }
    API-->>React: response
    React->>User: toast + refresh list
```

**Refresh (data + resolve):**

- Frontend: `POST /api/refresh` → `refresh_data_for_symbols()` (re-fetch cache for all tracked symbols) and `resolve_past_due_predictions()` + `recompute_resolved_outcomes()`.
- Startup (API lifespan): `ensure_db()`, `refresh_watchlist_cache()`, `resolve_past_due_predictions()`, `recompute_resolved_outcomes()`.

**Best Trade:** Watchlist from DB → Get Best calls `get_best_predictions_preview(horizon)` (writes to best_trade_log); Track calls `track_best_trade_prediction()` → `add_tracked_prediction(source='best_trade')`. Performance from log ("all suggestions"); View log modal. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md) and [PROPOSAL-BEST-TRADE-FULL-LOG.md](PROPOSAL-BEST-TRADE-FULL-LOG.md).

---

## 4. Directory and entry points

| Path | Role |
|------|------|
| `api/main.py` | REST API; add new endpoints here. No business logic in API. |
| `ai_trader/app_logic.py` | Business logic: create_prediction, refresh, resolve, backfill, Best Trade. |
| `ai_trader/db.py` | SQLite schema, HORIZON_OPTIONS/HORIZON_DAYS, predictions, snapshots, accuracy. |
| `ai_trader/data/` | Fetch (yfinance), cache (SQLite). |
| `ai_trader/model/` | Predict (get_prediction, get_prediction_as_of), train (per-symbol), generalized (Hybrid Option A blend). See [HANDOFF-ML.md](HANDOFF-ML.md). |
| `ai_trader/strike.py` | compute_predicted_strike, round_strike_to_increment. |
| `ai_trader/ui/` | build_prediction_display_rows, formatting (date range, bubble). |
| `ai_trader/symbols.py` | search_symbols, validate_symbol. |
| `frontend/src/App.tsx` | React root; toast via `notify()`. |
| `frontend/src/api.ts` | All frontend→backend calls; horizons. |
| `frontend/src/types.ts` | API response types, DisplayRow (backend contract). |

Search the repo for **`CENTRAL:`** to find single-source entry points. See [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md).

---

## 5. Data stores

Single local SQLite file: **`ai_trader_local.db`** (next to project root, gitignored).

| Table | Purpose |
|-------|---------|
| **price_cache** | Historic OHLCV per symbol/date (yfinance cache). |
| **tracked_predictions** | Watchlist: symbol, recommendation, confidence, horizon, created_at, end_date, starting_price, suggested_strike, outcome (✓/✗), source (manual \| best_trade), archived, etc. |
| **prediction_snapshots** | Per-prediction, per-day: confidence (and strike) over time; used for charts and Updated bubble. |
| **symbol_watchlist** | Best Trade tab: list of symbols for “Get Best”. |
| **best_trade_log** | Best Trade full log: every Get Best suggestion per symbol/horizon/day; resolution, exclude-from-training; used for Performance widget and Phase D+ training. |

Horizons (1d, 1w, 2w, 1mo) are defined in `ai_trader/db.py` (HORIZON_OPTIONS, HORIZON_DAYS); frontend mirrors via `getHorizons()` from API. 2mo/3mo removed for now; legacy rows may still have them. See [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md).

---

## 6. Runtime

| Command | What runs |
|---------|-----------|
| **`npm run dev`** | Starts API (uvicorn), then React (Vite). Open http://localhost:5173. API does ensure_db, refresh_watchlist_cache, resolve + recompute on startup. |
| **`streamlit run app.py`** | Legacy UI; same `ai_trader` backend. |
| **`pytest tests/ -v`** | Unit tests (temp DB, temp model cache). See [tests/README.md](../tests/README.md). |

---

## 7. Where to go next

- **Scope, roadmap, which doc when:** [PLAN.md](PLAN.md) (§6 doc guide).
- **Agent onboarding:** [AGENTS.md](AGENTS.md).
- **UI, layout, modals, cards:** [HANDOFF-UI.md](HANDOFF-UI.md).
- **Strike, backfill, resolution:** [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).
- **Model, features, labels:** [HANDOFF-ML.md](HANDOFF-ML.md).
- **Archive, resolve, Phase D/D+:** [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).
- **Tabs, Best Trade, watchlist:** [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md).
- **Centralized patterns (API, toast, horizons):** [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md).
- **Glossary:** [GLOSSARY.md](GLOSSARY.md).

When you add a new major component or layer, update this doc and the entry-point table so the next agent sees the big picture.
