"""
Local SQLite database for cached price data and tracked recommendations.
DB file is gitignored so it stays local only.
"""

import os
import sqlite3
from pathlib import Path

# Single local DB file next to project root (where you run the app).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = _PROJECT_ROOT / "ai_trader_local.db"


def get_connection() -> sqlite3.Connection:
    """Open a connection to the local DB. Creates the file and schema if needed."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def ensure_schema(conn: sqlite3.Connection) -> None:
    """
    Create tables if they do not exist.
    - price_cache: historic OHLCV per symbol/date (for yfinance cache).
    - tracked_predictions: watchlist of put/call predictions to resolve later.
    """
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS price_cache (
            symbol TEXT NOT NULL,
            date TEXT NOT NULL,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume INTEGER,
            PRIMARY KEY (symbol, date)
        );

        CREATE TABLE IF NOT EXISTS tracked_predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            recommendation TEXT NOT NULL,
            confidence REAL NOT NULL,
            created_at TEXT NOT NULL,
            resolved_at TEXT,
            outcome INTEGER
        );
    """)
    conn.commit()


def ensure_db() -> None:
    """Ensure DB file and schema exist. Safe to call at startup."""
    conn = get_connection()
    try:
        ensure_schema(conn)
    finally:
        conn.close()
