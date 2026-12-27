"""HTTP endpoints for the fasting counter.

Thin, like every router here: the rules live in ``analytics.fasting``. The server's clock is the
only "now" a rule is checked against; the browser computes the running counter from
``started_at`` on its own, and nothing here counts.

Describes: this module. See ``docs/dev/api.md`` and ``docs/adr/0032-a-fasting-counter.md``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from ..analytics.fasting import (
    LARGEST_PAGE,
    FastingError,
    change_fast,
    delete_fast,
    end_fast,
    fasting_log,
    start_fast,
)
from .deps import DatabaseDep
from .schemas import Fast, FastChange, FastEnd, FastLog, FastStart

router = APIRouter(prefix="/api", tags=["fasting"])

#: The status each rule answers with. A fast that does not exist is 404; one that is in the way
#: of what was asked -- still running, already ended, overlapping -- is 409, because the request
#: is sound and the log's state refuses it; a value outside what the log takes is 422.
_STATUS = {
    "unknown_fast": 404,
    "fast_running": 409,
    "fast_already_ended": 409,
    "fast_overlaps_another": 409,
}


def _fail(error: FastingError) -> HTTPException:
    return HTTPException(status_code=_STATUS.get(error.code, 422), detail=error.code)


def _now() -> datetime:
    return datetime.now(UTC)


@router.get("/fasts", summary="The running fast and one page of the ended ones")
def read_fasts(
    database: DatabaseDep,
    limit: Annotated[int, Query(ge=1, le=LARGEST_PAGE)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> FastLog:
    log = fasting_log(database, limit=limit, offset=offset)
    return FastLog(
        running=Fast(**log["running"]) if log["running"] else None,
        ended=[Fast(**fast) for fast in log["ended"]],
        ended_total=log["ended_total"],
        limit=log["limit"],
        offset=log["offset"],
        has_fasted=log["has_fasted"],
        last_goal_hours=log["last_goal_hours"],
    )


@router.post("/fasts", status_code=201, summary="Start a fast")
def create_fast(body: FastStart, database: DatabaseDep) -> Fast:
    try:
        return Fast(
            **start_fast(
                database,
                now=_now(),
                started_at=body.started_at,
                goal_hours=body.goal_hours,
                note=body.note,
            )
        )
    except FastingError as error:
        raise _fail(error) from None


@router.post("/fasts/{fast_id}/end", summary="End the running fast")
def finish_fast(fast_id: int, body: FastEnd, database: DatabaseDep) -> Fast:
    try:
        return Fast(**end_fast(database, fast_id=fast_id, now=_now(), ended_at=body.ended_at))
    except FastingError as error:
        raise _fail(error) from None


@router.patch("/fasts/{fast_id}", summary="Correct a fast's times, goal or note")
def correct_fast(fast_id: int, body: FastChange, database: DatabaseDep) -> Fast:
    """A field left out of the body is kept. ``goal_hours`` and ``note`` sent as ``null`` clear
    them; ``started_at`` and ``ended_at`` cannot be cleared, so ``null`` keeps those too."""
    given = body.model_fields_set
    changes: dict[str, object] = {}
    if "goal_hours" in given:
        changes["goal_hours"] = body.goal_hours
    if "note" in given:
        changes["note"] = body.note
    try:
        return Fast(
            **change_fast(
                database,
                fast_id=fast_id,
                now=_now(),
                started_at=body.started_at,
                ended_at=body.ended_at,
                **changes,  # type: ignore[arg-type]
            )
        )
    except FastingError as error:
        raise _fail(error) from None


@router.delete("/fasts/{fast_id}", status_code=204, summary="Delete a fast")
def remove_fast(fast_id: int, database: DatabaseDep) -> Response:
    try:
        delete_fast(database, fast_id=fast_id)
    except FastingError as error:
        raise _fail(error) from None
    return Response(status_code=204)
