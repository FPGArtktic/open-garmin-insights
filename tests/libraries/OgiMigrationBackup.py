"""Robot keyword library for the backup written before a migration.

Keywords return plain data and never assert: the .robot suite does the asserting, so a failure
names the behaviour that broke rather than the helper that noticed.
"""

from __future__ import annotations

import os
from importlib import resources
from pathlib import Path
from typing import Any

from OgiDatabase import _redirect_application_directories

from open_garmin_insights.db import Database, DatabaseError, initialise

_redirect_application_directories()


class OgiMigrationBackup:
    """Builds the one situation the pre-migration backup exists for.

    A database brought up to date by this build has nothing pending, so the interesting branch
    is unreachable from the outside without a migration newer than every one shipped. A probe
    migration is therefore written into the package's own migrations directory and removed
    afterwards: that exercises `available_migrations()` for real rather than standing in for
    it, which is the whole point — the function reads files through `importlib.resources`, and
    a substitute would prove only that the substitute works.
    """

    ROBOT_LIBRARY_SCOPE = "TEST"
    PROBE = "9999_probe_for_the_pre_migration_backup.sql"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._previous: tuple[str, str | None, bool] = ("", None, False)
        self._probe: Path | None = None

    def _migrations_directory(self) -> Path:
        from open_garmin_insights import migrations

        found = Path(str(resources.files(migrations.__name__)))
        if not found.is_dir():  # pragma: no cover - a wheel would not be writable anyway
            raise RuntimeError(f"migrations are not a real directory: {found}")
        return found

    def add_a_migration_this_build_has_not_applied(self) -> str:
        """Write a harmless migration newer than every applied one. Returns its name."""
        target = self._migrations_directory() / self.PROBE
        target.write_text(
            "CREATE TABLE IF NOT EXISTS probe_for_the_backup_test (id INTEGER);\n",
            encoding="utf-8",
        )
        self._probe = target
        return target.name

    def remove_the_added_migration(self) -> bool:
        """Take the probe away again. Returns whether a file was removed."""
        target = self._probe or (self._migrations_directory() / self.PROBE)
        self._probe = None
        existed = target.exists()
        target.unlink(missing_ok=True)
        return existed

    def the_schema_version_of_this_build(self) -> int:
        """What this build migrates to, so no test has to write the number down."""
        from open_garmin_insights import SCHEMA_VERSION

        return SCHEMA_VERSION

    def start_against(self, path: str, backup_dir: str, language: str = "en") -> dict[str, Any]:
        """Open a database the way `app.py` does, with settings, and report what happened."""
        from open_garmin_insights.config import Settings

        self.close()
        settings = Settings(backup_dir=backup_dir, language=language)  # type: ignore[arg-type]
        self._database = initialise(Path(path), language, settings=settings)  # type: ignore[arg-type]
        return {
            "schema_version": self._database.schema_version(),
            "applied": list(self._database.applied_versions()),
        }

    def starting_fails_with(self, path: str, backup_dir: str) -> str:
        """Open as above but report the refusal instead of raising. Returns the message."""
        from open_garmin_insights.config import Settings

        self.close()
        settings = Settings(backup_dir=backup_dir)
        try:
            self._database = initialise(Path(path), "en", settings=settings)
        except DatabaseError as error:
            return str(error)
        return ""

    def pretend_the_folder_is_synchronised(self, folder: str) -> str:
        """Make *folder* look like one a sync client mirrors, and remember what to put back."""
        from open_garmin_insights.cloud import ENVIRONMENT_ROOTS

        variable = ENVIRONMENT_ROOTS[0][0]
        self._previous = (variable, os.environ.get(variable), variable in os.environ)
        os.environ[variable] = folder
        return folder

    def stop_pretending(self) -> None:
        variable, previous, was_set = self._previous
        if not variable:
            return
        if was_set and previous is not None:
            os.environ[variable] = previous
        else:
            os.environ.pop(variable, None)
        self._previous = ("", None, False)

    def the_folder_an_automatic_copy_lands_in(self) -> str:
        from open_garmin_insights.config import data_dir

        return str(data_dir() / "backups")

    def backups_in(self, directory: str) -> list[str]:
        folder = Path(directory)
        if not folder.is_dir():
            return []
        return sorted(entry.name for entry in folder.iterdir() if entry.is_file())

    def rows_in(self, table: str) -> int:
        if self._database is None:
            raise RuntimeError("no database is open")
        row = self._database.query_one(f'SELECT count(*) FROM "{table}"')
        return int(row[0]) if row else 0

    def put_one_row_in_the_database(self) -> int:
        """A database with nothing in it is not what this protects. Returns rows after."""
        if self._database is None:
            raise RuntimeError("no database is open")
        with self._database.transaction() as cursor:
            cursor.execute(
                "INSERT INTO weight (day, kg, source) VALUES (DATE '2026-12-20', 80.0, 'manual')"
            )
        return self.rows_in("weight")

    def close(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None
