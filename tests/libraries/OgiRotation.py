"""Robot keyword library for the two-file rotation in a synchronised folder.

Keywords return plain data and never assert: the .robot suite does the asserting, so a failure
names the behaviour that broke rather than the helper that noticed.

The clock is simulated. A rotation that promotes `latest` only after seven days cannot be tested
against the real one without waiting a week, and a test that waits a week is a test nobody runs.
"""

from __future__ import annotations

import datetime as dt
import shutil
import tempfile
from pathlib import Path
from typing import Any

from OgiDatabase import _redirect_application_directories

from open_garmin_insights import backup as backup_module
from open_garmin_insights.backup import (
    CLOUD_LAST_WEEK,
    CLOUD_LATEST,
    SUFFIX,
    BackupError,
    Rotation,
    backup_created_at,
    read_manifest,
    rotate_cloud_backup,
)
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

_redirect_application_directories()

PASSWORD = "a-long-enough-password"


class OgiRotation:
    """Rotates a folder on a clock the test chooses."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._root: Path | None = None

    # -- lifecycle ----------------------------------------------------------

    def open_a_database_to_back_up(self) -> str:
        """An in-memory database with the schema applied. Returns the cloud folder."""
        self.close()
        self._database = initialise(None, "en")
        self._root = Path(tempfile.mkdtemp(prefix="ogi-rotation-"))
        (self._root / "cloud").mkdir()
        (self._root / "staging").mkdir()
        return str(self._root / "cloud")

    def close(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None
        if self._root is not None:
            shutil.rmtree(self._root, ignore_errors=True)
            self._root = None

    # -- doing it -----------------------------------------------------------

    def _paths(self) -> tuple[Path, Path]:
        assert self._root is not None
        return self._root / "cloud", self._root / "staging"

    def rotate_on_day(self, day: int, password: str = PASSWORD) -> dict[str, Any]:
        """One turn of the rotation, *day* days after an arbitrary fixed start."""
        assert self._database is not None
        cloud, staging = self._paths()
        result: Rotation = rotate_cloud_backup(
            self._database,
            Settings(language="en"),  # type: ignore[arg-type]
            cloud,
            password=password,
            now=dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC) + dt.timedelta(days=int(day)),
            staging_dir=staging,
            chunk_bytes=1024,
        )
        return {
            "latest": result.latest.name,
            "last_week": result.last_week.name if result.last_week else "",
            "promoted": result.promoted,
        }

    def rotating_on_day_fails_with(self, day: int, password: str = PASSWORD) -> str:
        """Try to rotate and return the error code rather than raising."""
        try:
            self.rotate_on_day(day, password)
        except BackupError as error:
            return error.code
        return ""

    # -- looking at the folder ----------------------------------------------

    def files_in_the_cloud_folder(self) -> list[str]:
        cloud, _ = self._paths()
        return sorted(entry.name for entry in cloud.iterdir() if entry.is_file())

    def the_day_recorded_in(self, filename: str) -> str:
        """The creation date the file itself carries, which is what promotion is decided on."""
        cloud, _ = self._paths()
        return backup_created_at(cloud / filename).date().isoformat()

    def rows_recorded_in(self, filename: str, table: str) -> int:
        cloud, _ = self._paths()
        manifest = read_manifest(cloud / filename, PASSWORD)
        return int(manifest.tables.get(table, -1))

    def add_a_row_to_the_database(self, offset: int = 0) -> int:
        """So two turns of the rotation hold visibly different data. Returns rows after.

        The weight is a plausible one because the column carries a CHECK of its own: a test row
        that the schema refuses is not a smaller version of a real one, it is no row at all.
        """
        assert self._database is not None
        with self._database.transaction() as cursor:
            cursor.execute(
                "INSERT INTO weight (day, kg, source) VALUES (?, ?, 'manual')",
                [dt.date(2026, 1, 1) + dt.timedelta(days=int(offset)), 70.0 + int(offset)],
            )
        row = self._database.query_one("SELECT count(*) FROM weight")
        return int(row[0]) if row else 0

    def rotating_on_day_with_a_damaged_write_fails_with(self, day: int) -> str:
        """Rotate while the disk damages the file the moment it is written.

        Nothing the application does can make a backup it has just written fail its own
        verification, so what is simulated here is the storage underneath: `write_backup` runs
        for real, and a byte of the file it produced is flipped before `rotate_cloud_backup`
        reads it back. That is a half-synced download or a bad sector, which is exactly the case
        verification exists to catch, and the verification that catches it is the real one.

        Returns the error code, or the empty string when the rotation went through regardless.
        """
        assert self._database is not None
        cloud, staging = self._paths()
        real_write = backup_module.write_backup

        def write_then_damage(*args: Any, **kwargs: Any) -> Any:
            written = real_write(*args, **kwargs)
            raw = bytearray(written.path.read_bytes())
            raw[len(raw) // 2] ^= 0xFF
            written.path.write_bytes(bytes(raw))
            return written

        backup_module.write_backup = write_then_damage
        try:
            rotate_cloud_backup(
                self._database,
                Settings(language="en"),  # type: ignore[arg-type]
                cloud,
                password=PASSWORD,
                now=dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC) + dt.timedelta(days=int(day)),
                staging_dir=staging,
                chunk_bytes=1024,
            )
        except BackupError as error:
            return error.code
        finally:
            backup_module.write_backup = real_write
        return ""

    def leave_a_file_from_an_unfinished_turn(self) -> str:
        """A `-rotating` file, as a crash between writing and renaming would leave."""
        cloud, _ = self._paths()
        stray = cloud / f"open-garmin-insights-20260101-1200-rotating{SUFFIX}"
        stray.write_bytes(b"half a backup")
        return stray.name

    def wreck_the_file_called(self, filename: str) -> bool:
        """Make a file unreadable in place. Returns whether it was there to wreck."""
        cloud, _ = self._paths()
        target = cloud / filename
        if not target.exists():
            return False
        target.write_bytes(b"this is not a backup any more")
        return True

    def the_fixed_names(self) -> dict[str, str]:
        return {"latest": CLOUD_LATEST, "last_week": CLOUD_LAST_WEEK}
