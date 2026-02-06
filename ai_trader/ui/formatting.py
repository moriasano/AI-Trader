"""
Display formatting for the Streamlit app: date ranges and bubble CSS.
Pure functions; no Streamlit dependency.
"""

from datetime import datetime
from typing import Tuple


def format_date_range(start_iso: str, end_iso: str) -> str:
    """
    Format a date range for display (e.g. "2/5/26 to 3/7/26").

    Args:
        start_iso: Start date as ISO string (YYYY-MM-DD or longer).
        end_iso: End date as ISO string.

    Returns:
        Short date range string (m/d/yy to m/d/yy), or "start_iso to end_iso" on parse error.
    """
    try:
        start = datetime.strptime(start_iso[:10], "%Y-%m-%d")
        end = datetime.strptime(end_iso[:10], "%Y-%m-%d")
        return f"{start.month}/{start.day}/{start:%y} to {end.month}/{end.day}/{end:%y}"
    except Exception:
        return f"{start_iso} to {end_iso}"


def _interpolate_bubble_color(
    t: float,
    r_range: Tuple[int, int],
    g_range: Tuple[int, int],
    b_range: Tuple[int, int],
    fg_dark: str,
    fg_light_threshold: float = 0.5,
) -> Tuple[str, str]:
    """Compute background hex and foreground color for green/red intensity 0–1."""
    r = int(r_range[0] + (r_range[1] - r_range[0]) * (1 - t))
    g = int(g_range[0] + (g_range[1] - g_range[0]) * (1 - t))
    b = int(b_range[0] + (b_range[1] - b_range[0]) * (1 - t))
    bg = f"#{r:02x}{g:02x}{b:02x}"
    fg = "#fff" if t > fg_light_threshold else fg_dark
    return bg, fg


def bubble_style(bubble_type: str, intensity: float, text: str) -> str:
    """
    Return inline CSS for the Updated-prediction bubble.

    Args:
        bubble_type: One of "white", "green", "red", "gray".
        intensity: 0.0–1.0; used for green/red shading.
        text: Display text (unused; for API consistency).

    Returns:
        CSS string for a span (background-color, color, padding, border-radius).
    """
    pad = "4px 10px"
    radius = "12px"
    if bubble_type == "white":
        return f"background-color: #ffffff; color: #212529; padding: {pad}; border-radius: {radius}; border: 1px solid #dee2e6;"
    if bubble_type == "green":
        t = max(0, min(1, (intensity - 0.3) / 0.7)) if intensity else 0
        bg, fg = _interpolate_bubble_color(t, (0x0D, 0xD4), (0x6B, 0xED), (0x0D, 0xDA), "#155724")
        return f"background-color: {bg}; color: {fg}; padding: {pad}; border-radius: {radius};"
    if bubble_type == "red":
        t = max(0, min(1, (intensity - 0.3) / 0.7)) if intensity else 0
        bg, fg = _interpolate_bubble_color(t, (0xB7, 0xF8), (0x1C, 0xD7), (0x1C, 0xDA), "#721c24")
        return f"background-color: {bg}; color: {fg}; padding: {pad}; border-radius: {radius};"
    # gray: no updated prediction
    return f"background-color: #e9ecef; color: #495057; padding: {pad}; border-radius: {radius};"
