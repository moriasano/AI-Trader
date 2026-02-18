"""
Tests for Phase 2 prediction model: features, labels, and get_prediction.
Uses synthetic data and a temp model cache so the real cache is untouched.
"""

import json
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from ai_trader.model.features import build_features
from ai_trader.model.labels import build_labels, TRADING_DAYS_1MO, UP_THRESHOLD


def test_build_features_returns_none_for_short_data():
    """Too few rows -> None."""
    df = pd.DataFrame({"close": [100.0] * 10, "volume": [1e6] * 10})
    df.index = pd.date_range("2020-01-01", periods=10, freq="B")
    assert build_features(df, lookback_days=20) is None


def test_build_features_returns_dataframe_with_expected_columns():
    """Enough rows -> DataFrame with all expected feature columns."""
    n = 50
    df = pd.DataFrame({
        "close": 100 + pd.Series(range(n)).astype(float),
        "volume": [1e6] * n,
    })
    df.index = pd.date_range("2020-01-01", periods=n, freq="B")
    out = build_features(df, lookback_days=20)
    assert out is not None
    assert not out.empty
    expected = [
        "return_5d", "return_10d", "return_20d", "volatility_20d",
        "volume_ratio", "volume_trend", "ma_crossover", "dist_ma20",
        "rsi_14d", "hl_range_20d",
        "spy_return_20d", "vix_level", "relative_strength_20d",
    ]
    for col in expected:
        assert col in out.columns


def test_build_features_accepts_Close_column():
    """Accepts both 'close' and 'Close'."""
    n = 50
    df = pd.DataFrame({
        "Close": 100 + pd.Series(range(n)).astype(float),
        "Volume": [1e6] * n,
    })
    df.index = pd.date_range("2020-01-01", periods=n, freq="B")
    out = build_features(df, lookback_days=20)
    assert out is not None
    assert not out.empty


def test_build_labels_returns_none_for_short_data():
    """Too few rows -> None."""
    df = pd.DataFrame({"close": [100.0] * 10})
    df.index = pd.date_range("2020-01-01", periods=10, freq="B")
    assert build_labels(df, forward_days=21) is None


def test_build_labels_binary():
    """Labels are 0 or 1; last forward_days rows dropped."""
    n = 100
    # Up trend: so forward return often > 1%
    close = 100.0 * (1.02 ** pd.Series(range(n)))
    df = pd.DataFrame({"close": close})
    df.index = pd.date_range("2020-01-01", periods=n, freq="B")
    labels = build_labels(df, forward_days=TRADING_DAYS_1MO, up_threshold=UP_THRESHOLD)
    assert labels is not None
    assert set(labels.unique()).issubset({0, 1})
    assert len(labels) == n - TRADING_DAYS_1MO


def test_build_labels_down_trend():
    """Down trend -> more 0s (put)."""
    n = 100
    close = 100.0 * (0.99 ** pd.Series(range(n)))
    df = pd.DataFrame({"close": close})
    df.index = pd.date_range("2020-01-01", periods=n, freq="B")
    labels = build_labels(df, forward_days=TRADING_DAYS_1MO, up_threshold=UP_THRESHOLD)
    assert labels is not None
    assert labels.sum() < len(labels) / 2


@pytest.fixture
def temp_model_cache(monkeypatch):
    """Use a temp dir for model cache in tests."""
    with tempfile.TemporaryDirectory() as d:
        cache_dir = Path(d)

        def _model_cache_dir():
            cache_dir.mkdir(parents=True, exist_ok=True)
            return cache_dir

        monkeypatch.setattr("ai_trader.model.train._model_cache_dir", _model_cache_dir)
        yield cache_dir


def test_get_prediction_returns_none_for_empty_symbol():
    """Empty symbol -> None."""
    from ai_trader.model.predict import get_prediction
    assert get_prediction("") is None
    assert get_prediction("   ") is None


def test_get_prediction_returns_none_without_data(temp_model_cache, monkeypatch):
    """No cached/fetched data -> None."""
    from ai_trader.model.predict import get_prediction

    def empty_cache(symbol):
        return None

    def empty_fetch(symbol, period="1y"):
        return None

    monkeypatch.setattr("ai_trader.model.predict.get_cached_prices", empty_cache)
    monkeypatch.setattr("ai_trader.model.predict.fetch_historic_prices", empty_fetch)
    result = get_prediction("AAPL", horizon="1mo")
    assert result is None


def test_get_prediction_returns_direction_and_confidence(temp_model_cache, monkeypatch):
    """With enough synthetic data, get_prediction returns direction and confidence."""
    from ai_trader.model.predict import get_prediction

    n = 260  # well over MIN_TRAINING_DAYS (252)
    df = pd.DataFrame({
        "close": 100 + 0.5 * pd.Series(range(n)).astype(float) + pd.Series(range(n)).astype(float).sample(frac=1).values,
        "volume": [1e6] * n,
    })
    df.index = pd.date_range("2020-01-01", periods=n, freq="B")

    def mock_cached(symbol):
        return df.copy()

    def mock_fetch(symbol, period="1y"):
        return df.copy()

    def mock_cache_prices(symbol, frame):
        pass

    monkeypatch.setattr("ai_trader.model.predict.get_cached_prices", mock_cached)
    monkeypatch.setattr("ai_trader.model.predict.fetch_historic_prices", mock_fetch)
    monkeypatch.setattr("ai_trader.model.predict.cache_prices", mock_cache_prices)

    result = get_prediction("AAPL", horizon="1mo")
    assert result is not None
    assert result["direction"] in ("call", "put")
    assert 0 <= result["confidence"] <= 100


# --- Hybrid model (Option A): generalized model + blend ---

def test_blend_probabilities_alpha_zero_when_low_resolved():
    """When resolved_count < MIN_RESOLVED_FOR_BLEND, blend returns p_ticker only (α=0)."""
    from ai_trader.model.generalized import blend_probabilities

    p_ticker = 0.6
    p_gen = 0.8
    assert blend_probabilities(p_ticker, p_gen, 10) == p_ticker
    assert blend_probabilities(p_ticker, p_gen, 19) == p_ticker


def test_blend_probabilities_uses_generalized_when_enough_resolved():
    """When resolved_count >= MIN_RESOLVED_FOR_BLEND, blend combines both (α=0.2)."""
    from ai_trader.model.generalized import blend_probabilities, HYBRID_BLEND_ALPHA

    p_ticker = 0.6
    p_gen = 0.8
    expected = (1.0 - HYBRID_BLEND_ALPHA) * p_ticker + HYBRID_BLEND_ALPHA * p_gen
    assert abs(blend_probabilities(p_ticker, p_gen, 20) - expected) < 1e-6
    assert abs(blend_probabilities(p_ticker, p_gen, 100) - expected) < 1e-6


def test_blend_probabilities_none_generalized_returns_ticker():
    """When p_generalized is None, blend returns p_ticker regardless of count."""
    from ai_trader.model.generalized import blend_probabilities

    assert blend_probabilities(0.7, None, 0) == 0.7
    assert blend_probabilities(0.7, None, 50) == 0.7


def test_generalized_model_trains_when_resolved_rows_exist(temp_model_cache, monkeypatch):
    """Generalized model trains and returns (model, count) when _build_resolved_XY has enough rows."""
    from ai_trader.model.features import FEATURE_NAMES
    from ai_trader.model.generalized import train_generalized_model, MIN_RESOLVED_FOR_BLEND

    monkeypatch.setattr("ai_trader.model.generalized._model_cache_dir", lambda: temp_model_cache)

    n_rows = MIN_RESOLVED_FOR_BLEND + 5
    X_fake = pd.DataFrame(
        [[0.0] * len(FEATURE_NAMES)] * n_rows,
        columns=FEATURE_NAMES,
    )
    y_fake = pd.Series([0, 1] * (n_rows // 2) + [1] * (n_rows % 2), dtype=int)

    def mock_build_resolved_XY():
        return (X_fake, y_fake)

    monkeypatch.setattr(
        "ai_trader.model.generalized._build_resolved_XY",
        mock_build_resolved_XY,
    )
    monkeypatch.setattr(
        "ai_trader.model.generalized._resolved_count",
        lambda: n_rows,
    )

    result = train_generalized_model(save_to_cache=True)
    assert result is not None
    model, count = result
    assert count == n_rows
    assert hasattr(model, "predict_proba")
    pred = model.predict_proba(X_fake.iloc[[0]])
    assert pred.shape == (1, 2)
    assert 0 <= pred[0][1] <= 1


def test_build_resolved_XY_dedupes_tracked_preferred(temp_model_cache, temp_db, monkeypatch):
    """When same (symbol, horizon, date) exists in both tracked and log, only tracked row is used."""
    from ai_trader.model.train import _build_resolved_XY
    from ai_trader.model.features import FEATURE_NAMES

    # Build two rows with same key (symbol, horizon, date); outcome different so we can tell which was kept
    created = "2025-02-18T12:00:00Z"
    features = {n: 0.0 for n in FEATURE_NAMES}
    row_tracked = {
        "symbol": "AAPL",
        "horizon": "1mo",
        "created_at": created,
        "features_json": json.dumps(features),
        "outcome": 1,
        "feature_set_version": "2",
    }
    row_log = {
        "symbol": "AAPL",
        "horizon": "1mo",
        "created_at": created,
        "features_json": json.dumps(features),
        "outcome": 0,
        "feature_set_version": "2",
    }

    def mock_tracked(*, feature_set_version=None):
        return [row_tracked]

    def mock_log(*, feature_set_version=None):
        return [row_log]

    monkeypatch.setattr("ai_trader.model.train.list_resolved_for_training", mock_tracked)
    monkeypatch.setattr("ai_trader.model.train.list_resolved_from_log_for_training", mock_log)
    monkeypatch.setattr("ai_trader.model.train.get_accuracy_global", lambda **kw: 0.5)
    monkeypatch.setattr("ai_trader.model.train.get_accuracy_for_symbol", lambda **kw: 0.5)
    monkeypatch.setattr("ai_trader.model.train.get_accuracy_for_symbol_horizon", lambda **kw: 0.5)

    X_extra, y_extra = _build_resolved_XY()
    assert X_extra is not None and y_extra is not None
    assert len(X_extra) == 1
    assert len(y_extra) == 1
    assert int(y_extra.iloc[0]) == 1  # tracked outcome (call correct)


def test_get_prediction_no_crash_when_zero_resolved(temp_model_cache, monkeypatch):
    """get_prediction still returns ticker-only result when no generalized model (zero resolved)."""
    from ai_trader.model.predict import get_prediction

    n = 260
    df = pd.DataFrame({
        "close": 100 + 0.5 * pd.Series(range(n)).astype(float) + pd.Series(range(n)).astype(float).sample(frac=1).values,
        "volume": [1e6] * n,
    })
    df.index = pd.date_range("2020-01-01", periods=n, freq="B")

    monkeypatch.setattr("ai_trader.model.predict.get_cached_prices", lambda s: df.copy())
    monkeypatch.setattr("ai_trader.model.predict.fetch_historic_prices", lambda s, period="1y": df.copy())
    monkeypatch.setattr("ai_trader.model.predict.cache_prices", lambda s, f: None)
    # Force no generalized model (e.g. zero resolved)
    monkeypatch.setattr("ai_trader.model.predict.get_generalized_model", lambda: None)

    result = get_prediction("AAPL", horizon="1mo")
    assert result is not None
    assert result["direction"] in ("call", "put")
    assert 0 <= result["confidence"] <= 100
