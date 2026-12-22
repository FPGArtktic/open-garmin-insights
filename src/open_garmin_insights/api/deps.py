"""Dependencies that hand routers the process-wide database and settings."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import Depends, Request

from ..config import Settings
from ..db import Database

logger = logging.getLogger(__name__)


def get_database(request: Request) -> Database:
    return request.app.state.database  # type: ignore[no-any-return]


def get_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


#: The settings the backup schedule reads. A change to anything else -- the interface language,
#: the unit system -- is no reason to wake it, and waking it for one used to mean taking a backup:
#: see `schedule._wait`. Even with that fixed, a language toggle would make a blocked schedule read
#: the keyring twenty seconds later, which on some systems means a password prompt.
SCHEDULE_SETTINGS = frozenset({"backup_schedule", "backup_dir", "backup_keep"})
#: The settings the Garmin sync schedule reads: offline mode stops it, the interval spaces it.
GARMIN_SETTINGS = frozenset({"offline", "sync_interval_hours", "backfill_days"})


def set_settings(request: Request, settings: Settings, changed: set[str] | None = None) -> None:
    """Store the new settings **and tell the schedule**, which may be asleep for a week.

    The second half is the whole point of the function. Measured on the first version of the
    schedule: the task captured the settings object at start-up, so turning the schedule on did
    nothing until the next restart, turning it off left it running, and a new backup folder was
    ignored. Any path that changes something the schedule reads calls this, or calls
    `wake_the_schedule` directly -- storing the backup password does the latter.

    *changed* names the fields the request actually changed; ``None`` means "assume it matters".
    """
    request.app.state.settings = settings
    if changed is None or changed & SCHEDULE_SETTINGS:
        wake_the_schedule(request)
    if changed is None or changed & GARMIN_SETTINGS:
        garmin = getattr(request.app.state, "garmin_schedule", None)
        if garmin is not None:
            garmin.wake()


def wake_the_schedule(request: Request) -> None:
    """Ask the backup schedule to re-read the settings now.

    Safe from a synchronous endpoint: `Schedule.wake` hands the work to the event loop. Never
    fatal, and a no-op before the loop is running, so a test that builds the application without a
    lifespan is unaffected.
    """
    schedule = getattr(request.app.state, "schedule_runner", None)
    if schedule is None:
        return
    try:
        schedule.wake()
    except RuntimeError as error:  # no running loop, e.g. a test client without a lifespan
        logger.debug("could not wake the backup schedule: %s", error)


def look_for_a_backup_from_elsewhere(database: Database, settings: Settings) -> object | None:
    """A backup in the folder that this computer did not put there, or ``None``.

    Worked out at start-up and again whenever the answer can have changed -- after a restore and
    after a dismissal -- rather than on every request: the question is "did something arrive while
    this computer was off", and `/api/meta` is on the path to the first paint of every screen, so
    it must not scan a folder. Recomputed rather than simply cleared, because a folder can hold
    more than one backup from elsewhere and restoring the newest should surface the next.

    Never fatal: a folder that cannot be read, or a file whose header will not parse, must not
    stop the application from starting. The offer is a convenience; the application is not.
    """
    from ..backup import backup_from_elsewhere

    try:
        return backup_from_elsewhere(
            settings.resolved_backup_dir, schema_version=database.schema_version()
        )
    except (OSError, ValueError) as error:
        logger.info("could not look for a backup from elsewhere: %s", error)
        return None


DatabaseDep = Annotated[Database, Depends(get_database)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
