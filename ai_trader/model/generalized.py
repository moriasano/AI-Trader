"""
Generalized model for Hybrid Option A: one model trained only on resolved predictions
(creation-time feature vector + outcome correct/incorrect). No per-symbol or per-horizon split.
Used at prediction time to blend with the per-ticker model: p_final = (1 − α) * p_ticker + α * p_generalized.
See docs/HANDOFF-ML.md § Hybrid model (Option A).
"""

from pathlib import Path
from typing import Optional, Tuple

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from ai_trader.db import list_resolved_for_training
from ai_trader.model.features import FEATURE_NAMES
from ai_trader.model.train import _build_resolved_XY

# Blend weight for generalized model (0 = ticker only, 1 = generalized only). Conservative default.
HYBRID_BLEND_ALPHA = 0.2

# Use α only when we have at least this many resolved predictions (otherwise α = 0).
MIN_RESOLVED_FOR_BLEND = 20

# Cache file for the single generalized model (project root / .model_cache).
GENERALIZED_CACHE_FILENAME = "generalized_model.joblib"


def _model_cache_dir() -> Path:
    """Directory for model cache (same as train.py)."""
    pkg_root = Path(__file__).resolve().parent.parent.parent
    d = pkg_root / ".model_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _generalized_cache_path() -> Path:
    return _model_cache_dir() / GENERALIZED_CACHE_FILENAME


def _resolved_count() -> int:
    """Number of resolved rows available for training (for cache invalidation)."""
    return len(list_resolved_for_training(feature_set_version=None))


def train_generalized_model(save_to_cache: bool = True) -> Optional[Tuple[RandomForestClassifier, int]]:
    """
    Train one RandomForest on all resolved predictions (creation-time features + outcome).
    Uses the same (X, y) as Phase D+ extra examples from _build_resolved_XY.

    Does not train if there are fewer than MIN_RESOLVED_FOR_BLEND resolved rows.
    Saves to .model_cache/generalized_model.joblib with metadata: resolved_count, feature_names.
    Invalidation: cache is invalid when resolved_count or feature_names change (see load_generalized_model).

    Returns:
        (model, resolved_count) if trained, else None.
    """
    X_extra, y_extra = _build_resolved_XY()
    if X_extra is None or y_extra is None or len(X_extra) < MIN_RESOLVED_FOR_BLEND:
        return None

    clf = RandomForestClassifier(
        n_estimators=100,
        max_depth=7,
        random_state=42,
        n_jobs=-1,
        class_weight="balanced",
    )
    clf.fit(X_extra, y_extra)
    resolved_count = len(X_extra)

    if save_to_cache:
        path = _generalized_cache_path()
        payload = {
            "model": clf,
            "resolved_count": resolved_count,
            "feature_names": list(X_extra.columns),
        }
        joblib.dump(payload, path)

    return (clf, resolved_count)


def load_generalized_model() -> Optional[Tuple[RandomForestClassifier, int]]:
    """
    Load cached generalized model if it exists and is still valid.

    Invalid when: resolved_count has changed (new resolutions or removed data) or
    feature_names differ from current FEATURE_NAMES. Caller should retrain when None.

    Returns:
        (model, resolved_count) or None.
    """
    path = _generalized_cache_path()
    if not path.exists():
        return None
    try:
        payload = joblib.load(path)
        model = payload.get("model")
        cached_count = payload.get("resolved_count", 0)
        cached_features = payload.get("feature_names")
        if model is None or cached_features != list(FEATURE_NAMES):
            return None
        current_count = _resolved_count()
        if current_count != cached_count:
            return None  # Resolved data changed; invalidate
        return (model, cached_count)
    except Exception:
        return None


def get_generalized_model() -> Optional[Tuple[RandomForestClassifier, int]]:
    """
    Return the generalized model and resolved count, loading from cache or training if needed.
    Returns None if there are too few resolved rows (caller should use α = 0).
    """
    loaded = load_generalized_model()
    if loaded is not None:
        return loaded
    trained = train_generalized_model(save_to_cache=True)
    return trained


def blend_probabilities(
    p_ticker_call: float,
    p_generalized_call: Optional[float],
    resolved_count: int,
) -> float:
    """
    Compute blended probability for the call (positive) class:
    p_final = (1 − α) * p_ticker + α * p_generalized.
    When generalized is unavailable or resolved_count < MIN_RESOLVED_FOR_BLEND, uses only p_ticker (α = 0).

    Args:
        p_ticker_call: P(call) from per-symbol model.
        p_generalized_call: P(call) from generalized model, or None if not available.
        resolved_count: Number of resolved rows used to train the generalized model.

    Returns:
        Blended P(call) in [0, 1].
    """
    if p_generalized_call is None or resolved_count < MIN_RESOLVED_FOR_BLEND:
        return p_ticker_call
    alpha = HYBRID_BLEND_ALPHA
    return (1.0 - alpha) * p_ticker_call + alpha * float(p_generalized_call)
