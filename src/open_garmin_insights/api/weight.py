"""HTTP endpoints for the body-weight log.

Thin, like every router here: the figures and the rules come from ``analytics.weight``,
so this screen, the assistant and an external MCP client cannot disagree about a number.

**Kilograms, always.** The unit system is a display setting, so pounds exist in the
browser and nowhere else -- not in a request, not in a response, not in the database.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from ..analytics import (
    WeightError,
    delete_weight,
    local_today,
    log_weight,
    weight_log,
    weight_trend,
)
from ..analytics.trend import MAXIMUM_WINDOW_DAYS
from .deps import DatabaseDep, SettingsDep
from .schemas import WeightEntry, WeightResponse, WeightTrend, WeightWrite

router = APIRouter(prefix="/api", tags=["weight"])

#: The default window, the same ninety days the Recovery screen uses, for the same reason: long
#: enough for a trend to mean something, short enough that this winter is not averaged into it.
DEFAULT_WINDOW_DAYS = 90


def _fail(error: WeightError) -> HTTPException:
    """The rule's own code, with the status an HTTP client can reason about.

    A figure outside the column's range is a 422: the request is well formed and its content is
    not acceptable. A day with nothing of the athlete's own to delete is a 404.
    """
    return HTTPException(
        status_code=404 if error.code == "unknown_weight_entry" else 422, detail=error.code
    )


@router.get("/weight", summary="The body-weight log and its trend")
def read_weight(
    database: DatabaseDep,
    settings: SettingsDep,
    days: Annotated[int, Query(ge=1, le=MAXIMUM_WINDOW_DAYS)] = DEFAULT_WINDOW_DAYS,
) -> WeightResponse:
    """Everything the Body weight screen draws, in one request.

    The window ends on the athlete's today, not the server's: a log counted from the machine's
    date would start and end on the wrong day for anyone whose computer sits in another zone.
    """
    today = local_today(settings.timezone)
    log = weight_log(database, days=days, today=today)
    return WeightResponse(
        today=today,
        window_days=log["window_days"],
        entries=[WeightEntry(**entry) for entry in log["entries"]],
        trend=WeightTrend(**weight_trend(database, days=days, today=today)),
    )


@router.put("/weight", summary="Record or replace the athlete's own figure for a day")
def write_weight(
    body: WeightWrite,
    database: DatabaseDep,
    settings: SettingsDep,
) -> WeightEntry:
    """A ``PUT`` and not a ``POST``, because a day holds one figure of the athlete's own.

    Sending the same day twice replaces it, which is what makes a correction possible and the
    write idempotent. It never touches a synced row: this application writes ``manual`` only.
    """
    try:
        written = log_weight(
            database,
            day=body.day,
            kg=body.kg,
            body_fat_pct=body.body_fat_pct,
            today=local_today(settings.timezone),
        )
    except WeightError as error:
        raise _fail(error) from None
    return WeightEntry(**written, editable=True, others=[])


@router.delete("/weight/{day}", summary="Remove the athlete's own figure for a day")
def remove_weight(day: date, database: DatabaseDep) -> Response:
    """Deletes the ``manual`` row only. A synced row would come back on the next sync."""
    try:
        delete_weight(database, day=day)
    except WeightError as error:
        raise _fail(error) from None
    return Response(status_code=204)
