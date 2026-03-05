# AI Trader — TODO index

**Purpose:** Single place for big-ticket feature TODOs (from docs) and code-level pointers. For full context open the linked docs. See [PLAN.md](PLAN.md) §5 for next-work priority.

---

## Conflicts and consolidation

**No conflicts.** All TODOs are compatible. A few notes:

- **Performance widget vs Best Trade full log:** The full log changes *what data* Best Trade Performance uses (log = “all suggestions”). The “Performance widget” TODO is about *how* we show it (trend, rolling, time-bucketed). Both done: full log = View log; accuracy-over-time widget = summary + chart; Best Trade uses best_trade_log (all suggestions). Improvements: see Performance widget (improve) in table below.
- **Phase D+ vs Best Trade full log:** Complementary. Phase D+ = “learn from resolved rows”; full log = add a second source (best_trade_log) and dedupe. Implement Phase D+ to consume tracked_predictions first; full log then adds log + dedupe.

**Collapsed below:** Duplicate/similar items are single entries with “Implement in” or “(Option A → B)” where applicable, so the same work isn’t listed twice.

---

## Big-ticket feature TODOs (by category)

### Self-improving / ML

| Item | Where | Doc ref |
|------|--------|---------|
| **Phase D then D+** | **Done.** D: accuracy module + wire into model. D+: point-in-time; resolved rows as training data. | [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md) |
| **Best Trade full log** | **Done.** best_trade_log, write on preview, resolve log, Performance (all suggestions), View log modal, Phase D+ from log + tracked with dedupe. | [PROPOSAL-BEST-TRADE-FULL-LOG.md](PROPOSAL-BEST-TRADE-FULL-LOG.md), [PLAN.md](PLAN.md) §5 |
| **Hybrid model (Option A → B)** | **Option A done:** generalized model + blend in get_prediction/get_prediction_as_of. Option B: meta-model when enough resolved (e.g. 300+). | [HANDOFF-ML.md](HANDOFF-ML.md), [PLAN.md](PLAN.md) §5 |

### Best Trade / Predictions UX

| Item | Where | Doc ref |
|------|--------|---------|
| **Best Trade ranking by expected value** | Rank by confidence × \|price delta\|; price delta already on cards | [PLAN.md](PLAN.md) §5, [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md) Future |
| **Duplicate / similar prediction protection** | **Best Trade Track done:** re-Track same (symbol, horizon) updates existing row (db: get_active_best_trade_prediction, update_tracked_prediction; app_logic returns (id, updated)). Manual: no de-dup; optional future warn/block. | [PLAN.md](PLAN.md) §5 |
| **Accuracy over time** | **Done.** Unified PerformanceWidget at top of Predictions and Best Trade (summary: Resolved, Correctness, x of y; 90-day chart; "Analytics" opens scope-aware modal). Predictions = all tracked; Best Trade = all suggestions from log (get_accuracy_series_log, accuracy_best_trade_log). | [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md), [PLAN.md](PLAN.md) §5 |
| **Performance widget (improve)** | Refetch after Refresh/Backfill; optional date-range selector (30/90/365 days); optional rolling-window or trend view; clearer empty state. See [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md) § TODO. | [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md) |
| **Experiments** | Experiment registry (model history), backtest (no interference with backfill), Experiments tab; agent-only creation; Run backtest button. Build **after** accuracy over time. | [HANDOFF-EXPERIMENTS.md](HANDOFF-EXPERIMENTS.md), [PLAN.md](PLAN.md) §5 |

### Modals / Analytics / Advanced

| Item | Where | Doc ref |
|------|--------|---------|
| **Advanced modal (reorg)** | **Done.** Tabs: Chart (overlaid price, strike, confidence; legend toggles in chart area; connectNulls; distinct colors), Details, Data (OHLC + Features), Resolution. Header strip, fixed size, backdrop blur, tooltips. | [HANDOFF-UI.md](HANDOFF-UI.md) § Advanced modal |
| **Analytics tab (modal)** | Update to show useful data (accuracy by symbol/horizon, strike hit %, Best Trade vs All; time-based breakdowns) | [PLAN.md](PLAN.md) §5 |
| **Price delta on resolved cards** | Show period return / price delta on resolved prediction cards (not inside Advanced modal). | [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) |
| **Deferred UX (Advanced modal)** | Not implemented; document for later: focus trap in modal, Escape to close, arrow-key tab switching (#10); focus management on open/close (#14). | [HANDOFF-UI.md](HANDOFF-UI.md) |

### Strike / display (deferred or later)

| Item | Where | Doc ref |
|------|--------|---------|
| **Strike chunk 9 — Red/green bubble** | Deferred; optional: green = more confident we hit strike, red = less (optimize for Updated semantics) | [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) TODO (later) |
| **Today's Update horizon mapping** | More horizons (2d, 3d, 4d) or true N-day model so direction/confidence match exact remaining days. **Implement in:** `ai_trader/model/labels.py` (remaining_trading_days_to_horizon). | [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) TODO (later) |

### Data / export / charts

| Item | Where | Doc ref |
|------|--------|---------|
| **Export watchlist** | Export predictions table to CSV or copy to clipboard | [PLAN.md](PLAN.md) §5 |
| **View modal: date range on chart** | Draw prediction date range (created_at → end_date) on price chart | [PLAN.md](PLAN.md) §5 |

### Options / product

| Item | Where | Doc ref |
|------|--------|---------|
| **Options (guidance → chain)** | (1) High-level text + maybe suggested expiry; no options chain yet. (2) Later: real strikes/expiries from Yahoo or similar. | [PLAN.md](PLAN.md) §2, §5; [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md) |

### Infra / UX polish

| Item | Where | Doc ref |
|------|--------|---------|
| **UI polish (next)** | Align UI with recent functionality: Best Trade full log (Performance “all suggestions,” View log modal), Hybrid Option A, Phase D+ from log. Polish Advanced modal, Analytics modal, Best Trade log modal styling, layout/copy. | [PLAN.md](PLAN.md) §5 Next work |
| **Predictions sort/filter: center options** | Sort and filter bar on Predictions tab (in-card) is left-aligned; center the options row. See TODO in frontend/src/App.css at .sort-filter-pane--in-card. | [HANDOFF-CARD-DISPLAY.md](HANDOFF-CARD-DISPLAY.md) § Sort and filter |
| **UI layout cleanup** | 3 stacked sections (Make prediction, Watchlist, Footer); React has this; Streamlit align | [PLAN.md](PLAN.md) §5 |
| **Non-blocking refresh with per-row progress** | Spinner or progress per row when refreshing many predictions | [PLAN.md](PLAN.md) §5 |

---

## Code-level pointers

The following are the only in-code TODOs; they match the big-ticket items above (so one source of truth).

| Location | Big-ticket item |
|----------|------------------|
| `ai_trader/app_logic.py` — create_prediction | **Duplicate / similar prediction (Manual only; optional future)** |
| `ai_trader/model/labels.py` — remaining_trading_days_to_horizon | **Today's Update horizon mapping** |

---

*Last updated: 2025-02-27. Accuracy over time done; Best Trade widget uses log (get_accuracy_series_log, accuracy_best_trade_log). TODO: Performance widget improvements. See [ACCURACY-OVER-TIME-PLAN.md](ACCURACY-OVER-TIME-PLAN.md) § TODO, [PLAN.md](PLAN.md) §5.*
