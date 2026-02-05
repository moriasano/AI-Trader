"""
Common ticker symbols for UI autocomplete. User can still type any symbol; this list is for suggestions.
"""

# Curated list of widely traded US symbols (alphabetical).
COMMON_SYMBOLS = [
    "AAPL", "ABNB", "ADBE", "AMC", "AMZN", "BA", "COIN", "DIS", "GOOG", "GOOGL",
    "META", "MSFT", "NFLX", "NVDA", "PYPL", "SHOP", "SPY", "SQ", "TSLA", "UBER",
]


def search_symbols(query: str, limit: int = 15) -> list[str]:
    """Return symbols that start with or contain the query (case-insensitive)."""
    q = (query or "").strip().upper()
    if not q:
        return COMMON_SYMBOLS[:limit]
    return [s for s in COMMON_SYMBOLS if q in s or s.startswith(q)][:limit]
