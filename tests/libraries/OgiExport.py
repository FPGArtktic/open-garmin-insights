"""Robot keyword library for the plain CSV and JSON export.

Keywords return plain data and never assert: the ``.robot`` suite does the asserting, so a
failure names the behaviour that broke rather than the helper that noticed.

The export is read back the way a user's own tool would read it — a ZIP, then bytes, then a
parser — rather than through the writer's own helpers, because a round trip through the same
code proves nothing about whether anything else can open the file.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from open_garmin_insights.db import Database, initialise
from open_garmin_insights.export import (
    BOM,
    INTERNAL_TABLES,
    ExportError,
    _free_name,
    export_everything,
    exportable_tables,
    unit_of,
)


def _redirect_application_directories() -> None:
    """Never let a suite touch the real user data directory."""
    for variable, suffix in (("OGI_DATA_DIR", "data"), ("OGI_DOCUMENTS_DIR", "documents")):
        if not os.environ.get(variable):
            path = Path(tempfile.gettempdir()) / f"ogi-robot-{suffix}"
            path.mkdir(parents=True, exist_ok=True)
            os.environ[variable] = str(path)


_redirect_application_directories()


class OgiExport:
    """Write exports from an in-memory database and read them back as a stranger would."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._directory: Path | None = None

    # -- the database under test ------------------------------------------------

    def open_a_database_with_a_little_of_everything(self) -> int:
        """An in-memory database, migrated, with one row in every table.

        Every table is filled on purpose. A table with no rows exports as an empty JSON array,
        which has no keys, so an export could drop or rename a column there and no comparison
        against the schema would notice. The rows are also chosen for what they do to a file: a
        Polish name for the encoding, a value holding a quote and a comma for the quoting, a
        left-out field for the difference between an empty string and a missing value, and a
        JSON column for a value that is itself a document.
        """
        self._database = initialise(None, language="pl")
        database = self._database
        for statement in (
            """
            INSERT INTO food_item (food_item_id, ean, name, brand, kcal_100g,
                                   protein_100g, carbs_100g, fat_100g, source)
            VALUES (1, '5901234123457', 'Śniadanie "mistrzów", duże', NULL,
                    250.5, 10.0, 30.0, 8.5, 'manual')
            """,
            """
            INSERT INTO weight (day, source, kg, body_fat_pct)
            VALUES (DATE '2026-12-20', 'manual', 78.4, 17.5)
            """,
            """
            INSERT INTO activity (activity_id, source, sport, sub_sport, name, start_time,
                                  local_date, duration_s, moving_duration_s, distance_m,
                                  avg_speed_mps, avg_hr_bpm, dedupe_key, has_records)
            VALUES ('a-1', 'fit', 'running', NULL, 'Poranny bieg',
                    TIMESTAMPTZ '2026-12-20 06:25:00+00', DATE '2026-12-20',
                    3600.0, 3540.0, 10000.0, 2.778, 146, 'k-1', true)
            """,
            """
            INSERT INTO activity_record
                   (activity_id, elapsed_s, recorded_at, hr_bpm, latitude, longitude)
            VALUES ('a-1', 0.0, TIMESTAMPTZ '2026-12-20 06:25:00+00', 110, 52.2297, 21.0122),
                   ('a-1', 1.0, TIMESTAMPTZ '2026-12-20 06:25:01+00', 112, 52.2298, 21.0123),
                   ('a-1', 4.0, TIMESTAMPTZ '2026-12-20 06:25:04+00', NULL, NULL, NULL)
            """,
            """
            INSERT INTO activity_lap (activity_id, lap_index, start_time, duration_s, distance_m,
                                      avg_hr_bpm, avg_speed_mps)
            VALUES ('a-1', 0, TIMESTAMPTZ '2026-12-20 06:25:00+00', 1800.0, 5000.0, 142, 2.778)
            """,
            """
            INSERT INTO activity_hr_zone (activity_id, zone_index, lower_bpm, upper_bpm,
                                          duration_s)
            VALUES ('a-1', 3, 145, 160, 900.0)
            """,
            """
            INSERT INTO daily_summary (day, steps, distance_m, active_kcal, resting_hr_bpm,
                                       spo2_avg_pct, source)
            VALUES (DATE '2026-12-20', 11240, 8600.0, 520, 48, 96.5, 'garmin')
            """,
            """
            INSERT INTO sleep (day, start_time, end_time, duration_s, deep_s, light_s, rem_s,
                               awake_s, sleep_score, source)
            VALUES (DATE '2026-12-20', TIMESTAMPTZ '2026-12-19 22:10:00+00',
                    TIMESTAMPTZ '2026-12-20 05:55:00+00', 27900.0, 5400.0, 16200.0, 5400.0,
                    900.0, 78, 'garmin')
            """,
            """
            INSERT INTO hrv (day, last_night_avg_ms, weekly_avg_ms, status, source)
            VALUES (DATE '2026-12-20', 62.0, 58.5, 'balanced', 'garmin')
            """,
            """
            INSERT INTO recipe (recipe_id, name, total_weight_g, portions, note)
            VALUES (1, 'Owsianka, "na szybko"', 450.0, 2, NULL)
            """,
            """
            INSERT INTO recipe_ingredient (recipe_id, position, food_item_id, grams)
            VALUES (1, 0, 1, 80.0)
            """,
            """
            INSERT INTO food_log (day, meal_slot_id, food_item_id, name, grams, kcal,
                                  protein_g, carbs_g, fat_g)
            SELECT DATE '2026-12-20', min(meal_slot_id), 1, 'Śniadanie', 80.0, 200.4,
                   8.0, 24.0, 6.8
            FROM meal_slot
            """,
            """
            INSERT INTO water_log (day, ml) VALUES (DATE '2026-12-20', 500)
            """,
            """
            INSERT INTO nutrition_target (weekday, kcal, protein_g, carbs_g, fat_g, water_ml)
            VALUES (-1, 2600.0, 150.0, 300.0, 80.0, 2500)
            """,
            """
            INSERT INTO chart_layout (chart_layout_id, name, layout)
            VALUES (1, 'Tydzień', '{"charts": ["hr", "pace"]}')
            """,
            """
            INSERT INTO sync_state (stream, last_synced_through, last_status, cursor)
            VALUES ('activities', DATE '2026-12-19', 'ok', 'page-7')
            """,
            """
            INSERT INTO import_log (kind, filename, result, activity_id)
            VALUES ('fit', '2026-12-20-06-25-00.fit', 'imported', 'a-1')
            """,
        ):
            database.execute(statement)
        return database.schema_version()

    def plant_a_canary_in_the_database(self, value: str) -> None:
        """Put *value* into a row, so a scan of the archive can be seen working.

        A scan for a secret is green by construction when the database holds none, which is the
        case here: no column in the schema is a token, a key or a password. So the scan is first
        shown finding something it should find, and only then trusted when it finds nothing.
        """
        assert self._database is not None
        self._database.execute("UPDATE food_item SET brand = ? WHERE food_item_id = 1", [value])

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

    def numeric_columns_without_a_unit(self) -> list[str]:
        """Every numeric column in the schema whose name declares no unit, as ``table.column``.

        Enumerated rather than spot-checked: a probe of a handful of names cannot show that the
        promise README.txt makes — a unit for each numeric column — holds for the rest.
        """
        assert self._database is not None
        rows = self._database.query(
            """
            SELECT c.table_name, c.column_name
            FROM information_schema.columns c
            JOIN information_schema.tables t
              ON t.table_schema = c.table_schema AND t.table_name = c.table_name
            WHERE c.table_schema = 'main'
              AND t.table_type = 'BASE TABLE'
              AND c.data_type IN ('BIGINT', 'INTEGER', 'SMALLINT', 'DOUBLE', 'FLOAT', 'DECIMAL')
            ORDER BY c.table_name, c.ordinal_position
            """
        )
        return [
            f"{row[0]}.{row[1]}"
            for row in rows
            if not unit_of(str(row[1])) and str(row[0]) not in INTERNAL_TABLES
        ]

    def take_the_database_away_mid_export(self) -> None:
        """Close the connection but keep the handle, so the next COPY fails inside the export.

        This is how a failed write is reached without depending on file permissions, which
        behave differently on Windows and would make the test platform-specific.
        """
        assert self._database is not None
        self._database.close()

    def close_the_database(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    def tables_the_export_offers(self) -> list[str]:
        assert self._database is not None
        return list(exportable_tables(self._database))

    def rows_in_table(self, table: str) -> int:
        assert self._database is not None
        row = self._database.query_one(f'SELECT count(*) FROM "{table}"')
        return int(row[0]) if row else 0

    # -- writing ----------------------------------------------------------------

    def export_everything_as(self, fmt: str, *tables: str, at: str = "") -> dict[str, Any]:
        """Write one archive and report where it went and what it claims to hold.

        Tables are varargs, not one list argument: Robot passes a bare scalar as a string, and
        ``list("food_item")`` is a list of ten letters, which would be a quietly wrong test.

        ``at`` fixes the creation time, so a suite can predict the filename instead of racing
        the clock. It is an ISO-8601 string; empty means now.
        """
        assert self._database is not None
        if self._directory is None:
            self._directory = Path(tempfile.mkdtemp(prefix="ogi-export-"))
        chosen = list(tables) if tables else None
        when = dt.datetime.fromisoformat(at) if at else None
        result = export_everything(self._database, self._directory, fmt, chosen, now=when)  # type: ignore[arg-type]
        return {
            "path": str(result.path),
            "name": result.path.name,
            "format": result.format,
            "schema_version": result.schema_version,
            "total_rows": result.total_rows,
            "tables": {entry.table: entry.rows for entry in result.tables},
            "files": [entry.filename for entry in result.tables],
        }

    def exporting_as_fails_with(self, fmt: str, *tables: str, at: str = "") -> str:
        """The code the export refused with, or an empty string when it did not refuse.

        The code, not the message: the message can carry an operating-system error whose wording
        differs between Linux and Windows, and the suite runs on both.
        """
        try:
            self.export_everything_as(fmt, *tables, at=at)
        except ExportError as error:
            return error.code
        return ""

    def exporting_no_table_at_all_fails_with(self, fmt: str) -> str:
        """An explicitly empty table list, which varargs cannot express."""
        assert self._database is not None
        if self._directory is None:
            self._directory = Path(tempfile.mkdtemp(prefix="ogi-export-"))
        try:
            export_everything(self._database, self._directory, fmt, [])  # type: ignore[arg-type]
        except ExportError as error:
            return error.code
        return ""

    def the_name_the_next_export_will_take(self, fmt: str, *tables: str, at: str = "") -> str:
        """Ask the module itself, rather than guess: the counter makes the name unguessable."""
        assert self._directory is not None
        when = dt.datetime.fromisoformat(at) if at else dt.datetime.now(dt.UTC)
        chosen = list(tables) if tables else list(exportable_tables(self._database))  # type: ignore[arg-type]
        return _free_name(self._directory, when, fmt, chosen).name  # type: ignore[arg-type]

    def exporting_into_a_file_fails_with(self, fmt: str) -> str:
        """Point the export at a path that is a file, not a folder, and report the code."""
        assert self._database is not None
        blocker = Path(tempfile.mkdtemp(prefix="ogi-export-")) / "not-a-folder"
        blocker.write_text("in the way", encoding="utf-8")
        try:
            export_everything(self._database, blocker, fmt)
        except ExportError as error:
            return error.code
        return ""

    def block_the_name(self, name: str) -> None:
        """Put a directory where the archive wants to land, so the final rename cannot happen.

        A directory is used rather than a read-only file because file permissions behave
        differently on Windows and the suite runs on both.
        """
        assert self._directory is not None
        (self._directory / name).mkdir(parents=True, exist_ok=True)

    def expected_archive_name(self, fmt: str, at: str) -> str:
        """The name an export at that moment will write, so a test can block it in advance."""
        stamp = dt.datetime.fromisoformat(at).strftime("%Y%m%d-%H%M")
        return f"open-garmin-insights-{stamp}-{fmt}.zip"

    def files_beside_the_export(self) -> list[str]:
        """The files in the output folder, so a test can see a partial one if any is left.

        Files only. A test blocks a name by putting a directory there, and a directory the test
        planted itself must not be mistaken for something the export left behind.
        """
        if self._directory is None:
            return []
        return sorted(entry.name for entry in self._directory.iterdir() if entry.is_file())

    # -- reading it back --------------------------------------------------------

    def names_in_the_archive(self, path: str) -> list[str]:
        with zipfile.ZipFile(path) as archive:
            return sorted(archive.namelist())

    def raw_bytes_of(self, path: str, member: str) -> bytes:
        with zipfile.ZipFile(path) as archive:
            return archive.read(member)

    def member_starts_with_a_byte_order_mark(self, path: str, member: str) -> bool:
        return self.raw_bytes_of(path, member).startswith(BOM)

    def csv_rows_of(self, path: str, member: str) -> list[dict[str, str]]:
        """Read a CSV the way a careful script would: utf-8-sig, so the mark is consumed."""
        text = self.raw_bytes_of(path, member).decode("utf-8-sig")
        return [dict(row) for row in csv.DictReader(io.StringIO(text))]

    def csv_headers_of(self, path: str, member: str) -> list[str]:
        """The header row, read with utf-8-sig as README.txt tells a script to read it.

        Separate from ``Csv Rows Of`` on purpose: a table with no rows gives that keyword an
        empty list and the header is lost with it, so the columns could not be checked there.
        """
        text = self.raw_bytes_of(path, member).decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text))
        return next(reader, [])

    def json_rows_of(self, path: str, table: str) -> list[Any]:
        """The rows of a table, whichever of the two JSON shapes it was written in."""
        names = set(self.names_in_the_archive(path))
        if f"{table}.jsonl" in names:
            return self.json_lines_of(path, f"{table}.jsonl")
        return list(self.json_of(path, f"{table}.json"))

    def the_byte_order_mark(self) -> str:
        """The mark itself, so a suite need not write an escape Robot may not read."""
        return BOM.decode("utf-8")

    def decode_bytes(self, raw: bytes, encoding: str = "utf-8") -> str:
        return raw.decode(encoding)

    def archive_contains_text(self, path: str, needle: str) -> bool:
        """Whether *needle* appears anywhere in the archive, member names included."""
        return needle in self.all_archive_text(path)

    def all_archive_text(self, path: str) -> str:
        """Every member decoded as text, plus the member names, as one string to scan.

        Never returned to a suite that would print it: Robot writes return values into
        log.html, which CI uploads. The suite passes it straight to a boolean keyword.
        """
        parts: list[str] = []
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                parts.append(name)
                parts.append(archive.read(name).decode("utf-8", errors="replace"))
        return "\n".join(parts)

    def columns_that_look_like_a_secret(self) -> list[str]:
        """Columns whose name suggests a credential, as ``table.column``.

        The export reads ``information_schema``, so a migration that adds a token column puts it
        in the archive without anyone touching this module. This is the tripwire for that.
        """
        assert self._database is not None
        rows = self._database.query(
            """
            SELECT c.table_name, c.column_name
            FROM information_schema.columns c
            JOIN information_schema.tables t
              ON t.table_schema = c.table_schema AND t.table_name = c.table_name
            WHERE c.table_schema = 'main' AND t.table_type = 'BASE TABLE'
            ORDER BY c.table_name, c.ordinal_position
            """
        )
        suspicious = ("token", "password", "passwd", "secret", "api_key", "apikey", "credential")
        found: list[str] = []
        for table, column in rows:
            lowered = str(column).lower()
            if any(word in lowered for word in suspicious):
                found.append(f"{table}.{column}")
        return found

    def csv_headers_read_naively(self, path: str, member: str) -> list[str]:
        """And the way a careless one would, so a test can pin what the mark costs."""
        text = self.raw_bytes_of(path, member).decode("utf-8")
        reader = csv.reader(io.StringIO(text))
        return next(reader, [])

    def json_of(self, path: str, member: str) -> Any:
        return json.loads(self.raw_bytes_of(path, member).decode("utf-8"))

    def json_lines_of(self, path: str, member: str) -> list[Any]:
        text = self.raw_bytes_of(path, member).decode("utf-8")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def text_of(self, path: str, member: str) -> str:
        return self.raw_bytes_of(path, member).decode("utf-8")

    def every_member_parses_as_json(self, path: str) -> list[str]:
        """The members that would not parse. An empty list is the answer a suite wants."""
        broken: list[str] = []
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if name.endswith(".json"):
                    try:
                        json.loads(archive.read(name).decode("utf-8"))
                    except Exception:  # noqa: BLE001 - the suite is told which, not why
                        broken.append(name)
                elif name.endswith(".jsonl"):
                    for line in archive.read(name).decode("utf-8").splitlines():
                        if not line.strip():
                            continue
                        try:
                            json.loads(line)
                        except Exception:  # noqa: BLE001
                            broken.append(name)
                            break
        return broken

    def unit_declared_by(self, column: str) -> str:
        return unit_of(column) or ""
