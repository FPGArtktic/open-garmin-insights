"""The timer that turns the backup rotation, and nothing else.

``Settings.backup_schedule`` has accepted ``off``, ``daily`` and ``weekly`` since milestone 1 and
nothing acted on it, so the application offered a schedule it did not run. This is that schedule.
``docs/adr/0014-the-backup-schedule-and-the-password.md`` settles its shape.

Five things about it are deliberate and are what the tests hold. The last four are here because
each was **measured as a defect in the first version of this module**, not because they were
foreseen:

- **It sleeps until due and wakes once.** It does not poll. The performance budget allows no
  background work except the configured sync and backup schedule, and an idle server must cost
  nothing, so ``off`` starts no task at all rather than one that wakes to find nothing to do.
- **When this computer last backed up is read from what it wrote, in the folder it is writing
  to.** A mirrored folder also holds the *other* computer's backups, and another machine's backup
  does not protect this machine's data -- but the bare marker is folder-agnostic, so pointing the
  setting at a new folder would otherwise report a backup that is not in it.
- **The settings are re-read on every pass, and a change wakes it at once.** Measured: the first
  version captured the object at start-up, so turning the schedule on did nothing until restart,
  turning it off kept it running, and storing the password a blocked schedule was waiting for
  changed nothing for up to a week.
- **A failure backs off to the interval.** Measured: a fresh install whose every write failed
  retried every twenty seconds for ever -- an export attempt three times a minute against a disk
  that is full or a folder that has gone away.
- **A write already under way is waited for on shutdown.** Cancelling the task does not stop the
  thread the export runs in, so the write is held in a future of its own and awaited. Without
  that, "cancellation is awaited" would be a claim about a thread nobody was waiting for.

**The write happens off the event loop.** ``EXPORT DATABASE`` is synchronous and takes seconds on a
real database; on the loop it would freeze every request, including the screen the user is looking
at. The database's own write lock then serialises it against a manual backup or a restore, exactly
as it serialises those against each other. Reading the keyring goes to a thread for the same
reason: an unlock prompt blocks until somebody types a password into it.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING

from .cloud import synchronised_folder
from .config import BackupSchedule, Settings
from .db import Database

if TYPE_CHECKING:  # the real import is lazy: `keyring` is heavy and may not be needed
    from .secret_store import KeyringState

logger = logging.getLogger(__name__)

#: How long each setting means.
INTERVALS: dict[BackupSchedule, dt.timedelta] = {
    "daily": dt.timedelta(days=1),
    "weekly": dt.timedelta(days=7),
}

#: A backup owed from before the machine was switched on is taken shortly after start, not at the
#: next period boundary: a laptop that is off at midnight every night would otherwise never take
#: one. Shortly, not immediately, because start-up has a two-second budget and an export does not
#: fit inside it.
GRACE = dt.timedelta(seconds=20)


#: Every code the schedule can put on its status, declared rather than searched for.
#:
#: The suite checks that each one has a sentence in both languages. It cannot find them by
#: reading this file: three arrive through `_missing_password_code`, one of those through an
#: `or` fallback, and a fourth through `BackupError.code`. A search finds the literals and
#: misses exactly the ones a reader would also miss, which is how `keyring_locked`,
#: `keyring_unavailable`, `no_password` and `unexpected_error` came to be reachable with
#: nothing to show the user. A separate test checks this set is not missing a literal either.
STATUS_CODES: frozenset[str] = frozenset(
    {
        "no_password",
        "keyring_locked",
        "keyring_unavailable",
        "backup_from_elsewhere_pending",
        "destination_unwritable",
        "unexpected_error",
    }
)


class ScheduleState(StrEnum):
    """What the schedule is doing, in terms the Data screen can say out loud."""

    #: No schedule configured.
    OFF = "off"
    #: Waiting for the next due time.
    WAITING = "waiting"
    #: A backup is being written right now.
    RUNNING = "running"
    #: Configured, but it cannot run: the folder is mirrored and no password is stored.
    NEEDS_PASSWORD = "needs_password"  # noqa: S105 - a state name, not a password
    #: Configured, but held: a backup from another computer is still being offered, and the
    #: rotation would overwrite it.
    HOLDING = "holding"
    #: Configured, but the last attempt failed. The reason is in ``detail``.
    FAILED = "failed"


@dataclass
class ScheduleStatus:
    """What the schedule last did and what it will do next, for `/api/meta` and the Data screen.

    Mutable on purpose: one object held on the application state and updated in place, so a screen
    reading it never sees a half-replaced status.
    """

    state: ScheduleState = ScheduleState.OFF
    schedule: BackupSchedule = "off"
    next_due: dt.datetime | None = None
    last_run: dt.datetime | None = None
    detail: str | None = None
    #: Error code when the last attempt failed, so the frontend translates it rather than printing
    #: a backend sentence. The backend returns codes and data, never translated prose.
    code: str | None = None
    runs: int = field(default=0)


def last_backup_written_here(folder: Path) -> dt.datetime | None:
    """When this installation last wrote a backup that is still in *folder*.

    Two tests, not one. The folder alone is the wrong answer because a mirrored folder holds the
    other computer's backups too, and another machine's backup does not protect this machine's
    data. The marker alone is the wrong answer because it records a write to *any* folder:
    measured, a user who points the setting at a new folder was told they were covered by a backup
    that had never been in it.
    """
    from .backup import newest_written_here_in

    return newest_written_here_in(folder)


def due_at(schedule: BackupSchedule, last: dt.datetime | None) -> dt.datetime | None:
    """When the next backup is owed, or ``None`` when no schedule is configured."""
    interval = INTERVALS.get(schedule)
    if interval is None:
        return None
    if last is None:
        # Nothing has ever been written here, so one is owed now.
        return dt.datetime.now(dt.UTC)
    return last + interval


def needs_a_stored_password(folder: Path) -> bool:
    """Whether writing into *folder* unattended requires a password this computer has kept.

    A mirrored folder is uploaded by a sync client, so a backup landing in it must be encrypted
    ([ADR 0011](../../docs/adr/0011-backup-encryption.md)), and nobody is present to type the
    password. An ordinary folder needs none.
    """
    return synchronised_folder(folder) is not None


def _take_one(database: Database, settings: Settings, folder: Path, password: str | None) -> str:
    """Write one scheduled backup and tidy up after it. In a worker thread, never on the loop.

    The copy carries the schedule's own label, which is what makes retention safe: measured before
    the label existed, keep-last-N treated a backup the user had made by hand as one of its own and
    deleted it.

    Pruning runs after every scheduled write, including into a mirrored folder: the rotation
    manages its own two files and `prune_backups` will not touch them, but a folder that used to
    be ordinary and has since been mirrored still holds this installation's old scheduled copies,
    and those are being uploaded.
    """
    from .backup import SCHEDULED_LABEL, prune_backups, rotate_cloud_backup, write_backup

    if password is not None:
        rotation = rotate_cloud_backup(database, settings, folder, password=password)
        name = rotation.latest.name
    else:
        name = write_backup(database, settings, folder, label=SCHEDULED_LABEL).path.name
    removed = prune_backups(folder, settings.backup_keep)
    if removed:
        logger.info("keep-last-%d removed %d old backups", settings.backup_keep, len(removed))
    return name


async def _wait(
    seconds: float,
    sleeper: Callable[[float], Awaitable[None]],
    wake: asyncio.Event | None,
) -> bool:
    """Sleep once, until due, or until somebody changes a setting -- whichever comes first.

    Returns **whether it was woken rather than due**, which the caller needs: a wake means
    "re-read and work out the due time again", never "a backup is due now". Measured on the first
    version of the wake, which returned nothing: changing the interface language called
    `set_settings`, which woke the schedule, which took a backup -- burning a keep-last-N slot, or
    rewriting `latest` in a mirrored folder, every time somebody switched to Polish.

    Never a poll loop. With no *wake* this is one ``sleep``; with one it is one ``sleep`` raced
    against one ``Event``, which is still two things parked on the loop rather than anything that
    runs.
    """
    if wake is None:
        await sleeper(seconds)
        return False

    nap = asyncio.ensure_future(sleeper(seconds))
    woken = asyncio.ensure_future(wake.wait())
    done, pending = await asyncio.wait({nap, woken}, return_when=asyncio.FIRST_COMPLETED)
    for unfinished in pending:
        unfinished.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await unfinished
    if woken in done:
        wake.clear()
        logger.debug("the backup schedule was woken by a change rather than by the clock")
    if nap in done:
        # Propagates whatever the sleeper raised, cancellation included: that is how a test stops
        # the loop, and how the real `asyncio.sleep` reports that the task is being shut down.
        nap.result()
        return False
    return True


async def run_schedule(
    database: Database,
    settings: Settings | Callable[[], Settings],
    status: ScheduleStatus,
    *,
    sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    wake: asyncio.Event | None = None,
    after_run: Callable[[], None] | None = None,
    arrived_now: Callable[[], object | None] | None = None,
    writing: Callable[[asyncio.Future[str] | None], None] | None = None,
) -> None:
    """Write a backup whenever one is due, until cancelled.

    *settings* may be the object or a callable returning it. The application passes a callable, so
    a change made in Settings is seen on the next pass instead of at the next restart.

    *sleeper* is injected so a test can turn seven days in an instant: a test that waits a week is
    a test nobody runs, exactly as `rotation.robot` already argues for the clock.

    *wake* is set by `Schedule.wake` when a setting changes, so the loop re-reads rather than
    finishing a sleep it no longer agrees with.

    *after_run* is called after each successful write. The application recomputes the "a backup
    arrived from another computer" offer there: the rotation may have just moved the file that
    offer names, and an offer naming a file whose contents are now ours is a lie.

    *arrived_now* reports what the "a backup arrived from another computer" offer currently
    names, so a run into a mirrored folder can be held while that offer stands rather than
    rotating the file out from under it.

    *writing* is handed the future of an export in flight, and ``None`` when it finishes, so
    shutdown can wait for the thread rather than for the task that was awaiting it.
    """
    from .backup import BackupError
    from .secret_store import BACKUP_PASSWORD, read

    settings_now = settings if callable(settings) else (lambda: settings)

    #: When the next attempt may happen after one that could not run. Measured on the first
    #: version: without it, a fresh install whose every write failed retried every twenty seconds
    #: for ever.
    retry_after: dt.datetime | None = None

    while True:
        current = settings_now()
        status.schedule = current.backup_schedule
        if current.backup_schedule == "off":
            status.state = ScheduleState.OFF
            status.next_due = None
            # The reason the *old* schedule could not run is not a reason this one cannot: left
            # behind, it keeps the `status.code is None` guard below from ever reporting
            # "waiting", so a schedule turned off and on again would look permanently off.
            status.code = None
            status.detail = None
            return

        folder = current.resolved_backup_dir
        interval = INTERVALS[current.backup_schedule]
        now = dt.datetime.now(dt.UTC)
        if retry_after is not None:
            when = max(retry_after, now)
            retry_after = None
        else:
            owed = due_at(current.backup_schedule, last_backup_written_here(folder))
            assert owed is not None  # "off" returned above
            when = max(owed, now + GRACE)
        status.next_due = when
        # A state that tells the user something is wrong **survives the wait**. Overwriting it
        # with "waiting" at the top of every pass would mean the Data screen almost never saw the
        # reason: a schedule blocked for want of a password spends a day waiting and a moment
        # reporting, so the user would be shown a schedule that looks healthy and never runs.
        if status.code is None:
            status.state = ScheduleState.WAITING
        woken = await _wait((when - dt.datetime.now(dt.UTC)).total_seconds(), sleeper, wake)
        if woken:
            # A setting changed, which is a reason to work the due time out again and nothing
            # else. Falling through to the write here is how changing the interface language came
            # to take a backup.
            continue

        # Re-read: a setting may have changed during a sleep that then ran its course.
        current = settings_now()
        if current.backup_schedule == "off":
            continue
        folder = current.resolved_backup_dir
        interval = INTERVALS[current.backup_schedule]

        password: str | None = None
        if needs_a_stored_password(folder):
            # In a thread: an unlock prompt blocks until somebody types into it, and on the loop
            # that would freeze every request, the Data screen included.
            stored = await asyncio.to_thread(read, BACKUP_PASSWORD)
            if stored.secret is None:
                # Not an error and not a silent redirect to the unmirrored fallback folder, which
                # would hand the user a local-only backup while the interface said cloud.
                status.state = ScheduleState.NEEDS_PASSWORD
                status.code = _missing_password_code(stored.state)
                status.detail = str(stored.state)
                logger.info(
                    "the scheduled backup needs a stored password it does not have (%s)",
                    stored.state,
                )
                retry_after = dt.datetime.now(dt.UTC) + interval
                continue
            password = stored.secret

        # After the password, deliberately. With no password stored nothing can be written,
        # so nothing is at risk and the missing password is the blocker the user has to clear
        # first; reporting the hold there would name the second problem and hide the first.
        if _would_overwrite_an_offer(folder, arrived_now):
            # Measured: with a foreign `latest` and a foreign `last-week` in the folder -- what a
            # second computer that has been running a while leaves -- one scheduled rotation
            # **destroys their newest backup**, and the offer on the Data screen is left naming
            # their older one. That offer appears at start-up and the first scheduled run is
            # twenty seconds later, so the window to act on it is twenty seconds.
            #
            # So the schedule holds, visibly, until the user accepts or dismisses. Holding costs a
            # backup that is late; writing costs the only copy another computer held.
            status.state = ScheduleState.HOLDING
            status.code = "backup_from_elsewhere_pending"
            status.detail = None
            logger.info("the scheduled backup is held: a backup from elsewhere is still offered")
            retry_after = dt.datetime.now(dt.UTC) + interval
            continue

        status.state = ScheduleState.RUNNING
        export: asyncio.Future[str] = asyncio.ensure_future(
            asyncio.to_thread(_take_one, database, current, folder, password)
        )
        if writing is not None:
            writing(export)
        try:
            # Shielded so that cancelling this task leaves the export running under its own
            # future, which shutdown then waits for. Cancelling a `to_thread` does not stop the
            # thread, so without this the archive would still be being written while the process
            # believed it had stopped.
            name = await asyncio.shield(export)
        except BackupError as error:
            status.state = ScheduleState.FAILED
            status.code = error.code
            status.detail = str(error)
            retry_after = dt.datetime.now(dt.UTC) + interval
            logger.warning("the scheduled backup failed: %s", error)
        except OSError as error:
            status.state = ScheduleState.FAILED
            status.code = "destination_unwritable"
            status.detail = str(error)
            retry_after = dt.datetime.now(dt.UTC) + interval
            logger.warning("the scheduled backup could not reach its folder: %s", error)
        except Exception as error:
            # Anything else at all. Without this the task ends, the state stays on "running" for
            # ever, and `stop()` re-raises the exception at shutdown -- so the user would see a
            # schedule that claims to be writing a backup and never writes another.
            status.state = ScheduleState.FAILED
            status.code = "unexpected_error"
            status.detail = f"{type(error).__name__}: {error}"
            retry_after = dt.datetime.now(dt.UTC) + interval
            logger.exception("the scheduled backup failed in a way that was not foreseen")
        else:
            status.last_run = dt.datetime.now(dt.UTC)
            status.runs += 1
            # Clearing the code is what lets the state go back to "waiting" on the next pass: a
            # run that worked is the only thing that resolves a reported problem.
            status.code = None
            status.detail = name
            status.state = ScheduleState.WAITING
            logger.info("scheduled backup written: %s", name)
            if after_run is not None:
                await asyncio.to_thread(_tell_the_application, after_run)
        finally:
            password = None
            if writing is not None and export.done():
                writing(None)


def _would_overwrite_an_offer(
    folder: Path, arrived_now: Callable[[], object | None] | None
) -> bool:
    """Whether a run into *folder* would rotate away a backup still being offered to the user.

    Only for a mirrored folder, because only there does the schedule rotate: into an ordinary
    folder it writes under a fresh timestamp and overwrites nothing. And only when the offer names
    one of the two files the rotation manages, because those are the only names it touches.
    """
    from .backup import CLOUD_LAST_WEEK, CLOUD_LATEST

    if arrived_now is None or synchronised_folder(folder) is None:
        return False
    offered = arrived_now()
    if offered is None:
        return False
    return getattr(offered, "filename", None) in {CLOUD_LATEST, CLOUD_LAST_WEEK}


def _missing_password_code(state: KeyringState) -> str:
    """Why the password is missing, kept apart from *that* it is missing.

    The table is `secret_store.state_code`, so the schedule and the password endpoints cannot
    drift apart. `None` from it means the keyring worked, which here means the user has not set
    a password.
    """
    from .secret_store import state_code

    return state_code(state) or "no_password"


def _tell_the_application(after_run: Callable[[], None]) -> None:
    """Run the after-a-backup callback without letting it break the schedule."""
    try:
        after_run()
    except Exception:
        logger.exception("the callback after a scheduled backup failed")


class Schedule:
    """One long-lived schedule, restartable from a request handler on another thread.

    The task is not recreated when a setting changes: it is woken, and it re-reads. Cancelling and
    recreating would race a write already in flight, and from a synchronous endpoint there is no
    safe way to await the old task anyway.
    """

    def __init__(
        self,
        database: Database,
        settings_now: Callable[[], Settings],
        status: ScheduleStatus,
        *,
        after_run: Callable[[], None] | None = None,
        arrived_now: Callable[[], object | None] | None = None,
        sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._database = database
        self._settings_now = settings_now
        self._status = status
        self._after_run = after_run
        self._arrived_now = arrived_now
        self._sleeper = sleeper
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task[None] | None = None
        self._wake = asyncio.Event()
        self._export: asyncio.Future[str] | None = None

    def _remember_the_export(self, export: asyncio.Future[str] | None) -> None:
        self._export = export

    async def start(self) -> None:
        """Start the task, unless the schedule is off, in which case start nothing."""
        self._loop = asyncio.get_running_loop()
        settings = self._settings_now()
        self._status.schedule = settings.backup_schedule
        if settings.backup_schedule == "off":
            self._status.state = ScheduleState.OFF
            return
        self._task = asyncio.create_task(
            run_schedule(
                self._database,
                self._settings_now,
                self._status,
                sleeper=self._sleeper,
                wake=self._wake,
                after_run=self._after_run,
                arrived_now=self._arrived_now,
                writing=self._remember_the_export,
            )
        )

    def wake(self) -> None:
        """Re-read the settings now. Safe to call from a request handler on another thread.

        Starts the task when the schedule has just been turned on, because ``off`` runs no task to
        wake. Measured on the first version: turning the schedule on did nothing until restart.
        """
        loop = self._loop
        if loop is None:
            return
        loop.call_soon_threadsafe(self._wake_now)

    def _wake_now(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(
                run_schedule(
                    self._database,
                    self._settings_now,
                    self._status,
                    sleeper=self._sleeper,
                    wake=self._wake,
                    after_run=self._after_run,
                    arrived_now=self._arrived_now,
                    writing=self._remember_the_export,
                )
            )
            return
        self._wake.set()

    async def stop(self) -> None:
        """Stop the task and **wait for any export still running in its thread**.

        Cancelling the task does not stop the thread: `asyncio.to_thread` hands back a future, and
        cancelling the await returns at once while the export carries on. So the export is held
        under its own future and awaited here. A write still in progress when the process exits
        would leave a `.partial` file in a folder a sync client watches, which is exactly what the
        atomic write exists to prevent.
        """
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        export = self._export
        if export is not None and not export.done():
            logger.info("waiting for a scheduled backup that is still being written")
            with contextlib.suppress(Exception):
                await export
        self._export = None


@contextlib.asynccontextmanager
async def scheduled_backups(  # type: ignore[no-untyped-def]
    database: Database,
    settings_now: Callable[[], Settings],
    status: ScheduleStatus,
    *,
    after_run: Callable[[], None] | None = None,
    arrived_now: Callable[[], object | None] | None = None,
):
    """Run the schedule for as long as the application is up, and stop it cleanly.

    Yields the `Schedule`, so the settings endpoint can wake it: a change the user makes in
    Settings has to reach a task that may be asleep for a week.
    """
    schedule = Schedule(
        database, settings_now, status, after_run=after_run, arrived_now=arrived_now
    )
    await schedule.start()
    try:
        yield schedule
    finally:
        await schedule.stop()


__all__ = [
    "GRACE",
    "INTERVALS",
    "STATUS_CODES",
    "Schedule",
    "ScheduleState",
    "ScheduleStatus",
    "due_at",
    "last_backup_written_here",
    "needs_a_stored_password",
    "run_schedule",
    "scheduled_backups",
]
