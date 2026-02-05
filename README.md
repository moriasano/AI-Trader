# AI Trader

Local app that predicts stock direction (put/call + confidence) for a watchlist, uses historic data from Yahoo Finance, and tracks predictions vs outcomes. No order execution.

See **PLAN.md** for scope, phases, and decisions. **Next:** enhance the UI (tabs, watchlist, persistence); then optimize the model.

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

   Open the URL shown (e.g. http://localhost:8501). Enter a ticker (or pick from the list), then: **Get prediction** — put/call + confidence (1-month horizon); needs at least 6 months of data. **Fetch data** — load historic prices; they’re cached locally.

---

## Project layout

| Path | Purpose |
|------|--------|
| `app.py` | **Single entry point** — run with `streamlit run app.py` |
| `ai_trader/` | Main package |
| `ai_trader/data/` | Fetch (yfinance) and store (SQLite cache) |
| `ai_trader/model/` | Phase 2: per-symbol prediction (features, labels, train, predict) |
| `ai_trader/db.py` | Local SQLite DB path and schema (price cache + tracked predictions) |
| `ai_trader/symbols.py` | Common tickers for UI autocomplete |
| `tests/` | Unit tests (data, DB, model) |

**Local DB:** `ai_trader_local.db` is created next to the project when you first fetch data. It’s **gitignored** so you can keep it locally without committing.

---

## Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

Tests use a temporary DB (they don’t touch your real `ai_trader_local.db`). Model tests use a temp model cache. The fetch test may skip if the network or Yahoo is unavailable.
