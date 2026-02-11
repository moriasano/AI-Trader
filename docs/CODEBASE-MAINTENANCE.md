# AI Trader — Codebase maintenance

**For future agents and contributors:** This doc lists **centralized** patterns and where they live. Use these instead of duplicating logic or inventing new patterns. When you add a new feature, prefer extending these central points.

---

## Centralized patterns (use these)

| What | Where | Use instead of |
|------|--------|----------------|
| **API calls** | `frontend/src/api.ts` | All fetch to the backend goes through `apiJson()`. Add new endpoints as exported functions. Do not add raw `fetch()` elsewhere. |
| **Horizon options** | `frontend/src/api.ts`: `getHorizons()` + `DEFAULT_HORIZONS` | Prefer `getHorizons()` from the API. When the API fails or before load, use `DEFAULT_HORIZONS`. Do not duplicate the list of horizons (1w, 2w, 1mo, 2mo, 3mo) in other files. |
| **User-facing error message from catch** | `frontend/src/utils.ts`: `getErrorMessage(e, fallback)` | In every `catch` that shows a toast or inline error, use `getErrorMessage(e, "Fallback message")`. Do not write `e instanceof Error ? e.message : "..."` in multiple places. |
| **User feedback (toast)** | `App.tsx`: `notify(type, text)` passed as `onNotify` | All success/error feedback goes through the toast system. Do not use `window.alert()`, inline error text, or one-off messaging. See HANDOFF-UI.md § Notifications. |
| **Design tokens (typography, color, spacing)** | `frontend/src/index.css`: `:root` | Use `var(--font-size-*)`, `var(--color-*)`, `var(--space-*)`. Do not add new hardcoded font-size, color hex, or spacing values. See docs/STYLE-GUIDE.md. |
| **Utility CSS classes** | `frontend/src/index.css` (e.g. `.text-muted`, `.text-caption`) and `frontend/src/App.css` (e.g. `.empty-state--error`) | Use these for muted/caption text and semantic states instead of inline `style={{ color: "#6c757d" }}`. |

---

## Markers in code

Files that define centralized behavior are marked so agents can find them. **For agents:** Search the repo for the string `CENTRAL:` (e.g. in `frontend/src` and this doc) to locate these entry points quickly.

- **`frontend/src/index.css`** — Top-of-file comment: `CENTRAL: Design tokens... See docs/STYLE-GUIDE.md`
- **`frontend/src/api.ts`** — Top-of-file comment: `CENTRAL: All API calls go through apiJson(); add new endpoints here`. Horizon list: `getHorizons()` + `DEFAULT_HORIZONS` (single source).
- **`frontend/src/utils.ts`** — JSDoc on `getErrorMessage`: `CENTRAL: User-facing error message from unknown throwable... See docs/CODEBASE-MAINTENANCE.md`
- **`App.tsx`** — Comment above `notify`: `CENTRAL: Toast notification (messaging standard)... See docs/CODEBASE-MAINTENANCE.md`

When you add a new centralized helper or constant, add a short **CENTRAL:** comment and point to this doc or STYLE-GUIDE.md so future agents can discover it.

---

## Related docs

- **UI and layout:** [HANDOFF-UI.md](HANDOFF-UI.md)
- **Typography, colors, spacing, CSS conventions:** [STYLE-GUIDE.md](STYLE-GUIDE.md)
- **Scope and roadmap:** [PLAN.md](PLAN.md)
