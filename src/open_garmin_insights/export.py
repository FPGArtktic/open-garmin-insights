"""The plain export: CSV and JSON that any program can open.

This is **not** a backup and never a restore path. It loses types, it cannot tell an empty
string from ``NULL`` without convention, and it carries no checksums and no manifest, so a
restore from it would silently produce a subtly different database. Restoring is
``.ogibackup`` only. See `ADR 0013 <../../docs/adr/0013-the-plain-export.md>`_.

Everything the writer relies on was measured against the installed DuckDB rather than assumed;
the measurements and the reasons live in the ADR.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import logging
import re
import shutil
import tempfile
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import duckdb

from . import SCHEMA_VERSION
from .config import staging_root, unique_path
from .db import Database

logger = logging.getLogger(__name__)

Format = Literal["csv", "json"]
FORMATS: tuple[Format, ...] = ("csv", "json")

#: DuckDB writes no byte-order mark. Excel on Windows then reads a CSV in the system code page
#: and turns ``Śniadanie`` into ``Åšniadanie``, so the CSV writer prepends one itself. JSON never
#: gets one: a leading mark makes ``json.loads`` refuse the file outright.
BOM = b"\xef\xbb\xbf"

#: Written one object per line rather than as one array. A single 200 000-element array has to
#: be parsed whole before anything can be read from it.
TIME_SERIES_TABLES = frozenset({"activity_record"})

#: The migration ledger is the application's bookkeeping, not the user's data.
INTERNAL_TABLES = frozenset({"schema_migration"})

#: A public catalogue the user downloaded and can download again, which is a third thing: neither
#: bookkeeping nor theirs. Measured in ADR 0018, it would add at least 113 MB to every backup -
#: rewritten on every scheduled cloud run - and 341 MB to a plain export, for data that exists
#: elsewhere. The backup and the export both read :func:`exportable_tables`, so this one entry
#: keeps it out of both, and a restore leaves it empty.
CATALOGUE_TABLES = frozenset({"off_product"})

#: The secret that shifts a route's hidden circle (ADR 0030). It goes into the backup, because a
#: restore that made a new one would give the same home a second, independent centre, and it
#: stays out of the plain export, which has no use for it: :func:`backed_up_tables` adds it back.
KEY_TABLES = frozenset({"privacy_key"})

#: What a column's name says it holds. The export's own readers need this because the numbers
#: carry no unit of their own once they leave the database.
UNIT_SUFFIXES: tuple[tuple[str, str], ...] = (
    # The per-100 g family comes first: `protein_100g` ends with `0g`, not `_g`, so without
    # these two it matches nothing at all and the column is reported as having no unit.
    ("kcal_100g", "kilocalories per 100 grams"),
    ("_100g", "grams per 100 grams"),
    ("_mps", "metres per second"),
    # `_ms` must precede `_s`, or `avg_hrv_ms` is reported in seconds.
    ("_ms", "milliseconds"),
    ("_brpm", "breaths per minute"),
    ("_bpm", "beats per minute"),
    ("_spm", "strokes per minute"),
    ("_rpm", "revolutions per minute"),
    ("_pct", "per cent"),
    ("_kcal", "kilocalories"),
    ("_kg", "kilograms"),
    ("_m", "metres"),
    ("_s", "seconds"),
    ("_g", "grams"),
    ("_c", "degrees Celsius"),
    ("_w", "watts"),
    ("_ml", "millilitres"),
)


#: Columns whose whole name carries the unit, where no suffix rule can reach it. A heuristic on
#: suffixes gets most of the schema; these are the rest, named one at a time rather than left
#: unitless, because README.txt promises a unit for every numeric column.
UNIT_BY_COLUMN: dict[str, str] = {
    "latitude": "degrees",
    "longitude": "degrees",
    "grams": "grams",
    "steps": "steps",
    "floors_climbed": "floors",
    # Minutes, not seconds: this is Garmin's own figure and the only duration in the schema that
    # is not in seconds, which is exactly why it has to be written down.
    "intensity_minutes_moderate": "minutes",
    "intensity_minutes_vigorous": "minutes",
    "bmi": "kilograms per square metre",
    # The fasting counter's goal: hours, because a fast is planned in hours and 16 reads as 16.
    "goal_hours": "hours",
}


#: A table name DuckDB will accept as a bare identifier. Names come from `information_schema`,
#: never from a request, but SQL cannot take an identifier as a parameter, so the name is
#: checked against this before it is ever interpolated. That is what makes the interpolation
#: below provably safe rather than merely believed to be.
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _identifier(name: str) -> str:
    """Answer *name* quoted for SQL, or refuse it."""
    if not _IDENTIFIER.match(name):
        raise ExportError("not_a_table_name", f"not a table name: {name!r}")
    return f'"{name}"'


class ExportError(RuntimeError):
    """The export could not be written. The partial file is removed before this is raised.

    Carries a machine-readable ``code`` as well as a message, because the API returns codes and
    never translated sentences, and because the message can hold an operating-system error with
    an absolute path in it — useful in a log, wrong in a response.
    """

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class TableExport:
    """One table, as it was written."""

    table: str
    filename: str
    rows: int


@dataclass(frozen=True)
class ExportResult:
    """Where the archive landed and what went into it."""

    path: Path
    format: Format
    tables: tuple[TableExport, ...]
    schema_version: int
    created_at: dt.datetime

    @property
    def total_rows(self) -> int:
        return sum(table.rows for table in self.tables)


def exportable_tables(database: Database) -> tuple[str, ...]:
    """Every table whose contents belong to the user, in a stable order.

    Read from the database rather than from a list in this file, so a migration that adds a
    table cannot quietly leave it out of the export. Leaving one out takes an entry in
    :data:`INTERNAL_TABLES`, :data:`CATALOGUE_TABLES` or :data:`KEY_TABLES`, which is a decision
    somebody has to write down rather than a table somebody forgot.
    """
    rows = database.query(
        """
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'main' AND table_type = 'BASE TABLE'
        ORDER BY table_name
        """
    )
    left_out = INTERNAL_TABLES | CATALOGUE_TABLES | KEY_TABLES
    return tuple(str(row[0]) for row in rows if str(row[0]) not in left_out)


def backed_up_tables(database: Database) -> tuple[str, ...]:
    """What a backup carries: every exportable table, and the privacy key as well.

    The key is left out of the plain export, which anyone may open and which has no use for it,
    and kept in the backup, so a restore keeps every route's hidden circle where it was.
    """
    present = {
        str(row[0])
        for row in database.query(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_type = 'BASE TABLE'"
        )
    }
    return tuple(sorted({*exportable_tables(database), *(KEY_TABLES & present)}))


def unit_of(column: str) -> str | None:
    """The unit a column name declares, or ``None`` when it declares none."""
    lowered = column.lower()
    exact = UNIT_BY_COLUMN.get(lowered)
    if exact:
        return exact
    for suffix, unit in UNIT_SUFFIXES:
        # A column may be named for nothing but its unit — `weight.kg`, `activity.kcal` — in
        # which case there is no underscore to match on and the suffix test alone misses it.
        if lowered.endswith(suffix) or lowered == suffix.lstrip("_"):
            return unit
    return None


def _filename_for(table: str, fmt: Format) -> str:
    if fmt == "csv":
        return f"{table}.csv"
    return f"{table}.jsonl" if table in TIME_SERIES_TABLES else f"{table}.json"


def _free_name(
    destination_dir: Path, when: dt.datetime, fmt: Format, chosen: Sequence[str]
) -> Path:
    """A name in *destination_dir* that is not taken yet.

    The stamp is to the minute, so two exports in one minute would otherwise collide, and the
    second would silently replace the first — including a one-table export replacing a whole
    archive. So the chosen table is named when there is exactly one, and a counter is appended
    until the name is free. Nothing an export writes ever overwrites a file already there.
    """
    stamp = when.strftime("%Y%m%d-%H%M")
    subject = f"-{chosen[0]}" if len(chosen) == 1 else ""
    return unique_path(destination_dir, f"open-garmin-insights-{stamp}{subject}-{fmt}", ".zip")


def _copy_options(table: str, fmt: Format) -> str:
    if fmt == "csv":
        return "(FORMAT CSV, HEADER)"
    # One object per line for a time series; an array for everything else.
    return "(FORMAT JSON)" if table in TIME_SERIES_TABLES else "(FORMAT JSON, ARRAY true)"


def _write_table(
    cursor: duckdb.DuckDBPyConnection, table: str, destination: Path, fmt: Format
) -> int:
    """Write one table and answer how many rows it held.

    ``COPY`` does the writing, so a long time series never passes through Python row by row,
    and ``COPY`` itself returns the count — measured on DuckDB 2.0.1, which answers ``Count``.
    Taking it from there rather than from a second ``SELECT count(*)`` means the number in
    ``README.txt`` cannot disagree with the number of rows in the file beside it.

    The byte-order mark is not written here. It is prepended as the file is streamed into the
    archive, so a 30 MB time series is never held in memory to have three bytes put in front.
    """
    name = _identifier(table)
    quoted = str(destination).replace("'", "''")
    row = cursor.execute(f"COPY {name} TO '{quoted}' {_copy_options(table, fmt)}").fetchone()
    return int(row[0]) if row else 0


def _readme(
    database: Database,
    tables: tuple[TableExport, ...],
    fmt: Format,
    when: dt.datetime,
) -> str:
    lines = [
        "open-garmin-insights — plain export",
        "",
        f"Written {when.strftime('%Y-%m-%d %H:%M:%S')} UTC, schema version {SCHEMA_VERSION}.",
        "",
        "THIS FILE IS NOT ENCRYPTED.",
        "",
        "It contains everything in the database in readable form, including exact GPS",
        "positions — among them the ones at your front door. Anyone who gets this file can",
        "read all of it. It is not protected by the backup password, and encryption is not",
        "offered for it: a format whose point is that any program can open it cannot also be",
        "encrypted. Where this file goes, and who sees it, is yours to decide.",
        "",
        "THIS IS NOT A BACKUP.",
        "",
        "It cannot be restored from. It loses types, it cannot tell an empty string from a",
        "missing value, and it carries no checksums. To be able to restore, export a backup",
        "(.ogibackup) instead.",
        "",
        "Conventions",
        "-----------",
        "",
        "Times are UTC, written as YYYY-MM-DD HH:MM:SS[.ffffff]+00. Dates are YYYY-MM-DD.",
        "Python's datetime.fromisoformat reads both as they are.",
        "",
    ]
    if fmt == "csv":
        lines += [
            "The decimal separator is a full stop, a missing value is an empty field, and",
            "quoting follows RFC 4180 (a quote inside a value is doubled).",
            "",
            "Each .csv begins with a UTF-8 byte-order mark, so that Excel on Windows reads",
            "accented characters correctly. If you read these files with a script, open them",
            "with encoding='utf-8-sig' — otherwise the first column will be named",
            "'\\ufeffsomething' instead of 'something'.",
            "",
        ]
    else:
        lines += [
            "A missing value is null. The files carry no byte-order mark, deliberately: a",
            "leading mark makes strict JSON parsers refuse the file, json.load among them.",
            "",
            "A .jsonl file holds one object per line rather than one array, so it can be read",
            "a line at a time instead of parsed whole.",
            "",
        ]
    lines += ["Tables", "------", ""]
    for entry in tables:
        plural = "row" if entry.rows == 1 else "rows"
        lines.append(f"  {entry.filename}  —  {entry.rows} {plural}")
    lines += ["", "Units", "-----", ""]
    for entry in tables:
        columns = database.query(
            """
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ?
            ORDER BY ordinal_position
            """,
            [entry.table],
        )
        measured = [
            (str(name[0]), unit_of(str(name[0])))
            for name in columns
            if unit_of(str(name[0])) is not None
        ]
        if not measured:
            continue
        lines.append(f"  {entry.table}")
        for column, unit in measured:
            lines.append(f"    {column}: {unit}")
    lines.append("")
    return "\n".join(lines)


def export_everything(
    database: Database,
    destination_dir: Path,
    fmt: Format = "csv",
    tables: Sequence[str] | None = None,
    *,
    now: dt.datetime | None = None,
    staging_dir: Path | None = None,
) -> ExportResult:
    """Write one ZIP holding one file per table, plus ``README.txt``.

    Written to a temporary name in the same folder and renamed into place, so a reader — or a
    sync client watching the folder — never sees a half-written archive.
    """
    if fmt not in FORMATS:
        raise ExportError("unknown_format", f"unknown export format: {fmt!r}")

    when = now or dt.datetime.now(dt.UTC)
    # Asking the database what it holds, and making the folder, can fail for reasons that have
    # nothing to do with this module. The caller is promised one exception type, so they are
    # wrapped: an endpoint that catches ExportError must not then meet a raw DatabaseError.
    try:
        available = exportable_tables(database)
    except Exception as error:
        raise ExportError(
            "database_unreadable", f"could not read the list of tables: {error}"
        ) from error

    chosen = tuple(tables) if tables is not None else available
    if tables is not None and not chosen:
        # `None` means every table. An empty list means the caller asked for no table at all,
        # which would write an archive holding nothing but its own warning.
        raise ExportError("no_tables_chosen", "no table was chosen")

    unknown = [table for table in chosen if table not in available]
    if unknown:
        raise ExportError("no_such_table", f"no such table: {', '.join(sorted(unknown))}")

    try:
        destination_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise ExportError(
            "destination_unwritable", f"could not write to {destination_dir}: {error}"
        ) from error
    final = _free_name(destination_dir, when, fmt, chosen)
    partial = final.with_name(final.name + ".partial")

    # Staging happens outside the destination, never beside the archive. The destination is
    # often the Documents folder, which on Windows is often inside OneDrive: a sync client or
    # an antivirus scanner can hold a staged file open, and a cleanup that raised there would
    # turn a finished export into a failure. `ignore_cleanup_errors` is what makes that safe.
    try:
        with tempfile.TemporaryDirectory(
            prefix="ogi-export-",
            ignore_cleanup_errors=True,
            # Under the data directory, not the system temporary folder. On Linux `/tmp` is
            # often a RAM disk, and a 300 000-row time series is 76 MB as JSON lines, so
            # staging there would put the whole export in memory on the machines with the
            # least of it. The data directory holds the database, so it is always on disk,
            # and the application refuses to put it in a cloud-synchronised folder.
            dir=str(staging_root(staging_dir)),
        ) as staging_name:
            staging = Path(staging_name)
            written: list[TableExport] = []
            # One transaction, so every table is written from the same snapshot. Without it a
            # sync finishing mid-export would leave an archive whose activity table knows about
            # an activity its records table does not.
            with database.transaction() as cursor:
                for table in chosen:
                    filename = _filename_for(table, fmt)
                    rows = _write_table(cursor, table, staging / filename, fmt)
                    written.append(TableExport(table=table, filename=filename, rows=rows))

            readme = _readme(database, tuple(written), fmt, when)
            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
                # No byte-order mark on README.txt: it is prose, and a mark would show up as
                # stray characters in a plain text viewer.
                archive.writestr("README.txt", readme.encode("utf-8"))
                for entry in written:
                    source = staging / entry.filename
                    # `force_zip64` because the size is not known when the entry is opened:
                    # `archive.write()` works it out from the file, streaming cannot, and a
                    # member over 2 GiB would otherwise raise. The largest databases first.
                    with (
                        archive.open(entry.filename, "w", force_zip64=True) as target,
                        source.open("rb") as raw,
                    ):
                        if entry.filename.endswith(".csv"):
                            target.write(BOM)
                        shutil.copyfileobj(raw, target, 1024 * 1024)
            partial.replace(final)
    except Exception as error:
        # The cleanup must never become the failure. `unlink` can itself raise — on Windows when
        # a sync client or an antivirus scanner still holds the partial file — and a raw
        # PermissionError escaping here would replace the real reason the export failed.
        with contextlib.suppress(OSError):
            partial.unlink()
        raise ExportError("write_failed", f"could not write the export: {error}") from error

    logger.info("exported %s tables as %s to %s", len(written), fmt, final)
    return ExportResult(
        path=final,
        format=fmt,
        tables=tuple(written),
        schema_version=SCHEMA_VERSION,
        created_at=when,
    )
