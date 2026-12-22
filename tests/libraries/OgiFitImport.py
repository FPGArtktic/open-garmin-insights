"""Robot keyword library for the FIT importer.

Keywords build a file, run the real importer over it and return plain data. They never assert:
the .robot suite does that, so a failure names the behaviour that broke rather than the helper
that noticed it.

Fixtures come from :mod:`fit_fixtures`, which writes them with the Garmin SDK's own encoder. No
FIT file is committed: the only real ones available carry the author's GPS positions and the
watch's serial number.
"""

from __future__ import annotations

import datetime as dt
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import fit_fixtures


def _redirect_application_directories() -> None:
    """Never let a suite touch the real user data directory.

    ``tests/robot/__init__.robot`` sets these for a whole run, but a single suite run skips it.
    """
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
from open_garmin_insights.garmin import fit_import  # noqa: E402

#: Files the suite has built, by the name a test gave them, so a .robot test can pass a name
#: around instead of bytes.
_BUILT: dict[str, bytes] = {}


def _plain(value: Any) -> Any:
    """Datetimes and dates as ISO strings, so Robot compares text rather than objects."""
    if isinstance(value, dt.datetime):
        return value.astimezone(dt.UTC).isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


class OgiFitImport:
    """Builds FIT files and runs the importer over them."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None

    # -- lifecycle ----------------------------------------------------------

    def open_importer_database(self) -> int:
        """An empty in-memory database with every migration applied. Returns the schema version."""
        self.close_importer_database()
        self._database = initialise(None, "en")
        _BUILT.clear()
        return self._database.schema_version()

    def close_importer_database(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    @property
    def _db(self) -> Database:
        if self._database is None:
            raise AssertionError("open the importer database first")
        return self._database

    # -- building fixtures --------------------------------------------------

    def build_activity_file(self, name: str = "activity.fit", **fields: Any) -> int:
        """Build an activity file under *name*. Returns its size in bytes.

        Every keyword argument is passed to ``fit_fixtures.build_activity``, so a test switches
        one thing off by naming it: ``with_zones=${False}``, ``serial=${None}``, ``laps=0``.
        """
        _BUILT[name] = fit_fixtures.build_activity(**self._coerce(fields))
        return len(_BUILT[name])

    def build_monitoring_file(self, name: str = "device.fit") -> int:
        """A FIT file with no session, like the watch's own device and monitoring files."""
        _BUILT[name] = fit_fixtures.build_monitoring_file()
        return len(_BUILT[name])

    def build_non_fit_file(self, name: str = "photo.fit") -> int:
        """Bytes that are not FIT at all, under a name that claims they are."""
        _BUILT[name] = fit_fixtures.build_not_fit_bytes()
        return len(_BUILT[name])

    def build_truncated_file(self, name: str = "cut.fit", keep: float = 0.5) -> int:
        """An activity file cut short, as a half-copied file off a watch is."""
        _BUILT[name] = fit_fixtures.build_truncated_activity(keep=float(keep))
        return len(_BUILT[name])

    def build_empty_file(self, name: str = "empty.fit") -> int:
        _BUILT[name] = b""
        return 0

    def build_zip_file(
        self, name: str, entries: list[str], directories: list[str] | None = None
    ) -> int:
        """Zip the already-built files named in *entries* into an archive called *name*.

        An entry may be given as ``path/inside.fit=built-name`` to place a built file at another
        path inside the archive, which is how a Garmin account export is imitated.
        """
        payload: list[tuple[str, bytes]] = []
        for entry in entries:
            inside, _, source = entry.partition("=")
            payload.append((inside, _BUILT[source or inside]))
        _BUILT[name] = fit_fixtures.build_zip(payload, directories=directories)
        return len(_BUILT[name])

    def build_text_entry(self, name: str, text: str = "not a fit file") -> int:
        """A non-FIT entry to sit beside the activities inside an archive."""
        _BUILT[name] = text.encode("utf-8")
        return len(_BUILT[name])

    def build_broken_zip(self, name: str = "broken.zip") -> int:
        _BUILT[name] = fit_fixtures.build_not_a_zip()
        return len(_BUILT[name])

    def get_file_size(self, name: str) -> int:
        return len(_BUILT[name])

    def corrupt_built_file(self, name: str, at: int = 80, length: int = 24) -> int:
        """Overwrite a stretch of a built file, as a bad transfer would."""
        data = bytearray(_BUILT[name])
        end = min(len(data), int(at) + int(length))
        for index in range(int(at), end):
            data[index] = 0xFF
        _BUILT[name] = bytes(data)
        return len(_BUILT[name])

    # -- running the importer -----------------------------------------------

    def parse_activity_file(self, name: str, time_zone: str = "UTC") -> dict[str, Any]:
        """Parse without storing. Returns the activity, its laps, records and zones as data."""
        parsed = fit_import.parse_activity(_BUILT[name], time_zone=time_zone)
        return {
            "activity": _plain(parsed.activity),
            "laps": _plain(parsed.laps),
            "records": _plain(parsed.records),
            "hr_zones": _plain(parsed.hr_zones),
        }

    def parsing_should_be_refused(self, name: str, time_zone: str = "UTC") -> dict[str, str]:
        """Parse a file expected to be rejected. Returns the exception type and message."""
        try:
            fit_import.parse_activity(_BUILT[name], time_zone=time_zone)
        except Exception as exc:  # noqa: BLE001 - the type is what the suite asserts on
            return {"type": type(exc).__name__, "message": str(exc)}
        return {"type": "", "message": ""}

    def import_file(self, name: str, time_zone: str = "UTC") -> dict[str, Any]:
        """Import one file through the real entry point. Returns the outcome as a dictionary."""
        outcome = fit_import.import_fit(self._db, name, _BUILT[name], time_zone=time_zone)
        return asdict(outcome)

    def import_files(self, *names: str, time_zone: str = "UTC") -> list[dict[str, Any]]:
        """Import a batch exactly as an upload does, zip archives included."""
        uploads = [(name, _BUILT[name]) for name in names]
        return [
            asdict(o) for o in fit_import.import_uploads(self._db, uploads, time_zone=time_zone)
        ]

    def store_activity_file(self, name: str, time_zone: str = "UTC") -> dict[str, Any]:
        """Parse and store without the duplicate check, so ``store()`` itself can be tested.

        ``import_fit`` would report a second write of the same activity as a duplicate and never
        reach ``store()``, but ``store()`` is what has to replace an activity's children when a
        file is imported again after being re-recorded.
        """
        parsed = fit_import.parse_activity(_BUILT[name], time_zone=time_zone)
        fit_import.store(self._db, parsed)
        return {
            "activity_id": parsed.activity["activity_id"],
            "laps": len(parsed.laps),
            "records": len(parsed.records),
            "hr_zones": len(parsed.hr_zones),
        }

    # -- looking at what landed ---------------------------------------------

    def count_rows(self, table: str) -> int:
        row = self._db.query_one(f"SELECT count(*) FROM {self._table(table)}")
        return int(row[0]) if row else 0

    def get_row_counts(self) -> dict[str, int]:
        """Every table the importer writes, counted. One keyword, so a test compares one value."""
        return {
            table: self.count_rows(table)
            for table in ("activity", "activity_lap", "activity_hr_zone", "activity_record")
        }

    def get_activities(self) -> list[dict[str, Any]]:
        return _plain(self._db.query_dicts("SELECT * FROM activity ORDER BY start_time"))

    def get_laps(self, activity_id: str) -> list[dict[str, Any]]:
        return _plain(
            self._db.query_dicts(
                "SELECT * FROM activity_lap WHERE activity_id = ? ORDER BY lap_index",
                [activity_id],
            )
        )

    def get_records(self, activity_id: str) -> list[dict[str, Any]]:
        return _plain(
            self._db.query_dicts(
                "SELECT * FROM activity_record WHERE activity_id = ? ORDER BY elapsed_s",
                [activity_id],
            )
        )

    def get_hr_zones(self, activity_id: str) -> list[dict[str, Any]]:
        return _plain(
            self._db.query_dicts(
                "SELECT * FROM activity_hr_zone WHERE activity_id = ? ORDER BY zone_index",
                [activity_id],
            )
        )

    def get_import_log(self) -> list[dict[str, Any]]:
        return _plain(self._db.query_dicts("SELECT * FROM import_log ORDER BY import_log_id"))

    def find_text_in_database(self, needle: str) -> list[str]:
        """Every ``table.column`` whose text holds *needle*, anywhere in the database.

        This is how the suite proves the device serial number is never stored: it searches rather
        than checking the columns someone thought of, so a new column cannot leak it unnoticed.
        """
        hits: list[str] = []
        tables = [
            row["table_name"]
            for row in self._db.query_dicts(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'main' ORDER BY table_name"
            )
        ]
        for table in tables:
            columns = self._db.query_dicts(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'main' AND table_name = ? ORDER BY ordinal_position",
                [table],
            )
            for column in columns:
                name = column["column_name"]
                found = self._db.query_one(
                    f"SELECT count(*) FROM {self._table(table)} "
                    f"WHERE CAST({self._table(name)} AS VARCHAR) LIKE ?",
                    [f"%{needle}%"],
                )
                if found and int(found[0]):
                    hits.append(f"{table}.{name}")
        return hits

    # -- helpers ------------------------------------------------------------

    @staticmethod
    def _table(name: str) -> str:
        """A validated identifier, since DuckDB cannot parameterise one."""
        if not name.replace("_", "").isalnum():
            raise AssertionError(f"not an identifier: {name!r}")
        return name

    @staticmethod
    def _coerce(fields: dict[str, Any]) -> dict[str, Any]:
        """Turn Robot's strings into the types the builder expects.

        Robot passes ``laps=0`` as the string ``'0'``; the builder needs an int. A test can still
        pass a real value with ``${0}``, and that comes through untouched.
        """
        numeric_int = {
            "records",
            "laps",
            "serial",
            "file_number",
            "avg_hr",
            "max_hr",
            "total_ascent",
            "kcal",
            "avg_cadence",
        }
        numeric_float = {
            "duration_s",
            "distance_m",
            "avg_speed_mps",
            "plain_avg_speed_mps",
            "record_interval_s",
            "latitude",
            "longitude",
            "local_offset_h",
            "avg_fractional_cadence",
        }
        out: dict[str, Any] = {}
        for key, value in fields.items():
            if isinstance(value, str) and key in numeric_int:
                out[key] = int(value)
            elif isinstance(value, str) and key in numeric_float:
                out[key] = float(value)
            else:
                out[key] = value
        return out
