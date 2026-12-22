"""HTTP endpoint for the energy balance: eaten against burned, one day at a time.

Thin, like every router here: the rules live in ``analytics.balance``, so this screen, the
assistant and an external MCP client cannot disagree about which days have a balance.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from ..analytics import daily_balance, local_today
from ..analytics.trend import MAXIMUM_WINDOW_DAYS
from .deps import DatabaseDep, SettingsDep
from .schemas import BalanceResponse

router = APIRouter(prefix="/api", tags=["nutrition"])

#: A week: long enough to see a pattern of days, short enough to read as a table.
DEFAULT_DAYS = 7


@router.get("/balance", summary="Energy eaten against energy burned, day by day")
def read_balance(
    database: DatabaseDep,
    settings: SettingsDep,
    days: Annotated[int, Query(ge=1, le=MAXIMUM_WINDOW_DAYS)] = DEFAULT_DAYS,
    last: Annotated[date | None, Query()] = None,
) -> BalanceResponse:
    """*days* days ending on *last*, which defaults to the athlete's today.

    Today is counted in the athlete's own time zone, not the server's, because it decides which
    days are over: a day that is not over has both figures and no balance.
    """
    today = local_today(settings.timezone)
    answer = daily_balance(database, last=last or today, days=days, today=today)
    return BalanceResponse(today=today, **answer)
