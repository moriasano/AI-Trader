# AI Trader — ML / prediction handoff

**When to use this doc:** When working on prediction quality, features, horizons, or model tuning. For UI see [HANDOFF-UI.md](HANDOFF-UI.md); for scope and phases see [PLAN.md](PLAN.md); for run instructions see [README.md](../README.md).

**Objective:** Improve suggestion quality and feed historical prediction accuracy back into the model so it self-improves over time (see README and PLAN §1).

---

## Checkpoint

**Current model:** Per-symbol, per-horizon RandomForest; horizons **1d, 1w, 2w, 1mo** (2mo/3mo removed for now; may return later). Training uses min 1 year (252 days), up to 2 years (504 days) when available. Features at creation and refresh stored for display. **Strike (chunks 1–8) done.** **Phase D and D+ done.** **Hybrid Option A done:** Generalized model (resolved-only) in generalized.py; blend p_final = (1−α)*p_ticker + α*p_generalized in get_prediction and get_prediction_as_of; α=0 when resolved &lt; 20. **Next:** Option B (meta-model) when enough resolved predictions. See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).

---

## What's built

**Entry point:** The app calls `get_prediction(symbol, horizon="1mo", status_callback)` from [ai_trader/model/predict.py](../ai_trader/model/predict.py). It returns `{"direction": "call"|"put", "confidence": float, "suggested_strike": float|None, "features": dict, "feature_set_version": str}` or `None`.

**Data flow**

1. **Input:** OHLCV from cache (or fetch). Requires at least `MIN_TRAINING_DAYS` rows (252 ≈ 1 year). When more is available, we use up to `MAX_TRAINING_DAYS` (504 ≈ 2 years); fetch uses period=2y; train slices to last 504 rows.
2. **Features** ([features.py](../ai_trader/model/features.py)): `build_features(df, lookback_days=20, market_close=..., vix_close=..., accuracy_*=0.5)` → return_5d, return_10d, return_20d, volatility_20d, volume_ratio, volume_trend, ma_crossover, dist_ma20, rsi_14d, hl_range_20d, spy_return_20d, vix_level, relative_strength_20d, **accuracy_global**, **accuracy_best_trade**, **accuracy_symbol**, **accuracy_symbol_horizon** (Phase D; point-in-time from db). SPY/VIX from Yahoo; if missing, 0. Accuracy from get_accuracy_* with as_of_date.
3. **Labels** ([labels.py](../ai_trader/model/labels.py)): `build_labels(df, forward_days=21, up_threshold=0.01)` → binary: 1 (call) if forward 1‑month return > 1%, else 0 (put). Last 21 rows dropped (no future). **build_labels_hit_strike(df, forward_days, up_threshold)** → binary hit (1 if end close ≥ strike for call or ≤ strike for put); for future P(hit strike) training (see HANDOFF-STRIKE).
4. **Train** ([train.py](../ai_trader/model/train.py)): `RandomForestClassifier(n_estimators=100, max_depth=7, class_weight='balanced', random_state=42)`. Per-symbol, per-horizon. Point-in-time accuracy per row (Phase D+); resolved rows from list_resolved_for_training concatenated as extra examples (backfill accuracy for old feature_set_version). Saved under `.model_cache/` with metadata (last_data_date, feature_names). Still trained on direction; hit-strike training is future work.
5. **Predict:** Latest feature row → ticker model `predict_proba`; **Hybrid Option A:** blend with generalized model when available (p_final = (1−α)*p_ticker + α*p_generalized) → direction and confidence (0–100%). **suggested_strike** in return is rule-based (ATM at last close); **app_logic** uses `compute_predicted_strike(entry, direction, horizon, symbol)` for stored/display strike (vol-based). Confidence is P(direction); P(hit strike) would require training on build_labels_hit_strike.

**Constants (change these for tuning)**

| Where | Constant | Current | Purpose |
|-------|----------|---------|---------|
| train.py | MIN_TRAINING_DAYS | 252 | Min rows to train (~1 year). |
| train.py | MAX_TRAINING_DAYS | 504 | Max rows to use (~2 years); train slices to last 504 when more data available. |
| train.py | LOOKBACK_DAYS | 20 | Rolling window for features. |
| labels.py | TRADING_DAYS_1MO | 21 | Forward window for 1‑month label. |
| labels.py | UP_THRESHOLD | 0.01 | Min return to count as "up" (1%). |

**Horizons:** Supported: `1d`, `1w`, `2w`, `1mo`. `labels.py` defines `HORIZON_TO_FORWARD_DAYS` (1, 5, 10, 21 trading days). 2mo/3mo removed for now; legacy DB rows may still have them. `predict.py` and `train.py` use this mapping; one model per (symbol, horizon) is cached. **Today's Update:** For remaining trading days we use **nearest supported horizon** (Option B) via `remaining_trading_days_to_horizon()`. See HANDOFF-STRIKE.

**Hybrid model**  
- **Option A (done):** Generalized model trained only on resolved predictions (creation-time features + outcome). At prediction time: `p_final = (1 − α) * p_ticker + α * p_generalized`. **Where:** Generalized model in [ai_trader/model/generalized.py](../ai_trader/model/generalized.py); cache `.model_cache/generalized_model.joblib`. **α:** `HYBRID_BLEND_ALPHA` (default 0.2) in generalized.py; when resolved count &lt; `MIN_RESOLVED_FOR_BLEND` (20), α = 0 (ticker only). **Invalidation:** Cache invalid when resolved count or FEATURE_NAMES change; load returns None and caller may retrain. Blend applied in `get_prediction` and `get_prediction_as_of`.  
- **Option B (when enough resolved predictions):** Meta-model: small model that takes `p_ticker`, `p_generalized`, and optional regime features → final probability. Requires hundreds of resolved predictions (e.g. 300+). See PLAN.md §5 and §5.1.

**Two models and how right/wrong predictions are used**

| Model | Training data | Role of right/wrong |
|-------|----------------|---------------------|
| **Per-symbol (ticker)** | (1) **1–2 years of price data** for that symbol (OHLCV → features, forward return → labels). (2) **Point-in-time accuracy** per row (aggregated: correct/total as of that date, global / best_trade / symbol / symbol+horizon). (3) **Resolved predictions as extra rows**: each resolved prediction = one (features at creation, outcome 0/1); merged from tracked_predictions + best_trade_log, deduped. | Accuracy = **aggregated** (four numbers). Resolved rows = **individual** training examples (not aggregated). |
| **Generalized** | **Only** resolved predictions: each row = (creation-time feature vector, outcome 0/1). No price-history rows. Min 20 resolved to train. | Entirely “right/wrong” data; each prediction is one example. Feature vectors already include accuracy (aggregated at creation time). |

So: **aggregation** = the four accuracy features (correct/total, optionally by source/symbol/horizon) fed into both models. **Individual examples** = each resolved prediction added as its own (X, y) row for the ticker model and as the only training data for the generalized model. Live prediction (`get_prediction`) passes point-in-time accuracy into `build_features` so the ticker model sees current accuracy at inference; see [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md) for Phase D/D+.

---

## Remaining work

From [PLAN.md](PLAN.md) §5 and §5.1:

1. **Get Best Prediction:** **Done.** Best Trade tab calls `get_best_predictions_preview(horizon)` per horizon (no DB write); same `get_prediction()` per symbol. User clicks **Track** to add one suggestion via `add_tracked_prediction(..., source='best_trade')`. No change to model or features. See [TABS-BEST-TRADE-PLAN.md](TABS-BEST-TRADE-PLAN.md).
2. **Model optimization (main)** — Improve accuracy: try more/different features, tune hyperparameters (depth, n_estimators), or change model type. Use resolved outcomes (Phase C done; see Analytics) to evaluate.
3. **Training window** — Done: min 1 year (252), up to 2 years (504) when available; fetch period=2y; train slices to last 504 rows.
4. **Multiple horizons** — Done: 1d, 1w, 2w, 1mo in labels/train/predict and UI dropdown. 2mo/3mo removed for now; may return later.
5. **Use predictions-over-time for accuracy** — Phase D and D+ done: accuracy module, four accuracy features, point-in-time in predict/train, resolved rows as training examples. See [HANDOFF-SELF-IMPROVING.md](HANDOFF-SELF-IMPROVING.md).
6. **Live news / sentiment (later)** — Add a single "good/bad press" style feature (e.g. percent) as extra model input; no commitment to source yet.

**Strike price (chunk 6 done)** — get_prediction() and get_prediction_as_of() return **suggested_strike** (rule-based ATM). App logic uses **compute_predicted_strike()** for the strike that is stored and shown: **predicted price at expiry** (entry + direction + vol-based move). **Confidence** remains P(direction correct) until we train on hit-strike labels. **build_labels_hit_strike()** in labels.py builds binary "hit strike" labels for future P(hit strike) training. **Today's Update** uses remaining **trading days** and nearest supported horizon (Option B). See [HANDOFF-STRIKE.md](HANDOFF-STRIKE.md).

**Best Trade ranking (future):** Right now "best" = highest confidence. A useful improvement is to rank by **expected value** (e.g. confidence × |price delta|) so we surface trades that combine probability with meaningful profit potential. Price delta is already on Best Trade cards; scoring/ranking by it is future work. See PLAN.md §5 TODOs.

---

## Key files

| Path | Purpose |
|------|--------|
| [ai_trader/model/predict.py](../ai_trader/model/predict.py) | `get_prediction()`, `get_prediction_as_of()`: load/fetch data, load or train ticker model; **Hybrid Option A:** blend with generalized model when available; returns direction, confidence, suggested_strike, features, feature_set_version. |
| [ai_trader/model/train.py](../ai_trader/model/train.py) | `train_model()`, `load_cached_model()`; point-in-time accuracy per row; _build_resolved_XY (Phase D+); cache under `.model_cache/`. |
| [ai_trader/model/generalized.py](../ai_trader/model/generalized.py) | **Hybrid Option A:** `train_generalized_model()`, `load_generalized_model()`, `get_generalized_model()`, `blend_probabilities()`. Cache: `.model_cache/generalized_model.joblib`. α and MIN_RESOLVED_FOR_BLEND here. |
| [ai_trader/model/features.py](../ai_trader/model/features.py) | `build_features()`: 10 OHLCV-derived + spy_return_20d, vix_level, relative_strength_20d + accuracy_global, accuracy_best_trade, accuracy_symbol, accuracy_symbol_horizon (Phase D). |
| [ai_trader/model/labels.py](../ai_trader/model/labels.py) | `build_labels()`; `build_labels_hit_strike()` for hit-strike labels; TRADING_DAYS_1MO, UP_THRESHOLD. |
| [ai_trader/db.py](../ai_trader/db.py) | get_accuracy_global, get_accuracy_for_symbol, get_accuracy_for_symbol_horizon (Phase D); list_resolved_for_training (Phase D+). |
| [ai_trader/data/](../ai_trader/data/) | `get_cached_prices`, `fetch_historic_prices`, `cache_prices` — predict.py uses these. |
| [tests/test_model.py](../tests/test_model.py) | Tests for features, labels, get_prediction (mocked data/cache). |

---

## Constraints

**When to trust the model:** Use the **Analytics** modal (accuracy by symbol, by horizon, strike hit %) to see where the model is strong or weak. Prefer acting on symbols and horizons where historical accuracy is higher.

**Technical:** Local only (no cloud); one model per (symbol, horizon); cache key = symbol + horizon. Retrain when new data: `load_cached_model(...)` returns None if cache is older than current data. No execution — model only outputs direction + confidence.

---

## Updating docs

When you change the model (constants, features, horizons, or API): update this handoff, the relevant docstrings, and [PLAN.md](PLAN.md) changelog (§7) if scope or behavior changes.
