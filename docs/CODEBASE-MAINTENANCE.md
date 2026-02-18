# AI Trader — Codebase maintenance

**For future agents and contributors:** This doc lists **centralized** patterns and where they live. Use these instead of duplicating logic or inventing new patterns. When you add a new feature, prefer extending these central points.

---

## Terminology (for agents)

- **direction** vs **recommendation:** The model returns `direction` ("call" | "put"); the DB column and API use `recommendation`. They mean the same thing. When wiring model output into the DB or display, use the same value under either name.

---

## Centralized patterns (use these)

| What | Where | Use instead of |
|------|--------|----------------|
| **API calls** | `frontend/src/api.ts` | All fetch to the backend goes through `apiJson()`. Add new endpoints as exported functions. Do not add raw `fetch()` elsewhere. |
| **Horizon options (frontend)** | `frontend/src/api.ts`: `getHorizons()` + `DEFAULT_HORIZONS` | Prefer `getHorizons()` from the API. When the API fails or before load, use `DEFAULT_HORIZONS`. Do not duplicate the list of horizons (1d, 1w, 2w, 1mo, 2mo, 3mo) in other frontend files. |
| **Horizon options (source of truth)** | `ai_trader/db.py`: `HORIZON_OPTIONS`, `HORIZON_DAYS` | Backend single source; API and Streamlit use these. Frontend mirrors via `getHorizons()`. See CENTRAL comment in db.py. |
| **User-facing error message from catch** | `frontend/src/utils.ts`: `getErrorMessage(e, fallback)` | In every `catch` that shows a toast or inline error, use `getErrorMessage(e, "Fallback message")`. Do not write `e instanceof Error ? e.message : "..."` in multiple places. |
| **User feedback (toast)** | `App.tsx`: `notify(type, text)` passed as `onNotify` | All success/error feedback goes through the toast system. Do not use `window.alert()`, inline error text, or one-off messaging. See HANDOFF-UI.md § Notifications. |
| **Design tokens (typography, color, spacing)** | `frontend/src/index.css`: `:root` | Use `var(--font-size-*)`, `var(--color-*)`, `var(--space-*)`. Do not add new hardcoded font-size, color hex, or spacing values. See docs/STYLE-GUIDE.md. |
| **Utility CSS classes** | `frontend/src/index.css` (e.g. `.text-muted`, `.text-caption`) and `frontend/src/App.css` (e.g. `.empty-state--error`) | Use these for muted/caption text and semantic states instead of inline `style={{ color: "#6c757d" }}`. |
| **API response types / DisplayRow** | `frontend/src/types.ts` | All API response interfaces and DisplayRow live here. DisplayRow must match backend `build_prediction_display_rows()`. Add new response types here when adding endpoints. |

---

## Adding a new API endpoint

1. **Backend:** Add the route and handler in `api/main.py`; call into `ai_trader` (app_logic, db, etc.). No business logic in the API layer.
2. **Frontend:** Add an exported async function in `frontend/src/api.ts` that calls `apiJson()` with the path and options.
3. **Types:** If the response shape is new, add an interface in `frontend/src/types.ts` and use it in the api.ts return type.

---

## Markers in code

Files that define centralized behavior are marked so agents can find them. **For agents:** Search the repo for the string `CENTRAL:` (e.g. in `frontend/src` and this doc) to locate these entry points quickly.

- **`api/main.py`** — Top-of-file: `CENTRAL: REST API entry; add new endpoints here.`
- **`ai_trader/db.py`** — Top-of-file comment: `CENTRAL: Horizon options (HORIZON_OPTIONS, HORIZON_DAYS), schema, migrations. See docs/PLAN.md.`
- **`ai_trader/app_logic.py`** — Top-of-file comment: `CENTRAL: Business logic (create_prediction, refresh, resolve, backfill). See docs/PLAN.md, HANDOFF-UI.md.`
- **`ai_trader/data/__init__.py`** — Top-of-file: `CENTRAL: Data layer (fetch, cache).`
- **`frontend/src/types.ts`** — Top-of-file: `CENTRAL: API response types and DisplayRow (backend contract). Add new API types here.`
- **`frontend/src/index.css`** — Top-of-file comment: `CENTRAL: Design tokens... See docs/STYLE-GUIDE.md`
- **`frontend/src/api.ts`** — Top-of-file comment: `CENTRAL: All API calls go through apiJson(); add new endpoints here`. Horizon list: `getHorizons()` + `DEFAULT_HORIZONS` (single source).
- **`frontend/src/utils.ts`** — JSDoc on `getErrorMessage`: `CENTRAL: User-facing error message from unknown throwable... See docs/CODEBASE-MAINTENANCE.md`
- **`App.tsx`** — Comment above `notify`: `CENTRAL: Toast notification (messaging standard)... See docs/CODEBASE-MAINTENANCE.md`

When you add a new centralized helper or constant, add a short **CENTRAL:** comment and point to this doc or STYLE-GUIDE.md so future agents can discover it.

---

## Related docs

- **Big picture (layers, request flow, directory map):** [ARCHITECTURE.md](ARCHITECTURE.md)
- **Agent onboarding:** [AGENTS.md](AGENTS.md)
- **Glossary (put, call, strike, etc.):** [GLOSSARY.md](GLOSSARY.md)
- **UI and layout:** [HANDOFF-UI.md](HANDOFF-UI.md)
- **Typography, colors, spacing, CSS conventions:** [STYLE-GUIDE.md](STYLE-GUIDE.md)
- **Scope and roadmap:** [PLAN.md](PLAN.md)
