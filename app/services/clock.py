"""Application clock: timezone-aware 'now' in the configured zone.

Centralizes time so every app-generated timestamp is consistent and the zone is
swappable via one env var (TZ, default Asia/Tashkent). Storage and comparisons
stay correct because these datetimes are timezone-aware — they compare by
absolute instant regardless of which zone produced them.
"""

import datetime as dt

from ..config import TZINFO


def now() -> dt.datetime:
    """Current time as a timezone-aware datetime in the application timezone."""
    return dt.datetime.now(TZINFO)
