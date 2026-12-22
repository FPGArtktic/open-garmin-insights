"""HTTP endpoints for the Garmin Connect login and sync.

Thin, like every router here: signing in is ``garmin.auth``, syncing ``garmin.sync``, running it
in the background ``jobs`` and running it by itself ``garmin.schedule``. In offline mode every
endpoint that would reach Garmin answers ``garmin_offline`` before anything is built. See
docs/adr/0020-garmin-connect-sync.md.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import logging
from typing import Any

from fastapi import APIRouter, FastAPI, HTTPException, Request

from ..analytics.trend import local_today
from ..garmin import auth, sync
from ..jobs import Job, JobBoard, JobBusyError, JobSnapshot
from .deps import DatabaseDep, SettingsDep
from .schemas import (
    GarminCredentials,
    GarminSecondFactor,
    GarminSignIn,
    GarminStatus,
    GarminStream,
    JobState,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/garmin", tags=["garmin"])

#: The HTTP status that goes with each code; the code is what the interface translates.
_STATUS = {
    auth.OFFLINE: 409,
    auth.NOT_CONNECTED: 409,
    auth.AUTH_REJECTED: 401,
    auth.MFA_REJECTED: 401,
    auth.MFA_EXPIRED: 410,
    auth.RATE_LIMITED: 429,
    auth.UNREACHABLE: 502,
    auth.NOT_FOUND: 502,
}


def _refuse(error: auth.GarminError) -> HTTPException:
    return HTTPException(status_code=_STATUS.get(error.code, 502), detail=error.code)


def _offline_now(app: FastAPI) -> auth.OfflineCheck:
    """Read live, so switching offline mode on reaches a sync that is already running."""
    return lambda: bool(app.state.settings.offline)


def _board(request: Request) -> JobBoard:
    return request.app.state.jobs  # type: ignore[no-any-return]


def _wake_schedule(app: FastAPI) -> None:
    schedule = getattr(app.state, "garmin_schedule", None)
    if schedule is not None:
        schedule.wake()


def begin_sync(app: FastAPI) -> JobSnapshot:
    """Start one sync on the board. What "Sync now" and the schedule both call."""
    state = app.state

    def work(job: Job) -> dict[str, Any]:
        settings = state.settings
        return sync.sync_now(
            state.database,
            offline=_offline_now(app),
            today=local_today(settings.timezone),
            backfill_days=settings.backfill_days,
            time_zone=settings.timezone,
            factory=state.garmin_factory,
            job=job,
        )

    return state.jobs.start(sync.JOB_KIND, work)


def next_due(app: FastAPI) -> dt.datetime | None:
    settings = app.state.settings
    return sync.due_at(
        app.state.database,
        interval_hours=settings.sync_interval_hours,
        connected=auth.is_connected(),
        offline=settings.offline,
    )


def _job(snapshot: JobSnapshot | None) -> JobState | None:
    return None if snapshot is None else JobState(**snapshot.as_dict())


@router.get("")
def status(request: Request, database: DatabaseDep, settings: SettingsDep) -> GarminStatus:
    """Connected or not, how the last sync ended, when the next runs, and the one running now."""
    states = sync.read_state(database)
    account = states.get(sync.ACCOUNT)
    due = next_due(request.app)
    return GarminStatus(
        connected=auth.is_connected(),
        offline=settings.offline,
        waiting_for_code=request.app.state.garmin_logins.waiting(),
        state=account.last_status if account and account.last_status else "never",  # type: ignore[arg-type]
        code=account.last_error_code if account else None,
        last_run_at=account.last_run_at if account else None,
        # Due in the past means due now: the schedule's "now" for an account that never ran is the
        # earliest instant there is, which no screen should print.
        next_due=None if due is None else max(due, dt.datetime.now(dt.UTC)),
        interval_hours=settings.sync_interval_hours,
        backfill_days=settings.backfill_days,
        streams=[
            GarminStream(
                stream=name,  # type: ignore[arg-type]
                through=states[name].last_synced_through if name in states else None,
                last_run_at=states[name].last_run_at if name in states else None,
            )
            for name in sync.STREAMS
        ],
        job=_job(_board(request).latest(sync.JOB_KIND)),
    )


def _signed_in(request: Request, database: DatabaseDep) -> None:
    """A new login clears a refused one and starts the first sync at once.

    Started here rather than left to the schedule, so the answer that says "signed in" is also
    one after which the status already shows the sync running. Left to the schedule, a panel that
    read the status a moment too early offered "Sync now" for a sync about to start, and the click
    was refused as ``job_running``.
    """
    sync.forget_account_state(database)
    # A sync is running already, or the application is stopping: either will do.
    with contextlib.suppress(JobBusyError):
        begin_sync(request.app)
    _wake_schedule(request.app)


@router.post("/login")
def login(body: GarminCredentials, request: Request, database: DatabaseDep) -> GarminSignIn:
    """Sign in. The password is handed to the library and to nothing else."""
    logins: auth.Logins = request.app.state.garmin_logins
    try:
        waiting = logins.begin(
            body.email,
            body.password,
            offline=_offline_now(request.app),
            factory=request.app.state.garmin_factory,
        )
    except auth.GarminError as error:
        raise _refuse(error) from None
    if waiting is not None:
        return GarminSignIn(second_factor=True, login=waiting)
    _signed_in(request, database)
    return GarminSignIn(second_factor=False)


@router.post("/login/code")
def second_factor(
    body: GarminSecondFactor, request: Request, database: DatabaseDep
) -> GarminSignIn:
    """Finish a sign-in with the code Garmin sent. A wrong code ends it; the user starts again."""
    logins: auth.Logins = request.app.state.garmin_logins
    try:
        logins.finish(
            body.login,
            body.code,
            offline=_offline_now(request.app),
            factory=request.app.state.garmin_factory,
        )
    except auth.GarminError as error:
        raise _refuse(error) from None
    _signed_in(request, database)
    return GarminSignIn(second_factor=False)


@router.post("/logout")
def logout(request: Request, database: DatabaseDep, settings: SettingsDep) -> GarminStatus:
    """Forget the tokens here. Everything already imported stays."""
    _board(request).cancel(sync.JOB_KIND)
    request.app.state.garmin_logins.cancel()
    auth.forget_tokens()
    sync.forget_account_state(database)
    _wake_schedule(request.app)
    return status(request, database, settings)


@router.post("/sync", status_code=202)
def sync_now(request: Request, settings: SettingsDep) -> JobState:
    """Start a sync now. Refused here, not on the stream, when it could not even begin."""
    if settings.offline:
        raise HTTPException(status_code=409, detail=auth.OFFLINE)
    if not auth.is_connected():
        raise HTTPException(status_code=409, detail=auth.NOT_CONNECTED)
    try:
        snapshot = begin_sync(request.app)
    except JobBusyError as error:
        code = "shutting_down" if error.holder == "shutdown" else "job_running"
        raise HTTPException(status_code=409, detail=code) from None
    return JobState(**snapshot.as_dict())


@router.post("/sync/cancel")
def cancel(request: Request) -> JobState:
    """Stops at the next request to Garmin. Every day already stored stays."""
    snapshot = _board(request).cancel(sync.JOB_KIND)
    if snapshot is None:
        raise HTTPException(status_code=409, detail="no_sync_running")
    return JobState(**snapshot.as_dict())
