"""
Back up the local SQLite DB and clear only prediction data (tracked_predictions + prediction_snapshots).
Watchlist (symbol_watchlist) and price_cache are left intact.
Use after schema/data changes (e.g. strike price) to avoid corruption.
Backup is written to project root as ai_trader_local_backup_YYYY-MM-DD_HHMMSS.db
"""

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

# Same path as ai_trader/db.py (ai_trader_local.db)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = _PROJECT_ROOT / "ai_trader_local.db"

# Tables to clear: only predictions (child before parent for FK). Watchlist and price_cache are left intact.
TABLES = ["prediction_snapshots", "tracked_predictions"]


def main() -> None:
    if not DB_PATH.exists():
        print(f"DB not found at {DB_PATH}; nothing to back up or clear.")
        return

    # 1) Backup
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    backup_path = _PROJECT_ROOT / f"ai_trader_local_backup_{ts}.db"
    shutil.copy2(DB_PATH, backup_path)
    print(f"Backup written: {backup_path}")

    # 2) Clear prediction tables only (watchlist and price_cache kept)
    conn = sqlite3.connect(str(DB_PATH))
    try:
        for table in TABLES:
            try:
                conn.execute(f"DELETE FROM {table}")
                n = conn.total_changes
                print(f"Cleared table {table} ({n} row(s) removed).")
            except sqlite3.OperationalError as e:
                print(f"Note: {table} — {e}")
        conn.execute("DELETE FROM sqlite_sequence")
        conn.commit()
        conn.execute("VACUUM")
        conn.commit()
        print("DB cleared and vacuumed. Schema unchanged.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
