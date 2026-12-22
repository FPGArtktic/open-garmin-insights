"""Analysis over the stored data.

Everything here returns plain data with units in the key names, so ``api/`` and
``mcp_server.py`` can both call it and never disagree about a number.
"""

from . import charts, training
from .balance import BALANCE_GAPS, daily_balance
from .recovery import (
    RECOVERY_METRICS,
    latest_recovery,
    recovery_trend,
)
from .trend import MINIMUM_DAYS_FOR_A_TREND, local_today, theil_sen
from .weight import (
    WEIGHT_CODES,
    WeightError,
    delete_weight,
    log_weight,
    weight_log,
    weight_trend,
)

__all__ = [
    "BALANCE_GAPS",
    "MINIMUM_DAYS_FOR_A_TREND",
    "RECOVERY_METRICS",
    "WEIGHT_CODES",
    "WeightError",
    "charts",
    "daily_balance",
    "delete_weight",
    "latest_recovery",
    "local_today",
    "log_weight",
    "recovery_trend",
    "theil_sen",
    "training",
    "weight_log",
    "weight_trend",
]
