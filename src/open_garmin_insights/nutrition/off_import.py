"""The Open Food Facts catalogue: importing a dump from disk, and reading products out of it.

Offline mode has no Open Food Facts service, so the brief's answer is a Parquet dump the user
downloaded elsewhere. This module reads one into ``off_product`` and answers questions about what
is there. Nothing in it opens a socket: the dump is a local file, checked in Python before any
SQL sees its path, and ``db.py`` has already taken away DuckDB's ability to fetch an extension,
so a URL would be unreachable even if a check were forgotten.

**The acceptance rule is ``off_client.figures_from`` and ``product_from``, expressed in SQL.** A
dump of five million rows cannot go through Python row by row, so the same decision is written
set-based, with the two ceilings bound from the same constants. Two implementations of one rule
are a thing to be nervous about, so the test suite sends the same rows through both and requires
the same verdict, the same reason and the same figures.

**An import is atomic.** The file is read in slices by row number into a temporary table on this
thread's own cursor, which needs no write lock, so the rest of the application carries on
writing while a large file is read. Only the last step -- replacing the catalogue -- takes the
lock, inside one transaction. A failed or cancelled import leaves the catalogue as it was.

Measured on the real dump and recorded in ``docs/adr/0018-the-open-food-facts-dump.md``.

Describes: this module. See ``docs/dev/database.md`` and ``docs/dev/api.md``.
"""

from __future__ import annotations

import datetime as dt
import logging
import re
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb

from ..db import Database
from .barcode import canonical_barcode, canonical_barcode_sql, readable_sql, stripped_sql
from .diary import every_word_matches
from .off_client import MAX_GRAMS_100G, MAX_KCAL_100G, OPTIONAL_NUTRIENTS, REQUIRED_NUTRIENTS

logger = logging.getLogger(__name__)

#: Rows read per slice of the file. DuckDB skips the row groups outside a slice -- measured at
#: 6 of 2 442 read for a slice of 10 000 rows -- so this sets how often progress is reported, not
#: how much is read. About twenty reports for the five-million-row dump.
CHUNK_ROWS = 250_000

#: Why a row was refused, in the order they are decided. A row is refused for the first that
#: applies, which is the order ``off_client.product_from`` checks in after the barcode: the name
#: before the figures, an impossible figure before a missing one.
REASONS: tuple[str, ...] = ("no_barcode", "no_name", "implausible", "incomplete")

CATALOGUE_CODES: frozenset[str] = frozenset(
    {
        "catalogue_busy",
        "catalogue_file_missing",
        "catalogue_file_unexpected",
        "catalogue_file_unreadable",
        "catalogue_import_cancelled",
        "catalogue_import_failed",
        "catalogue_path_is_folder",
        "catalogue_path_not_local",
        "catalogue_path_relative",
        "catalogue_path_unusable",
    }
)

#: Anything that names a scheme -- ``https://``, ``hf://``, ``s3://`` -- is a URL, and DuckDB
#: would treat it as one. A Windows drive letter is a single letter and a backslash, never ``://``.
_URL = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]*://")

#: DuckDB expands these as a glob before it opens anything, so a path holding one could read files
#: other than the one that was checked. Neither is allowed in a Windows file name anyway.
_GLOB_CHARACTERS = frozenset("*?")

_STAGING = "off_import_staging"
_CHUNK = "off_import_chunk"
_NEW = "off_import_new"
_MERGED = "off_import_merged"

_FIGURES: tuple[str, ...] = (*REQUIRED_NUTRIENTS, *OPTIONAL_NUTRIENTS)
_COLUMNS = ("barcode", "code", "name", "brand", *_FIGURES)

#: One catalogue operation at a time. An import builds its replacement from the catalogue as it
#: was when the import finished reading, so a removal or a second import in between would be
#: silently undone by it.
_BUSY = threading.Lock()


class CatalogueError(RuntimeError):
    """A catalogue operation that could not be done, with a code the interface translates."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code
        self.message = message or code


@dataclass(frozen=True, slots=True)
class DumpInfo:
    """What a file is, as far as can be told without reading its rows."""

    path: Path
    rows: int
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ImportResult:
    """What one import did.

    ``accepted`` counts the rows that passed the rule; ``products`` the barcodes written, which is
    fewer when one barcode appears more than once in the file (``duplicates``). ``replaced`` is how
    many of those the catalogue already held.
    """

    rows_in_file: int
    accepted: int
    products: int
    duplicates: int
    replaced: int
    refused: dict[str, int] = field(default_factory=dict)
    catalogue_products: int = 0


# -- the file -----------------------------------------------------------------


def local_file(raw: str) -> Path:
    """The file *raw* names, or a refusal saying why it cannot be read.

    Surrounding quotes are dropped: Windows' "Copy as path" puts them there, and a person pasting
    what their file manager gave them should not be told it is wrong.
    """
    text = raw.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1].strip()
    if not text:
        raise CatalogueError("catalogue_file_missing", "no path was given")
    if _URL.match(text):
        raise CatalogueError(
            "catalogue_path_not_local",
            "the catalogue is imported from a file on this computer, never from an address",
        )
    if any(character in _GLOB_CHARACTERS for character in text):
        raise CatalogueError("catalogue_path_unusable", f"{text} holds * or ?")
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise CatalogueError("catalogue_path_relative", f"{text} is not a full path")
    if path.is_dir():
        raise CatalogueError("catalogue_path_is_folder", f"{path} is a folder")
    if not path.is_file():
        raise CatalogueError("catalogue_file_missing", f"{path} does not exist")
    return path


def _sql_path(path: Path) -> str:
    return path.as_posix()


def check_dump(database: Database, raw: str) -> DumpInfo:
    """Check that *raw* names a dump this importer can read, without reading its rows.

    Reads the Parquet footer only: the row count, and the types of the four columns used. The
    dump's ``schema_version`` changes within one file and between releases, so the columns and the
    struct fields the import relies on are checked by name before anything is inserted, and a
    file that lacks one is refused with a code rather than with a binder error.
    """
    path = local_file(raw)
    cursor = database.cursor()
    location = _sql_path(path)
    try:
        row = cursor.execute(
            "SELECT sum(num_rows) FROM parquet_file_metadata(?)", [location]
        ).fetchone()
        described = cursor.execute("DESCRIBE SELECT * FROM read_parquet(?)", [location]).fetchall()
    except duckdb.Error as error:
        raise CatalogueError("catalogue_file_unreadable", str(error)) from error
    types = {str(entry[0]): str(entry[1]) for entry in described}
    for column in ("code", "product_name", "brands", "nutriments"):
        if column not in types:
            raise CatalogueError("catalogue_file_unexpected", f"the file has no {column} column")
    for column in ("code", "brands"):
        if types[column] != "VARCHAR":
            raise CatalogueError(
                "catalogue_file_unexpected", f"{column} is {types[column]}, not text"
            )
    try:
        cursor.execute(
            """
            SELECT CAST(struct_extract(product_name[1], 'lang') AS VARCHAR),
                   CAST(struct_extract(product_name[1], 'text') AS VARCHAR),
                   CAST(struct_extract(nutriments[1], 'name') AS VARCHAR),
                   CAST(struct_extract(nutriments[1], '100g') AS DOUBLE)
            FROM read_parquet(?) LIMIT 0
            """,
            [location],
        ).fetchall()
    except duckdb.Error as error:
        raise CatalogueError(
            "catalogue_file_unexpected",
            "product_name or nutriments does not have the fields an Open Food Facts dump has",
        ) from error
    return DumpInfo(path=path, rows=int(row[0] or 0) if row else 0, size_bytes=path.stat().st_size)


# -- the rule, in SQL -----------------------------------------------------------


def _figure_sql(nutrient: str) -> str:
    """The per-100 g figure of *nutrient*, or NULL.

    The first entry of that name with a figure wins. ``100g`` is a 32-bit FLOAT in the dump, and
    read straight into a DOUBLE 6.8 becomes 6.800000190734863; through text it is 6.8, which is
    the figure the label printed.
    """
    entry = f"list_filter(nutriments, lambda n: n.name = '{nutrient}' AND n.\"100g\" IS NOT NULL)"
    return f"TRY_CAST(CAST(struct_extract({entry}[1], '100g') AS VARCHAR) AS DOUBLE)"


def _name_sql() -> str:
    """The name in the interface's language, else the ``main`` entry, else the first readable."""
    readable = readable_sql('p."text"')
    picks = [
        f"list_filter(product_name, lambda p: p.lang = $language AND {readable})",
        f"list_filter(product_name, lambda p: p.lang = 'main' AND {readable})",
        f"list_filter(product_name, lambda p: {readable})",
    ]
    chosen = ", ".join(f"struct_extract({pick}[1], 'text')" for pick in picks)
    return stripped_sql(f"coalesce({chosen})")


def _present(column: str) -> str:
    return f"({column} IS NOT NULL AND isfinite({column}))"


def _chunk_sql() -> str:
    """Read one slice of the file into the chunk table, each row with its reason or none."""
    figures = ",\n               ".join(
        f"{_figure_sql(nutrient)} AS {column}" for column, nutrient in _all_nutrients().items()
    )
    implausible = " OR ".join(
        f"({_present(column)} AND ({column} < 0 OR {column} > "
        f"{'$max_kcal' if column == 'kcal_100g' else '$max_grams'}))"
        for column in REQUIRED_NUTRIENTS
    )
    missing = " OR ".join(f"NOT {_present(column)}" for column in REQUIRED_NUTRIENTS)
    return f"""
        CREATE OR REPLACE TEMP TABLE {_CHUNK} AS
        WITH raw AS (
            SELECT file_row_number AS row_number, code, product_name, brands, nutriments
            FROM read_parquet($path, file_row_number = true)
            WHERE file_row_number >= $first AND file_row_number < $stop
        ),
        parsed AS (
            SELECT row_number,
                   {canonical_barcode_sql("code")} AS barcode,
                   {stripped_sql("code")} AS code,
                   nullif({_name_sql()}, '') AS name,
                   nullif({stripped_sql("brands")}, '') AS brand,
                   {figures}
            FROM raw
        )
        SELECT *,
               CASE
                   WHEN barcode IS NULL THEN 'no_barcode'
                   WHEN name IS NULL THEN 'no_name'
                   WHEN {implausible} THEN 'implausible'
                   WHEN {missing} THEN 'incomplete'
               END AS reason
        FROM parsed
    """  # noqa: S608 - module constants; every value is bound


def _all_nutrients() -> dict[str, str]:
    return {**REQUIRED_NUTRIENTS, **OPTIONAL_NUTRIENTS}


def _kept_sql() -> str:
    """The accepted rows of the chunk, with an optional figure dropped when it cannot be true.

    ``figures_from`` keeps an optional figure only when it is a number between 0 and 100 g, and
    stores nothing otherwise rather than refusing the product: a missing sugar figure is not a
    reason to lose the energy and the macronutrients.
    """
    optional = ", ".join(
        f"CASE WHEN {_present(column)} AND {column} >= 0 AND {column} <= $max_grams "
        f"THEN {column} END"
        for column in OPTIONAL_NUTRIENTS
    )
    required = ", ".join(REQUIRED_NUTRIENTS)
    return f"""
        INSERT INTO {_STAGING}
        SELECT row_number, barcode, code, name, brand, {required}, {optional}
        FROM {_CHUNK} WHERE reason IS NULL
    """  # noqa: S608 - module constants; every value is bound


# -- importing -------------------------------------------------------------------


def _drop_temporary(cursor: duckdb.DuckDBPyConnection) -> None:
    for table in (_CHUNK, _STAGING, _NEW, _MERGED):
        try:
            cursor.execute(f"DROP TABLE IF EXISTS temp.{table}")
        except duckdb.Error:  # pragma: no cover - the connection itself is gone
            logger.debug("could not drop %s", table, exc_info=True)


def import_dump(
    database: Database,
    raw: str,
    *,
    language: str = "en",
    now: dt.datetime | None = None,
    chunk_rows: int = CHUNK_ROWS,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> ImportResult:
    """Read the dump at *raw* into the catalogue and say what happened.

    *progress* is called after every slice with the rows read so far and the rows in the file.
    *cancelled* is asked before every slice; when it answers true the import stops and the
    catalogue is left exactly as it was. To stop within a slice, interrupt this thread's cursor
    as well; that too ends as ``catalogue_import_cancelled``.

    Must run on a thread of its own -- or at least on one whose cursor nothing else uses while it
    runs -- because the temporary tables live on this thread's cursor.
    """
    if not _BUSY.acquire(blocking=False):
        raise CatalogueError("catalogue_busy", "another catalogue operation is running")
    try:
        return _import(
            database,
            raw,
            language=language,
            now=now or dt.datetime.now(dt.UTC),
            chunk_rows=max(1, int(chunk_rows)),
            progress=progress,
            cancelled=cancelled,
        )
    finally:
        _BUSY.release()


def _import(
    database: Database,
    raw: str,
    *,
    language: str,
    now: dt.datetime,
    chunk_rows: int,
    progress: Callable[[int, int], None] | None,
    cancelled: Callable[[], bool] | None,
) -> ImportResult:
    info = check_dump(database, raw)
    location = _sql_path(info.path)
    cursor = database.cursor()
    parameters: dict[str, Any] = {
        "path": location,
        "language": language,
        "max_kcal": MAX_KCAL_100G,
        "max_grams": MAX_GRAMS_100G,
    }
    refused = dict.fromkeys(REASONS, 0)
    accepted = 0
    figures = ", ".join(f"{column} DOUBLE" for column in _FIGURES)
    try:
        _drop_temporary(cursor)
        cursor.execute(
            f"CREATE TEMP TABLE {_STAGING} (row_number BIGINT, barcode VARCHAR, code VARCHAR, "
            f"name VARCHAR, brand VARCHAR, {figures})"
        )
        chunk_sql = _chunk_sql()
        kept_sql = _kept_sql()
        first = 0
        while first < info.rows:
            if cancelled is not None and cancelled():
                raise CatalogueError("catalogue_import_cancelled", "the import was cancelled")
            stop = first + chunk_rows
            cursor.execute(chunk_sql, {**parameters, "first": first, "stop": stop})
            for reason, count in cursor.execute(
                f"SELECT reason, count(*) FROM {_CHUNK} GROUP BY reason"  # noqa: S608 - module constants; every value is bound
            ).fetchall():
                if reason is None:
                    accepted += int(count)
                else:
                    refused[str(reason)] += int(count)
            cursor.execute(kept_sql, {"max_grams": MAX_GRAMS_100G})
            first = stop
            if progress is not None:
                progress(min(first, info.rows), info.rows)
        if cancelled is not None and cancelled():
            raise CatalogueError("catalogue_import_cancelled", "the import was cancelled")
        return _replace_catalogue(database, cursor, info, accepted, refused, now)
    except CatalogueError:
        raise
    except duckdb.InterruptException as error:
        # A statement stopped from another thread, which is how a cancel stops a slice midway
        # rather than after it (see jobs.py). Measured: the statement fails with this, a
        # transaction around it rolls back and the write lock is released, so the catalogue is
        # exactly as it was. Before `duckdb.Error`, which it is a kind of, or a cancel would be
        # reported as a failure.
        raise CatalogueError("catalogue_import_cancelled", "the import was cancelled") from error
    except duckdb.Error as error:
        raise CatalogueError("catalogue_import_failed", str(error)) from error
    finally:
        _drop_temporary(cursor)


def _replace_catalogue(
    database: Database,
    cursor: duckdb.DuckDBPyConnection,
    info: DumpInfo,
    accepted: int,
    refused: Mapping[str, int],
    now: dt.datetime,
) -> ImportResult:
    """Write the catalogue as the old one plus this file, with the file winning on a barcode.

    The last occurrence of a barcode in the file wins, so a file that lists a product twice keeps
    the later entry. The replacement is built before the write lock is taken, and the lock is held
    only to swap it in: one transaction, so the catalogue is never seen half-replaced.

    Written back in barcode order. The table has no index (see the migration), so a barcode lookup
    finds its row through DuckDB's per-block minimum and maximum, which only narrow the search
    when neighbouring rows hold neighbouring barcodes.
    """
    columns = ", ".join(_COLUMNS)
    cursor.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {_NEW} AS
        SELECT {columns} FROM {_STAGING}
        QUALIFY row_number() OVER (PARTITION BY barcode ORDER BY row_number DESC) = 1
        """  # noqa: S608 - module constants; every value is bound
    )
    products_row = cursor.execute(f"SELECT count(*) FROM {_NEW}").fetchone()  # noqa: S608 - module constants; every value is bound
    products = int(products_row[0]) if products_row else 0
    replaced_row = cursor.execute(
        f"SELECT count(*) FROM {_NEW} WHERE barcode IN (SELECT barcode FROM off_product)"  # noqa: S608 - module constants; every value is bound
    ).fetchone()
    replaced = int(replaced_row[0]) if replaced_row else 0
    cursor.execute(
        f"""
        CREATE OR REPLACE TEMP TABLE {_MERGED} AS
        SELECT {columns}, CAST(? AS TIMESTAMPTZ) AS imported_at FROM {_NEW}
        UNION ALL
        SELECT {columns}, imported_at FROM off_product
        WHERE barcode NOT IN (SELECT barcode FROM {_NEW})
        """,  # noqa: S608 - module constants; every value is bound
        [now],
    )
    with database.transaction() as locked:
        locked.execute("DELETE FROM off_product")
        locked.execute(
            f"INSERT INTO off_product ({columns}, imported_at) "  # noqa: S608
            f"SELECT {columns}, imported_at FROM {_MERGED} ORDER BY barcode"
        )
        total_row = locked.execute("SELECT count(*) FROM off_product").fetchone()
    total = int(total_row[0]) if total_row else 0
    logger.info(
        "catalogue: %s products from %s rows, %s replaced, %s in all",
        products,
        info.rows,
        replaced,
        total,
    )
    return ImportResult(
        rows_in_file=info.rows,
        accepted=accepted,
        products=products,
        duplicates=accepted - products,
        replaced=replaced,
        refused=dict(refused),
        catalogue_products=total,
    )


def clear_catalogue(database: Database) -> int:
    """Remove every product from the catalogue. Returns how many there were.

    The user's own products are untouched, including every one first chosen from the catalogue:
    those were copied into ``food_item`` when they were chosen.
    """
    if not _BUSY.acquire(blocking=False):
        raise CatalogueError("catalogue_busy", "another catalogue operation is running")
    try:
        with database.transaction() as cursor:
            row = cursor.execute("SELECT count(*) FROM off_product").fetchone()
            cursor.execute("DELETE FROM off_product")
        return int(row[0]) if row else 0
    finally:
        _BUSY.release()


# -- reading ---------------------------------------------------------------------


#: How many files ``likely_dumps`` offers. A Downloads folder can hold hundreds of files, and a
#: list longer than this is a search the user would rather do in their file manager.
LIKELY_DUMPS = 5


def likely_dumps(folder: Path, limit: int = LIKELY_DUMPS) -> list[Path]:
    """``.parquet`` files directly in *folder*, newest first: where a downloaded dump usually is.

    Offered, never opened: listing a folder reads no file, and nothing is imported until the
    user chooses one. A folder that is missing or cannot be read is an empty list rather than an
    error, because a suggestion that is unavailable is not a failure of anything the user did.
    """

    def modified(path: Path) -> float:
        try:
            return path.stat().st_mtime
        except OSError:
            return 0.0

    try:
        found = [
            entry
            for entry in folder.iterdir()
            if entry.suffix.lower() == ".parquet" and entry.is_file()
        ]
    except OSError:
        return []
    found.sort(key=modified, reverse=True)
    return found[:limit]


def catalogue_status(database: Database) -> dict[str, Any]:
    """How many products the catalogue holds and when the newest of them was imported."""
    row = database.query_one("SELECT count(*), max(imported_at) FROM off_product")
    products = int(row[0]) if row else 0
    imported_at = row[1] if row else None
    return {"products": products, "imported_at": imported_at}


_PRODUCT_COLUMNS = (
    "code, name, brand, kcal_100g, protein_100g, carbs_100g, fat_100g, "
    "sugars_100g, saturated_fat_100g, fiber_100g, salt_100g, imported_at"
)


def catalogue_product(database: Database, code: str) -> dict[str, Any] | None:
    """The catalogue's product for the barcode *code*, however it was spelled, or nothing."""
    barcode = canonical_barcode(code)
    if barcode is None:
        return None
    rows = database.query_dicts(
        f"SELECT {_PRODUCT_COLUMNS} FROM off_product WHERE barcode = ? LIMIT 1",  # noqa: S608
        [barcode],
    )
    return rows[0] if rows else None


def search_catalogue(database: Database, query: str, limit: int = 20) -> list[dict[str, Any]]:
    """Catalogue products whose name or brand contains every word of *query*, as candidates.

    The same shape as an online search's candidates, so the interface shows both one way and
    confirms both one way: by barcode. A catalogue row always carries all four figures, because
    the import refused every row that did not.
    """
    match = every_word_matches(query)
    if match is None:
        return []
    condition, patterns = match
    rows = database.query(
        f"SELECT code, name, brand, kcal_100g FROM off_product WHERE {condition} "  # noqa: S608
        "ORDER BY length(name), name LIMIT ?",
        [*patterns, max(1, min(int(limit), 50))],
    )
    return [
        {
            "ean": str(code),
            "name": str(name),
            "brand": brand,
            "quantity": None,
            "kcal_100g": float(kcal),
            "complete": True,
        }
        for code, name, brand, kcal in rows
    ]


__all__ = [
    "CATALOGUE_CODES",
    "CHUNK_ROWS",
    "REASONS",
    "CatalogueError",
    "DumpInfo",
    "ImportResult",
    "catalogue_product",
    "catalogue_status",
    "check_dump",
    "clear_catalogue",
    "import_dump",
    "local_file",
    "search_catalogue",
]
