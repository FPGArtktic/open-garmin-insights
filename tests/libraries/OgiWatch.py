"""Robot keyword library for importing from a mounted watch folder.

Keywords build a folder shaped like a real watch, run the real importer over it and return plain
data. They never assert: the .robot suite does that, so a failure names the behaviour that broke
rather than the helper that noticed it.

The folders are synthetic. The author's own watch copy is git-ignored and carries real GPS
positions and a device serial, so what it taught -- ``GARMIN/Activity`` holding ``*.fit`` beside
``GARMIN/Monitor`` holding ``*.FIT``, flat, no ``Sleep`` folder at all -- is reproduced here with
files the SDK's encoder writes.
"""

from __future__ import annotations

import datetime as dt
import os
import tempfile
from pathlib import Path
from typing import Any

import fit_fixtures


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

from open_garmin_insights.db import Database, initialise  # noqa: E402
from open_garmin_insights.garmin import watch  # noqa: E402

START = dt.datetime(2026, 5, 1, 6, 0, 0, tzinfo=dt.UTC)


class OgiWatch:
    """Builds watch folders and reports what the importer did with them."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None

    # -- lifecycle ----------------------------------------------------------

    def start_a_database(self) -> None:
        """A fresh in-memory database with the migrations applied."""
        self.close_the_database()
        self._database = initialise(None, "en")

    def close_the_database(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    @property
    def _db(self) -> Database:
        if self._database is None:
            raise RuntimeError("call 'Start A Database' first")
        return self._database

    # -- building a folder --------------------------------------------------

    def build_a_watch_folder(
        self,
        root: str,
        activities: int = 3,
        *,
        garmin_name: str = "GARMIN",
        activity_name: str = "Activity",
        suffix: str = ".fit",
        monitor_files: int = 1,
    ) -> str:
        """A folder shaped like a mounted watch, and the path to its root.

        ``garmin_name`` and ``activity_name`` are arguments because a folder copied off a watch
        by a file manager can arrive in another case, and on a case-sensitive filesystem that is
        a different name.
        """
        base = Path(root)
        activity_dir = base / garmin_name / activity_name
        activity_dir.mkdir(parents=True, exist_ok=True)
        for index in range(activities):
            start = START + dt.timedelta(days=index)
            data = fit_fixtures.build_activity(start=start, file_number=index)
            name = start.strftime("%Y-%m-%d-%H-%M-%S") + suffix
            (activity_dir / name).write_bytes(data)
        if monitor_files:
            monitor = base / garmin_name / "Monitor"
            monitor.mkdir(parents=True, exist_ok=True)
            for index in range(monitor_files):
                # Upper case, as the watch writes them, and a monitoring file rather than an
                # activity: neither may be imported as an activity.
                (monitor / f"MCIG{index:04d}.FIT").write_bytes(fit_fixtures.build_monitoring_file())
        return str(base)

    def put_a_stray_file_in(self, folder: str, name: str, text: str = "not a fit file") -> str:
        """A file the importer should ignore or refuse, depending on its name."""
        path = Path(folder) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def make_an_empty_activity_folder(self, root: str) -> str:
        """``GARMIN/Activity`` with nothing in it, which a watch straight out of the box has."""
        (Path(root) / "GARMIN" / "Activity").mkdir(parents=True, exist_ok=True)
        return str(root)

    def activity_folder_path_in(self, root: str) -> str:
        """What the scanner resolves *root* to, or ``none``."""
        found = watch.activity_folder(Path(root))
        return "none" if found is None else str(found)

    def fit_files_in(self, folder: str) -> list[str]:
        """The names the scanner would import from *folder*, in the order it would use."""
        return [path.name for path in watch.fit_files(Path(folder))]

    # -- importing ----------------------------------------------------------

    def import_from(self, folder: str) -> list[dict[str, Any]]:
        """Run the real importer over a folder and return one row per file."""
        outcomes = watch.import_folder(self._db, Path(folder))
        return [
            {
                "filename": outcome.filename,
                "result": outcome.result,
                "detail": outcome.detail,
                "activity_id": outcome.activity_id,
            }
            for outcome in outcomes
        ]

    def import_refusal_from(self, folder: str) -> str:
        """The code a folder is refused with, or ``none`` when it is accepted."""
        try:
            watch.import_folder(self._db, Path(folder))
        except watch.WatchError as error:
            return error.code
        return "none"

    def results_of(self, rows: list[dict[str, Any]]) -> list[str]:
        """Just the result column, which is what most assertions are about."""
        return [str(row["result"]) for row in rows]

    def activity_count(self) -> int:
        row = self._db.query_one("SELECT count(*) FROM activity")
        return int(row[0]) if row else 0

    def import_log_rows(self) -> list[dict[str, Any]]:
        return self._db.query_dicts(
            "SELECT kind, filename, result, detail FROM import_log ORDER BY import_log_id"
        )

    def watch_error_codes(self) -> list[str]:
        """Every code the module declares, so the suite can check the set is complete."""
        return sorted(watch.WATCH_CODES)

    # -- proving the watch is untouched -------------------------------------

    def snapshot_of(self, folder: str) -> list[str]:
        """Every file under *folder*, with its size and modification time.

        This is how "read-only, always" is checked: the promise is that a failed import cannot
        cost the athlete data that exists nowhere else, and the only way to show it is to compare
        the tree before and after.
        """
        base = Path(folder)
        rows: list[str] = []
        for path in sorted(base.rglob("*")):
            stat = path.stat()
            kind = "d" if path.is_dir() else "f"
            size = 0 if path.is_dir() else stat.st_size
            rows.append(f"{kind}|{path.relative_to(base).as_posix()}|{size}|{stat.st_mtime_ns}")
        return rows

    # -- the suggestions ----------------------------------------------------

    def suggested_folders(self) -> list[str]:
        """What the application would offer. An empty list is an ordinary answer."""
        return [str(folder) for folder in watch.likely_folders()]

    def suggested_folders_under(self, runtime_dir: str) -> list[str]:
        """The suggestions when ``XDG_RUNTIME_DIR`` points at a folder this test built.

        Windows has no such variable and takes the drive-letter path instead, so the suite skips
        this there rather than asserting a Linux answer on a Windows runner.
        """
        previous = os.environ.get("XDG_RUNTIME_DIR")
        os.environ["XDG_RUNTIME_DIR"] = runtime_dir
        try:
            return [str(folder) for folder in watch.likely_folders()]
        finally:
            if previous is None:
                os.environ.pop("XDG_RUNTIME_DIR", None)
            else:
                os.environ["XDG_RUNTIME_DIR"] = previous

    def this_is_windows(self) -> bool:
        return os.name == "nt"

    # -- the settings file --------------------------------------------------

    def settings_on_disk(self) -> dict[str, Any]:
        """The settings file as it stands, which is not the same as the running settings.

        The two differ by exactly the one-off flags, so a test that wants to know whether a
        request made one of them permanent has to read the file rather than ask the API.
        """
        import json

        from open_garmin_insights.config import settings_path

        path = settings_path()
        if not path.exists():
            return {}
        return dict(json.loads(path.read_text(encoding="utf-8")))

    def forget_the_settings_file(self) -> None:
        """Delete the settings file, so a test starts from the defaults."""
        from open_garmin_insights.config import settings_path

        settings_path().unlink(missing_ok=True)
