"""
CENTRAL: Horizon options (HORIZON_OPTIONS, HORIZON_DAYS), schema, migrations.
See docs/PLAN.md. Single source for horizons; API and Streamlit use this; frontend mirrors via getHorizons().

Local SQLite database for cached price data and tracked recommendations.
DB file is gitignored so it stays local only.
"""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

# Single local DB file next to project root (where you run the app).
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = _PROJECT_ROOT / "ai_trader_local.db"

# Master list of horizons (single source for UI dropdown and API).
# Must match model (labels.HORIZON_TO_FORWARD_DAYS). (label, value) for dropdowns.
# 2mo/3mo removed for now; may return later. Legacy rows with 2mo/3mo still display (raw value).
HORIZON_OPTIONS = [
    ("1 day", "1d"),
    ("1 week", "1w"),
    ("2 weeks", "2w"),
    ("1 month", "1mo"),
]

# Horizon value -> short label for table/card display (e.g. "1 d", "1 wk", "1 mo").
# Includes 2mo/3mo for legacy DB rows only.
HORIZON_DISPLAY_SHORT = {"1d": "1 d", "1w": "1 wk", "2w": "2 wk", "1mo": "1 mo", "2mo": "2 mo", "3mo": "3 mo"}

# Horizon value -> calendar days (for end_date from created_at). Includes 2mo/3mo for legacy rows.
HORIZON_DAYS = {
    "1d": 1,
    "1w": 7,
    "2w": 14,
    "1mo": 30,
    "2mo": 60,
    "3mo": 90,
}

# SELECT column list for tracked_predictions (shared by list_tracked, list_archived, get_tracked).
# source: 'manual' | 'best_trade' (set at insert; used for Best Trade dashboard and Analytics filter).
# starting_price: price at creation (for display and ATM/strike rule). suggested_strike: rule-based v1; period_high/period_low for future peak metrics.
# start_close, end_close: stored at resolution for ML and Resolution detail in Advanced.
_TRACKED_PREDICTIONS_SELECT = (
    "id, symbol, recommendation, confidence, created_at, end_date, horizon, "
    "resolved_at, outcome, features_json, feature_set_version, archived, archived_at, source, "
    "starting_price, suggested_strike, period_high, period_low, start_close, end_close"
)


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

        CREATE TABLE IF NOT EXISTS prediction_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            prediction_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            confidence REAL NOT NULL,
            direction TEXT NOT NULL,
            FOREIGN KEY (prediction_id) REFERENCES tracked_predictions(id) ON DELETE CASCADE
        );
    """)
    conn.commit()

    # Migrations: add columns to existing tables (no-op if already present).
    for col_def in [
        "ALTER TABLE tracked_predictions ADD COLUMN end_date TEXT",
        "ALTER TABLE tracked_predictions ADD COLUMN horizon TEXT",
        "ALTER TABLE tracked_predictions ADD COLUMN features_json TEXT",
        "ALTER TABLE tracked_predictions ADD COLUMN feature_set_version TEXT",
        "ALTER TABLE tracked_predictions ADD COLUMN archived INTEGER DEFAULT 0",
        "ALTER TABLE tracked_predictions ADD COLUMN archived_at TEXT",
        "ALTER TABLE prediction_snapshots ADD COLUMN features_json TEXT",
        "ALTER TABLE prediction_snapshots ADD COLUMN feature_set_version TEXT",
        "ALTER TABLE tracked_predictions ADD COLUMN source TEXT DEFAULT 'manual'",
        "ALTER TABLE tracked_predictions ADD COLUMN starting_price REAL",
        "ALTER TABLE tracked_predictions ADD COLUMN suggested_strike REAL",
        "ALTER TABLE tracked_predictions ADD COLUMN period_high REAL",
        "ALTER TABLE tracked_predictions ADD COLUMN period_low REAL",
        "ALTER TABLE prediction_snapshots ADD COLUMN suggested_strike REAL",
        "ALTER TABLE tracked_predictions ADD COLUMN start_close REAL",
        "ALTER TABLE tracked_predictions ADD COLUMN end_close REAL",
    ]:
        try:
            conn.execute(col_def)
            conn.commit()
        except sqlite3.OperationalError:
            pass

    # Backfill source for existing rows (NULL -> 'manual' for backward compatibility).
    try:
        conn.execute(
            "UPDATE tracked_predictions SET source = 'manual' WHERE source IS NULL"
        )
        conn.commit()
    except sqlite3.OperationalError:
        pass

    # Symbol watchlist for Best Trade tab (tickers to scan for top 3).
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS symbol_watchlist (
            symbol TEXT NOT NULL PRIMARY KEY,
            created_at TEXT
        );
    """)
    conn.commit()

    # Best Trade full log: every suggestion (12 per run), one per (symbol, horizon, date). See PROPOSAL-BEST-TRADE-FULL-LOG.md.
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS best_trade_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            recommendation TEXT NOT NULL,
            confidence REAL NOT NULL,
            created_at TEXT NOT NULL,
            end_date TEXT NOT NULL,
            horizon TEXT NOT NULL,
            features_json TEXT,
            feature_set_version TEXT,
            starting_price REAL,
            suggested_strike REAL,
            resolved_at TEXT,
            outcome INTEGER,
            start_close REAL,
            end_close REAL,
            excluded_from_training INTEGER NOT NULL DEFAULT 0
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_best_trade_log_symbol_horizon_date
            ON best_trade_log(symbol, horizon, date(created_at));
    """)
    conn.commit()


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
    features_dict: Optional[dict] = None,
    feature_set_version: Optional[str] = None,
    source: str = "manual",
    starting_price: Optional[float] = None,
    suggested_strike: Optional[float] = None,
) -> int:
    """
    Insert a prediction into the watchlist. Returns the new row id.

    recommendation: "call" or "put".
    horizon: e.g. "1mo"; used to compute end_date from created_at.
    features_dict: optional feature vector at creation (stored as JSON for logging/display).
    feature_set_version: optional version string for backtest/reproducibility.
    source: "manual" (Create Prediction) or "best_trade" (Get Best Prediction). Default "manual" for backward compatibility.
    starting_price: optional price at creation (for display and strike/ATM logic).
    suggested_strike: optional rule-based strike (v1); see HANDOFF-STRIKE.md.
    """
    if source not in ("manual", "best_trade"):
        source = "manual"
    now = datetime.utcnow()
    created_at = now.strftime("%Y-%m-%d")
    days = HORIZON_DAYS.get(horizon, 30)
    end_dt = now + timedelta(days=days)
    end_date = end_dt.strftime("%Y-%m-%d")

    features_json = json.dumps(features_dict) if features_dict is not None else None

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO tracked_predictions
            (symbol, recommendation, confidence, created_at, end_date, horizon, features_json, feature_set_version, archived, source, starting_price, suggested_strike, period_high, period_low)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, NULL, NULL)
            """,
            (
                symbol.strip().upper(),
                recommendation.lower(),
                confidence,
                created_at,
                end_date,
                horizon,
                features_json,
                feature_set_version or None,
                source,
                starting_price,
                suggested_strike,
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_tracked_predictions() -> List[dict]:
    """
    Return all active (non-archived) tracked predictions, newest first.
    Each row includes: id, symbol, recommendation, confidence, created_at, end_date, horizon,
    resolved_at, outcome, features_json, feature_set_version, archived, archived_at, source.
    Does not compute days_remaining or updated prediction; caller can derive those.
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            f"SELECT {_TRACKED_PREDICTIONS_SELECT} FROM tracked_predictions "
            "WHERE COALESCE(archived, 0) = 0 ORDER BY created_at DESC, id DESC"
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def list_archived_predictions() -> List[dict]:
    """
    Return all archived predictions, newest first.
    Same columns as list_tracked_predictions (features_json, feature_set_version, etc.).
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            f"SELECT {_TRACKED_PREDICTIONS_SELECT} FROM tracked_predictions "
            "WHERE archived = 1 ORDER BY COALESCE(archived_at, created_at) DESC, id DESC"
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def list_archived_predictions_paginated(
    limit: int = 20,
    offset: int = 0,
    symbol: Optional[str] = None,
    direction: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> List[dict]:
    """
    Return archived predictions with pagination, optional filter and sort.
    sort_by: ticker | days_left | timeframe | confidence | date (date = created_at).
    sort_dir: asc | desc.
    """
    conn = get_connection()
    try:
        conditions = ["archived = 1"]
        params: List[object] = []
        if symbol and symbol.strip():
            conditions.append("LOWER(TRIM(symbol)) = LOWER(TRIM(?))")
            params.append(symbol.strip())
        if direction and direction.strip():
            conditions.append("LOWER(TRIM(recommendation)) = LOWER(TRIM(?))")
            params.append(direction.strip())
        where_sql = " AND ".join(conditions)
        order_col = {
            "ticker": "symbol",
            "days_left": "end_date",
            "timeframe": "horizon",
            "confidence": "confidence",
            "date": "created_at",
        }.get(sort_by, "created_at")
        dir_sql = "DESC" if (sort_dir or "desc").lower() == "desc" else "ASC"
        sql = (
            f"SELECT {_TRACKED_PREDICTIONS_SELECT} FROM tracked_predictions "
            f"WHERE {where_sql} ORDER BY {order_col} {dir_sql}, id DESC LIMIT ? OFFSET ?"
        )
        params.extend([limit, offset])
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def count_archived_predictions(
    symbol: Optional[str] = None,
    direction: Optional[str] = None,
) -> int:
    """Count archived predictions with same filters as list_archived_predictions_paginated."""
    conn = get_connection()
    try:
        conditions = ["archived = 1"]
        params: List[object] = []
        if symbol and symbol.strip():
            conditions.append("LOWER(TRIM(symbol)) = LOWER(TRIM(?))")
            params.append(symbol.strip())
        if direction and direction.strip():
            conditions.append("LOWER(TRIM(recommendation)) = LOWER(TRIM(?))")
            params.append(direction.strip())
        where_sql = " AND ".join(conditions)
        sql = f"SELECT COUNT(*) FROM tracked_predictions WHERE {where_sql}"
        cur = conn.execute(sql, params)
        return cur.fetchone()[0]
    finally:
        conn.close()


def list_archived_tickers() -> List[str]:
    """Return distinct symbols from archived predictions (for dropdown). Sorted A–Z."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT DISTINCT symbol FROM tracked_predictions WHERE archived = 1 ORDER BY symbol ASC"
        )
        return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def archive_prediction(prediction_id: int) -> None:
    """Mark a prediction as archived. It will no longer appear in the active watchlist."""
    conn = get_connection()
    try:
        now = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.execute(
            "UPDATE tracked_predictions SET archived = 1, archived_at = ? WHERE id = ?",
            (now, prediction_id),
        )
        conn.commit()
    finally:
        conn.close()


def restore_prediction(prediction_id: int) -> None:
    """Un-archive a prediction so it appears in the active watchlist again."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE tracked_predictions SET archived = 0, archived_at = NULL WHERE id = ?",
            (prediction_id,),
        )
        conn.commit()
    finally:
        conn.close()


def get_tracked_prediction(prediction_id: int) -> Optional[dict]:
    """
    Return a single prediction by id, or None if not found.
    Works for both active and archived predictions (e.g. for Advanced modal or Log detail).
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            f"SELECT {_TRACKED_PREDICTIONS_SELECT.strip()} FROM tracked_predictions WHERE id = ?",
            (prediction_id,),
        )
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_active_best_trade_prediction(
    symbol: str,
    horizon: str,
    created_date: Optional[str] = None,
) -> Optional[dict]:
    """
    Return one active (non-archived) tracked prediction with source='best_trade' for the given symbol and horizon, or None.
    If created_date is provided (YYYY-MM-DD), only return a row created on that date (UTC).
    Used to decide whether to update or insert when user Tracks from Best Trade:
    one Best Trade row per (symbol, horizon, day); same-day re-Track updates, next-day Track inserts.
    """
    conn = get_connection()
    try:
        sql = (
            f"SELECT {_TRACKED_PREDICTIONS_SELECT} FROM tracked_predictions "
            "WHERE symbol = ? AND horizon = ? AND source = 'best_trade' AND COALESCE(archived, 0) = 0"
        )
        params: list = [symbol.strip().upper(), horizon]
        if created_date:
            sql += " AND created_at = ?"
            params.append(created_date)
        sql += " LIMIT 1"
        cur = conn.execute(sql, params)
        row = cur.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_tracked_prediction(
    prediction_id: int,
    recommendation: str,
    confidence: float,
    created_at: str,
    end_date: str,
    features_json: Optional[str] = None,
    feature_set_version: Optional[str] = None,
    starting_price: Optional[float] = None,
    suggested_strike: Optional[float] = None,
) -> None:
    """
    Update an existing tracked prediction with new suggestion data (e.g. when re-Tracking same symbol+horizon from Best Trade).
    Updates recommendation, confidence, created_at, end_date, features, starting_price, suggested_strike; keeps id, symbol, horizon, source.
    """
    conn = get_connection()
    try:
        conn.execute(
            """
            UPDATE tracked_predictions SET
                recommendation = ?, confidence = ?, created_at = ?, end_date = ?,
                features_json = ?, feature_set_version = ?, starting_price = ?, suggested_strike = ?
            WHERE id = ?
            """,
            (
                recommendation.lower(),
                confidence,
                created_at,
                end_date,
                features_json,
                feature_set_version,
                starting_price,
                suggested_strike,
                prediction_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def delete_tracked_prediction(prediction_id: int) -> None:
    """Remove a tracked prediction from the watchlist by id (and its snapshots)."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM prediction_snapshots WHERE prediction_id = ?", (prediction_id,))
        conn.execute("DELETE FROM tracked_predictions WHERE id = ?", (prediction_id,))
        conn.commit()
    finally:
        conn.close()


def add_prediction_snapshot(
    prediction_id: int,
    confidence: float,
    direction: str,
    features_dict: Optional[dict] = None,
    feature_set_version: Optional[str] = None,
    timestamp: Optional[datetime] = None,
    suggested_strike: Optional[float] = None,
) -> None:
    """
    Record one recalculation: timestamp, confidence, direction, optional features, optional strike.
    Used for confidence-over-time graph; features_json and suggested_strike at refresh for
    logging/display and strike-over-time in Advanced. For backfilling past days, pass timestamp
    (e.g. noon UTC on that day) so the snapshot groups to the correct calendar day.
    """
    features_json = json.dumps(features_dict) if features_dict is not None else None
    if timestamp is not None:
        ts_str = timestamp.isoformat() if hasattr(timestamp, "isoformat") else str(timestamp)
    else:
        ts_str = datetime.utcnow().isoformat()
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO prediction_snapshots
            (prediction_id, timestamp, confidence, direction, features_json, feature_set_version, suggested_strike)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prediction_id,
                ts_str,
                confidence,
                (direction or "").lower(),
                features_json,
                feature_set_version,
                suggested_strike,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def update_prediction_strike(
    prediction_id: int,
    starting_price: Optional[float],
    suggested_strike: Optional[float],
) -> None:
    """
    Update starting_price and suggested_strike for a prediction (e.g. after backfill).
    Pass None to clear. Does not touch period_high/period_low.
    """
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE tracked_predictions SET starting_price = ?, suggested_strike = ? WHERE id = ?",
            (starting_price, suggested_strike, prediction_id),
        )
        conn.commit()
    finally:
        conn.close()


def resolve_prediction(
    prediction_id: int,
    outcome: int,
    resolved_at: str,
    start_close: Optional[float] = None,
    end_close: Optional[float] = None,
) -> None:
    """
    Set outcome (1=correct, 0=wrong) and resolved_at for a prediction.
    Optionally store start_close and end_close for ML and Resolution detail in Advanced.
    Idempotent: only call when resolved_at IS NULL.
    """
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE tracked_predictions SET outcome = ?, resolved_at = ?, start_close = ?, end_close = ? WHERE id = ?",
            (outcome, resolved_at, start_close, end_close, prediction_id),
        )
        conn.commit()
    finally:
        conn.close()


def list_predictions_past_due_unresolved() -> List[dict]:
    """
    Return predictions where end_date <= today and resolved_at IS NULL.
    Used to run resolution on app start and Refresh. We include end_date = today
    so that on the last day we attempt resolution (if price data exists); otherwise
    the card would show "0 days left" but not "Resolved" until the next day.
    """
    today = datetime.utcnow().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        cur = conn.execute(
            f"SELECT {_TRACKED_PREDICTIONS_SELECT} FROM tracked_predictions "
            "WHERE end_date <= ? AND (resolved_at IS NULL OR resolved_at = '') ORDER BY id",
            (today,),
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def list_resolved_with_strike() -> List[dict]:
    """
    Return resolved predictions that have suggested_strike and end_close (for recomputing outcome).
    Each row: id, recommendation, suggested_strike, end_close, outcome.
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT id, recommendation, suggested_strike, end_close, outcome FROM tracked_predictions "
            "WHERE resolved_at IS NOT NULL AND resolved_at != '' "
            "AND suggested_strike IS NOT NULL AND suggested_strike > 0 AND end_close IS NOT NULL"
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def update_prediction_outcome(prediction_id: int, outcome: int) -> None:
    """Update only the outcome (1=correct, 0=wrong) for a resolved prediction. Used when recomputing."""
    conn = get_connection()
    try:
        conn.execute("UPDATE tracked_predictions SET outcome = ? WHERE id = ?", (outcome, prediction_id))
        conn.commit()
    finally:
        conn.close()


def get_accuracy_stats(source: Optional[str] = None) -> dict:
    """
    Return accuracy stats from resolved predictions (for analytics).

    Args:
        source: If "best_trade", only include predictions with source='best_trade'.
                If "manual", only include source='manual'. If None, include all (backward compatible).

    Returns:
        Dict with keys: total_resolved, correct, accuracy_pct, by_symbol, by_horizon.
        by_symbol / by_horizon: { key: { "total": n, "correct": m, "pct": float } }.
    """
    conn = get_connection()
    try:
        sql = (
            "SELECT symbol, horizon, outcome FROM tracked_predictions "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL"
        )
        params: tuple = ()
        if source is not None:
            sql += " AND source = ?"
            params = (source,)
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()

    total = len(rows)
    correct = sum(1 for r in rows if r[2] == 1)
    by_symbol: dict = {}
    by_horizon: dict = {}
    for symbol, horizon, outcome in rows:
        by_symbol.setdefault(symbol, {"total": 0, "correct": 0})
        by_symbol[symbol]["total"] += 1
        by_symbol[symbol]["correct"] += 1 if outcome == 1 else 0
        by_horizon.setdefault(horizon or "—", {"total": 0, "correct": 0})
        by_horizon[horizon or "—"]["total"] += 1
        by_horizon[horizon or "—"]["correct"] += 1 if outcome == 1 else 0

    def pct(c, t):
        return round(100.0 * c / t, 1) if t else 0

    return {
        "total_resolved": total,
        "correct": correct,
        "accuracy_pct": pct(correct, total),
        "by_symbol": {k: {"total": v["total"], "correct": v["correct"], "pct": pct(v["correct"], v["total"])} for k, v in by_symbol.items()},
        "by_horizon": {k: {"total": v["total"], "correct": v["correct"], "pct": pct(v["correct"], v["total"])} for k, v in by_horizon.items()},
    }


def get_accuracy_stats_strike(source: Optional[str] = None) -> dict:
    """
    Return accuracy stats for resolved predictions that have suggested_strike set (strike hit %).
    Same shape as get_accuracy_stats. Used for Analytics "Strike hit %" metric. See HANDOFF-STRIKE.

    Args:
        source: If "best_trade", only predictions with source='best_trade'. If "manual", only manual. If None, all.

    Returns:
        Dict with keys: total_resolved, correct, accuracy_pct, by_symbol, by_horizon.
    """
    conn = get_connection()
    try:
        sql = (
            "SELECT symbol, horizon, outcome FROM tracked_predictions "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL AND suggested_strike IS NOT NULL AND suggested_strike > 0"
        )
        params: tuple = ()
        if source is not None:
            sql += " AND source = ?"
            params = (source,)
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()

    total = len(rows)
    correct = sum(1 for r in rows if r[2] == 1)
    by_symbol: dict = {}
    by_horizon: dict = {}
    for symbol, horizon, outcome in rows:
        by_symbol.setdefault(symbol, {"total": 0, "correct": 0})
        by_symbol[symbol]["total"] += 1
        by_symbol[symbol]["correct"] += 1 if outcome == 1 else 0
        by_horizon.setdefault(horizon or "—", {"total": 0, "correct": 0})
        by_horizon[horizon or "—"]["total"] += 1
        by_horizon[horizon or "—"]["correct"] += 1 if outcome == 1 else 0

    def pct(c, t):
        return round(100.0 * c / t, 1) if t else 0

    return {
        "total_resolved": total,
        "correct": correct,
        "accuracy_pct": pct(correct, total),
        "by_symbol": {k: {"total": v["total"], "correct": v["correct"], "pct": pct(v["correct"], v["total"])} for k, v in by_symbol.items()},
        "by_horizon": {k: {"total": v["total"], "correct": v["correct"], "pct": pct(v["correct"], v["total"])} for k, v in by_horizon.items()},
    }


def get_accuracy_series(
    start_date: str,
    end_date: str,
    source: Optional[str] = None,
) -> List[dict]:
    """
    Return cumulative accuracy as of each date in [start_date, end_date].
    Each point uses only resolved predictions with end_date < that date (point-in-time).
    Used for the accuracy-over-time chart. See ACCURACY-OVER-TIME-PLAN.md.

    Args:
        start_date, end_date: Inclusive date range (YYYY-MM-DD).
        source: If "best_trade", only predictions with source='best_trade'. If None, all.

    Returns:
        List of {"date": str, "accuracy_pct": float, "total_resolved": int, "correct": int}.
        Points with total_resolved == 0 are omitted.
    """
    conn = get_connection()
    try:
        sql = (
            "SELECT end_date, outcome FROM tracked_predictions "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL AND end_date IS NOT NULL"
        )
        params: list = []
        if source is not None:
            sql += " AND source = ?"
            params.append(source)
        cur = conn.execute(sql, tuple(params))
        rows = cur.fetchall()
    finally:
        conn.close()

    # Sort by end_date so we can compute cumulative counts per date
    sorted_rows = sorted((r[0], r[1]) for r in rows if r[0])
    if not sorted_rows:
        return []

    # Build list of calendar dates in range
    start = datetime.strptime(start_date[:10], "%Y-%m-%d").date()
    end_d = datetime.strptime(end_date[:10], "%Y-%m-%d").date()
    dates = []
    d = start
    while d <= end_d:
        dates.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)

    # For each date, cumulative counts: rows with end_date <= date (include resolutions that ended on this day)
    result = []
    idx = 0
    total = 0
    correct = 0
    for date_str in dates:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        while idx < len(sorted_rows):
            row_date_str = sorted_rows[idx][0][:10]
            row_date = datetime.strptime(row_date_str, "%Y-%m-%d").date()
            if row_date > date_obj:
                break
            total += 1
            if sorted_rows[idx][1] == 1:
                correct += 1
            idx += 1
        if total > 0:
            pct = round(100.0 * correct / total, 1)
            result.append({
                "date": date_str,
                "accuracy_pct": pct,
                "total_resolved": total,
                "correct": correct,
            })
    return result


def get_accuracy_series_log(
    start_date: str,
    end_date: str,
    exclude_excluded: bool = True,
) -> List[dict]:
    """
    Return cumulative accuracy as of each date from best_trade_log (all Best Trade suggestions).
    Same semantics as get_accuracy_series but for best_trade_log. Used for Best Trade Performance widget.
    """
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = (
            "SELECT end_date, outcome FROM best_trade_log "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL AND end_date IS NOT NULL"
        )
        if exclude_excluded:
            sql += " AND excluded_from_training = 0"
        cur = conn.execute(sql)
        rows = cur.fetchall()
    finally:
        conn.close()

    sorted_rows = sorted((r[0], r[1]) for r in rows if r[0])
    if not sorted_rows:
        return []

    start = datetime.strptime(start_date[:10], "%Y-%m-%d").date()
    end_d = datetime.strptime(end_date[:10], "%Y-%m-%d").date()
    dates = []
    d = start
    while d <= end_d:
        dates.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)

    # Include rows with end_date <= date so resolutions that ended today appear on today's point
    result = []
    idx = 0
    total = 0
    correct = 0
    for date_str in dates:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        while idx < len(sorted_rows):
            row_date_str = sorted_rows[idx][0][:10]
            row_date = datetime.strptime(row_date_str, "%Y-%m-%d").date()
            if row_date > date_obj:
                break
            total += 1
            if sorted_rows[idx][1] == 1:
                correct += 1
            idx += 1
        if total > 0:
            pct = round(100.0 * correct / total, 1)
            result.append({
                "date": date_str,
                "accuracy_pct": pct,
                "total_resolved": total,
                "correct": correct,
            })
    return result


def _accuracy_ratio(
    source: Optional[str] = None,
    as_of_date: Optional[str] = None,
    symbol: Optional[str] = None,
    horizon: Optional[str] = None,
) -> float:
    """
    Return correct/total for resolved predictions as a float in [0, 1].
    Uses only rows with end_date < as_of_date when as_of_date is set (point-in-time).
    Returns 0.5 when there are no matching rows (no history). Used by Phase D/D+.
    """
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = (
            "SELECT outcome FROM tracked_predictions "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL"
        )
        params: list = []
        if source is not None:
            sql += " AND source = ?"
            params.append(source)
        if as_of_date is not None:
            sql += " AND end_date < ?"
            params.append(as_of_date)
        if symbol is not None:
            sql += " AND symbol = ?"
            params.append(symbol)
        if horizon is not None:
            sql += " AND horizon = ?"
            params.append(horizon)
        cur = conn.execute(sql, tuple(params))
        rows = cur.fetchall()
    finally:
        conn.close()
    if not rows:
        return 0.5
    total = len(rows)
    correct = sum(1 for r in rows if r[0] == 1)
    return correct / total


def get_accuracy_global(
    as_of_date: Optional[str] = None,
    source: Optional[str] = None,
) -> float:
    """
    Global accuracy (all resolved or filtered by source) as float in [0, 1].
    When as_of_date is set, only resolutions with end_date < as_of_date (point-in-time).
    Returns 0.5 when no history. Phase D/D+. See HANDOFF-SELF-IMPROVING.
    """
    return _accuracy_ratio(source=source, as_of_date=as_of_date)


def get_accuracy_for_symbol(
    symbol: str,
    as_of_date: Optional[str] = None,
    source: Optional[str] = None,
) -> float:
    """
    Per-symbol accuracy as float in [0, 1]. Point-in-time when as_of_date set.
    Returns 0.5 when no history. Phase D/D+.
    """
    if not (symbol or "").strip():
        return 0.5
    return _accuracy_ratio(
        symbol=(symbol or "").strip().upper(),
        as_of_date=as_of_date,
        source=source,
    )


def get_accuracy_for_symbol_horizon(
    symbol: str,
    horizon: str,
    as_of_date: Optional[str] = None,
    source: Optional[str] = None,
) -> float:
    """
    Per-symbol, per-horizon accuracy as float in [0, 1]. Point-in-time when as_of_date set.
    Returns 0.5 when no history. Phase D/D+.
    """
    if not (symbol or "").strip():
        return 0.5
    return _accuracy_ratio(
        symbol=(symbol or "").strip().upper(),
        horizon=horizon or "1mo",
        as_of_date=as_of_date,
        source=source,
    )


def list_resolved_for_training(feature_set_version: Optional[str] = None) -> List[dict]:
    """
    Return resolved predictions for Phase D+ training (learn from each outcome).

    Each row has: symbol, horizon, created_at, features_json, outcome, feature_set_version.
    Filter: resolved_at IS NOT NULL, outcome IS NOT NULL.
    If feature_set_version is set, only rows with that version are returned; otherwise all resolved.

    Returns:
        List of dicts with keys symbol, horizon, created_at, features_json, outcome, feature_set_version.
    """
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = (
            "SELECT symbol, horizon, created_at, features_json, outcome, feature_set_version "
            "FROM tracked_predictions "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL AND features_json IS NOT NULL"
        )
        params: tuple = ()
        if feature_set_version is not None:
            sql += " AND feature_set_version = ?"
            params = (feature_set_version,)
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()
    return [
        {
            "symbol": r[0],
            "horizon": r[1] or "1mo",
            "created_at": r[2],
            "features_json": r[3],
            "outcome": r[4],
            "feature_set_version": r[5],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Best Trade full log (PROPOSAL-BEST-TRADE-FULL-LOG.md)
# ---------------------------------------------------------------------------


def upsert_best_trade_log_row(
    symbol: str,
    horizon: str,
    created_at: str,
    recommendation: str,
    confidence: float,
    end_date: str,
    features_json: Optional[str],
    feature_set_version: Optional[str],
    starting_price: Optional[float],
    suggested_strike: Optional[float],
) -> None:
    """
    Insert or replace one row in best_trade_log. One-per-day per (symbol, horizon):
    if a row exists for (symbol, horizon, date(created_at)), update it (preserve excluded_from_training;
    clear resolved_at/outcome/start_close/end_close). Else insert. Set excluded_from_training=0 on insert.
    """
    conn = get_connection()
    try:
        ensure_schema(conn)
        # created_at may be full timestamp; date(created_at) in SQLite gives YYYY-MM-DD
        cur = conn.execute(
            "SELECT id FROM best_trade_log WHERE symbol = ? AND horizon = ? AND date(created_at) = date(?)",
            (symbol.strip().upper(), horizon, created_at),
        )
        row = cur.fetchone()
        if row:
            log_id = row[0]
            conn.execute(
                """UPDATE best_trade_log SET
                   recommendation = ?, confidence = ?, created_at = ?, end_date = ?,
                   features_json = ?, feature_set_version = ?, starting_price = ?, suggested_strike = ?,
                   resolved_at = NULL, outcome = NULL, start_close = NULL, end_close = NULL
                   WHERE id = ?""",
                (
                    recommendation.lower(),
                    confidence,
                    created_at,
                    end_date,
                    features_json,
                    feature_set_version,
                    starting_price,
                    suggested_strike,
                    log_id,
                ),
            )
        else:
            conn.execute(
                """INSERT INTO best_trade_log
                   (symbol, recommendation, confidence, created_at, end_date, horizon,
                    features_json, feature_set_version, starting_price, suggested_strike, excluded_from_training)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
                (
                    symbol.strip().upper(),
                    recommendation.lower(),
                    confidence,
                    created_at,
                    end_date,
                    horizon,
                    features_json,
                    feature_set_version,
                    starting_price,
                    suggested_strike,
                ),
            )
        conn.commit()
    finally:
        conn.close()


def list_best_trade_log(
    limit: int = 50,
    offset: int = 0,
    include_excluded: bool = True,
    symbol: Optional[str] = None,
    horizon: Optional[str] = None,
    direction: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
) -> List[dict]:
    """Return log rows for modal (paginated). Filters: symbol (case-insensitive), horizon, direction (call/put).
    sort_by: ticker | days_left | timeframe | confidence | created_at. sort_dir: asc | desc."""
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = (
            "SELECT id, symbol, horizon, recommendation, confidence, created_at, end_date, "
            "resolved_at, outcome, start_close, end_close, excluded_from_training, "
            "features_json, feature_set_version, starting_price, suggested_strike "
            "FROM best_trade_log "
        )
        conditions = []
        params: List[object] = []
        if not include_excluded:
            conditions.append("excluded_from_training = 0")
        if symbol and symbol.strip():
            conditions.append("LOWER(TRIM(symbol)) = LOWER(TRIM(?))")
            params.append(symbol.strip())
        if horizon and horizon.strip():
            conditions.append("horizon = ?")
            params.append(horizon.strip())
        if direction and direction.strip():
            conditions.append("LOWER(TRIM(recommendation)) = LOWER(TRIM(?))")
            params.append(direction.strip())
        if conditions:
            sql += "WHERE " + " AND ".join(conditions) + " "
        order_col = {
            "ticker": "symbol",
            "days_left": "end_date",
            "timeframe": "horizon",
            "confidence": "confidence",
            "date": "created_at",
        }.get(sort_by, "created_at")
        dir_sql = "DESC" if (sort_dir or "desc").lower() == "desc" else "ASC"
        sql += f"ORDER BY {order_col} {dir_sql}, id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
        keys = [
            "id", "symbol", "horizon", "recommendation", "confidence", "created_at", "end_date",
            "resolved_at", "outcome", "start_close", "end_close", "excluded_from_training",
            "features_json", "feature_set_version", "starting_price", "suggested_strike",
        ]
        return [dict(zip(keys, r)) for r in rows]
    finally:
        conn.close()


def list_best_trade_log_tickers(include_excluded: bool = True) -> List[str]:
    """Return distinct symbols from best_trade_log (for dropdown). Sorted A–Z."""
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = "SELECT DISTINCT symbol FROM best_trade_log"
        if not include_excluded:
            sql += " WHERE excluded_from_training = 0"
        sql += " ORDER BY symbol ASC"
        cur = conn.execute(sql)
        return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def count_best_trade_log(
    include_excluded: bool = True,
    symbol: Optional[str] = None,
    horizon: Optional[str] = None,
    direction: Optional[str] = None,
) -> int:
    """Total count of log rows (for pagination). Uses same filters as list_best_trade_log."""
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = "SELECT COUNT(*) FROM best_trade_log"
        conditions = []
        params: List[object] = []
        if not include_excluded:
            conditions.append("excluded_from_training = 0")
        if symbol and symbol.strip():
            conditions.append("LOWER(TRIM(symbol)) = LOWER(TRIM(?))")
            params.append(symbol.strip())
        if horizon and horizon.strip():
            conditions.append("horizon = ?")
            params.append(horizon.strip())
        if direction and direction.strip():
            conditions.append("LOWER(TRIM(recommendation)) = LOWER(TRIM(?))")
            params.append(direction.strip())
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        cur = conn.execute(sql, params) if params else conn.execute(sql)
        return cur.fetchone()[0]
    finally:
        conn.close()


def set_log_entry_excluded(log_id: int, excluded: bool) -> None:
    """Set excluded_from_training = 1 or 0 for a log row."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE best_trade_log SET excluded_from_training = ? WHERE id = ?",
            (1 if excluded else 0, log_id),
        )
        conn.commit()
    finally:
        conn.close()


def delete_best_trade_log_entry(log_id: int) -> None:
    """Permanently remove a best_trade_log row by id (same behavior as delete_tracked_prediction for Archive)."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM best_trade_log WHERE id = ?", (log_id,))
        conn.commit()
    finally:
        conn.close()


def list_past_due_unresolved_log() -> List[dict]:
    """Return log rows where end_date <= today and resolved_at IS NULL (for resolution at startup/Refresh)."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        ensure_schema(conn)
        cur = conn.execute(
            """SELECT id, symbol, horizon, recommendation, created_at, end_date, suggested_strike, starting_price
               FROM best_trade_log
               WHERE end_date <= ? AND (resolved_at IS NULL OR resolved_at = '')
               ORDER BY id""",
            (today,),
        )
        rows = cur.fetchall()
        keys = ["id", "symbol", "horizon", "recommendation", "created_at", "end_date", "suggested_strike", "starting_price"]
        return [dict(zip(keys, r)) for r in rows]
    finally:
        conn.close()


def resolve_log_entry(
    log_id: int,
    outcome: int,
    resolved_at: str,
    start_close: Optional[float] = None,
    end_close: Optional[float] = None,
) -> None:
    """Set outcome and resolved_at for a log row (and optionally start_close, end_close)."""
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE best_trade_log SET outcome = ?, resolved_at = ?, start_close = ?, end_close = ? WHERE id = ?",
            (outcome, resolved_at, start_close, end_close, log_id),
        )
        conn.commit()
    finally:
        conn.close()


def get_accuracy_stats_log(exclude_excluded: bool = True) -> dict:
    """
    Return accuracy stats from best_trade_log (same shape as get_accuracy_stats).
    When exclude_excluded=True, only rows with excluded_from_training=0.
    """
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = (
            "SELECT symbol, horizon, outcome FROM best_trade_log "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL"
        )
        if exclude_excluded:
            sql += " AND excluded_from_training = 0"
        cur = conn.execute(sql)
        rows = cur.fetchall()
    finally:
        conn.close()

    total = len(rows)
    correct = sum(1 for r in rows if r[2] == 1)
    by_symbol: dict = {}
    by_horizon: dict = {}
    for symbol, horizon, outcome in rows:
        by_symbol.setdefault(symbol, {"total": 0, "correct": 0})
        by_symbol[symbol]["total"] += 1
        by_symbol[symbol]["correct"] += 1 if outcome == 1 else 0
        by_horizon.setdefault(horizon or "—", {"total": 0, "correct": 0})
        by_horizon[horizon or "—"]["total"] += 1
        by_horizon[horizon or "—"]["correct"] += 1 if outcome == 1 else 0

    def pct(c, t):
        return round(100.0 * c / t, 1) if t else 0

    return {
        "total_resolved": total,
        "correct": correct,
        "accuracy_pct": pct(correct, total),
        "by_symbol": {k: {"total": v["total"], "correct": v["correct"], "pct": pct(v["correct"], v["total"])} for k, v in by_symbol.items()},
        "by_horizon": {k: {"total": v["total"], "correct": v["correct"], "pct": pct(v["correct"], v["total"])} for k, v in by_horizon.items()},
    }


def list_resolved_from_log_for_training(feature_set_version: Optional[str] = None) -> List[dict]:
    """
    Return resolved log rows for Phase D+ training (same shape as list_resolved_for_training).
    Filter: resolved_at IS NOT NULL, outcome IS NOT NULL, features_json IS NOT NULL, excluded_from_training = 0.
    """
    conn = get_connection()
    try:
        ensure_schema(conn)
        sql = (
            "SELECT symbol, horizon, created_at, features_json, outcome, feature_set_version "
            "FROM best_trade_log "
            "WHERE resolved_at IS NOT NULL AND outcome IS NOT NULL AND features_json IS NOT NULL AND excluded_from_training = 0"
        )
        params: tuple = ()
        if feature_set_version is not None:
            sql += " AND feature_set_version = ?"
            params = (feature_set_version,)
        cur = conn.execute(sql, params)
        rows = cur.fetchall()
    finally:
        conn.close()
    return [
        {
            "symbol": r[0],
            "horizon": r[1] or "1mo",
            "created_at": r[2],
            "features_json": r[3],
            "outcome": r[4],
            "feature_set_version": r[5],
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Symbol watchlist (Best Trade tab)
# ---------------------------------------------------------------------------


def list_watchlist_symbols() -> List[str]:
    """Return all symbols in the Best Trade watchlist, in no particular order."""
    conn = get_connection()
    try:
        cur = conn.execute("SELECT symbol FROM symbol_watchlist ORDER BY symbol")
        return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def add_watchlist_symbol(symbol: str) -> None:
    """Add a symbol to the watchlist. Normalizes to uppercase/stripped. Raises if duplicate."""
    sym = (symbol or "").strip().upper()
    if not sym:
        raise ValueError("Symbol is empty")
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO symbol_watchlist (symbol, created_at) VALUES (?, ?)",
            (sym, datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        raise ValueError(f"Symbol {sym} is already in the watchlist")
    finally:
        conn.close()


def remove_watchlist_symbol(symbol: str) -> bool:
    """Remove a symbol from the watchlist. Returns True if a row was deleted."""
    sym = (symbol or "").strip().upper()
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM symbol_watchlist WHERE symbol = ?", (sym,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def has_best_trade_run_today() -> bool:
    """True if any prediction with source='best_trade' was created today (UTC). No longer used by Best Trade UI (preview + Track flow has no run limit). Kept for possible future use."""
    today = datetime.utcnow().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT 1 FROM tracked_predictions WHERE source = 'best_trade' AND date(created_at) = ? LIMIT 1",
            (today,),
        )
        return cur.fetchone() is not None
    finally:
        conn.close()


def get_last_best_trade_predictions(limit: int = 3) -> List[dict]:
    """
    Return the most recent best_trade predictions (by created_at DESC), up to limit.
    Best Trade UI now uses preview + sessionStorage for the suggestion grid; GET /api/best-prediction/latest
    returns dashboard only (rows=[]). This helper remains for other callers if needed.
    Same row shape as list_tracked_predictions.
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            f"SELECT {_TRACKED_PREDICTIONS_SELECT} FROM tracked_predictions "
            "WHERE source = 'best_trade' ORDER BY created_at DESC, id ASC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        conn.close()


def count_best_trade_predictions() -> int:
    """Total count of predictions with source='best_trade' (active + archived). For dashboard."""
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT COUNT(*) FROM tracked_predictions WHERE source = 'best_trade'"
        )
        return cur.fetchone()[0]
    finally:
        conn.close()


def get_prediction_snapshots_by_day(prediction_id: int) -> List[dict]:
    """
    Return daily aggregates: one row per *local* calendar day with avg confidence,
    (when present) features and suggested_strike from the first snapshot of that day.
    Timestamps are stored in UTC; we group by the user's local date so the graph
    doesn't show an extra "tomorrow" point when it's still today locally.
    Each row: day (YYYY-MM-DD), avg_confidence, features_json?, feature_set_version?, suggested_strike?.
    Ordered by day ascending.
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            SELECT timestamp, confidence, features_json, feature_set_version, suggested_strike
            FROM prediction_snapshots
            WHERE prediction_id = ?
            ORDER BY timestamp ASC
            """,
            (prediction_id,),
        )
        rows = cur.fetchall()
    finally:
        conn.close()

    # Group by local calendar day; keep first snapshot's features and suggested_strike per day
    by_day: dict[str, dict] = {}
    for row in rows:
        ts_str, confidence = row[0], row[1]
        features_json = row[2] if len(row) > 2 else None
        feature_set_version = row[3] if len(row) > 3 else None
        suggested_strike = row[4] if len(row) > 4 else None
        try:
            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            local_date = dt.astimezone().date().isoformat()
            if local_date not in by_day:
                by_day[local_date] = {
                    "confidences": [],
                    "features_json": features_json,
                    "feature_set_version": feature_set_version,
                    "suggested_strike": suggested_strike,
                }
            by_day[local_date]["confidences"].append(confidence)
        except (ValueError, TypeError):
            continue
    return [
        {
            "day": day,
            "avg_confidence": sum(data["confidences"]) / len(data["confidences"]),
            "features_json": data.get("features_json"),
            "feature_set_version": data.get("feature_set_version"),
            "suggested_strike": data.get("suggested_strike"),
        }
        for day in sorted(by_day.keys())
        for data in [by_day[day]]
    ]


def update_snapshot_suggested_strike_for_day(
    prediction_id: int,
    day_str: str,
    suggested_strike: float,
) -> bool:
    """
    Set suggested_strike on the first snapshot (by timestamp) for this prediction and local calendar day.
    Used when backfilling strike for days that already have a snapshot with null suggested_strike.
    Returns True if a row was updated.
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            "SELECT id, timestamp FROM prediction_snapshots WHERE prediction_id = ? ORDER BY timestamp ASC",
            (prediction_id,),
        )
        rows = cur.fetchall()
        for row in rows:
            snap_id = row[0]
            ts_str = row[1]
            try:
                dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                local_date = dt.astimezone().date().isoformat()
                if local_date == day_str:
                    conn.execute(
                        "UPDATE prediction_snapshots SET suggested_strike = ? WHERE id = ?",
                        (suggested_strike, snap_id),
                    )
                    conn.commit()
                    return True
            except (ValueError, TypeError):
                continue
        return False
    finally:
        conn.close()
