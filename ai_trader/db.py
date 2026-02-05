"""
Local SQLite database for cached price data and tracked recommendations.
DB file is gitignored so it stays local only.
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

# Single local DB file next to project root (where you run the app).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = _PROJECT_ROOT / "ai_trader_local.db"

# Horizon string -> days (for end_date). Extend as we add time scales.
HORIZON_DAYS = {"1mo": 30, "2w": 14, "3mo": 90}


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
            end_date TEXT NOT NULL,
            horizon TEXT NOT NULL,
            resolved_at TEXT,
            outcome INTEGER
        );
    """)
    conn.commit()
    # Add new columns to existing tables (no-op if already present).
    for col_def in [
        "ALTER TABLE tracked_predictions ADD COLUMN end_date TEXT",
        "ALTER TABLE tracked_predictions ADD COLUMN horizon TEXT",
    ]:
        try:
            conn.execute(col_def)
            conn.commit()
        except sqlite3.OperationalError:
            pass


def ensure_db() -> None:
    """Ensure DB file and schema exist. Safe to call at startup."""
    conn = get_connection()
    try:
        ensure_schema(conn)
    finally:
        conn.close()


def add_tracked_prediction(
    symbol: str,
    recommendation: str,
    confidence: float,
    horizon: str = "1mo",
) -> int:
    """
    Insert a prediction into the watchlist. Returns the new row id.

    recommendation: "call" or "put".
    horizon: e.g. "1mo"; used to compute end_date from created_at.
    """
    now = datetime.utcnow()
    created_at = now.strftime("%Y-%m-%d")
    days = HORIZON_DAYS.get(horizon, 30)
    end_dt = now + timedelta(days=days)
    end_date = end_dt.strftime("%Y-%m-%d")

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO tracked_predictions
            (symbol, recommendation, confidence, created_at, end_date, horizon)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (symbol.strip().upper(), recommendation.lower(), confidence, created_at, end_date, horizon),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_tracked_predictions() -> List[dict]:
    """
    Return all tracked predictions, newest first.
    Each row: id, symbol, recommendation, confidence, created_at, end_date, horizon, resolved_at, outcome.
    Does not compute days_remaining or updated prediction; caller can derive those.
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            SELECT id, symbol, recommendation, confidence, created_at, end_date, horizon, resolved_at, outcome
            FROM tracked_predictions
            ORDER BY created_at DESC, id DESC
            """
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()
