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
import functools
import shutil
from pathlib import Path
from types import SimpleNamespace

from keyring import set_keyring
from ogi_temp import temp_root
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
        self._offers: list[str] = []
        self._changes: dict[int, str] = {}
        self._offered: str | None = None
        self._theirs: set[dt.datetime] = set()

    # -- setting the scene ------------------------------------------------------------------

    def a_database_and_an_empty_backup_folder(self) -> str:
        """A real database in a file, and a folder of this test's own to back it up into."""
        from sample_rows import seed_one_row_in_every_table

        workspace = temp_root("ogi-schedule-")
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

    def the_user_changes_the_schedule_to(self, schedule: str) -> str:
        """Change the setting the way the Settings screen does: a **new object**.

        Not a mutation. `Settings` is frozen and `set_settings` replaces the object wholesale, so a
        test that mutated a field in place would pass against a schedule that captured the old
        object -- which is the defect this exists to catch.
        """
        self._settings = self._settings.with_values(backup_schedule=schedule)
        return schedule

    def the_user_points_the_backup_folder_at(self, folder: str) -> str:
        """Change the backup folder the way the Settings screen does."""
        self._settings = self._settings.with_values(backup_dir=folder)
        return folder

    def a_second_empty_folder(self) -> str:
        """Another folder, so "the last backup was written *here*" can be told from "anywhere"."""
        assert self._folder is not None
        other = self._folder.parent / "elsewhere"
        other.mkdir(parents=True, exist_ok=True)
        return str(other)

    def the_folder_cannot_be_written_to(self) -> str:
        """Point the backup folder somewhere no folder can be made: its parent is a file.

        Chosen over revoking permissions because it fails the same way on Windows and on Linux, and
        the suite runs on both.
        """
        assert self._folder is not None
        blocker = self._folder.parent / "not-a-folder"
        blocker.write_text("this is a file, so nothing can be created inside it", encoding="utf-8")
        target = blocker / "backups"
        self._settings = self._settings.with_values(backup_dir=str(target))
        return str(target)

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

    def a_scheduled_backup_was_written_here(self, hours_ago: int = 0) -> str:
        """One of the schedule's own copies, carrying its label, dated in the past."""
        assert self._database is not None and self._folder is not None
        when = dt.datetime.now(dt.UTC) - dt.timedelta(hours=int(hours_ago))
        written = backup_module.write_backup(
            self._database,
            self._settings,
            self._folder,
            now=when,
            label=backup_module.SCHEDULED_LABEL,
        )
        return written.path.name

    def a_backup_made_by_hand_is_in_the_folder(self, hours_ago: int = 0) -> str:
        """A backup the user asked for. Retention was never meant to remove one of these.

        Dated on purpose: retention deletes oldest-first, so a hand-made backup written just now
        would be spared by the ordering rather than by the rule, and the test would pass against an
        implementation that deletes them.
        """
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
        away = temp_root("ogi-other-")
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

    def a_backup_from_another_computer_is_the_cloud_latest(self) -> str:
        """A foreign backup under the rotation's own `…-latest` name, encrypted as a cloud one is.

        This is the arrangement the measurement found: the rotation promotes `latest` to
        `last-week` and writes its own `latest`, so the file the offer named goes on existing under
        a different name while the name itself comes to hold this computer's data.
        """
        assert self._database is not None and self._folder is not None
        from open_garmin_insights.config import data_dir

        marker = data_dir() / backup_module.SEEN_FILENAME
        kept = marker.read_bytes() if marker.is_file() else None
        away = temp_root("ogi-other-")
        written = backup_module.write_backup(
            self._database,
            self._settings,
            away,
            password=PASSWORD,
            now=dt.datetime.now(dt.UTC) - dt.timedelta(days=30),
        )
        if kept is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_bytes(kept)
        target = self._folder / f"open-garmin-insights-latest{backup_module.SUFFIX}"
        shutil.copy2(written.path, target)
        return target.name

    # -- running it -------------------------------------------------------------------------

    def at_wakeup_the_user_changes_the_schedule_to(self, wakeup: int, schedule: str) -> str:
        """Queue a settings change for the moment the schedule goes to sleep for the *n*th time.

        Robot cannot reach into a running event loop, so the change is made from inside the
        injected sleeper, which is the only code of this test's that runs while the loop does.
        """
        self._changes[int(wakeup)] = schedule
        return schedule

    def run_the_schedule_for(self, wakeups: int = 1) -> list[int]:
        """Let the schedule wake *wakeups* times, then cancel it. Returns the sleeps it asked for.

        The sleeps are the interesting return value: a schedule that sleeps until due asks for the
        interval once, and one that polls asks for a small number over and over.

        The settings are passed as a **getter**, exactly as the application passes them, so every
        test in this suite exercises the re-read rather than only the one that is about it.
        """
        assert self._database is not None
        self._asked = []
        self._offers = []
        limit = int(wakeups)
        asked = self._asked

        async def sleeper(seconds: float) -> None:
            asked.append(seconds)
            queued = self._changes.pop(len(asked), None)
            if queued is not None:
                self._settings = self._settings.with_values(backup_schedule=queued)
            if len(asked) > limit:
                raise asyncio.CancelledError

        async def main() -> None:
            with contextlib.suppress(asyncio.CancelledError):
                await run_schedule(
                    self._database,
                    lambda: self._settings,
                    self._status,
                    sleeper=sleeper,
                    after_run=self._record_the_offer,
                    arrived_now=self._what_is_offered,
                )

        asyncio.run(main())
        return [round(seconds) for seconds in asked]

    def _what_is_offered(self) -> object | None:
        """The offer the schedule must not rotate away, shaped as `/api/meta` serves it."""
        if self._offered is None:
            return None
        return SimpleNamespace(filename=self._offered)

    def _record_the_offer(self) -> None:
        """What the "a backup arrived from another computer" offer would say right now.

        This is the callback the application passes, doing what the application does with it:
        recompute. Recording it here is how the suite sees that it was recomputed at all.
        """
        assert self._database is not None
        found = backup_module.backup_from_elsewhere(
            self._settings.resolved_backup_dir,
            schema_version=self._database.schema_version(),
        )
        self._offers.append(found.filename if found is not None else "")

    def the_offer_after_each_run(self) -> list[str]:
        """What the offer named after each scheduled backup, in order."""
        return list(self._offers)

    def turning_it_on_while_it_runs(self) -> dict[str, object]:
        """Switch from off to daily on a live `Schedule` and report whether anything started.

        The one case the injected sleeper cannot reach: `off` runs no task, so there is nothing
        asleep to wake, and the switch has to start one. Measured before the hook existed --
        nothing happened until the application was restarted.

        The real `asyncio.sleep` is used here on purpose, and the task is stopped immediately: what
        is being checked is that a task exists at all, not what it eventually writes.
        """
        assert self._database is not None
        from open_garmin_insights.schedule import Schedule

        async def main() -> dict[str, object]:
            schedule = Schedule(self._database, lambda: self._settings, self._status)
            await schedule.start()
            before = {
                "task": schedule._task is not None,
                "state": str(self._status.state),
            }
            self._settings = self._settings.with_values(backup_schedule="daily")
            schedule.wake()
            await asyncio.sleep(0)  # let the loop run the callback it was handed
            await asyncio.sleep(0)  # and let the task it created reach its first await
            after = {
                "task": schedule._task is not None,
                "state": str(self._status.state),
            }
            await schedule.stop()
            return {"before": before, "after": after}

        return asyncio.run(main())

    def a_foreign_cloud_pair_is_in_the_folder(self) -> dict[str, str]:
        """Both rotation files written by another computer: `latest`, and `last-week` older.

        What a second computer that has been running a while actually leaves. The first
        measurement of this feature had `last-week` missing, which is the rotation\'s
        promote-anyway case and the only arrangement in which the foreign `latest` survives.
        """
        assert self._database is not None and self._folder is not None
        from open_garmin_insights.config import data_dir

        marker = data_dir() / backup_module.SEEN_FILENAME
        kept = marker.read_bytes() if marker.is_file() else None
        away = temp_root("ogi-their-pair-")
        names = {}
        for name, days in (("latest", 0), ("last-week", 3)):
            written = backup_module.write_backup(
                self._database,
                self._settings,
                away,
                password=PASSWORD,
                now=dt.datetime.now(dt.UTC) - dt.timedelta(days=days),
            )
            target = self._folder / f"open-garmin-insights-{name}{backup_module.SUFFIX}"
            shutil.copy2(written.path, target)
            names[name] = target.name
        if kept is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_bytes(kept)
        self._theirs = {backup_module.backup_created_at(self._folder / n) for n in names.values()}
        return names

    def how_many_of_their_backups_are_left(self) -> int:
        """Counted by the creation time in each header, which no rename can change."""
        assert self._folder is not None
        here = {when for _, when in backup_module.backups_in(self._folder)}
        return len(here & self._theirs)

    def a_backup_from_elsewhere_is_being_offered(self, filename: str) -> str:
        """Stand in for `/api/meta`\'s `arrived`, which is what the schedule consults."""
        self._offered = filename
        return filename

    def the_user_dismisses_the_offer(self) -> str:
        """What dismissing does to the schedule: the offer is gone, so the hold ends."""
        self._offered = None
        return "dismissed"

    def an_unforeseen_failure_in_the_write(self) -> dict[str, object]:
        """Make the export raise something that is neither a `BackupError` nor an `OSError`.

        A `ValueError`, say, from a library two levels down. Without a catch-all the task ends
        there: the state stays on "running" for ever and `stop()` re-raises at shutdown, so the
        user sees a schedule that claims to be writing a backup and never writes another.
        """
        assert self._database is not None
        import open_garmin_insights.schedule as schedule_module

        real = schedule_module._take_one

        def explode(*args: object, **kwargs: object) -> str:
            raise ValueError("something two levels down went wrong")

        schedule_module._take_one = explode  # type: ignore[assignment]
        try:
            asked = self.run_the_schedule_for(3)
        finally:
            schedule_module._take_one = real  # type: ignore[assignment]
        return {
            "state": str(self._status.state),
            "code": self._status.code or "",
            "runs": self._status.runs,
            "slept_for": asked,
        }

    def which_settings_changes_wake_the_schedule(self) -> dict[str, bool]:
        """Which fields in a settings update reach the schedule, and which are none of its business.

        Waking it for a change it does not read is not free: a blocked schedule reads the keyring
        on its next pass, and on some systems that is a password prompt. It used to be worse --
        a wake took a backup -- but that is fixed and this is the second line.
        """
        from open_garmin_insights.api.deps import set_settings

        woken: dict[str, bool] = {}
        for field, value in (
            ("backup_schedule", "weekly"),
            ("backup_dir", "/somewhere/else"),
            ("backup_keep", 3),
            ("language", "pl"),
            ("units", "imperial"),
            ("offline", True),
        ):
            calls: list[int] = []
            state = SimpleNamespace(
                settings=self._settings,
                schedule_runner=SimpleNamespace(wake=functools.partial(calls.append, 1)),
            )
            request = SimpleNamespace(app=SimpleNamespace(state=state))
            set_settings(
                request,  # type: ignore[arg-type]
                self._settings.with_values(**{field: value}),
                changed={field},
            )
            woken[field] = bool(calls)
        return woken

    def waking_it_while_it_sleeps(self) -> dict[str, object]:
        """Wake a sleeping schedule the way a settings change does, and report what it did.

        The one thing the recording sleeper cannot show: it returns at once, so the event never
        wins the race. Here the sleeper parks, the event is set, and the question is whether the
        schedule worked out its due time again -- or took a backup, which is what changing the
        interface language used to do.
        """
        assert self._database is not None
        from open_garmin_insights.schedule import Schedule

        asked: list[float] = []
        parked = asyncio.Event()

        async def sleeper(seconds: float) -> None:
            asked.append(seconds)
            parked.set()
            await asyncio.Event().wait()

        async def main() -> dict[str, object]:
            schedule = Schedule(
                self._database,
                lambda: self._settings,
                self._status,
                arrived_now=self._what_is_offered,
                sleeper=sleeper,
            )
            await schedule.start()
            await asyncio.wait_for(parked.wait(), timeout=5)
            parked.clear()
            schedule.wake()
            # Long enough for a write to have happened if the wake had started one: the export
            # runs in a thread and a seeded database exports in well under this.
            await asyncio.wait_for(parked.wait(), timeout=5)
            await asyncio.sleep(0.2)
            runs = self._status.runs
            state = str(self._status.state)
            await schedule.stop()
            return {
                "runs": runs,
                "state": state,
                "slept_for": [round(s) for s in asked],
            }

        return asyncio.run(main())

    def storing_the_password_and_waking_it(self) -> dict[str, object]:
        """A schedule stuck on a missing password, given one, then woken. What does it do?

        The other half of the endpoint test. `PUT /api/backup/password` is shown to *ask* for a
        wake; this shows what a wake is worth once it arrives, which is the part that decides
        whether the user sees anything happen. The no-password branch backs off for a whole
        interval, so without a wake the answer would be "nothing, for up to a week".

        Run against the same parking sleeper as `waking_it_while_it_sleeps`, so no real time
        passes and the result cannot depend on how fast this machine is.
        """
        assert self._database is not None
        from open_garmin_insights.schedule import GRACE, Schedule
        from open_garmin_insights.secret_store import remember

        asked: list[float] = []
        parked = asyncio.Event()
        grace = GRACE.total_seconds()

        async def sleeper(seconds: float) -> None:
            """Let a short wait elapse; park on one that is really an interval away.

            The schedule asks for two very different waits. A short one means a backup is due
            now or within the start-up grace, and letting it elapse is exactly what a clock
            would do. A long one is the next scheduled time, or the back-off after a failure,
            and that is the one this test needs to interrupt.

            The threshold is `GRACE` itself rather than a number chosen here, because both of
            the short waits are bounded by it. Getting this wrong cost two wrong answers while
            the test was being written: parking on every wait left the schedule reporting
            `waiting`, because the password is only read once the wait until due is over, and
            parking on the zero-length wait after the wake stopped it one step short of the
            write it exists to prove.
            """
            asked.append(seconds)
            if seconds > grace:
                parked.set()
                await asyncio.Event().wait()

        async def main() -> dict[str, object]:
            schedule = Schedule(
                self._database,
                lambda: self._settings,
                self._status,
                arrived_now=self._what_is_offered,
                sleeper=sleeper,
            )
            await schedule.start()
            await asyncio.wait_for(parked.wait(), timeout=5)
            parked.clear()
            stuck_state = str(self._status.state)
            stuck_code = self._status.code or ""
            wrote_before = self._status.runs

            # What the endpoint does, in the order it does it: store, then wake.
            await asyncio.to_thread(remember, PASSWORD)
            schedule.wake()

            # A schedule that was never woken simply stays parked on its back-off, so this
            # wait is allowed to time out: what the test needs is what it did, not an
            # exception. Without this the red proof fails as a bare TimeoutError, naming
            # nothing, and a failing test here is supposed to say what broke.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(parked.wait(), timeout=10)
            await asyncio.sleep(0.2)
            result = {
                "stuck_state": stuck_state,
                "stuck_code": stuck_code,
                "wrote_before": wrote_before,
                "wrote_after": self._status.runs,
                "state_after": str(self._status.state),
                "code_after": self._status.code or "",
                "slept_for": [round(s) for s in asked],
            }
            await schedule.stop()
            return result

        return asyncio.run(main())

    def stopping_it_while_it_writes(self) -> dict[str, object]:
        """Stop the schedule with an export still running in its thread, and report the order.

        Cancelling the task does not stop the thread: `asyncio.to_thread` hands back a future and
        cancelling the await returns at once while the export carries on. So the claim that
        "cancellation is awaited" is only true if something waits for that future, and this is what
        says whether anything does. A write still running when the process exits leaves a
        `.partial` file in a folder a sync client watches.
        """
        assert self._database is not None
        import threading

        import open_garmin_insights.schedule as schedule_module
        from open_garmin_insights.schedule import Schedule

        started = threading.Event()
        release = threading.Event()
        finished = threading.Event()
        real = schedule_module._take_one

        def slow_take_one(*args: object, **kwargs: object) -> str:
            started.set()
            release.wait(timeout=10)
            finished.set()
            return "slow.ogibackup"

        schedule_module._take_one = slow_take_one  # type: ignore[assignment]
        try:
            naps = 0

            async def sleeper(seconds: float) -> None:
                # Straight past the grace period the first time, so the export actually starts;
                # parked for ever afterwards, so the loop sits still while the test stops it.
                # Without this the task spends the whole test asleep and `stop` has nothing to
                # wait for -- measured: the test passed while proving nothing.
                nonlocal naps
                naps += 1
                if naps > 1:
                    await asyncio.Event().wait()

            async def main() -> dict[str, object]:
                schedule = Schedule(
                    self._database, lambda: self._settings, self._status, sleeper=sleeper
                )
                await schedule.start()
                reached = await asyncio.to_thread(started.wait, 10)
                stopping = asyncio.ensure_future(schedule.stop())
                await asyncio.sleep(0.05)
                mid_stop = {
                    "stop_returned": stopping.done(),
                    "export_finished": finished.is_set(),
                }
                release.set()
                await stopping
                return {
                    "export_started": reached,
                    "while_writing": mid_stop,
                    "after": {
                        "stop_returned": stopping.done(),
                        "export_finished": finished.is_set(),
                    },
                }

            return asyncio.run(main())
        finally:
            release.set()
            schedule_module._take_one = real  # type: ignore[assignment]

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
