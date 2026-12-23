"""Robot keyword library for the DuckDB layer.

Keywords return plain data and never assert: the .robot suite does the asserting, so a failure
names the behaviour that broke rather than the helper that noticed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from open_garmin_insights import SCHEMA_VERSION
from open_garmin_insights.db import (
    DEFAULT_MEAL_SLOTS,
    Database,
    available_migrations,
    initialise,
)


def _redirect_application_directories() -> None:
    """Never let a suite touch the real user data directory.

    ``tests/robot/__init__.robot`` sets these for a whole run, but a single suite run
    (``robot tests/robot/api.robot``) skips it, so the guard is repeated here.
    """
    import os
    import tempfile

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


class OgiDatabase:
    """Opens in-memory databases and reports what is in them."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None

    # -- lifecycle ----------------------------------------------------------

    def open_in_memory_database(self, language: str = "en") -> int:
        """Open an empty in-memory database with every migration applied. Returns schema version."""
        self.close_database()
        self._database = initialise(None, language)
        return self._database.schema_version()

    def open_file_database(self, path: str, language: str = "en") -> int:
        """Open (creating it if needed) a database file on disk. Returns the schema version."""
        self.close_database()
        self._database = initialise(Path(path), language)
        return self._database.schema_version()

    def use_a_fixed_privacy_key(self) -> None:
        """Replace the key the database was made with by one that is the same on every run.

        For a suite that takes guide pictures of a route: the hidden circle is moved by the key
        (ADR 0030), so a fresh key on every run would redraw the picture every time.
        """
        assert self._database is not None, "open a database first"
        self._database.execute(
            "INSERT INTO privacy_key (id, key, created_at) "
            "VALUES (1, unhex(sha256('open-garmin-insights guide key')), current_timestamp) "
            "ON CONFLICT (id) DO UPDATE SET key = excluded.key"
        )

    def open_empty_database(self) -> None:
        """Open an in-memory database with no migrations applied."""
        self.close_database()
        self._database = Database.in_memory()

    def close_database(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    @property
    def database(self) -> Database:
        if self._database is None:
            raise RuntimeError("no database is open; call 'Open In Memory Database' first")
        return self._database

    # -- queries ------------------------------------------------------------

    def apply_migrations(self) -> list[int]:
        """Run pending migrations. Returns the versions applied by this call."""
        return list(self.database.migrate())

    def get_schema_version(self) -> int:
        return self.database.schema_version()

    def get_expected_schema_version(self) -> int:
        """The version this build of the application declares."""
        return SCHEMA_VERSION

    def get_available_migration_versions(self) -> list[int]:
        return [m.version for m in available_migrations()]

    def list_tables(self) -> list[str]:
        rows = self.database.query(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'main' ORDER BY table_name"
        )
        return [str(row[0]) for row in rows]

    def count_rows(self, table: str) -> int:
        if not table.isidentifier():
            raise ValueError(f"not a table name: {table!r}")
        row = self.database.query_one(f"SELECT count(*) FROM {table}")
        return int(row[0]) if row else 0

    def run_query(self, sql: str, *parameters: Any) -> list[dict[str, Any]]:
        return self.database.query_dicts(sql, list(parameters) or None)

    def run_statement(self, sql: str, *parameters: Any) -> None:
        self.database.execute(sql, list(parameters) or None)

    def statement_should_be_rejected(self, sql: str, *parameters: Any) -> dict[str, str]:
        """Run a statement expected to violate a constraint.

        Returns ``{"rejected": "yes"|"no", ...}`` so the suite decides what that means.
        """
        try:
            self.database.execute(sql, list(parameters) or None)
        except Exception as exc:  # noqa: BLE001 - the suite judges the outcome
            return {"rejected": "yes", "error": type(exc).__name__, "message": str(exc)[:200]}
        return {"rejected": "no", "error": "", "message": ""}

    def get_now_timezone(self) -> str:
        """Time zone that ``now()`` renders in, read through this thread's cursor."""
        row = self.database.query_one("SELECT current_setting('TimeZone')")
        return str(row[0]) if row else ""

    def get_timezone_from_new_thread(self) -> str:
        """Same, but from a thread that has never used the database before.

        A DuckDB cursor does not inherit the connection's time zone, so this guards the fix that
        pins every new per-thread cursor to UTC.
        """
        import threading

        result: dict[str, str] = {}

        def read() -> None:
            row = self.database.query_one("SELECT current_setting('TimeZone')")
            result["tz"] = str(row[0]) if row else ""

        thread = threading.Thread(target=read)
        thread.start()
        thread.join()
        return result.get("tz", "")

    def get_default_meal_slot_names(self, language: str = "en") -> list[str]:
        return list(DEFAULT_MEAL_SLOTS[language])

    def seed_meal_slots(self, language: str = "en") -> int:
        return self.database.seed_meal_slots(language)

    def insert_minimal_food_item(self, name: str = "Oats", kcal_100g: float = 370.0) -> int:
        row = self.database.query_one(
            "INSERT INTO food_item (name, kcal_100g, source) VALUES (?, ?, 'manual') "
            "RETURNING food_item_id",
            [name, float(kcal_100g)],
        )
        return int(row[0]) if row else 0

    def get_first_meal_slot_id(self) -> int:
        row = self.database.query_one(
            "SELECT meal_slot_id FROM meal_slot ORDER BY position LIMIT 1"
        )
        return int(row[0]) if row else 0
