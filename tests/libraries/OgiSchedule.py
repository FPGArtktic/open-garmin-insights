"""Robot keyword library for the backup schedule: the timer that turns the rotation.

Keywords return plain data and never assert: the .robot suite does the asserting, so a failure
names the behaviour that broke rather than the helper that noticed.

**The clock is not waited on.** The schedule sleeps until due and wakes once, so a test that let
it sleep for real would take a day. The sleeper is injected, returns immediately, and **records
what it was asked to wait for** -- which is itself the evidence that the schedule sleeps rather
than polls: a poll loop asks for seconds over and over, and this asks for 86 400 once.

The keyring is never the user's. A scheduled backup into a mirrored folder needs a stored
password, so these tests install a backend of their own, exactly as `keyring.robot` does.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import shutil
import tempfile
from pathlib import Path

from keyring import set_keyring
from OgiDatabase import _redirect_application_directories
from OgiKeyring import _ORIGINAL, _InMemory

from open_garmin_insights import backup as backup_module
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.schedule import ScheduleStatus, run_schedule

_redirect_application_directories()

PASSWORD = "a-long-enough-password"


class OgiSchedule:
    """Runs the schedule on a clock that never waits, and reports what it did."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._settings = Settings()
        self._folder: Path | None = None
        self._status = ScheduleStatus()
        self._asked: list[float] = []

    # -- setting the scene ------------------------------------------------------------------

    def a_database_and_an_empty_backup_folder(self) -> str:
        """A real database in a file, and a folder of this test's own to back it up into."""
        from sample_rows import seed_one_row_in_every_table

        workspace = Path(tempfile.mkdtemp(prefix="ogi-schedule-"))
        self._database = initialise(workspace / "live.duckdb")
        seed_one_row_in_every_table(self._database)
        self._folder = workspace / "backups"
        self._folder.mkdir(parents=True, exist_ok=True)
        self._forget_what_was_written()
        return str(self._folder)

    def the_schedule_is(self, schedule: str, keep: int = 10) -> str:
        """Configure the schedule and the retention limit, pointed at this test's folder."""
        assert self._folder is not None
        self._settings = Settings(
            backup_schedule=schedule,  # type: ignore[arg-type]
            backup_keep=int(keep),
            backup_dir=str(self._folder),
        )
        self._status = ScheduleStatus()
        return schedule

    def a_keyring_holding_the_backup_password(self) -> str:
        """An in-memory keyring with the password in it. Never the user's own store."""
        from open_garmin_insights.secret_store import remember

        set_keyring(_InMemory())
        remember(PASSWORD)
        return "stored"

    def a_keyring_holding_nothing(self) -> str:
        set_keyring(_InMemory())
        return "empty"

    def the_folder_looks_mirrored(self) -> str:
        """Make `synchronised_folder` report this folder as one a sync client mirrors.

        Patched rather than really put inside OneDrive: `cloud.robot` already tests the detection
        itself, and this suite is about what the schedule does with the answer.
        """
        import open_garmin_insights.schedule as schedule_module
        from open_garmin_insights.cloud import SynchronisedFolder

        assert self._folder is not None
        folder = self._folder
        answer = SynchronisedFolder(service="onedrive", root=folder, evidence="a test said so")
        schedule_module.synchronised_folder = lambda path: answer if path == folder else None  # type: ignore[assignment]
        return "mirrored"

    def the_folder_looks_ordinary(self) -> str:
        import open_garmin_insights.schedule as schedule_module

        schedule_module.synchronised_folder = lambda path: None  # type: ignore[assignment]
        return "ordinary"

    def a_backup_was_written_here(self, hours_ago: int = 0) -> str:
        """One of this installation's own backups, dated in the past, so a schedule is not due."""
        assert self._database is not None and self._folder is not None
        when = dt.datetime.now(dt.UTC) - dt.timedelta(hours=int(hours_ago))
        written = backup_module.write_backup(self._database, self._settings, self._folder, now=when)
        return written.path.name

    def a_safety_copy_is_in_the_folder(self) -> str:
        """The undo written before a restore: the one file a user cannot recreate."""
        assert self._database is not None and self._folder is not None
        written = backup_module.write_backup(
            self._database, self._settings, self._folder, label="before-restore"
        )
        return written.path.name

    def a_backup_from_another_computer_is_in_the_folder(self) -> str:
        """Written elsewhere with the marker restored afterwards, then copied in."""
        assert self._database is not None and self._folder is not None
        from open_garmin_insights.config import data_dir

        marker = data_dir() / backup_module.SEEN_FILENAME
        kept = marker.read_bytes() if marker.is_file() else None
        away = Path(tempfile.mkdtemp(prefix="ogi-other-"))
        written = backup_module.write_backup(
            self._database,
            self._settings,
            away,
            now=dt.datetime.now(dt.UTC) - dt.timedelta(days=30),
        )
        if kept is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_bytes(kept)
        shutil.copy2(written.path, self._folder / written.path.name)
        return written.path.name

    # -- running it -------------------------------------------------------------------------

    def run_the_schedule_for(self, wakeups: int = 1) -> list[int]:
        """Let the schedule wake *wakeups* times, then cancel it. Returns the sleeps it asked for.

        The sleeps are the interesting return value: a schedule that sleeps until due asks for the
        interval once, and one that polls asks for a small number over and over.
        """
        assert self._database is not None
        self._asked = []
        limit = int(wakeups)
        asked = self._asked

        async def sleeper(seconds: float) -> None:
            asked.append(seconds)
            if len(asked) > limit:
                raise asyncio.CancelledError

        async def main() -> None:
            with contextlib.suppress(asyncio.CancelledError):
                await run_schedule(self._database, self._settings, self._status, sleeper=sleeper)

        asyncio.run(main())
        return [round(seconds) for seconds in asked]

    # -- what happened ------------------------------------------------------------------------

    def the_schedule_state(self) -> str:
        return str(self._status.state)

    def the_schedule_code(self) -> str:
        return self._status.code or ""

    def how_many_backups_it_wrote(self) -> int:
        return self._status.runs

    def the_files_in_the_folder(self) -> list[str]:
        assert self._folder is not None
        return sorted(p.name for p in self._folder.glob(f"*{backup_module.SUFFIX}"))

    def partial_files_left_behind(self) -> list[str]:
        """Any half-written archive. A sync client must never see one, so there must be none."""
        assert self._folder is not None
        return sorted(p.name for p in self._folder.glob("*.partial"))

    # -- cleaning up ---------------------------------------------------------------------------

    def _forget_what_was_written(self) -> None:
        from open_garmin_insights.config import data_dir

        (data_dir() / backup_module.SEEN_FILENAME).unlink(missing_ok=True)

    def close_the_schedule(self) -> None:
        """Put the real keyring and the real folder detection back, and close the database."""
        import open_garmin_insights.schedule as schedule_module
        from open_garmin_insights.cloud import synchronised_folder

        schedule_module.synchronised_folder = synchronised_folder  # type: ignore[assignment]
        set_keyring(_ORIGINAL)
        if self._database is not None:
            self._database.close()
            self._database = None
