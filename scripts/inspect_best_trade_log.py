#!/usr/bin/env python3
"""
Inspect best_trade_log: counts by date and optionally list symbol+horizon per date.
Run from project root: python scripts/inspect_best_trade_log.py

The "Performance (all suggestions)" count is the total number of rows in best_trade_log
(excluding excluded_from_training=1). The log has a one-per-day rule: at most one row per
(symbol, horizon, calendar date). So:
- Same day, multiple Get Best / Refresh → we UPDATE those 12 rows (count unchanged).
- New calendar day (UTC) → we INSERT 12 new rows (count +12).

So 24 → 36 usually means the UTC date rolled over between runs.
"""

import sys
from pathlib import Path

# Project root on path so we can import ai_trader
root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))

from ai_trader.db import get_connection, ensure_schema

def main():
    ensure_schema(get_connection())
    conn = get_connection()
    try:
        # Total count (excluding excluded)
        cur = conn.execute(
            "SELECT COUNT(*) FROM best_trade_log WHERE COALESCE(excluded_from_training, 0) = 0"
        )
        total = cur.fetchone()[0]
        print(f"Total log entries (excluding excluded): {total}")

        # By date
        cur = conn.execute(
            """SELECT date(created_at) AS d, COUNT(*) AS c
               FROM best_trade_log
               WHERE COALESCE(excluded_from_training, 0) = 0
               GROUP BY date(created_at)
               ORDER BY d DESC
               LIMIT 10"""
        )
        rows = cur.fetchall()
        print("\nBy calendar date (UTC):")
        for (d, c) in rows:
            print(f"  {d}: {c} suggestions")

        # Sample: last 15 rows (symbol, horizon, date)
        cur = conn.execute(
            """SELECT symbol, horizon, date(created_at), created_at
               FROM best_trade_log
               WHERE COALESCE(excluded_from_training, 0) = 0
               ORDER BY id DESC
               LIMIT 15"""
        )
        print("\nLatest 15 entries (symbol, horizon, date):")
        for (sym, h, d, full) in cur.fetchall():
            print(f"  {sym} {h}  date={d}  created_at={full}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
