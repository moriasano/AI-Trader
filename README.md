# AI Trader

A **local** research tool that suggests options-oriented direction (put/call) and confidence for a watchlist, using historic price data. You run it; you execute any trades in your own brokerage.

**Goal (for contributors and agents):** Improve the quality of those suggestions over time. The system is designed to (1) monitor every prediction vs outcome and store accuracy historically, (2) use that history as a feature for the model so it can self-improve, and (3) later scan the options chain and surface the most promising ideas—and eventually rank by opportunity size so suggestions stay relevant to your portfolio. All of this is local and non-custodial; no order execution.

- **Scope and roadmap:** [docs/PLAN.md](docs/PLAN.md)
- **UI:** [docs/HANDOFF-UI.md](docs/HANDOFF-UI.md) — layout, table, key files
- **ML / prediction:** [docs/HANDOFF-ML.md](docs/HANDOFF-ML.md) — model, features, tuning
- **Self-improving:** [docs/HANDOFF-SELF-IMPROVING.md](docs/HANDOFF-SELF-IMPROVING.md) — archive/log, resolve, accuracy-as-feature

**For agents:** Before changing UI, model, or self-improving behavior, open the matching handoff and docs/PLAN.md for current scope and remaining work.

---

## How to run

1. **Install dependencies** (use your system Python; a venv is recommended so work projects stay untouched):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

   If you use a private pip index (e.g. work Artifactory), install from PyPI for this project:  
   `pip install --index-url https://pypi.org/simple/ -r requirements.txt`

2. **Start the app** (single entry point):

   ```bash
   streamlit run app.py
   ```

   Open the URL shown (e.g. http://localhost:8501). For page layout and flows see [docs/HANDOFF-UI.md](docs/HANDOFF-UI.md).

---

## Project layout

| Path | Purpose |
|------|--------|
| `app.py` | **Entry point** — thin Streamlit UI; run with `streamlit run app.py` |
| `ai_trader/` | Main package (data, model, db, app logic, UI helpers) |
| `ai_trader/data/` | Fetch (yfinance) and store (SQLite cache) |
| `ai_trader/model/` | Per-symbol prediction (features, labels, train, predict). See [docs/HANDOFF-ML.md](docs/HANDOFF-ML.md). |
| `ai_trader/db.py` | Local SQLite (price_cache, tracked_predictions, prediction_snapshots); add/list/delete predictions, snapshots |
| `ai_trader/app_logic.py` | Business logic: refresh_watchlist_cache, create_prediction, refresh_data_for_symbols |
| `ai_trader/ui/` | Display helpers: formatting (date range, bubble CSS), build_prediction_display_rows for table |
| `ai_trader/symbols.py` | Common tickers for UI autocomplete |
| `docs/` | PLAN.md (scope, phases), HANDOFF-UI.md, HANDOFF-ML.md, HANDOFF-SELF-IMPROVING.md |
| `tests/` | Unit tests (data, DB, model) |

**Local DB:** `ai_trader_local.db` is created next to the project when you first fetch data. It’s **gitignored** so you can keep it locally without committing.

---

## Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

Tests use a temporary DB (they don’t touch your real `ai_trader_local.db`). Model tests use a temp model cache. The fetch test may skip if the network or Yahoo is unavailable.
