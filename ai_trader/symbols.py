"""
Common ticker symbols for UI autocomplete. User can still type any symbol; this list is for suggestions.
"""

import yfinance as yf

# Curated list of widely traded US symbols (alphabetical). Used for type-ahead suggestions.
COMMON_SYMBOLS = [
    "AAPL", "ABNB", "ADBE", "AMC", "AMZN", "BA", "BAC", "BABA", "COIN", "CRM",
    "DIS", "GOOG", "GOOGL", "INTC", "JPM", "META", "MSFT", "NFLX", "NVDA", "PYPL",
    "QQQ", "SHOP", "SPY", "SQ", "TSLA", "UBER", "V", "WMT", "XOM",
]


def get_symbol_names(symbols: list[str]) -> dict[str, str]:
    """Return a map of symbol -> long name (e.g. AAPL -> Apple Inc.) for display. Falls back to symbol if fetch fails."""
    result: dict[str, str] = {}
    for s in (s for s in symbols if s and s.strip()):
        sym = s.strip().upper()
        if sym in result:
            continue
        try:
            ticker = yf.Ticker(sym)
            info = getattr(ticker, "info", None) or {}
            name = info.get("longName") or info.get("shortName") or sym
            result[sym] = str(name) if name else sym
        except Exception:
            result[sym] = sym
    return result


def validate_symbol(symbol: str) -> tuple[bool, str]:
    """
    Check that a symbol exists and has at least some price data (quick yfinance check).
    Use before Get prediction or adding to watchlist; insufficient history is handled later.

    Args:
        symbol: Ticker symbol (e.g. AAPL). Caller should strip/uppercase.

    Returns:
        (True, "") if valid; (False, "Symbol XYZ not found or has no price data.") if invalid.
    """
    sym = (symbol or "").strip().upper()
    if not sym:
        return (False, "No symbol entered.")
    try:
        ticker = yf.Ticker(sym)
        hist = ticker.history(period="5d")
        if hist is None or hist.empty or len(hist) == 0:
            return (False, f"Symbol {sym} not found or has no price data.")
        return (True, "")
    except Exception:
        return (False, f"Symbol {sym} not found or has no price data.")


def search_symbols(query: str, limit: int = 15) -> list[str]:
    """Return symbols that start with or contain the query (case-insensitive)."""
    q = (query or "").strip().upper()
    if not q:
        return COMMON_SYMBOLS[:limit]
    return [s for s in COMMON_SYMBOLS if q in s or s.startswith(q)][:limit]
