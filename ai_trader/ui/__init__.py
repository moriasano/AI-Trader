"""
UI helpers: formatting and prediction table row building.
Used by app.py (Streamlit entry point); no Streamlit dependency here.
"""

from ai_trader.ui.formatting import format_date_range, bubble_style
from ai_trader.ui.table import build_prediction_display_rows

__all__ = ["format_date_range", "bubble_style", "build_prediction_display_rows"]
