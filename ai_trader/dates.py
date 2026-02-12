"""
Date helpers used by app_logic and ui/table.
Kept in a separate module to avoid circular imports.
"""

import pandas as pd


def trading_days_remaining(today_str: str, end_date_str: str) -> int:
    """
    Number of trading days after today up to and including end_date (business days only).
    Used for "X trading days left" and for Today's Update (strike + model horizon mapping).
    Returns 0 if end_date <= today or on parse error.
    """
    try:
        today_ts = pd.Timestamp(today_str)
        end_ts = pd.Timestamp(end_date_str)
        if end_ts <= today_ts:
            return 0
        # Business days in (today, end_date] = from tomorrow through end_date
        start = today_ts + pd.Timedelta(days=1)
        bdays = pd.bdate_range(start=start, end=end_ts)
        return len(bdays)
    except Exception:
        return 0
