"""The timer that turns the backup rotation, and nothing else.

``Settings.backup_schedule`` has accepted ``off``, ``daily`` and ``weekly`` since milestone 1 and
nothing acted on it, so the application offered a schedule it did not run. This is that schedule.
``docs/adr/0014-the-backup-schedule-and-the-password.md`` settles its shape.

Three things about it are deliberate and are what the tests hold:

- **It sleeps until due and wakes once.** It does not poll. The performance budget allows no
  background work except the configured sync and backup schedule, and an idle server must cost
  nothing, so ``off`` starts no task at all rather than one that wakes to find nothing to do.
- **When this computer last backed up is read from what it wrote**, not from the folder. A
  mirrored folder also holds the *other* computer's backups, and another machine's backup does
  not protect this machine's data.
- **The write happens off the event loop.** ``EXPORT DATABASE`` is synchronous and takes seconds
  on a real database; on the loop it would freeze every request, including the screen the user is
  looking at. The database's own write lock then serialises it against a manual backup or a
  restore, exactly as it serialises those against each other.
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

from .cloud import synchronised_folder
from .config import BackupSchedule, Settings
from .db import Database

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


def last_backup_written_here() -> dt.datetime | None:
    """When this installation last wrote a backup, from the marker it already keeps.

    Not from the folder. A mirrored folder holds the other computer's backups too, and treating
    one of those as "we are covered" would let this computer's own data go unbacked for as long as
    the other machine kept writing.
    """
    from .backup import written_here

    written = written_here()
    return max(written) if written else None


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

    Pruning runs after every scheduled write, including into a mirrored folder: the rotation
    manages its own two files and `prune_backups` will not touch them, but a folder that used to
    be ordinary and has since been mirrored still holds this installation's old timestamped
    copies, and those are being uploaded.
    """
    from .backup import prune_backups, rotate_cloud_backup, write_backup

    if password is not None:
        rotation = rotate_cloud_backup(database, settings, folder, password=password)
        name = rotation.latest.name
    else:
        name = write_backup(database, settings, folder).path.name
    removed = prune_backups(folder, settings.backup_keep)
    if removed:
        logger.info("keep-last-%d removed %d old backups", settings.backup_keep, len(removed))
    return name


async def _sleep_until(when: dt.datetime, sleeper: Callable[[float], Awaitable[None]]) -> None:
    """Sleep once, until *when*, never in a poll loop."""
    seconds = (when - dt.datetime.now(dt.UTC)).total_seconds()
    await sleeper(max(seconds, 0.0))


async def run_schedule(
    database: Database,
    settings: Settings,
    status: ScheduleStatus,
    *,
    sleeper: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Write a backup whenever one is due, until cancelled.

    *sleeper* is injected so a test can turn seven days in an instant: a test that waits a week is
    a test nobody runs, exactly as `rotation.robot` already argues for the clock.
    """
    from .backup import BackupError
    from .secret_store import BACKUP_PASSWORD, KeyringState, read

    status.schedule = settings.backup_schedule
    if settings.backup_schedule == "off":
        status.state = ScheduleState.OFF
        return

    folder = settings.resolved_backup_dir
    while True:
        owed = due_at(settings.backup_schedule, last_backup_written_here())
        assert owed is not None  # "off" returned above
        earliest = dt.datetime.now(dt.UTC) + GRACE
        when = max(owed, earliest)
        status.next_due = when
        # A state that tells the user something is wrong **survives the wait**. Overwriting it
        # with "waiting" at the top of every pass would mean the Data screen almost never saw the
        # reason: a schedule blocked for want of a password spends a day waiting and a moment
        # reporting, so the user would be shown a schedule that looks healthy and never runs.
        if status.code is None:
            status.state = ScheduleState.WAITING
        await _sleep_until(when, sleeper)

        password: str | None = None
        if needs_a_stored_password(folder):
            stored = read(BACKUP_PASSWORD)
            if stored.secret is None:
                # Not an error and not a silent redirect to the unmirrored fallback folder, which
                # would hand the user a local-only backup while the interface said cloud.
                status.state = ScheduleState.NEEDS_PASSWORD
                status.code = (
                    "keyring_locked" if stored.state is KeyringState.LOCKED else "no_password"
                )
                status.detail = str(stored.state)
                logger.info(
                    "the scheduled backup needs a stored password it does not have (%s)",
                    stored.state,
                )
                await _sleep_until(
                    dt.datetime.now(dt.UTC) + INTERVALS[settings.backup_schedule], sleeper
                )
                continue
            password = stored.secret

        status.state = ScheduleState.RUNNING
        try:
            name = await asyncio.to_thread(_take_one, database, settings, folder, password)
        except BackupError as error:
            status.state = ScheduleState.FAILED
            status.code = error.code
            status.detail = str(error)
            logger.warning("the scheduled backup failed: %s", error)
        except OSError as error:
            status.state = ScheduleState.FAILED
            status.code = "destination_unwritable"
            status.detail = str(error)
            logger.warning("the scheduled backup could not reach its folder: %s", error)
        else:
            status.last_run = dt.datetime.now(dt.UTC)
            status.runs += 1
            # Clearing the code is what lets the state go back to "waiting" on the next pass: a
            # run that worked is the only thing that resolves a reported problem.
            status.code = None
            status.detail = name
            status.state = ScheduleState.WAITING
            logger.info("scheduled backup written: %s", name)
        finally:
            password = None


@contextlib.asynccontextmanager
async def scheduled_backups(database: Database, settings: Settings, status: ScheduleStatus):  # type: ignore[no-untyped-def]
    """Run the schedule for as long as the application is up, and stop it cleanly.

    Cancellation is awaited rather than fired and forgotten: a task still writing when the process
    exits would leave a `.partial` file in a folder a sync client watches, which is exactly what
    the atomic write exists to prevent.
    """
    if settings.backup_schedule == "off":
        status.state = ScheduleState.OFF
        status.schedule = "off"
        yield
        return

    task = asyncio.create_task(run_schedule(database, settings, status))
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


__all__ = [
    "GRACE",
    "INTERVALS",
    "ScheduleState",
    "ScheduleStatus",
    "due_at",
    "last_backup_written_here",
    "needs_a_stored_password",
    "run_schedule",
    "scheduled_backups",
]
