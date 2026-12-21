"""Analysis over the stored data.

Everything here returns plain data with units in the key names, so ``api/`` and
``mcp_server.py`` can both call it and never disagree about a number.
"""

from .recovery import (
    MINIMUM_DAYS_FOR_A_TREND,
    RECOVERY_METRICS,
    latest_recovery,
    local_today,
    recovery_trend,
)

__all__ = [
    "MINIMUM_DAYS_FOR_A_TREND",
    "RECOVERY_METRICS",
    "latest_recovery",
    "local_today",
    "recovery_trend",
]
