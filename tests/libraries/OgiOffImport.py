"""Robot keyword library for importing an Open Food Facts dump into the catalogue.

Nothing here asserts. Keywords return plain data, or the code of the ``CatalogueError`` or
``OffError`` raised, and ``off_import.robot`` decides what that means.

**Two paths for one rule.** The importer decides in SQL which rows of a dump become products;
``off_client.product_from`` decides the same thing in Python for one product the service answered.
:meth:`OgiOffImport.what_python_decides` sends each row of a dump through the Python path -- the
row reshaped into the envelope the service answers, then ``product_from`` itself -- so the suite
can require both paths to give the same verdict, the same reason and the same figures.

**The fixture is synthetic and built here**, in the column types measured on the real dump on
2026-12-22. The real dump is ODbL data and is never committed; the one test that reads a slice of
it runs only where ``data/off/head3000.parquet`` was saved locally, and is skipped elsewhere.
"""

from __future__ import annotations

import datetime as dt
import math
import threading
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import duckdb
from ogi_temp import temp_root

from open_garmin_insights.db import Database, initialise
from open_garmin_insights.nutrition import barcode as barcode_module
from open_garmin_insights.nutrition import diary, off_client, off_import

#: The dump's own types, as `DESCRIBE` reported them on the real file.
NAME_TYPE = 'STRUCT(lang VARCHAR, "text" VARCHAR)[]'
NUTRIMENTS_TYPE = (
    'STRUCT("name" VARCHAR, "value" FLOAT, "100g" FLOAT, serving FLOAT, unit VARCHAR, '
    "prepared_value FLOAT, prepared_100g FLOAT, prepared_serving FLOAT, prepared_unit VARCHAR)[]"
)

#: Where a local copy of the first 3 000 rows of the real dump is kept, if anywhere. Git-ignored.
REAL_SLICE = Path(__file__).resolve().parents[2] / "data" / "off" / "head3000.parquet"

NAN = float("nan")
INF = float("inf")


def _nutrients(**figures: Any) -> list[tuple[str, Any]]:
    """Name and per-100 g figure pairs, in the dump's nutrient names."""
    names = {
        "kcal": "energy-kcal",
        "protein": "proteins",
        "carbs": "carbohydrates",
        "fat": "fat",
        "sugars": "sugars",
        "saturated_fat": "saturated-fat",
        "fiber": "fiber",
        "salt": "salt",
    }
    return [(names[key], value) for key, value in figures.items()]


def _complete(**overrides: Any) -> list[tuple[str, Any]]:
    figures: dict[str, Any] = {"kcal": 250.0, "protein": 10.0, "carbs": 30.0, "fat": 8.5}
    figures.update(overrides)
    return _nutrients(**{key: value for key, value in figures.items() if value is not ...})


#: One row per case: (case, code, names, brands, nutrients). ``names`` is a list of (language,
#: text) pairs or None; ``nutrients`` a list of (name, figure) pairs, a figure of None being an
#: entry present with no per-100 g figure, or None for no nutriments at all.
FIXTURE: tuple[tuple[str, Any, Any, Any, Any], ...] = (
    ("plain", "5900000000017", [("pl", "Owsianka")], "Młyn", _complete(sugars=5.0)),
    ("float noise", "5900000000024", [("main", "Ser")], None, _complete(fat=6.8, carbs=0.1)),
    ("no energy", "5900000000031", [("main", "Bez energii")], None, _complete(kcal=...)),
    ("energy nan", "5900000000048", [("main", "NaN")], None, _complete(kcal=NAN)),
    ("protein infinite", "5900000000055", [("main", "Inf")], None, _complete(protein=INF)),
    (
        "at both ceilings",
        "5900000000062",
        [("main", "Smalec")],
        None,
        _complete(kcal=900.0, fat=100.0),
    ),
    ("energy over", "5900000000079", [("main", "Za dużo")], None, _complete(kcal=900.5)),
    ("carbs over", "5900000000086", [("main", "Cukier+")], None, _complete(carbs=100.5)),
    ("protein negative", "5900000000093", [("main", "Ujemne")], None, _complete(protein=-1.0)),
    (
        "over and missing",
        "5900000000109",
        [("main", "Oba")],
        None,
        _complete(kcal=4590.0, protein=...),
    ),
    (
        "missing then over",
        "5900000000116",
        [("main", "Oba odwrotnie")],
        None,
        _complete(kcal=..., fat=510.0),
    ),
    (
        "an entry with no figure first",
        "5900000000123",
        [("main", "Dwa wpisy")],
        None,
        [("fat", None), *_complete()],
    ),
    (
        "a nutrient twice",
        "5900000000130",
        [("main", "Dwa razy")],
        None,
        [*_complete(fat=5.0), ("fat", 7.0)],
    ),
    ("no nutriments", "5900000000147", [("main", "Pusto")], None, None),
    ("empty nutriments", "5900000000154", [("main", "Pusta lista")], None, []),
    ("blank name", "5900000000161", [("main", "\t \u00a0\u3000")], None, _complete()),
    ("no names", "5900000000178", None, None, _complete()),
    ("empty names", "5900000000185", [], None, _complete()),
    ("padded name", "5900000000192", [("main", "  Jogurt naturalny \n")], None, _complete()),
    (
        "the interface language wins",
        "5900000000208",
        [("en", "Yoghurt"), ("main", "Jogurt grecki"), ("pl", "Jogurt")],
        None,
        _complete(),
    ),
    (
        "main when the language is blank",
        "5900000000215",
        [("pl", "  "), ("de", "Quark"), ("main", "Twaróg")],
        None,
        _complete(),
    ),
    (
        "first readable when no main",
        "5900000000222",
        [("main", ""), ("fr", " "), ("de", "Brot"), ("en", "Bread")],
        None,
        _complete(),
    ),
    ("upc-a typed", "737628064502", [("main", "Twelve digits")], None, _complete()),
    ("padded code", " 0737628064519 ", [("main", "Spaces round")], None, _complete()),
    ("fifteen digits", "123456789012345", [("main", "Too long")], None, _complete()),
    ("long but zeros", "0001234567890128", [("main", "Leading zeros")], None, _complete()),
    ("letters", "ABC123", [("main", "Not a barcode")], None, _complete()),
    ("all zeros", "00000000", [("main", "Zeros")], None, _complete()),
    ("no code", None, [("main", "No code")], None, _complete()),
    ("empty code", "", [("main", "Empty code")], None, _complete()),
    ("no code and no name", None, None, None, _complete()),
    ("no name and over", "5900000000239", [("main", " ")], None, _complete(kcal=1000.0)),
    ("twice, first", "5900000000246", [("main", "Pierwszy")], None, _complete(kcal=100.0)),
    ("twice, second", "5900000000246", [("main", "Drugi")], None, _complete(kcal=200.0)),
    ("spelled two ways, long", "05900000000253", [("main", "Długi")], None, _complete()),
    ("spelled two ways, short", "5900000000253", [("main", "Krótki")], None, _complete()),
    (
        "an optional figure over",
        "5900000000260",
        [("main", "Słony")],
        None,
        _complete(sugars=150.0, salt=NAN, fiber=-2.0, saturated_fat=3.2),
    ),
    ("blank brand", "5900000000277", [("main", "Marka pusta")], "  \t", _complete()),
    ("padded brand", "5900000000284", [("main", "Marka")], "  Ferrero  ", _complete()),
    ("zero energy", "5900000000291", [("main", "Woda")], None, _complete(kcal=0.0, protein=0.0)),
)


class OgiOffImport:
    """Builds dumps on disk, imports them, and runs the same rows through the Python rule."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._dir: Path | None = None

    # -- lifecycle -------------------------------------------------------------

    def open_a_database_with_no_catalogue(self) -> None:
        self._database = initialise(None, language="pl")  # type: ignore[arg-type]

    def close_everything(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    def _db(self) -> Database:
        if self._database is None:
            self.open_a_database_with_no_catalogue()
        assert self._database is not None
        return self._database

    def _folder(self) -> Path:
        if self._dir is None:
            self._dir = temp_root("ogi-off-import-")
        return self._dir

    # -- building dumps -------------------------------------------------------------

    def _write(
        self,
        name: str,
        rows: Sequence[tuple[Any, Any, Any, Any]],
        *,
        row_group_size: int = 4,
        columns: str | None = None,
    ) -> str:
        """Write *rows* of (code, names, brands, nutrients) as a dump. Returns the path."""
        path = self._folder() / name
        connection = duckdb.connect()
        try:
            connection.execute(
                columns
                or f"CREATE TABLE dump (code VARCHAR, product_name {NAME_TYPE}, "
                f"brands VARCHAR, nutriments {NUTRIMENTS_TYPE}, extra VARCHAR)"
            )
            for code, names, brands, nutrients in rows:
                connection.execute(
                    "INSERT INTO dump (code, product_name, brands, nutriments) VALUES (?, ?, ?, ?)",
                    [
                        code,
                        None if names is None else [{"lang": a, "text": b} for a, b in names],
                        brands,
                        None
                        if nutrients is None
                        else [
                            {
                                "name": nutrient,
                                "value": figure,
                                "100g": figure,
                                "serving": None,
                                "unit": "g",
                                "prepared_value": None,
                                "prepared_100g": None,
                                "prepared_serving": None,
                                "prepared_unit": None,
                            }
                            for nutrient, figure in nutrients
                        ],
                    ],
                )
            connection.execute(
                f"COPY dump TO '{path.as_posix()}' "
                f"(FORMAT PARQUET, ROW_GROUP_SIZE {row_group_size})"
            )
        finally:
            connection.close()
        return str(path)

    def a_dump_of_every_case(self) -> str:
        """The fixture above, four rows to a row group, so slices cross row groups."""
        return self._write("every-case.parquet", [row[1:] for row in FIXTURE])

    def the_case_names(self) -> list[str]:
        return [row[0] for row in FIXTURE]

    def a_dump_of(self, name: str, *products: str) -> str:
        """A dump of plain products, each given as ``code=kcal``: the name is the code."""
        rows = []
        for product in products:
            code, _, kcal = product.partition("=")
            rows.append((code, [("main", f"Product {code}")], None, _complete(kcal=float(kcal))))
        return self._write(name, rows)

    def a_dump_without(self, column: str) -> str:
        """A dump missing one of the four columns the importer reads."""
        columns = {
            "code": "code VARCHAR",
            "product_name": f"product_name {NAME_TYPE}",
            "brands": "brands VARCHAR",
            "nutriments": f"nutriments {NUTRIMENTS_TYPE}",
        }
        kept = [definition for key, definition in columns.items() if key != column]
        path = self._folder() / f"without-{column}.parquet"
        connection = duckdb.connect()
        try:
            connection.execute(f"CREATE TABLE dump ({', '.join(kept)})")
            connection.execute(f"COPY dump TO '{path.as_posix()}' (FORMAT PARQUET)")
        finally:
            connection.close()
        return str(path)

    def a_dump_whose_names_are_text(self) -> str:
        """``product_name`` as a plain string, as an older export might have it."""
        path = self._folder() / "names-as-text.parquet"
        connection = duckdb.connect()
        try:
            connection.execute(
                "COPY (SELECT '5900000000017' AS code, 'Owsianka' AS product_name, "
                "NULL::VARCHAR AS brands, "
                f"NULL::{NUTRIMENTS_TYPE} AS nutriments) TO '{path.as_posix()}' (FORMAT PARQUET)"
            )
        finally:
            connection.close()
        return str(path)

    def a_large_dump_at(self, path: str, rows: Any) -> str:
        """*rows* plain, acceptable products at *path*, written by DuckDB itself.

        For a test that has to see an import *running* in a separate process, where the gate this
        library's in-process suites use cannot reach. Small row groups, as in the real dump, so the
        import reads it in many slices. Every row is a product: ``lpad`` gives each a 13-digit
        code, and the figures stay inside the ceilings.
        """

        def entry(name: str, expression: str) -> str:
            return (
                f"{{'name': '{name}', 'value': ({expression})::FLOAT, "
                f"'100g': ({expression})::FLOAT, 'serving': NULL::FLOAT, 'unit': 'g', "
                "'prepared_value': NULL::FLOAT, 'prepared_100g': NULL::FLOAT, "
                "'prepared_serving': NULL::FLOAT, 'prepared_unit': NULL::VARCHAR}"
            )

        nutrients = ", ".join(
            [
                entry("energy-kcal", "range % 900"),
                entry("proteins", "range % 50"),
                entry("carbohydrates", "range % 50"),
                entry("fat", "range % 40"),
            ]
        )
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        connection = duckdb.connect()
        connection.execute("SET enable_progress_bar = false")
        connection.execute(
            f"""COPY (
                SELECT lpad((range + 1)::VARCHAR, 13, '0') AS code,
                       [{{'lang': 'main', 'text': 'Product ' || range}}]::{NAME_TYPE}
                           AS product_name,
                       'Brand ' || (range % 1000) AS brands,
                       [{nutrients}]::{NUTRIMENTS_TYPE} AS nutriments
                FROM range({int(rows)})
            ) TO '{target.as_posix()}' (FORMAT PARQUET, ROW_GROUP_SIZE 2000)"""
        )
        connection.close()
        return str(target)

    def a_file_that_is_not_parquet(self) -> str:
        path = self._folder() / "notes.parquet"
        path.write_text("this is not a Parquet file\n", encoding="utf-8")
        return str(path)

    def a_folder(self) -> str:
        path = self._folder() / "a-folder"
        path.mkdir(exist_ok=True)
        return str(path)

    def the_real_slice(self) -> str:
        """The local copy of the real dump's first 3 000 rows, or an empty string."""
        return str(REAL_SLICE) if REAL_SLICE.is_file() else ""

    # -- the SQL path ---------------------------------------------------------------

    def import_the_dump(self, path: str, language: str = "pl", chunk_rows: Any = 5) -> dict:
        """Import, in slices of *chunk_rows* rows. Returns the result and the progress seen."""
        seen: list[list[int]] = []
        result = off_import.import_dump(
            self._db(),
            path,
            language=language,
            chunk_rows=int(chunk_rows),
            progress=lambda done, total: seen.append([done, total]),
            now=dt.datetime(2026, 12, 22, 12, 0, tzinfo=dt.UTC),
        )
        return {
            "rows_in_file": result.rows_in_file,
            "accepted": result.accepted,
            "products": result.products,
            "duplicates": result.duplicates,
            "replaced": result.replaced,
            "refused": dict(result.refused),
            "catalogue_products": result.catalogue_products,
            "progress": seen,
        }

    def importing_fails_with(self, path: str) -> str:
        """The code an import refuses with, or ``none``."""
        try:
            self.import_the_dump(path)
        except off_import.CatalogueError as error:
            return error.code
        return "none"

    def checking_fails_with(self, path: str) -> str:
        """The code checking a path refuses with, or ``none``. Reads no rows."""
        try:
            off_import.check_dump(self._db(), path)
        except off_import.CatalogueError as error:
            return error.code
        return "none"

    def cancel_an_import_after_slices(self, path: str, slices: Any) -> dict[str, Any]:
        """Import, answering "cancel" once *slices* slices have been read.

        Returns the code it stopped with and how many slices it had read by then, so a test can
        tell an import that stopped at once from one that read to the end and then gave up.
        """
        done = {"slices": 0}

        def progress(_done: int, _total: int) -> None:
            done["slices"] += 1

        try:
            off_import.import_dump(
                self._db(),
                path,
                chunk_rows=5,
                progress=progress,
                cancelled=lambda: done["slices"] >= int(slices),
            )
        except off_import.CatalogueError as error:
            return {"code": error.code, "slices": done["slices"]}
        return {"code": "none", "slices": done["slices"]}

    def interrupt_an_import_in_slice(self, path: str, slice_number: Any) -> dict[str, Any]:
        """Import with the statement that reads slice *slice_number* interrupted, as a cancel does.

        DuckDB raises ``InterruptException`` from a statement interrupted on another thread;
        measured, and recorded in jobs.py. Timing a real interrupt against a statement that takes
        half a second on this machine and five on another would be a test of the machine, so the
        cursor raises it itself, at a known statement. Returns the code the import ended with and
        whether the catalogue changed.
        """
        database = self._db()
        before = self.the_catalogue()
        real_cursor = database.cursor
        target = int(slice_number)
        seen = {"slices": 0}

        class Interrupting:
            def __init__(self, cursor: Any) -> None:
                self._cursor = cursor

            def execute(self, sql: str, parameters: Any = None) -> Any:
                if "file_row_number" in sql:
                    seen["slices"] += 1
                    if seen["slices"] == target:
                        raise duckdb.InterruptException("INTERRUPT Error: Interrupted!")
                return self._cursor.execute(sql, parameters)

            def __getattr__(self, name: str) -> Any:
                return getattr(self._cursor, name)

        database.cursor = lambda: Interrupting(real_cursor())  # type: ignore[method-assign]
        try:
            off_import.import_dump(database, path, chunk_rows=5)
        except off_import.CatalogueError as error:
            code = error.code
        else:
            code = "none"
        finally:
            del database.cursor
        return {"code": code, "unchanged": self.the_catalogue() == before}

    def start_a_second_operation_during_an_import(self, path: str, operation: str) -> str:
        """Import *path*, and while it reads, try *operation* (``import`` or ``clear``).

        Returns the code the second operation was refused with, or ``none``. Tried from the
        progress callback, so the first import is certainly still running.
        """
        answer = {"code": "not tried"}

        def progress(_done: int, _total: int) -> None:
            if answer["code"] != "not tried":
                return
            try:
                if operation == "import":
                    off_import.import_dump(self._db(), path)
                else:
                    off_import.clear_catalogue(self._db())
            except off_import.CatalogueError as error:
                answer["code"] = error.code
            else:
                answer["code"] = "none"

        off_import.import_dump(self._db(), path, chunk_rows=5, progress=progress)
        return answer["code"]

    def write_a_diary_row_from_another_thread_during_an_import(self, path: str) -> dict:
        """While the import reads, write a weight from another thread, with a time limit.

        Returns whether the write finished within five seconds while the import was still
        reading. The write takes the application's write lock, so it finishing proves the import
        does not hold that lock while it reads -- a thread of its own, because the lock is
        re-entrant and this thread would take it regardless.
        """
        outcome = {"finished": False, "error": ""}

        def write() -> None:
            try:
                self._db().execute(
                    "INSERT INTO weight (day, source, kg) VALUES (DATE '2026-12-22', 'manual', 80)"
                )
                outcome["finished"] = True
            except Exception as error:  # noqa: BLE001 - reported to the suite, not swallowed
                outcome["error"] = repr(error)

        state = {"tried": False}

        def progress(_done: int, _total: int) -> None:
            if state["tried"]:
                return
            state["tried"] = True
            # A daemon, so that if the lock is ever held while reading, the test fails after
            # five seconds instead of leaving a thread that keeps the whole run from exiting.
            writer = threading.Thread(target=write, daemon=True)
            writer.start()
            writer.join(timeout=5.0)

        off_import.import_dump(self._db(), path, chunk_rows=5, progress=progress)
        return outcome

    def what_sql_decides(self, path: str, language: str = "pl") -> list[dict[str, Any]]:
        """Each row of *path*, in file order, with the reason the importer's SQL refuses it for.

        Runs the importer's own per-slice statement over the whole file as one slice, so the
        reasons are the ones the import counts. ``reason`` is ``accepted`` for a row it keeps.
        """
        cursor = self._db().cursor()
        cursor.execute(
            off_import._chunk_sql(),
            {
                "path": Path(path).as_posix(),
                "language": language,
                "max_kcal": off_client.MAX_KCAL_100G,
                "max_grams": off_client.MAX_GRAMS_100G,
                "first": 0,
                "stop": 1 << 62,
            },
        )
        rows = cursor.execute(
            "SELECT row_number, barcode, reason FROM off_import_chunk ORDER BY row_number"
        ).fetchall()
        cursor.execute("DROP TABLE IF EXISTS temp.off_import_chunk")
        return [
            {"row": int(row), "barcode": barcode, "reason": reason or "accepted"}
            for row, barcode, reason in rows
        ]

    def the_reasons_by_case(self, path: str, language: str = "pl") -> dict[str, str]:
        """The SQL path's reason for each row of :meth:`a_dump_of_every_case`, by case name."""
        decided = self.what_sql_decides(path, language)
        return {case[0]: row["reason"] for case, row in zip(FIXTURE, decided, strict=True)}

    def the_catalogue(self) -> dict[str, dict[str, Any]]:
        """Every catalogue row, by barcode."""
        rows = self._db().query_dicts("SELECT * FROM off_product ORDER BY barcode")
        return {str(row["barcode"]): row for row in rows}

    def products_in_the_catalogue(self) -> int:
        row = self._db().query_one("SELECT count(*) FROM off_product")
        return int(row[0]) if row else 0

    def distinct_barcodes_in_the_catalogue(self) -> int:
        row = self._db().query_one("SELECT count(DISTINCT barcode) FROM off_product")
        return int(row[0]) if row else 0

    def the_catalogue_is_in_barcode_order(self) -> bool:
        rows = self._db().query("SELECT barcode FROM off_product")
        barcodes = [str(row[0]) for row in rows]
        return barcodes == sorted(barcodes)

    # -- the Python path -------------------------------------------------------------

    def what_python_decides(self, path: str, language: str = "pl") -> list[dict[str, Any]]:
        """Each row of *path*, decided by ``product_from``, the rule the service path uses.

        The row is reshaped into the envelope the product API answers: the name in the
        interface's language as ``product_name_<language>``, the ``main`` name -- or the first
        readable one -- as ``product_name``, and each nutrient's first per-100 g figure as
        ``<name>_100g``. The figure is read as text, the same conversion the importer makes, so
        what is compared is the rule and not two roundings of one 32-bit number.
        """
        connection = duckdb.connect()
        try:
            rows = connection.execute(
                """
                SELECT file_row_number, code, product_name, brands,
                       [{'name': n.name, 'figure': CAST(n."100g" AS VARCHAR)}
                        FOR n IN nutriments] AS figures,
                       nutriments IS NULL AS no_nutriments
                FROM read_parquet(?, file_row_number = true)
                ORDER BY file_row_number
                """,
                [Path(path).as_posix()],
            ).fetchall()
        finally:
            connection.close()
        decided: list[dict[str, Any]] = []
        for row_number, code, names, brands, figures, no_nutriments in rows:
            decided.append(
                {
                    "row": int(row_number),
                    **self._decide(code, names, brands, figures, no_nutriments, language),
                }
            )
        return decided

    @staticmethod
    def _first_readable(names: Any, wanted: str | None) -> str | None:
        for entry in names or []:
            text = entry.get("text")
            if wanted is not None and entry.get("lang") != wanted:
                continue
            if isinstance(text, str) and text.strip():
                return text
        return None

    def _decide(
        self,
        code: Any,
        names: Any,
        brands: Any,
        figures: Any,
        no_nutriments: bool,
        language: str,
    ) -> dict[str, Any]:
        barcode = barcode_module.canonical_barcode(code)
        if barcode is None:
            return {"barcode": None, "reason": "no_barcode"}
        product: dict[str, Any] = {"code": code, "brands": brands}
        localised = self._first_readable(names, language)
        if localised is not None:
            product[f"product_name_{language}"] = localised
        plain = self._first_readable(names, "main") or self._first_readable(names, None)
        if plain is not None:
            product["product_name"] = plain
        # A row with no nutriments at all is a product with none of the figures, which the
        # service answers as an empty object -- so `product_from` reaches the name first, as it
        # does for every other product, rather than refusing on the missing object.
        nutriments: dict[str, Any] = {}
        for entry in [] if no_nutriments else figures or []:
            key = f"{entry['name']}_100g"
            if entry["figure"] is not None and key not in nutriments:
                nutriments[key] = entry["figure"]
        product["nutriments"] = nutriments
        try:
            row = off_client.product_from(product, language=language)
        except off_client.OffError as error:
            if error.code == "off_product_has_no_name":
                reason = "no_name"
            elif "cannot be true" in str(error):
                reason = "implausible"
            else:
                reason = "incomplete"
            return {"barcode": barcode, "reason": reason}
        return {
            "barcode": barcode,
            "reason": "accepted",
            "name": row["name"],
            "brand": row["brand"],
            **{column: row[column] for column in off_import._FIGURES},
        }

    def compare_the_two_paths(self, path: str, language: str = "pl") -> list[str]:
        """Every row on which the SQL and Python paths disagree, described. Empty when none."""
        by_sql = self.what_sql_decides(path, language)
        by_python = self.what_python_decides(path, language)
        differences = []
        if len(by_sql) != len(by_python):
            differences.append(f"{len(by_sql)} rows by SQL, {len(by_python)} by Python")
        for sql_row, python_row in zip(by_sql, by_python, strict=False):
            if (sql_row["barcode"], sql_row["reason"]) != (
                python_row["barcode"],
                python_row["reason"],
            ):
                differences.append(
                    f"row {sql_row['row']}: SQL {sql_row['barcode']}/{sql_row['reason']}, "
                    f"Python {python_row['barcode']}/{python_row['reason']}"
                )
        return differences

    def compare_the_stored_figures(self, path: str, language: str = "pl") -> list[str]:
        """Import *path* and compare every stored product with what Python made of its row.

        The row Python's answer is taken from is the last accepted one for each barcode, which is
        the one the import keeps. Every figure must be equal exactly, ``None`` against ``NULL``.
        """
        expected: dict[str, dict[str, Any]] = {}
        for row in self.what_python_decides(path, language):
            if row["reason"] == "accepted":
                expected[row["barcode"]] = row
        self.import_the_dump(path, language=language)
        stored = self.the_catalogue()
        differences = []
        if sorted(stored) != sorted(expected):
            differences.append(f"barcodes stored {sorted(stored)}, expected {sorted(expected)}")
        for barcode, want in expected.items():
            got = stored.get(barcode)
            if got is None:
                continue
            for column in ("name", "brand", *off_import._FIGURES):
                a, b = got[column], want[column]
                same = (a is None and b is None) or (
                    a is not None
                    and b is not None
                    and (a == b if isinstance(a, str) else math.isclose(a, b, rel_tol=0, abs_tol=0))
                )
                if not same:
                    differences.append(f"{barcode}.{column}: stored {a!r}, Python {b!r}")
        return differences

    # -- the building blocks -----------------------------------------------------------

    def compare_whitespace_stripping(self) -> list[str]:
        """Every character Python strips, and some it does not, through the SQL strip."""
        characters = [chr(code) for code in range(0x110000) if chr(code).isspace()]
        not_space = ["\u200b", "\u180e", "\ufeff", "\u2060", "x", "0"]
        samples = [f"{c}a{c}" for c in characters + not_space] + [c * 3 for c in characters]
        connection = duckdb.connect()
        try:
            differences = []
            for text in samples:
                row = connection.execute(
                    f"SELECT {barcode_module.stripped_sql('?')}, "
                    f"{barcode_module.readable_sql('?')}",
                    [text, text],
                ).fetchone()
                assert row is not None
                if row[0] != text.strip() or bool(row[1]) != bool(text.strip()):
                    differences.append(
                        f"{text!r}: SQL {row[0]!r}/{row[1]}, Python {text.strip()!r}"
                    )
            return differences
        finally:
            connection.close()

    def how_many_characters_python_strips(self) -> int:
        return sum(1 for code in range(0x110000) if chr(code).isspace())

    def compare_canonical_barcodes(self, *codes: str) -> list[str]:
        """Each code through the Python and the SQL canonical form. Empty when they agree."""
        connection = duckdb.connect()
        try:
            differences = []
            for code in [*codes, None]:
                row = connection.execute(
                    f"SELECT {barcode_module.canonical_barcode_sql('c')} "
                    "FROM (SELECT CAST(? AS VARCHAR) AS c)",
                    [code],
                ).fetchone()
                assert row is not None
                python = barcode_module.canonical_barcode(code)
                if row[0] != python:
                    differences.append(f"{code!r}: SQL {row[0]!r}, Python {python!r}")
            return differences
        finally:
            connection.close()

    def canonical_barcode_of(self, code: str) -> str:
        return barcode_module.canonical_barcode(code) or ""

    def lpad_of(self, text: str, width: Any) -> str:
        """What DuckDB's ``lpad`` makes of *text*: the reason the length check exists."""
        connection = duckdb.connect()
        try:
            row = connection.execute("SELECT lpad(?, ?, '0')", [text, int(width)]).fetchone()
            return str(row[0]) if row else ""
        finally:
            connection.close()

    # -- reading the catalogue ---------------------------------------------------------

    def the_catalogue_product_for(self, code: str) -> dict[str, Any]:
        return off_import.catalogue_product(self._db(), code) or {}

    def search_the_catalogue(self, text: str) -> list[dict[str, Any]]:
        return off_import.search_catalogue(self._db(), text)

    def search_own_products(self, text: str) -> list[dict[str, Any]]:
        """What ``GET /api/food`` answers: the search the photograph's match panel uses."""
        return diary.search_food(self._db(), text)

    def the_catalogue_status(self) -> dict[str, Any]:
        status = off_import.catalogue_status(self._db())
        return {"products": status["products"], "imported": status["imported_at"] is not None}

    def clear_the_catalogue(self) -> int:
        return off_import.clear_catalogue(self._db())
