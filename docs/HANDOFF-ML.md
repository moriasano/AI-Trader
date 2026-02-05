# AI Trader — ML / prediction handoff

**When to use this doc:** When working on prediction quality, features, horizons, or model tuning. For UI see [HANDOFF-UI.md](HANDOFF-UI.md); for scope and phases see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md).

---

## What’s built (current model)

**Entry point:** The app calls `get_prediction(symbol, horizon="1mo", status_callback)` from [ai_trader/model/predict.py](../ai_trader/model/predict.py). It returns `{"direction": "call"|"put", "confidence": float}` or `None`.

**Data flow**

1. **Input:** OHLCV from cache (or fetch). Requires at least `MIN_TRAINING_DAYS` rows (126 ≈ 6 months).
2. **Features** ([features.py](../ai_trader/model/features.py)): `build_features(df, lookback_days=20)` → return_5d, return_20d, volatility_20d, volume_ratio, ma_crossover.
3. **Labels** ([labels.py](../ai_trader/model/labels.py)): `build_labels(df, forward_days=21, up_threshold=0.01)` → binary: 1 (call) if forward 1‑month return > 1%, else 0 (put). Last 21 rows dropped (no future).
4. **Train** ([train.py](../ai_trader/model/train.py)): `RandomForestClassifier(n_estimators=50, max_depth=5, random_state=42)`. Per-symbol, per-horizon. Saved under `.model_cache/` with metadata (last_data_date) so we retrain when new data exists.
5. **Predict:** Latest feature row → `predict_proba` → direction and confidence (0–100%).

**Constants (change these for tuning)**

| Where | Constant | Current | Purpose |
|-------|----------|---------|---------|
| train.py | MIN_TRAINING_DAYS | 126 | Min rows to train (~6 months). |
| train.py | LOOKBACK_DAYS | 20 | Rolling window for features. |
| labels.py | TRADING_DAYS_1MO | 21 | Forward window for 1‑month label. |
| labels.py | UP_THRESHOLD | 0.01 | Min return to count as “up” (1%). |

**Horizon:** Only `"1mo"` is wired; `predict.py` uses `TRADING_DAYS_1MO` for any horizon. Adding 1w/3mo means new forward_days and label logic (and possibly separate constants in labels.py).

---

## What to work on (optimization)

From [PLAN.md](PLAN.md) §5 and §5.1:

1. **Model optimization (main)** — Improve accuracy: try more/different features, tune hyperparameters (depth, n_estimators), or change model type. Use resolved outcomes (once prediction tracking exists) to evaluate.
2. **Default training window 1 year** — Increase `MIN_TRAINING_DAYS` to ~252; update any “6 months” messaging in app_logic or UI.
3. **Multiple horizons** — Support 1w, 1mo, 3mo (or more) in labels/train/predict and in the UI (expiry dropdown). Each horizon needs a forward_days (and optionally its own threshold).
4. **Use predictions-over-time for accuracy** — Once we have resolved outcomes, use them to backtest, tune thresholds, or retrain (approach TBD).
5. **Live news / sentiment (later)** — Add a single “good/bad press” style feature (e.g. percent) as extra model input; no commitment to source yet.

---

## Key files

| Path | Purpose |
|------|--------|
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | `get_prediction()`: load/fetch data, load or train model, return direction + confidence. |
| [ai_trader/model/train.py](../ai_trader/model/train.py) | `train_model()`, `load_cached_model()`; MIN_TRAINING_DAYS, LOOKBACK_DAYS; cache under `.model_cache/`. |
| [ai_trader/model/features.py](../ai_trader/model/features.py) | `build_features()`: return_5d, return_20d, volatility_20d, volume_ratio, ma_crossover. |
| [ai_trader/model/labels.py](../ai_trader/model/labels.py) | `build_labels()`; TRADING_DAYS_1MO, UP_THRESHOLD. |
| [ai_trader/data/](../ai_trader/data/) | `get_cached_prices`, `fetch_historic_prices`, `cache_prices` — predict.py uses these. |
| [tests/test_model.py](../tests/test_model.py) | Tests for features, labels, get_prediction (mocked data/cache). |

---

## Constraints

- **Local only:** No cloud; models and data stay on disk.
- **Per-symbol, per-horizon:** One trained model per (symbol, horizon); cache key is symbol + horizon.
- **Retrain when new data:** `load_cached_model(symbol, horizon, last_data_date)` returns None if cache is older than current data, so caller trains again.
- **No execution:** Model only outputs direction + confidence; no trading.

---

## Updating docs

When you change the model (constants, features, horizons, or API): update this handoff, the relevant docstrings, and [PLAN.md](PLAN.md) changelog (§7) if scope or behavior changes.
