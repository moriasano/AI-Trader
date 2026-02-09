"""
Prediction model: per-symbol classifier for put/call + confidence.
Phase 2: first prediction model (direction + 0–100% confidence).
"""

from ai_trader.model.predict import get_prediction, get_prediction_as_of

__all__ = ["get_prediction", "get_prediction_as_of"]
