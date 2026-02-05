"""
Tests for Phase 2 prediction model: features, labels, and get_prediction.
Uses synthetic data and a temp model cache so the real cache is untouched.
"""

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

    n = 200  # well over MIN_TRAINING_DAYS (126)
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
