"""Robot keyword library for the ``.ogibackup`` file.

Keywords return plain data and never assert: the ``.robot`` suite does the asserting, so a
failure names the behaviour that broke rather than the helper that noticed.

A backup is read back the way a stranger's own tool would read it — a ZIP, then bytes, then a
parser — rather than through the writer's helpers, because a round trip through one piece of code
proves nothing about whether anything else can open the file. The one exception is
``verify_backup`` itself, which is the thing under test.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from ogi_temp import temp_root
from sample_rows import database_with_a_little_of_everything, seed_one_row_in_every_table

from open_garmin_insights import SCHEMA_VERSION
from open_garmin_insights.backup import (
    MANIFEST_NAME,
    SETTINGS_NAME,
    SUFFIX,
    TABLE_PREFIX,
    BackupError,
    backup_created_at,
    looks_encrypted,
    newest_backup_in,
    read_manifest,
    restore_backup,
    tables_in,
    verify_backup,
    write_backup,
)
from open_garmin_insights.config import Settings, unique_path
from open_garmin_insights.db import Database, initialise


def _redirect_application_directories() -> None:
    """Never let a suite touch the real user data directory."""
    for variable, suffix in (
        ("OGI_DATA_DIR", "data"),
        ("OGI_DOCUMENTS_DIR", "documents"),
        ("OGI_DOWNLOADS_DIR", "downloads"),
    ):
        if not os.environ.get(variable):
            path = Path(tempfile.gettempdir()) / f"ogi-robot-{suffix}"
            path.mkdir(parents=True, exist_ok=True)
            os.environ[variable] = str(path)


_redirect_application_directories()

#: A fixed instant, so a name and a creation time are the same on every run.
WHEN = dt.datetime(2026, 12, 20, 11, 5, tzinfo=dt.UTC)


class OgiBackup:
    """Write backups from an in-memory database and read them back as a stranger would."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._directory: Path | None = None
        self._staging: Path | None = None
        self._live: Path | None = None
        self._client: Any = None
        self._wakes: Any = None
        self._previous_onedrive: tuple[str | None, bool] = (None, False)

    # -- the database under test ------------------------------------------------

    def open_a_database_with_a_little_of_everything(self) -> int:
        """An in-memory database, migrated, with one row in every table."""
        self._database = database_with_a_little_of_everything()
        return self._database.schema_version()

    def open_a_database_in_a_file(self) -> str:
        """A file-backed database, migrated and seeded, so it can be replaced by a restore.

        An in-memory database has no file to swap, which is why the suites that only read use
        one and this one does not.
        """
        _, staging = self._dirs()
        self._live = staging.parent / "live" / "open-garmin-insights.duckdb"
        self._live.parent.mkdir(parents=True, exist_ok=True)
        self._database = initialise(self._live, language="pl")
        seed_one_row_in_every_table(self._database)
        return str(self._live)

    def open_a_database_in_a_file_held_at_schema_version(self, version: int) -> str:
        """Like :meth:`open_a_database_in_a_file`, but migrated no further than *version*.

        This is the database an older build of the application wrote, which is what a backup
        from an older build is a copy of.
        """
        _, staging = self._dirs()
        self._live = staging.parent / "live" / "open-garmin-insights.duckdb"
        self._live.parent.mkdir(parents=True, exist_ok=True)
        self._database = Database.open(self._live)
        self._database.migrate(up_to=int(version))
        self._database.seed_meal_slots("pl")
        seed_one_row_in_every_table(self._database)
        return str(self._live)

    def the_schema_version_of_this_build(self) -> int:
        """What this build migrates to, so no test has to write the number down."""
        return SCHEMA_VERSION

    def close_the_database(self) -> None:
        """Close it, so the next backup has nothing to read."""
        assert self._database is not None
        self._database.close()

    # -- restoring --------------------------------------------------------------

    def wreck_the_database(self) -> None:
        """Delete and add rows, so a restore that does nothing cannot look like one that worked."""
        assert self._database is not None
        self._database.execute("DELETE FROM food_item")
        self._database.execute(
            "INSERT INTO weight (day, kg, source) VALUES (DATE '2020-01-01', 1.0, 'manual')"
        )

    def restore_from(self, path: str) -> dict[str, Any]:
        """Restore, and return what came back as plain data."""
        assert self._database is not None
        _, staging = self._dirs()
        safety = staging.parent / "safety"
        result = restore_backup(
            self._database,
            Path(path),
            Settings(language="pl"),
            safety_backup_dir=safety,
            staging_dir=staging,
            now=WHEN + dt.timedelta(minutes=1),
        )
        return {
            "total_rows": result.total_rows,
            "rows": dict(result.rows),
            "schema_version_restored": result.schema_version_restored,
            "schema_version_now": result.schema_version_now,
            "safety_backup": result.safety_backup.name if result.safety_backup else "",
        }

    def restoring_from_fails_with(self, path: str) -> str:
        """Try to restore and return the error code, or ``none`` if it succeeded."""
        assert self._database is not None
        try:
            self.restore_from(path)
        except BackupError as error:
            return error.code
        return "none"

    def contents_of_table(
        self, table: str, order_by: str, columns: list[str] | None = None
    ) -> list[str]:
        """Every row as text, in a fixed order, so contents can be compared and not only counts.

        *columns* narrows it to the columns a table had at some schema version: a migration that
        adds a column to a table changes `SELECT *` without changing a single stored value.
        """
        assert self._database is not None
        chosen = ", ".join(f'"{column}"' for column in columns) if columns else "*"
        rows = self._database.query(f'SELECT {chosen} FROM "{table}" ORDER BY "{order_by}"')
        return [" | ".join("" if value is None else str(value) for value in row) for row in rows]

    def add_a_food_item(self, name: str) -> int:
        """Insert a row whose key comes from a sequence, and return the key it was given."""
        assert self._database is not None
        self._database.execute(
            "INSERT INTO food_item (name, kcal_100g, source) VALUES (?, 10, 'manual')", [name]
        )
        row = self._database.query_one("SELECT food_item_id FROM food_item WHERE name = ?", [name])
        return int(row[0]) if row else -1

    def files_beside_the_live_database(self) -> list[str]:
        """What is in the data folder, so a leftover journal or staging file would show."""
        assert self._live is not None
        return sorted(p.name for p in self._live.parent.iterdir())

    # -- the same database, served over HTTP ------------------------------------

    def serve_the_live_database(self) -> None:
        """Put the application in front of the live database, so other threads hold cursors.

        A restore swaps the file under a running application. Driving it through
        ``TestClient`` is what makes the test honest: the request handlers run off the main
        thread, so each has its own cursor from the connection the swap closes, and a swap that
        only worked on the thread that performed it would pass a single-threaded test.
        """
        from fastapi.testclient import TestClient

        from open_garmin_insights.app import create_app

        assert self._database is not None
        destination, _ = self._dirs()
        self._client = TestClient(
            create_app(
                self._database,
                Settings(language="pl", backup_dir=str(destination)),  # type: ignore[arg-type]
            ),
            base_url="http://127.0.0.1",
        )
        self._client.__enter__()

    def forget_which_backups_have_been_seen(self) -> None:
        """Remove the marker, so a test starts as a fresh installation does.

        It lives under the data directory, which every suite shares, and it holds a timestamp
        that only ever moves forward. One test writing a backup dated two hours from now would
        silence the offer for every test after it -- including, as this was being written, the
        red run that was supposed to prove the assertion could fail at all.
        """
        from open_garmin_insights.backup import SEEN_FILENAME
        from open_garmin_insights.config import data_dir

        (data_dir() / SEEN_FILENAME).unlink(missing_ok=True)

    def start_the_application_again(self) -> None:
        """Stop serving and serve again, so anything computed at start-up is computed afresh.

        The offer of a backup that arrived from elsewhere is worked out once when the application
        starts, because the question it answers is "did something turn up while this computer was
        off". A test that only ever looks at one start cannot tell that from a value cached by
        accident.
        """
        self.stop_serving()
        self.serve_the_live_database()

    def a_second_backup_folder(self) -> str:
        """A folder the application is not configured to look in, for changing the folder to.

        Empty and new, so a backup put in it is invisible until the folder is chosen -- which is
        what makes "choosing it made the application look" a measurement rather than a
        coincidence of the two folders being the same one.
        """
        return str(temp_root("ogi-other-folder-"))

    def a_backup_another_computer_made(
        self, hours_ahead: int = 2, password: str = "", named: str = "", into: str = ""
    ) -> str:
        """Put a backup in the folder that this installation did not write.

        Written somewhere else, with the marker this installation keeps restored afterwards, then
        copied in -- which is what a sync client does. Writing it here directly would mark it as
        written here, since `write_backup` records every backup this installation makes, and the
        test would then be measuring its own setup.

        *password* encrypts it, which is what really arrives: the folder two computers share is a
        mirrored one, and an unencrypted backup is refused there. *named* overrides the filename,
        for the fixed names cloud rotation reuses. *into* puts it in a folder other than the
        configured one, for a test that then points the application at that folder.
        """
        import shutil

        assert self._database is not None
        from open_garmin_insights.backup import SEEN_FILENAME
        from open_garmin_insights.config import data_dir

        configured, staging = self._dirs()
        destination = Path(into) if into else configured
        marker = data_dir() / SEEN_FILENAME
        kept = marker.read_bytes() if marker.is_file() else None
        away = temp_root("ogi-other-computer-")
        when = dt.datetime.now(dt.UTC) + dt.timedelta(hours=int(hours_ahead))
        written = write_backup(
            self._database,
            Settings(language="pl"),  # type: ignore[arg-type]
            away,
            now=when,
            staging_dir=staging,
            password=password or None,
        )
        if kept is None:
            marker.unlink(missing_ok=True)
        else:
            marker.write_bytes(kept)
        destination.mkdir(parents=True, exist_ok=True)
        name = named or written.path.name
        shutil.copy2(written.path, destination / name)
        return name

    def say_the_backup_came_from_a_newer_build(self, filename: str) -> None:
        """Rewrite a backup in the folder so its manifest claims a schema version from the future.

        A newer build of the application writes a higher schema version, and that is all a file
        from it looks like from here. The manifest is rewritten in place rather than copied,
        because the point is that the file the application finds in the folder is this one.
        """
        destination, _ = self._dirs()
        target = destination / filename
        with zipfile.ZipFile(target) as archive:
            members = [
                (info.filename, archive.read(info.filename))
                for info in archive.infolist()
                if not info.is_dir()
            ]
        raw = json.loads(dict(members)[MANIFEST_NAME])
        raw["schema_version"] = raw["schema_version"] + 99
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, payload in members:
                archive.writestr(
                    name,
                    json.dumps(raw, indent=2, sort_keys=True).encode("utf-8")
                    if name == MANIFEST_NAME
                    else payload,
                )

    def touch_the_backup(self, filename: str) -> None:
        """Give a file a fresh modification time without changing a byte of it.

        A sync client rewrites the modification time when it downloads a file, so a copy that
        arrived this morning looks new by that measure whatever its header says.
        """
        destination, _ = self._dirs()
        os.utime(destination / filename, None)

    def stop_serving(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        # Reset with the client: a recorder left behind would let one test read another's wakes.
        self._wakes = None

    def ask_the_application(self, path: str) -> Any:
        assert self._client is not None
        response = self._client.get(path)
        response.raise_for_status()
        return response.json()

    def post_to_the_application(self, path: str, **fields: Any) -> dict[str, Any]:
        """POST JSON and return the status and the body together, so a test can assert on both.

        Robot turns everything into a string, so ``true`` and a number arrive as text; the few
        fields that are not strings are converted here rather than in every suite.
        """
        assert self._client is not None
        payload: dict[str, Any] = {}
        for key, value in fields.items():
            if isinstance(value, str) and value.lower() in {"true", "false"}:
                payload[key] = value.lower() == "true"
            else:
                payload[key] = value
        response = self._client.post(path, json=payload)
        body = response.json() if response.content else {}
        return {"status": response.status_code, "body": body, "code": body.get("code", "")}

    def put_to_the_application(self, path: str, **fields: Any) -> dict[str, Any]:
        """PUT JSON and return the status and the body together, like `post_to_the_application`."""
        assert self._client is not None
        payload: dict[str, Any] = {}
        for key, value in fields.items():
            if isinstance(value, str) and value.lower() in {"true", "false"}:
                payload[key] = value.lower() == "true"
            else:
                payload[key] = value
        response = self._client.put(path, json=payload)
        body = response.json() if response.content else {}
        return {"status": response.status_code, "body": body, "code": body.get("code", "")}

    def delete_from_the_application(self, path: str) -> dict[str, Any]:
        """DELETE and report the status and the body."""
        assert self._client is not None
        response = self._client.delete(path)
        body = response.json() if response.content else {}
        return {"status": response.status_code, "body": body, "code": body.get("code", "")}

    def watch_for_a_wake(self) -> None:
        """Put a recorder in place of the running schedule, so a test can see it being woken.

        It replaces a real one. `serve_the_live_database` enters the client, which runs the
        lifespan, and the lifespan attaches a live `Schedule` -- measured, not assumed. The real
        one is driven by real time, so asking it for a wake and then waiting to see a backup
        appear would be a slow and flaky way to learn one thing. So this pins the part that was
        actually missing: whether the endpoint asks at all. That a wake then works the due time
        out again and writes is proven against an injectable clock in `schedule.robot`.
        """
        assert self._client is not None

        class _Recorder:
            def __init__(self) -> None:
                self.wakes = 0

            def wake(self) -> None:
                self.wakes += 1

        self._wakes = _Recorder()
        self._client.app.state.schedule_runner = self._wakes  # type: ignore[attr-defined]

    def how_often_the_schedule_was_woken(self) -> int:
        """How many times the endpoint asked the schedule to work its due time out again."""
        return 0 if self._wakes is None else self._wakes.wakes

    def upload_a_backup_to_the_application(self, path: str, filename: str = "") -> dict[str, Any]:
        """Send a file to the upload endpoint the way a browser would."""
        assert self._client is not None
        source = Path(path)
        name = filename or source.name
        response = self._client.post(
            "/api/backup/upload",
            files={"file": (name, source.read_bytes(), "application/octet-stream")},
        )
        body = response.json() if response.content else {}
        return {"status": response.status_code, "body": body, "code": body.get("code", "")}

    def copy_a_file_into_the_backup_folder(self, path: str, filename: str = "") -> str:
        """Put a file into the configured folder under a name of the caller's choosing.

        This is a sync client, not the application: the configured folder is written by one, so a
        file can land there under a name the other folder is already using. No care at the
        writing end prevents that, which is why the reading end has to be told which is meant.
        """
        destination, _ = self._dirs()
        destination.mkdir(parents=True, exist_ok=True)
        source = Path(path)
        target = destination / (filename or source.name)
        target.write_bytes(source.read_bytes())
        return str(target)

    def files_in_the_safety_folder(self) -> list[str]:
        _, staging = self._dirs()
        safety = staging.parent / "safety"
        if not safety.is_dir():
            return []
        return sorted(p.name for p in safety.iterdir() if p.is_file())

    def rows_in_table(self, table: str) -> int:
        assert self._database is not None
        row = self._database.query_one(f'SELECT count(*) FROM "{table}"')
        return int(row[0]) if row else 0

    def tables_in_the_database(self) -> list[str]:
        assert self._database is not None
        rows = self._database.query(
            """
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'main' AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
        return [str(row[0]) for row in rows]

    def columns_of_table(self, table: str) -> list[str]:
        """The table's columns in the order the schema declares them."""
        assert self._database is not None
        rows = self._database.query(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ?
            ORDER BY ordinal_position
            """,
            [table],
        )
        return [str(row[0]) for row in rows]

    def plant_a_canary_in_the_database(self, value: str) -> None:
        """Put *value* into a row, so a scan of the archive can be seen working."""
        assert self._database is not None
        self._database.execute("UPDATE food_item SET brand = ? WHERE food_item_id = 1", [value])

    # -- writing ----------------------------------------------------------------

    def _dirs(self) -> tuple[Path, Path]:
        if self._directory is None:
            root = temp_root("ogi-backup-suite-")
            self._directory = root / "backups"
            self._staging = root / "staging"
            self._directory.mkdir(parents=True, exist_ok=True)
            self._staging.mkdir(parents=True, exist_ok=True)
        assert self._staging is not None
        return self._directory, self._staging

    def pretend_the_backup_folder_is_synchronised(self) -> str:
        """Make the configured backup folder look like one a sync client mirrors.

        The OneDrive variable is the signal because it is one value and behaves the same on both
        operating systems; whether the detection is right at all is the cloud suite's business.
        It is process-wide, so it is always put back, and the keyword that does so belongs in
        the test's own teardown.
        """
        from open_garmin_insights.cloud import ENVIRONMENT_ROOTS

        # Taken from the module under test rather than written out again, so renaming the
        # variable there cannot leave a test here passing against a name nothing reads. Its
        # mixed case is what Windows actually sets, and `os.environ` is case-sensitive on Linux,
        # where this runs -- which is why it cannot simply be spelled in capitals.
        variable = ENVIRONMENT_ROOTS[0][0]
        destination, _ = self._dirs()
        self._previous_onedrive = (os.environ.get(variable), variable in os.environ)
        os.environ[variable] = str(destination)
        return str(destination)

    def stop_pretending_the_backup_folder_is_synchronised(self) -> None:
        from open_garmin_insights.cloud import ENVIRONMENT_ROOTS

        variable = ENVIRONMENT_ROOTS[0][0]
        previous, was_set = self._previous_onedrive
        if was_set and previous is not None:
            os.environ[variable] = previous
        else:
            os.environ.pop(variable, None)
        self._previous_onedrive = (None, False)

    def the_backup_folder(self) -> str:
        return str(self._dirs()[0])

    def the_folder_an_automatic_copy_lands_in(self) -> str:
        """Where the application puts a copy it takes on its own behalf, as it stands now."""
        from open_garmin_insights.config import data_dir

        return str(data_dir() / "backups")

    def write_a_backup_into(self, directory: str) -> str:
        """Write one unencrypted backup into a folder of the caller's choosing, and name it.

        On the **real** clock, not the suite's fixed one. A backup's name carries the minute it
        was made, so a file stamped with a fixed date can never collide with one the endpoint
        writes now -- and a test about colliding names that cannot produce a collision passes
        whatever the code does.
        """
        assert self._database is not None
        _, staging = self._dirs()
        written = write_backup(
            self._database,
            Settings(language="pl"),  # type: ignore[arg-type]
            Path(directory),
            staging_dir=staging,
        )
        return str(written.path)

    def the_backup_named(self, filename: str) -> str:
        """The path of a file in the configured backup folder, by name."""
        destination, _ = self._dirs()
        return str(destination / filename)

    def files_in(self, directory: str) -> list[str]:
        folder = Path(directory)
        if not folder.is_dir():
            return []
        return sorted(entry.name for entry in folder.iterdir() if entry.is_file())

    def write_a_backup(self, language: str = "pl") -> str:
        """Write one backup and return its path."""
        assert self._database is not None
        destination, staging = self._dirs()
        written = write_backup(
            self._database,
            Settings(language=language),  # type: ignore[arg-type]
            destination,
            now=WHEN,
            staging_dir=staging,
        )
        return str(written.path)

    def write_an_encrypted_backup(self, password: str, chunk_bytes: int = 1024) -> str:
        """Write one with a password, and in small chunks so more than one chunk is exercised."""
        assert self._database is not None
        destination, staging = self._dirs()
        written = write_backup(
            self._database,
            Settings(language="pl"),  # type: ignore[arg-type]
            destination,
            password=password,
            now=WHEN,
            staging_dir=staging,
            chunk_bytes=int(chunk_bytes),
        )
        return str(written.path)

    def writing_an_encrypted_backup_fails_with(self, password: str) -> str:
        """Try to write an encrypted backup and return the error code."""
        assert self._database is not None
        try:
            self.write_an_encrypted_backup(password)
        except BackupError as error:
            return error.code
        return "none"

    def writing_a_backup_fails_with(self, where: str = "") -> str:
        """Try to write a backup and return the error code, or ``none`` if it succeeded."""
        assert self._database is not None
        destination, staging = self._dirs()
        try:
            write_backup(
                self._database,
                Settings(),
                Path(where) if where else destination,
                now=WHEN,
                staging_dir=staging,
            )
        except BackupError as error:
            return error.code
        return "none"

    def writing_into_a_broken_staging_area_fails_with(self) -> str:
        """Stage into a path that is a file, which no directory can be made at."""
        assert self._database is not None
        destination, staging = self._dirs()
        blocked = staging / "not-a-directory"
        blocked.write_text("in the way", encoding="utf-8")
        try:
            write_backup(self._database, Settings(), destination, now=WHEN, staging_dir=blocked)
        except BackupError as error:
            return error.code
        return "none"

    def put_a_directory_where_the_partial_archive_goes(self) -> str:
        """Make a directory under the name the half-written archive will take.

        This drives the failure *and* makes the cleanup itself fail: the archive cannot be
        opened for writing, and the path that must then be removed is a directory, which
        ``unlink`` refuses. If the cleanup's own error were not suppressed it would replace the
        real reason, and the caller would be told the wrong thing about why the backup failed.
        That is the mistake this project has already made once, in the plain export.
        """
        destination, _ = self._dirs()
        blocked = destination / f"{self.the_name_the_next_backup_will_take()}.partial"
        blocked.mkdir(parents=True, exist_ok=True)
        return blocked.name

    def partial_files_in_the_backup_folder(self) -> list[str]:
        """Any half-written archive still lying about."""
        destination, _ = self._dirs()
        return sorted(p.name for p in destination.iterdir() if p.name.endswith(".partial"))

    def the_name_the_next_backup_will_take(self) -> str:
        destination, _ = self._dirs()
        return unique_path(destination, f"open-garmin-insights-{WHEN:%Y%m%d-%H%M}", SUFFIX).name

    def fill_the_backup_folder_with_things_that_are_not_backups(self) -> list[str]:
        """Put four plausible non-backups in the folder, and return what they are called.

        A folder named like a backup is not hypothetical: an earlier ``shutil.move`` bug created
        exactly one. ``glob`` matches a directory as readily as a file, and the listing reads
        ``stat()`` and ``looks_encrypted()`` on whatever it finds.
        """
        folder, _ = self._dirs()
        (folder / "a-directory.ogibackup").mkdir(exist_ok=True)
        (folder / "zero-bytes.ogibackup").write_bytes(b"")
        (folder / "claims-encryption.ogibackup").write_bytes(b"OGIBAK\x01" + b"\xff" * 64)
        (folder / "not-an-archive.ogibackup").write_bytes(b"this is not a zip file")
        (folder / "wrong-suffix.zip").write_bytes(b"nor is this")
        return sorted(p.name for p in folder.iterdir())

    def files_in_the_backup_folder(self) -> list[str]:
        """Files only, so a directory planted in the way is not reported as a leftover."""
        destination, _ = self._dirs()
        return sorted(p.name for p in destination.iterdir() if p.is_file())

    def the_newest_backup_in_the_folder(self) -> str:
        destination, _ = self._dirs()
        found = newest_backup_in(destination)
        return found[0].name if found else ""

    def put_a_file_that_is_not_a_backup_in_the_folder(self, name: str) -> None:
        destination, _ = self._dirs()
        (destination / name).write_text("not an archive", encoding="utf-8")

    # -- reading ----------------------------------------------------------------

    @staticmethod
    def members_in(path: str) -> list[str]:
        with zipfile.ZipFile(path) as archive:
            return sorted(info.filename for info in archive.infolist() if not info.is_dir())

    @staticmethod
    def the_manifest_in(path: str) -> dict[str, Any]:
        """The manifest as it is written, read straight out of the ZIP."""
        with zipfile.ZipFile(path) as archive:
            raw = json.loads(archive.read(MANIFEST_NAME))
        return dict(raw)

    @staticmethod
    def the_settings_in(path: str) -> dict[str, Any]:
        with zipfile.ZipFile(path) as archive:
            return dict(json.loads(archive.read(SETTINGS_NAME)))

    @staticmethod
    def rows_recorded_for(path: str, table: str) -> int:
        with zipfile.ZipFile(path) as archive:
            raw = json.loads(archive.read(MANIFEST_NAME))
        return int(raw["tables"].get(table, -1))

    @staticmethod
    def rows_actually_in(path: str, table: str) -> int:
        """Count a table's rows in the Parquet file itself, with DuckDB as a reader would."""
        import duckdb

        with (
            zipfile.ZipFile(path) as archive,
            tempfile.TemporaryDirectory(prefix="ogi-read-") as work,
        ):
            member = f"{TABLE_PREFIX}{table}.parquet"
            target = Path(work) / f"{table}.parquet"
            target.write_bytes(archive.read(member))
            with duckdb.connect(":memory:") as con:
                row = con.execute(
                    "SELECT count(*) FROM read_parquet(?)", [target.as_posix()]
                ).fetchone()
        return int(row[0]) if row else -1

    @staticmethod
    def columns_actually_in(path: str, table: str) -> list[str]:
        import duckdb

        with (
            zipfile.ZipFile(path) as archive,
            tempfile.TemporaryDirectory(prefix="ogi-read-") as work,
        ):
            target = Path(work) / f"{table}.parquet"
            target.write_bytes(archive.read(f"{TABLE_PREFIX}{table}.parquet"))
            with duckdb.connect(":memory:") as con:
                rows = con.execute(
                    "DESCRIBE SELECT * FROM read_parquet(?)", [target.as_posix()]
                ).fetchall()
        return [str(row[0]) for row in rows]

    @staticmethod
    def the_creation_time_in(path: str) -> str:
        return read_manifest(Path(path)).created_at.isoformat()

    @staticmethod
    def tables_the_backup_carries(path: str) -> list[str]:
        return list(tables_in(read_manifest(Path(path))))

    @staticmethod
    def raw_bytes_contain(path: str, needle: str) -> bool:
        """Whether the file's own bytes hold *needle*, with nothing unpacked or decrypted.

        This is what shows an encrypted backup is encrypted rather than merely wrapped: the same
        value that is plainly visible in a plain archive must not be findable in a sealed one.
        """
        return needle.encode("utf-8") in Path(path).read_bytes()

    @staticmethod
    def the_creation_time_without_a_password(path: str) -> str:
        return backup_created_at(Path(path)).isoformat()

    @staticmethod
    def verifying_with_says(path: str, password: str) -> str:
        try:
            verify_backup(Path(path), password)
        except BackupError as error:
            return error.code
        return "ok"

    @staticmethod
    def reading_the_manifest_with_says(path: str, password: str) -> str:
        try:
            read_manifest(Path(path), password)
        except BackupError as error:
            return error.code
        return "ok"

    def restore_from_with_password(self, path: str, password: str) -> dict[str, Any]:
        assert self._database is not None
        _, staging = self._dirs()
        safety = staging.parent / "safety"
        result = restore_backup(
            self._database,
            Path(path),
            Settings(language="pl"),  # type: ignore[arg-type]
            safety_backup_dir=safety,
            password=password,
            staging_dir=staging,
            now=WHEN + dt.timedelta(minutes=1),
        )
        return {
            "total_rows": result.total_rows,
            "safety_backup": result.safety_backup.name if result.safety_backup else "",
        }

    def restoring_with_password_fails_with(self, path: str, password: str) -> str:
        assert self._database is not None
        try:
            self.restore_from_with_password(path, password)
        except BackupError as error:
            return error.code
        return "none"

    def backup_is_encrypted(self, filename: str) -> bool:
        """Whether a named file in the backup folder is encrypted, by its magic bytes.

        By the bytes at the front, never by the name: the extension does not change when a backup
        is encrypted, exactly so that a renamed file cannot lie about what it is.
        """
        destination, _ = self._dirs()
        return looks_encrypted(destination / filename)

    def the_safety_backup_is_encrypted(self) -> bool:
        _, staging = self._dirs()
        safety = staging.parent / "safety"
        files = sorted(p for p in safety.iterdir() if p.is_file())
        if not files:
            return False
        return files[0].read_bytes()[:6] == b"OGIBAK"

    @staticmethod
    def verifying_says(path: str) -> str:
        """``ok`` when the archive checks out, otherwise the error code."""
        try:
            verify_backup(Path(path))
        except BackupError as error:
            return error.code
        return "ok"

    @staticmethod
    def reading_the_manifest_says(path: str) -> str:
        try:
            read_manifest(Path(path))
        except BackupError as error:
            return error.code
        return "ok"

    @staticmethod
    def all_archive_text(path: str) -> str:
        """Every member decoded as text, so a scan can look through the whole archive."""
        pieces: list[str] = []
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                pieces.append(archive.read(info.filename).decode("utf-8", errors="replace"))
        return "\n".join(pieces)

    # -- damaging a backup on purpose -------------------------------------------

    @staticmethod
    def _copy(path: str, label: str) -> Path:
        source = Path(path)
        target = source.with_name(f"{label}-{source.name}")
        shutil.copy(source, target)
        return target

    def a_copy_with_a_flipped_byte_inside(self, path: str, table: str) -> str:
        """A copy of the backup with one byte changed inside a table's Parquet data."""
        target = self._copy(path, "flipped")
        with zipfile.ZipFile(target) as archive:
            info = archive.getinfo(f"{TABLE_PREFIX}{table}.parquet")
        offset = info.header_offset + 30 + len(info.filename) + len(info.extra) + 20
        data = bytearray(target.read_bytes())
        data[offset] ^= 0xFF
        target.write_bytes(bytes(data))
        return str(target)

    def a_copy_with_an_extra_file(self, path: str, name: str) -> str:
        target = self._copy(path, "extra")
        with zipfile.ZipFile(target, "a") as archive:
            archive.writestr(name, b"smuggled in beside the checked files")
        return str(target)

    def a_copy_cut_short(self, path: str) -> str:
        target = self._copy(path, "cut")
        whole = target.read_bytes()
        target.write_bytes(whole[: int(len(whole) * 0.7)])
        return str(target)

    def a_copy_whose_manifest_says(self, path: str, **changes: Any) -> str:
        """A copy whose manifest has been edited, as a hand-made or older file might be."""
        target = self._copy(path, "edited")
        with zipfile.ZipFile(target) as archive:
            members = [
                (info.filename, archive.read(info.filename))
                for info in archive.infolist()
                if not info.is_dir()
            ]
        raw = json.loads(dict(members)[MANIFEST_NAME])
        for key, value in changes.items():
            if value == "<<drop>>":
                raw.pop(key, None)
            else:
                raw[key] = value
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, payload in members:
                archive.writestr(
                    name,
                    json.dumps(raw, indent=2, sort_keys=True).encode("utf-8")
                    if name == MANIFEST_NAME
                    else payload,
                )
        return str(target)

    def a_copy_without(self, path: str, member: str) -> str:
        """A copy with one member left out, the manifest untouched."""
        target = self._copy(path, "missing")
        with zipfile.ZipFile(target) as archive:
            members = [
                (info.filename, archive.read(info.filename))
                for info in archive.infolist()
                if not info.is_dir() and info.filename != member
            ]
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, payload in members:
                archive.writestr(name, payload)
        return str(target)
