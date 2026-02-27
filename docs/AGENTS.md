# AI Trader — Agent onboarding

**Purpose:** Quick orientation for AI agents (and contributors) working in this repo. Read this and the linked docs before making changes.

---

## 1. Start here

**Doc map (quick lookup):** Scope → PLAN. Architecture → ARCHITECTURE. TODOs → TODO-INDEX. UI → HANDOFF-UI. Cards → HANDOFF-CARD-DISPLAY. Strike → HANDOFF-STRIKE. ML → HANDOFF-ML. Self-improving → HANDOFF-SELF-IMPROVING. Tabs/Best Trade → TABS-BEST-TRADE-PLAN. Full log → PROPOSAL-BEST-TRADE-FULL-LOG. **Accuracy over time** → ACCURACY-OVER-TIME-PLAN. **Experiments** → HANDOFF-EXPERIMENTS. Patterns → CODEBASE-MAINTENANCE. Style → STYLE-GUIDE. Terms → GLOSSARY. Bugs → BUGS-FIXED. Full table: [PLAN.md §6](PLAN.md#6-documentation).

- **Source of truth:** [docs/PLAN.md](PLAN.md) — scope, roadmap, phases, and **doc guide** (§6) that says which doc to open for each area.
- **Big picture:** [ARCHITECTURE.md](ARCHITECTURE.md) — layers, request flow, directory map, data stores. Use it to see how the system fits together before diving into a HANDOFF.
- **Before editing:** Open the HANDOFF that matches your change:
  - UI, layout, modals, cards → [HANDOFF-UI.md](HANDOFF-UI.md)
  - Strike price, display, backfill, resolution → [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md)
  - Model, features, prediction → [HANDOFF-ML.md](HANDOFF-ML.md)
  - Archive, resolve, accuracy-as-feature → [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md)
  - Tabs, Best Trade, watchlist → [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md)
  - Best Trade full log (proposal) → [PROPOSAL-BEST-TRADE-FULL-LOG.md](PROPOSAL-BEST-TRADE-FULL-LOG.md)
  - Card layout (Predictions / Best Trade) → [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md)
  - Accuracy over time (widget, chart) → [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md)
  - Experiments (registry, backtest, tab) → [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md)
- **Centralized patterns:** [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md) — API, horizons, error handling, toast, design tokens. **Search the repo for `CENTRAL:`** to find single-source entry points.
- **Bugs fixed (root cause + context):** [BUGS-FIXED.md](BUGS-FIXED.md) — log of non-trivial bugs and how they were fixed (for similar issues later).
- **TODOs (big-ticket + code):** [TODO-INDEX.md](TODO-INDEX.md) — feature TODOs by category and code TODOs by importance.

---

## 2. Single-source patterns (do not duplicate)

| What | Where |
|------|--------|
| All API calls | `frontend/src/api.ts` — use `apiJson()`; add new endpoints as exported functions. |
| Horizon options | Backend: `ai_trader/db.py` (HORIZON_OPTIONS, HORIZON_DAYS). Frontend: `getHorizons()` / DEFAULT_HORIZONS in `api.ts`. |
| User-facing error from catch | `frontend/src/utils.ts`: `getErrorMessage(e, fallback)` |
| Success/error feedback | `notify(type, text)` in App.tsx, passed as `onNotify` — no `alert()` or inline errors. |
| Design tokens (CSS) | `frontend/src/index.css` `:root` — use `var(--font-size-*)`, `var(--color-*)`, `var(--space-*)`. See [STYLE-GUIDE.md](STYLE-GUIDE.md). |

---

## 3. Key entry points

For the full map (including data stores and request flow), see [ARCHITECTURE.md](ARCHITECTURE.md).

| Path | Role |
|------|------|
| `api/main.py` | REST API; thin HTTP layer. Add new endpoints here. |
| `ai_trader/app_logic.py` | Business logic: create_prediction, refresh, resolve, backfill, Best Trade preview/track. |
| `ai_trader/db.py` | SQLite schema, horizons, predictions, snapshots, accuracy stats. |
| `ai_trader/data/` | Data layer: fetch (yfinance), cache (SQLite). |
| `ai_trader/model/generalized.py` | Hybrid Option A: generalized model (resolved-only), blend α, cache load/train. See [HANDOFF-ML.md](HANDOFF-ML.md). |
| `frontend/src/App.tsx` | React root; toast via `notify()`. |
| `frontend/src/api.ts` | All frontend→backend requests; horizons. Add new API functions here. |
| `frontend/src/types.ts` | API response types and DisplayRow (backend contract). Add new types when adding endpoints. |
| `tests/` | Unit tests (data, db, model). Run: `pytest tests/ -v`. See [tests/README.md](../tests/README.md). |

---

## 4. Terminology

- **direction** vs **recommendation:** Model returns `direction` ("call" | "put"); DB and API use `recommendation`. Same value. See [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md) § Terminology.

---

## 5. Adding a new API endpoint

1. **Backend:** Add route and handler in `api/main.py`; call into `ai_trader` only. No business logic in the API layer.
2. **Frontend:** Add an exported function in `frontend/src/api.ts` that uses `apiJson()`.
3. **Types:** If the response shape is new, add an interface in `frontend/src/types.ts`. See [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md) § Adding a new API endpoint.

---

## 6. Running the app

- **Primary:** `npm run dev` (starts API then React; open http://localhost:5173).
- **Legacy/debug:** `streamlit run app.py`.
- **Tests:** `pytest tests/ -v` (uses temporary DB; see `tests/conftest.py`).

---

## 7. Updating these docs

When you add a new centralized pattern, key file, or endpoint convention, update this doc and [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md) so the next agent can find it. When you add a new major component or layer, update [ARCHITECTURE.md](ARCHITECTURE.md) so the big picture stays accurate.
