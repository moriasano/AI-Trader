"""
Prediction model: per-symbol classifier for put/call + confidence.
Entry: get_prediction(symbol, horizon), get_prediction_as_of(symbol, horizon, as_of_date).
See docs/HANDOFF-ML.md for features, labels, and tuning.
"""

from ai_trader.model.predict import get_prediction, get_prediction_as_of

__all__ = ["get_prediction", "get_prediction_as_of"]
