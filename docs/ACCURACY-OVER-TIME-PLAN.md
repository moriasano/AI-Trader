# AI Trader — Accuracy over time (feature plan)

**When to use this doc:** Implementing or planning the accuracy-over-time chart, unified performance widget, and Analytics dashboard. For scope see [PLAN.md](PLAN.md); for UI see [HANDOFF-UI.md](HANDOFF-UI.md); for self-improving/accuracy data see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md); for experiments (separate feature) see [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md).

---

## Status

**Not started.** This is a **separate feature** from the Experiments/backtest work. Build **accuracy over time first**, then Experiments (see PLAN.md §5).

---

## Purpose

- **Track and monitor accuracy over time** so the user can see whether the system is improving or degrading.
- Replace or augment the current Analytics **modal** with a **unified performance widget** at the top of both Predictions and Best Trade tabs (same component, different scope: All vs Best Trade only).
- Widget shows **summary + accuracy-over-time chart** inline; **detailed breakdown** (by symbol/horizon, confidence buckets, strike hit %) in a modal when the user clicks through.

---

## Decisions (locked)

| Decision | Choice |
|----------|--------|
| **Widget placement** | One shared widget at the **top** of Predictions and at the **top** of Best Trade (same as current Best Trade performance area). |
| **Unify** | One shared component for both tabs; scope prop (e.g. `scope="all"` vs `scope="best_trade"`) so Predictions shows All, Best Trade shows Best Trade only. |
| **Widget content** | Summary (counts, current accuracy %) + **accuracy-over-time chart** inline; detailed breakdown (by symbol, by horizon, confidence buckets, strike hit %) in a **modal** (e.g. "View details" / "Analytics" opens modal). |
| **Accuracy-over-time metric** | Cumulative accuracy as of each date (only resolved predictions with `end_date < date`). Optional: support rolling window (e.g. last N resolutions) later. |
| **Order** | This feature is built **before** Experiments (registry, backtest, Experiments tab). |

---

## Implementation breakdown

### Backend

1. **API:** Add `GET /api/analytics/accuracy-over-time?days=90&source=best_trade|all` (or equivalent).
   - Returns time series: `{ points: [{ date, accuracy_pct, total_resolved, correct }, ...] }`.
   - Implement via a function in `ai_trader/db.py` (e.g. `get_accuracy_series(start_date, end_date, source=None)`) that, for each date in range, computes cumulative accuracy using existing point-in-time logic (`_accuracy_ratio(as_of_date=date, source=source)`). Cap range (e.g. 90 days) and optionally sample (e.g. weekly) to keep response fast.
2. **No new tables** for this feature; accuracy is derived from existing `tracked_predictions` and `best_trade_log` (resolved rows).

### Frontend

1. **Unified widget component:** One component (e.g. `PerformanceWidget` or `AnalyticsWidget`) used on both Predictions and Best Trade.
   - Props: `scope: "all" | "best_trade"` (and any API params).
   - Renders: summary line (e.g. active/archived counts, current accuracy %, N resolved) + one **Recharts** line chart (X = date, Y = accuracy_pct). Reuse chart pattern from [ModalAdvanced](frontend/src/ModalAdvanced.tsx) (LineChart, XAxis, YAxis, Tooltip, Legend).
   - "View details" or "Analytics" button opens the existing Analytics modal (or a details modal) with by-symbol, by-horizon, confidence buckets, strike hit %.
2. **Predictions tab:** Add the widget at the top (above cards); scope = All. Remove or repurpose the footer "Analytics" button (e.g. "View full Analytics" if widget is summary-only and modal has detail).
3. **Best Trade tab:** Replace or extend the current performance dashboard with the same unified widget; scope = Best Trade only. Same layout and chart; data filtered by source.
4. **API usage:** Widget calls `getAnalytics()` (existing) for summary and a new `getAccuracyOverTime(days?, source?)` for the chart. Types in `frontend/src/types.ts`; new function in `frontend/src/api.ts`.

### Data

- Accuracy-over-time uses the same resolution data as current Analytics (`get_accuracy_stats`, `get_accuracy_stats_log`). No schema changes.
- Optional later: add caching or a pre-aggregated snapshot table if the on-the-fly series is too slow for large ranges.

---

## Out of scope (this feature)

- Experiment registry, backtest, or Experiments tab (see [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md)).
- Per-experiment accuracy over time (that belongs in Experiments feature).

---

## Key files (when implemented)

| Area | Path |
|------|------|
| Backend accuracy series | `ai_trader/db.py` — `get_accuracy_series()` or equivalent |
| API | `api/main.py` — GET accuracy-over-time route |
| Frontend widget | New component + usage in Predictions and Best Trade tabs |
| API / types | `frontend/src/api.ts`, `frontend/src/types.ts` |
| Analytics modal | `frontend/src/ModalAnalytics.tsx` (may stay for detail view) |

---

*Last updated: 2025-02-27. See PLAN.md §5 and TODO-INDEX.md for next-work order.*
