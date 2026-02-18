# AI Trader — ML / prediction handoff

**When to use this doc:** When working on prediction quality, features, horizons, or model tuning. For UI see [HANDOFF-UI.md](HANDOFF-UI.md); for scope and phases see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md).

**Objective:** Improve suggestion quality and feed historical prediction accuracy back into the model so it self-improves over time (see README and PLAN §1).

---

## Checkpoint

**Current model:** Per-symbol, per-horizon RandomForest; horizons **1d, 1w, 2w, 1mo** (2mo/3mo removed for now; may return later). Training uses min 1 year (252 days), up to 2 years (504 days) when available. Features at creation and refresh stored for display. **Strike (chunks 1–8) done:** Stored/display strike = predicted price at expiry (entry + direction + vol); Today's Update = new prediction from today for same expiry (strike from today's close + remaining trading days; model at nearest supported horizon, Option B). **Phase C done:** resolve past-due, ✓/✗, accuracy in Analytics. **Next:** Phase D and D+ (accuracy as model features, point-in-time, learn from each outcome); **hybrid model** (Option A: weighted blend ticker + generalized; Option B: meta-model when enough resolved predictions). See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md) and Remaining work below.

---

## What's built

**Entry point:** The app calls `get_prediction(symbol, horizon="1mo", status_callback)` from [ai_trader/model/predict.py](../ai_trader/model/predict.py). It returns `{"direction": "call"|"put", "confidence": float, "suggested_strike": float|None, "features": dict, "feature_set_version": str}` or `None`.

**Data flow**

1. **Input:** OHLCV from cache (or fetch). Requires at least `MIN_TRAINING_DAYS` rows (252 ≈ 1 year). When more is available, we use up to `MAX_TRAINING_DAYS` (504 ≈ 2 years); fetch uses period=2y; train slices to last 504 rows.
2. **Features** ([features.py](../ai_trader/model/features.py)): `build_features(df, lookback_days=20, market_close=..., vix_close=...)` → return_5d, return_10d, return_20d, volatility_20d, volume_ratio, volume_trend, ma_crossover, dist_ma20, rsi_14d, hl_range_20d, **spy_return_20d**, **vix_level**, **relative_strength_20d**. The last three use SPY and VIX (Yahoo: SPY, ^VIX); predict.py fetches/caches them and passes into build_features and train_model. If missing, they are 0.
3. **Labels** ([labels.py](../ai_trader/model/labels.py)): `build_labels(df, forward_days=21, up_threshold=0.01)` → binary: 1 (call) if forward 1‑month return > 1%, else 0 (put). Last 21 rows dropped (no future). **build_labels_hit_strike(df, forward_days, up_threshold)** → binary hit (1 if end close ≥ strike for call or ≤ strike for put); for future P(hit strike) training (see HANDOFF-STRIKE).
4. **Train** ([train.py](../ai_trader/model/train.py)): `RandomForestClassifier(n_estimators=100, max_depth=7, class_weight='balanced', random_state=42)`. Per-symbol, per-horizon. Saved under `.model_cache/` with metadata (last_data_date) so we retrain when new data exists. Still trained on direction; hit-strike training is future work.
5. **Predict:** Latest feature row → `predict_proba` → direction and confidence (0–100%). **suggested_strike** in return is rule-based (ATM at last close); **app_logic does not use it for storage** — it uses `compute_predicted_strike(entry, direction, horizon, symbol)` so the stored/display strike is **predicted price at expiry** (vol-based). Confidence is still P(direction); P(hit strike) would require training on build_labels_hit_strike.

**Constants (change these for tuning)**

| Where | Constant | Current | Purpose |
|-------|----------|---------|---------|
| train.py | MIN_TRAINING_DAYS | 252 | Min rows to train (~1 year). |
| train.py | MAX_TRAINING_DAYS | 504 | Max rows to use (~2 years); train slices to last 504 when more data available. |
| train.py | LOOKBACK_DAYS | 20 | Rolling window for features. |
| labels.py | TRADING_DAYS_1MO | 21 | Forward window for 1‑month label. |
| labels.py | UP_THRESHOLD | 0.01 | Min return to count as "up" (1%). |

**Horizons:** Supported: `1d`, `1w`, `2w`, `1mo`. `labels.py` defines `HORIZON_TO_FORWARD_DAYS` (1, 5, 10, 21 trading days). 2mo/3mo removed for now; legacy DB rows may still have them. `predict.py` and `train.py` use this mapping; one model per (symbol, horizon) is cached. **Today's Update:** For remaining trading days we use **nearest supported horizon** (Option B) via `remaining_trading_days_to_horizon()`. See HANDOFF-STRIKE.

**Hybrid model (planned)**  
- **Option A (current plan):** Train a **generalized model** only on our resolved predictions (creation-time features + correct/incorrect). At prediction time: `p_final = (1 − α) * p_ticker + α * p_generalized`. Simple; one parameter α; easy to tune or set to 0 when few resolved predictions.  
- **Option B (when enough resolved predictions):** Meta-model: small model that takes `p_ticker`, `p_generalized`, and optional regime features → final probability. Learns when to trust which model. Requires hundreds of resolved predictions. See PLAN.md §5 and §5.1.

---

## Remaining work

From [PLAN.md](PLAN.md) §5 and §5.1:

1. **Get Best Prediction:** **Done.** Best Trade tab calls `get_best_predictions_preview(horizon)` per horizon (no DB write); same `get_prediction()` per symbol. User clicks **Track** to add one suggestion via `add_tracked_prediction(..., source='best_trade')`. No change to model or features. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md).
2. **Model optimization (main)** — Improve accuracy: try more/different features, tune hyperparameters (depth, n_estimators), or change model type. Use resolved outcomes (Phase C done; see Analytics) to evaluate.
3. **Training window** — Done: min 1 year (252), up to 2 years (504) when available; fetch period=2y; train slices to last 504 rows.
4. **Multiple horizons** — Done: 1d, 1w, 2w, 1mo in labels/train/predict and UI dropdown. 2mo/3mo removed for now; may return later.
5. **Use predictions-over-time for accuracy** — Phase C done (resolve, ✓/✗, accuracy in UI). Next: accuracy module and optional accuracy features in the model (Phase D). See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).
6. **Live news / sentiment (later)** — Add a single "good/bad press" style feature (e.g. percent) as extra model input; no commitment to source yet.

**Strike price (chunk 6 done)** — get_prediction() and get_prediction_as_of() return **suggested_strike** (rule-based ATM). App logic uses **compute_predicted_strike()** for the strike that is stored and shown: **predicted price at expiry** (entry + direction + vol-based move). **Confidence** remains P(direction correct) until we train on hit-strike labels. **build_labels_hit_strike()** in labels.py builds binary "hit strike" labels for future P(hit strike) training. **Today's Update** uses remaining **trading days** and nearest supported horizon (Option B). See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

**Best Trade ranking (future):** Right now "best" = highest confidence. A useful improvement is to rank by **expected value** (e.g. confidence × |price delta|) so we surface trades that combine probability with meaningful profit potential. Price delta is already on Best Trade cards; scoring/ranking by it is future work. See PLAN.md §5 TODOs.

---

## Key files

| Path | Purpose |
|------|--------|
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | `get_prediction()`: load/fetch data, load or train model; returns direction, confidence, **suggested_strike** (rule-based), features (4 dp), feature_set_version. |
| [ai_trader/model/train.py](../ai_trader/model/train.py) | `train_model()`, `load_cached_model()`; MIN_TRAINING_DAYS, MAX_TRAINING_DAYS, LOOKBACK_DAYS; cache under `.model_cache/`. |
| [ai_trader/model/features.py](../ai_trader/model/features.py) | `build_features()`: 10 OHLCV-derived + spy_return_20d, vix_level, relative_strength_20d (SPY/VIX from Yahoo). |
| [ai_trader/model/labels.py](../ai_trader/model/labels.py) | `build_labels()`; `build_labels_hit_strike()` for hit-strike labels; TRADING_DAYS_1MO, UP_THRESHOLD. |
| [ai_trader/data/](../ai_trader/data/) | `get_cached_prices`, `fetch_historic_prices`, `cache_prices` — predict.py uses these. |
| [tests/test_model.py](../tests/test_model.py) | Tests for features, labels, get_prediction (mocked data/cache). |

---

## Constraints

**When to trust the model:** Use the **Analytics** modal (accuracy by symbol, by horizon, strike hit %) to see where the model is strong or weak. Prefer acting on symbols and horizons where historical accuracy is higher.

---

## Constraints

- **Local only:** No cloud; models and data stay on disk.
- **Per-symbol, per-horizon:** One trained model per (symbol, horizon); cache key is symbol + horizon.
- **Retrain when new data:** `load_cached_model(symbol, horizon, last_data_date)` returns None if cache is older than current data, so caller trains again.
- **No execution:** Model only outputs direction + confidence; no trading.

---

## Updating docs

When you change the model (constants, features, horizons, or API): update this handoff, the relevant docstrings, and [PLAN.md](PLAN.md) changelog (§7) if scope or behavior changes.
