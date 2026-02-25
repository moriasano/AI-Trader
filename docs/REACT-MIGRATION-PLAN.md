# AI Trader — React app (reference)

**Status:** **Migration complete.** React is the primary UI. Run with `npm run dev` (API + React); open http://localhost:5173. Streamlit (`streamlit run app.py`) is legacy/debug.

**Use this doc for:** API surface (endpoints, request/response shape), single-command launch, and migration history. All phases below are **complete**; this doc is reference only. For current UI behavior see [HANDOFF-UI.md](HANDOFF-UI.md) and [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md).

---

## Decisions (summary)

| Topic | Choice |
|-------|--------|
| Backend API | Dedicated REST API (FastAPI) wrapping existing `ai_trader` code |
| Single command | npm script at repo root (e.g. `npm run dev`) runs API + React dev server |
| Startup behavior | On API server start: `ensure_db()` → `refresh_watchlist_cache()` → `resolve_past_due_predictions()` (same as current Streamlit first load) |
| Front-end stack | React + TypeScript; Vite |
| Repo layout | New `frontend/` directory at repo root |
| First React UI | Card view (row of cards per ticker, per HANDOFF-CARD-DISPLAY) |
| Users / auth | None for now |
| Updates | Manual refresh only (no WebSockets) |
| Streamlit | Keep; no removal. Backend lives in `ai_trader`; Streamlit is optional UI. |
| Deployment | Local only for now |

---

## Phase 1: REST API

**Goal:** Expose all operations the Streamlit app uses via a FastAPI app, without duplicating logic.

### 1.1 Add FastAPI and API entrypoint

- Add to `requirements.txt`: `fastapi`, `uvicorn[standard]`.
- Create `api/` at repo root (or `ai_trader/api/` if you prefer under the package):
  - `main.py` — FastAPI app, CORS for local dev, startup event.
  - Startup event runs (in order): `ensure_db()`, `refresh_watchlist_cache()`, `resolve_past_due_predictions()`. Optionally store `resolve_past_due` result (e.g. unresolvable count) for a one-off `GET /api/startup-status` if the front-end wants to show a message; otherwise no extra endpoint.
- Run with: `uvicorn api.main:app --reload` (or `ai_trader.api.main:app` if under package).

### 1.2 API surface

All handlers call into existing `ai_trader` modules; no business logic in the API layer.

| Method + path | Purpose | Backend |
|---------------|---------|--------|
| `GET /api/predictions` | List active predictions as **display rows** (for cards/table) | `list_tracked_predictions()` → `build_prediction_display_rows()` |
| `POST /api/predictions` | Create prediction | `create_prediction(symbol, horizon)`; body `{ "symbol": "AAPL", "horizon": "1mo" }`; return when done (no streaming for now) |
| `GET /api/predictions/:id` | Single prediction (for Advanced modal) | `get_tracked_prediction(id)` |
| `GET /api/predictions/:id/snapshots` | Confidence by day + features per day + suggested_strike per day (Advanced Confidence, Strike, Features tabs) | `get_prediction_snapshots_by_day(id)` |
| `GET /api/prices/:symbol` | Cached OHLC for chart / Advanced | `get_cached_prices(symbol)` — return JSON (e.g. index as date, columns as OHLC) |
| `POST /api/predictions/:id/archive` | Archive prediction | `archive_prediction(id)`; optional body `{ "confirm_not_expired": true }` if you want server-side check |
| `DELETE /api/predictions/:id` | Remove prediction | `delete_tracked_prediction(id)` |
| `GET /api/archived` | List archived (for Log modal) | `list_archived_predictions()`; support `?page=&page_size=` for pagination |
| `POST /api/archived/:id/restore` | Restore from log | `restore_prediction(id)` |
| `GET /api/analytics` | Metrics + distribution + accuracy | `list_tracked_predictions()`, `list_archived_predictions()`, `get_accuracy_stats()` — return structured JSON |
| `POST /api/refresh` | Re-fetch data + resolve past-due | `refresh_data_for_symbols(symbols)` then `resolve_past_due_predictions()`; symbols from active predictions |
| `POST /api/backfill` | Backfill strike (point-in-time) then snapshots | `backfill_strike_for_predictions()` then `backfill_predictions_for_missing_days()`; response includes strike_updated, strike_errors, backfilled, errors |

**Display rows for cards:**  
`build_prediction_display_rows()` currently returns a "Prediction" field with HTML. For the API and card UI, add **structured fields** so the front-end doesn’t parse HTML:

- In `ai_trader/ui/table.py`: add to each row dict e.g. `horizon_label`, `date_range_short` (and keep `Prediction` for Streamlit if desired). API then returns these; React uses them for card header (horizon + date range).

**Symbol search (autocomplete):**  
`GET /api/symbols/search?q=&limit=` — returns `{ "symbols": ["AAPL", ...] }` via `search_symbols(q, limit)`; React Create Prediction shows suggestions after 1 character.

**Horizon options:**  
Expose `GET /api/horizons` or embed in a small config response (e.g. `[{"label":"1 week","value":"1w"}, ...]`) so the create-prediction form uses the same list as the backend.

### 1.3 CORS and port

- Enable CORS for `http://localhost:5173` (Vite default) and optionally `http://127.0.0.1:5173`.
- API default port: e.g. `8000` (configurable via env or `--port`).

---

## Phase 2: Single-command launch (npm)

**Goal:** One command starts both the API and the React dev server.

- **Repo root `package.json`:**
  - Scripts:
    - `"dev"`: run API and front-end in parallel (e.g. `concurrently "npm run dev:api" "npm run dev:frontend"`).
    - `"dev:api"`: start Python API (e.g. `uvicorn api.main:app --reload --port 8000`). Use a small Node script or `run-script-os` if you need different commands per OS; otherwise assume `uvicorn` is on PATH when `npm run dev` is used).
    - `"dev:frontend"`: `cd frontend && npm run dev` (or `npm run dev --prefix frontend`).
  - Dev dependency: `concurrently`.
- **Docs:** In README, document:
  - `npm install` at root (and `npm install` in `frontend/` if not using workspaces).
  - `npm run dev` — starts API + React; open React app (e.g. http://localhost:5173); API at http://localhost:8000.
  - Streamlit (unchanged): `streamlit run app.py` for the legacy UI.

If running `uvicorn` from npm is awkward (e.g. Windows), alternatives: a small Python script `scripts/run_api.py` that calls `uvicorn.api.main:app` and is invoked as `python scripts/run_api.py`, and `dev:api` runs that with `python`.

---

## Phase 3: React app in `frontend/`

**Goal:** Vite + React + TypeScript app that talks to the API and implements the card-based predictions UI.

### 3.1 Scaffold

- Create `frontend/` with Vite + React + TypeScript (e.g. `npm create vite@latest frontend -- --template react-ts`).
- Configure dev server proxy (optional): proxy `/api` to `http://localhost:8000` so the app can use relative URLs; or use env (e.g. `VITE_API_ORIGIN=http://localhost:8000`) and fetch to that origin.
- Single-user, no auth; no real-time — manual refresh only.

### 3.2 Pages / layout

- **Single-page layout** matching current sections:
  1. Header (“AI Trader”).
  2. Create prediction: ticker input with autocomplete (suggestions after typing 1+ character), timeframe dropdown (from API horizons), “Get prediction” button.
  3. Predictions: **card layout** (see below).
  4. Footer: View Archived, Analytics, Refresh, Backfill.

### 3.3 Card layout (first React version)

- Follow [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md):
  - One **row per symbol**; row label = symbol.
  - Each row: horizontal scroll container of **cards** (fixed width ~280–320px); cards ordered by days remaining (sooner first).
  - Per card: header (horizon + date range), days remaining, initial prediction, updated prediction (bubble: green/red/white/gray), result (✓/✗/—/empty), footer actions: Advanced, Archive, Remove (with same confirmations as current UI).
  - Expand/collapse per symbol row; default all expanded. Optional “Expand all” checkbox for debugging.
- Data: `GET /api/predictions` returns display rows; group by `symbol` and sort cards by days remaining.

### 3.4 Modals and actions

- **Advanced (detail) modal:** Fetch `/api/predictions/:id`, `/api/predictions/:id/snapshots`, `/api/prices/:symbol`; show price chart, OHLC table, confidence-over-time chart, “Features at prediction time” if present.
- **Archive:** `POST /api/predictions/:id/archive`; confirm if not expired.
- **Remove:** `DELETE /api/predictions/:id`; confirm.
- **View Archived (Log):** `GET /api/archived?page=&page_size=&ticker=&direction=&sort_by=&sort_dir=`; list with Sort by (Ticker, Days left, Timeframe, Confidence, Date), Filter by Ticker (dropdown), Direction; Restore and Delete (with confirm); pagination; response includes `tickers` for dropdown.
- **Analytics:** `GET /api/analytics`; show metrics, distribution charts, accuracy (same info as Streamlit).
- **Refresh:** `POST /api/refresh` then re-fetch `GET /api/predictions`.
- **Backfill:** `POST /api/backfill` then optionally re-fetch.

### 3.5 Styling and UX

- Desktop-first (no mobile requirement). Use CSS or a light UI library; no need to lock in a heavy design system yet.
- Bubbles and result (✓/✗) per HANDOFF-UI.md.

### 3.6 Implemented details (current)

- **Refresh:** Calls `POST /api/refresh` (re-fetch data + resolve past-due), then `GET /api/predictions` in the background; list stays visible and updates when done (no full-screen loading, no page reload).
- **Card actions:** Icon-only buttons (📊 📦 🗑️) with `data-tooltip` (CSS tooltips); compact padding. Card status circle top-right: pending −, correct ✓, wrong ✗.
- **Advanced modal:** Tab order Price → Confidence → OHLC → Features (default Price). Price tab: prediction-period chart then last 120 days. Confidence: daily avg. OHLC: prediction period. Features by date: Version dropdown (1, 2, 3…) at bottom; date as table title; at prediction + per refresh day. Modal header: title + source badge + × close. Brief description under each tab.

- **Live updates:** All actions (Create Prediction, Archive, Remove, Refresh, Backfill, Restore) refetch predictions in the background (no full-screen loading); list stays visible and updates when refetch completes—no full page refresh.
- **Notifications (toast) — messaging standard:** All errors and non-empty feedback use the toast system (top-right, 3s auto-dismiss): yellow for success, red for error. No inline error text or `window.alert` for feedback. See HANDOFF-UI.md § Notifications. New features must use `notify()` for success/error.
- **Create Prediction section:** Single-row widget (label "Manual Prediction" left, ticker + timeframe + Predict right), outlined with border and padding (`.create-section` in App.css), extra margin above from cards.
- **Row label / expand:** Full company name (SYMBOL) from API; per-row ▶/▼; Expand all / Collapse all in footer. Row scrollbar on hover. Buttons: `data-tooltip`.

---

## Phase 4: Display row shape (backend)

**Goal:** API and React consume structured card data; Streamlit can keep using existing row dict.

- In `ai_trader/ui/table.py`, ensure each row from `build_prediction_display_rows()` includes:
  - `horizon_label` (e.g. `"1 mo"`),
  - `date_range_short` (e.g. `"2/6/26 to 3/7/26"`),
  so the API can return JSON without HTML. Streamlit table can keep using `Prediction` or switch to these fields; React uses only the structured fields.

---

## File and folder summary

```
AI Trader/
├── api/
│   └── main.py              # FastAPI app, CORS, startup, routes
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── api.ts            # fetch wrappers for /api/*
│   │   ├── components/       # Card, CardRow, CreatePrediction, Modals, etc.
│   │   └── types.ts          # Prediction, DisplayRow, etc.
│   └── public/
├── ai_trader/                # unchanged core; table.py gets horizon_label, date_range_short
├── app.py                    # Streamlit UI — keep
├── package.json              # root: dev, dev:api, dev:frontend
├── requirements.txt          # + fastapi, uvicorn[standard]
└── docs/
    └── REACT-MIGRATION-PLAN.md (this file)
```

---

## Streamlit and backend

- **Keep Streamlit.** No removal. Run with `streamlit run app.py` when you want the legacy UI.
- All backend logic stays in `ai_trader` (db, app_logic, model, data, ui). The API is a thin HTTP layer; `app.py` stays a thin Streamlit layer. Both UIs call the same logic.

---

## Order of work (suggested)

1. **Phase 4** (optional first): Add `horizon_label` and `date_range_short` to `build_prediction_display_rows()` so the API can return clean JSON.
2. **Phase 1:** Implement FastAPI app and all routes; test with curl or a small script. Ensure startup runs ensure_db + refresh_watchlist_cache + resolve_past_due.
3. **Phase 2:** Root `package.json` and `npm run dev` (API + frontend in parallel).
4. **Phase 3:** Scaffold `frontend/`, implement Create Prediction and `GET /api/predictions` with a simple list/cards view, then full card layout, then modals (Advanced, Log, Analytics) and footer actions (Refresh, Backfill).

---

## Out of scope (for this plan)

- Auth and multi-user.
- WebSockets or server-sent events.
- Production deployment (Docker, etc.); local only.
- Removing Streamlit.

---

## Success criteria

- From repo root: `npm run dev` starts API and React; opening the React app shows the card-based predictions view and startup has already run DB ensure + cache refresh + resolve past-due.
- Create prediction, Refresh, Backfill, Archive, Remove, Restore, Advanced modal, Analytics, and Log work via the React UI against the same backend as Streamlit.
- `streamlit run app.py` still works unchanged for debugging.
