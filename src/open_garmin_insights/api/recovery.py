"""HTTP endpoints for recovery: sleep, heart-rate variability, resting pulse, stress.

Thin, like every router here: the figures come from ``analytics.recovery``, so this
screen, the assistant and an external MCP client cannot disagree about a number.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from ..analytics import RECOVERY_METRICS, latest_recovery, local_today, recovery_trend
from ..analytics.recovery import MAXIMUM_WINDOW_DAYS
from .deps import DatabaseDep, SettingsDep
from .schemas import (
    DailySummary,
    HrvDay,
    RecoveryResponse,
    RecoveryTrend,
    SleepDay,
)

router = APIRouter(prefix="/api", tags=["recovery"])

#: The default window. Long enough that a trend means something, short enough that a change of
#: training shows up in it rather than being averaged away by last winter.
DEFAULT_WINDOW_DAYS = 90


@router.get("/recovery", summary="The newest day of each stream, and the trends")
def read_recovery(
    database: DatabaseDep,
    settings: SettingsDep,
    days: Annotated[int, Query(ge=1, le=MAXIMUM_WINDOW_DAYS)] = DEFAULT_WINDOW_DAYS,
) -> RecoveryResponse:
    """Everything the Recovery screen draws, in one request.

    One round trip rather than one per chart: the screen shows five metrics, and five requests
    for a handful of numbers each would cost more in latency than the numbers are worth.
    """
    # The window ends on the athlete's today, not the server's: see `local_today`.
    today = local_today(settings.timezone)
    latest = latest_recovery(database)
    return RecoveryResponse(
        sleep=SleepDay(**latest["sleep"]) if latest["sleep"] else None,
        hrv=HrvDay(**latest["hrv"]) if latest["hrv"] else None,
        daily=DailySummary(**latest["daily"]) if latest["daily"] else None,
        window_days=days,
        trends=[
            RecoveryTrend(**recovery_trend(database, metric, days=days, today=today))
            for metric in RECOVERY_METRICS
        ],
    )


@router.get("/recovery/{metric}", summary="One recovery metric over a window")
def read_recovery_metric(
    metric: str,
    database: DatabaseDep,
    settings: SettingsDep,
    days: Annotated[int, Query(ge=1, le=MAXIMUM_WINDOW_DAYS)] = DEFAULT_WINDOW_DAYS,
) -> RecoveryTrend:
    """One metric on its own, for a chart the user has widened or narrowed.

    An unknown metric is a 404 and not a 400: the path names a thing, and there is no such thing.
    """
    if metric not in RECOVERY_METRICS:
        raise HTTPException(status_code=404, detail="unknown_metric")
    return RecoveryTrend(
        **recovery_trend(database, metric, days=days, today=local_today(settings.timezone))
    )
