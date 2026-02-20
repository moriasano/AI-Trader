# AI Trader — UI style guide

**For future agents and contributors:** This doc describes how to keep the React UI consistent. Use the design tokens and conventions below so the app stays scalable and readable.

---

## Design tokens (`frontend/src/index.css`)

All typography, color, and spacing are defined in **`:root`** in `frontend/src/index.css`. Use the variables instead of hardcoded values.

### Typography

- **Scale:** `--font-size-xs` (0.65rem) through `--font-size-h1` (1.75rem). **Weights:** `--font-weight-normal` (400) through `--font-weight-bold` (700).
- **Semantic aliases (prefer these in component CSS):**
  - `--font-size-header` — page title
  - `--font-size-title` — modal title, row header
  - `--font-size-section-title` — card symbol, section heading
  - `--font-size-caption` — secondary text, labels
  - `--font-size-meta` — small labels, badges
  - `--font-size-tooltip` — tooltip text
- **Base:** `--font-family` (global: system stack), `--font-size-base` (16px), `--line-height-base`. **Card-only font:** `--font-family-card` — General Sans, used only for prediction-card ticker symbol, horizon (e.g. 1wk/2wk), and days left; loaded in `frontend/index.html` via Fontshare.

### Color

The palette is **elevated**: deeper primary (slate/navy), softer neutrals (cool grays), and slightly muted semantic colors so the UI feels refined rather than default.

- **Text:** `--color-text`, `--color-muted`, `--color-muted-strong`
- **Borders:** `--color-border`, `--color-border-light`
- **Backgrounds:** `--color-bg`, `--color-surface`, `--color-surface-hover`, `--color-surface-hover-alt`
- **Primary:** `--color-primary`, `--color-primary-hover`, `--color-primary-light`, `--color-primary-light-hover`
- **Feedback:** `--color-success`, `--color-success-border`, `--color-success-bg`; `--color-error`, `--color-error-border`, `--color-error-hover`, `--color-error-bg`; `--color-warning*`, `--color-warning-alt*`
- **Overlay / shadow:** `--color-overlay`, `--color-shadow`, `--color-tooltip-bg`
- **Charts (Advanced modal, Recharts):** `--chart-price`, `--chart-strike`, `--chart-confidence` (themeable; use in stroke/fill)

Do not introduce new hex or rgb values in CSS or inline styles; add a token if needed. Recharts and similar libs that need a color string: use the same hex as the token (see `index.css` :root) so charts match the palette.

### Spacing

- **Scale:** `--space-xs` (0.25rem), `--space-sm` (0.5rem), `--space-md` (1rem), `--space-lg` (1.5rem), `--space-xl` (2rem).
- Use for `padding`, `margin`, `gap`. Prefer these over raw `0.5rem`, `1rem`, etc.

### Radius and shadows

- **Radius:** `--radius-sm` (6px), `--radius-md` (10px), `--radius-lg` (16px). Use for `border-radius` on buttons, inputs, cards, modals.
- **Shadows (layered, soft):** `--shadow-card` (cards and panes), `--shadow-card-hover` (card hover state), `--shadow-modal` (modals), `--shadow-dropdown` (dropdowns, e.g. ticker suggestions). Use these instead of hardcoded `box-shadow`.

### Motion

- **Interaction:** `--duration-interaction` (0.2s), `--ease-out`. Use for `transition` on interactive elements (buttons, tabs, cards, dropdown items, modal close). Keeps hover/active feedback consistent.
- **Card hover:** Prediction cards use `--shadow-card-hover` and a slight `translateY(-2px)` on hover; the card row has padding so the shadow is not clipped.
- **Modal entrance:** Overlay and modal use short fade/scale animations on open (see `overlay-in` and `modal-in` keyframes in `index.css`).

---

## Utility classes

Use these instead of inline styles for common cases:

| Class | Purpose |
|-------|--------|
| `.text-muted` | Muted body text (color + font-size) |
| `.text-caption` | Caption/secondary text |
| `.text-caption-sm` | Smaller caption |
| `.empty-state--error` | Empty state variant for load/error (red border + background) |
| `.empty-state-hint` | Hint text under empty state (margin + block) |

Defined in `index.css` and `App.css`. Add new utilities there when a pattern repeats.

---

## Conventions

1. **No new hardcoded typography or color** — Use `var(--...)` in CSS and the utility classes in JSX. Exception: Recharts or other libs that need a color string can use `var(--color-*)` in the style prop where the lib supports it.
2. **Prefer CSS classes over inline styles** — For layout, spacing, colors, and font, use classes. Inline `style` is acceptable only for one-off layout (e.g. modal min-width) or when a component has no reusable pattern.
3. **User feedback via toast** — Use `notify(type, text)` (passed as `onNotify`) for all success/error messages. No `alert()` or inline error copy. See [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md).
4. **Error messages from catch** — Use `getErrorMessage(e, fallback)` from `frontend/src/utils.ts` in every catch that surfaces a message to the user. See [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md).

---

## Where to look

- **Tokens and utilities:** `frontend/src/index.css` (top: `:root` block; bottom: `.text-muted`, etc.), `frontend/src/App.css` (component and utility classes).
- **Centralized patterns:** [CODEBASE-MAINTENANCE.md](CODEBASE-MAINTENANCE.md).
- **UI layout and flows:** [HANDOFF-UI.md](HANDOFF-UI.md) (including § Typography).
