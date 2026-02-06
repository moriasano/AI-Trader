"""
Common ticker symbols for UI autocomplete. User can still type any symbol; this list is for suggestions.
Not yet wired in the Create Prediction form; kept for future dynamic ticker input (TODO).
"""

# Curated list of widely traded US symbols (alphabetical). Used for type-ahead suggestions.
COMMON_SYMBOLS = [
    "AAPL", "ABNB", "ADBE", "AMC", "AMZN", "BA", "BAC", "BABA", "COIN", "CRM",
    "DIS", "GOOG", "GOOGL", "INTC", "JPM", "META", "MSFT", "NFLX", "NVDA", "PYPL",
    "QQQ", "SHOP", "SPY", "SQ", "TSLA", "UBER", "V", "WMT", "XOM",
]


def search_symbols(query: str, limit: int = 15) -> list[str]:
    """Return symbols that start with or contain the query (case-insensitive)."""
    q = (query or "").strip().upper()
    if not q:
        return COMMON_SYMBOLS[:limit]
    return [s for s in COMMON_SYMBOLS if q in s or s.startswith(q)][:limit]
