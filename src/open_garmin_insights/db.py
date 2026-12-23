"""The single owner of the DuckDB database.

DuckDB allows one read-write process, so every read and write in the application goes through this
module. The process holds one connection; each thread gets its own cursor from it, and writes are
serialised with a lock so two request handlers cannot produce a transaction conflict.

Describes: this module and ``migrations/``. See ``docs/dev/database.md``.
"""

from __future__ import annotations

import logging
import secrets
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any, Self

import duckdb

from . import SCHEMA_VERSION
from .config import Language, Settings

logger = logging.getLogger(__name__)

MIGRATIONS_PACKAGE = "open_garmin_insights.migrations"

#: Default meal slots, seeded once on first start in the UI language.
DEFAULT_MEAL_SLOTS: dict[Language, tuple[str, ...]] = {
    "en": ("Breakfast", "Second breakfast", "Lunch", "Afternoon snack", "Dinner", "Snacks"),
    "pl": ("Śniadanie", "Drugie śniadanie", "Obiad", "Podwieczorek", "Kolacja", "Przekąski"),
}


#: Bytes in the privacy key that moves a route's hidden circle (ADR 0030).
PRIVACY_KEY_BYTES = 32


class DatabaseError(RuntimeError):
    """Raised for problems this module detects itself, such as an unknown schema version."""


@dataclass(frozen=True, slots=True)
class Migration:
    version: int
    name: str
    sql: str


def available_migrations() -> tuple[Migration, ...]:
    """Read the bundled migrations in version order.

    Uses :mod:`importlib.resources` so the files are found both from a wheel and from inside a
    PyInstaller one-file build, where paths relative to ``__file__`` do not exist.
    """
    found: list[Migration] = []
    for entry in resources.files(MIGRATIONS_PACKAGE).iterdir():
        if not entry.name.endswith(".sql"):
            continue
        prefix = entry.name.split("_", 1)[0]
        if not prefix.isdigit():
            raise DatabaseError(f"migration file does not start with a number: {entry.name}")
        found.append(
            Migration(
                version=int(prefix),
                name=entry.name,
                sql=entry.read_text(encoding="utf-8"),
            )
        )
    found.sort(key=lambda m: m.version)
    versions = [m.version for m in found]
    if len(set(versions)) != len(versions):
        raise DatabaseError(f"duplicate migration version among {versions}")
    return tuple(found)


class Database:
    """One DuckDB database, owned by this process."""

    def __init__(self, connection: duckdb.DuckDBPyConnection, path: Path | None) -> None:
        self._connection = connection
        self._path = path
        self._local = threading.local()
        self._write_lock = threading.RLock()
        self._closed = False
        self._configure(connection)

    # -- construction -------------------------------------------------------

    @classmethod
    def open(cls, path: Path) -> Self:
        """Open (and create if needed) the database file at *path*."""
        path.parent.mkdir(parents=True, exist_ok=True)
        return cls(duckdb.connect(str(path)), path)

    @classmethod
    def in_memory(cls) -> Self:
        """An empty in-memory database; used by the test suite."""
        return cls(duckdb.connect(":memory:"), None)

    @staticmethod
    def _configure(connection: duckdb.DuckDBPyConnection) -> None:
        """Pin the session to UTC, and take away DuckDB's ability to fetch an extension.

        DuckDB renders TIMESTAMPTZ in the session time zone and ``now()`` follows it, so without
        this a machine in Europe/Warsaw would write and read local-looking timestamps. A cursor
        does NOT inherit this setting, so :meth:`cursor` repeats it.

        The two extension settings close a hole in hard constraint 5. ``http.py`` is meant to be
        the only way out of this process, and offline mode is enforced there -- but DuckDB has a
        road of its own: ``read_parquet('https://...')`` makes it load ``httpfs``, installing it
        from the internet first if it is missing, and then fetch the file. Neither request passes
        through ``http.py``, so neither is refused in offline mode and neither is logged.

        Measured rather than assumed. Against a closed port, the default connection spent 0.97 s
        and reported ``Could not connect to server error for HTTP HEAD`` -- it really tried. With
        these two settings it answers in 0.00 s with ``requires the extension httpfs to be
        loaded``, having opened no socket. That is the whole fix: without autoload, the only
        extensions available are the ones compiled in.

        Nothing is lost, because everything this application uses is compiled in:
        ``core_functions``, ``icu``, ``json`` and ``parquet`` all report STATICALLY_LINKED, and
        they cover the exports, the backup and every timestamp. ``enable_external_access`` stays
        **on**, because that one governs local files too and turning it off would break the
        backup, the export and the Parquet import.

        ``allocator_background_threads`` lets DuckDB's allocator hand freed memory back to the
        operating system while the application is idle. Without it the memory a large statement
        used stays with the process until it exits: measured on 2026-12-22, importing 4.6 million
        synthetic Open Food Facts rows left the process at 2 754 MB twenty seconds later, although
        DuckDB itself reported 97 MB in use, against a budget of 250 MB at idle. With it, 317 MB,
        and the idle process used no measurable CPU over the same twenty seconds either way.
        Measured on Linux; whether Windows' allocator gives memory back the same way is not known.
        """
        connection.execute("SET TimeZone='UTC'")
        connection.execute("SET autoinstall_known_extensions = false")
        connection.execute("SET autoload_known_extensions = false")
        connection.execute("SET allocator_background_threads = true")

    # -- access -------------------------------------------------------------

    @property
    def path(self) -> Path | None:
        return self._path

    @property
    def closed(self) -> bool:
        return self._closed

    def cursor(self) -> duckdb.DuckDBPyConnection:
        """Return this thread's cursor, creating it on first use."""
        if self._closed:
            raise DatabaseError("database is closed")
        cursor = getattr(self._local, "cursor", None)
        if cursor is None:
            cursor = self._connection.cursor()
            self._configure(cursor)
            self._local.cursor = cursor
        return cursor

    def execute(self, sql: str, parameters: Sequence[Any] | None = None) -> None:
        """Run a statement that returns nothing, holding the write lock."""
        with self._write_lock:
            self.cursor().execute(sql, list(parameters) if parameters else None)

    def query(self, sql: str, parameters: Sequence[Any] | None = None) -> list[tuple[Any, ...]]:
        return self.cursor().execute(sql, list(parameters) if parameters else None).fetchall()

    def query_dicts(
        self, sql: str, parameters: Sequence[Any] | None = None
    ) -> list[dict[str, Any]]:
        """Rows as dictionaries keyed by column name, ready to return as JSON."""
        cursor = self.cursor().execute(sql, list(parameters) if parameters else None)
        columns = [d[0] for d in cursor.description or []]
        return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]

    def query_one(
        self, sql: str, parameters: Sequence[Any] | None = None
    ) -> tuple[Any, ...] | None:
        return self.cursor().execute(sql, list(parameters) if parameters else None).fetchone()

    @contextmanager
    def separate_cursor(self) -> Iterator[duckdb.DuckDBPyConnection]:
        """A cursor of its own for one block, configured like every other and closed after it.

        For a caller that changes a cursor's own state -- temporary views, a read-only
        transaction -- which must not stay behind on the thread's shared cursor: a worker thread
        serves the next request too, and it would inherit them. ``query_sql`` is the one user.
        """
        if self._closed:
            raise DatabaseError("database is closed")
        cursor = self._connection.cursor()
        try:
            self._configure(cursor)
            yield cursor
        finally:
            cursor.close()

    @contextmanager
    def transaction(self) -> Iterator[duckdb.DuckDBPyConnection]:
        """Run a block inside one transaction, serialised against other writers."""
        with self._write_lock:
            cursor = self.cursor()
            cursor.execute("BEGIN TRANSACTION")
            try:
                yield cursor
            except Exception:
                cursor.execute("ROLLBACK")
                raise
            else:
                cursor.execute("COMMIT")

    def replace_file(self, replacement: Path) -> None:
        """Put *replacement* in place of this database's file and reopen on it.

        Restoring a backup builds a whole new database file and then swaps it in, because writing
        over the live file in place leaves nothing behind at all when it fails halfway: not the
        new data and not the old.

        The swap happens inside this object, so the object itself survives it. That matters
        because the MCP server was handed this instance when the application started and holds it
        for the life of the process; if a restore produced a *different* ``Database``, the MCP
        tools would go on answering from a closed one.

        A cursor dies with the connection it came from, so closing invalidates every thread's
        cursor at once and the next call makes a fresh one against the new file. Reads do not
        take the write lock, so a query already in flight during a swap fails with a closed
        connection rather than quietly reading the file that is no longer there. For a
        single-user application performing a restore it has just confirmed, that is the right
        trade: the alternative is a quiesce protocol around every read in the application.
        """
        if self._path is None:
            raise DatabaseError("an in-memory database has no file to replace")
        with self._write_lock:
            try:
                self._connection.close()
            except duckdb.Error as error:  # pragma: no cover - nothing useful to do
                raise DatabaseError(
                    f"could not close the database before replacing it: {error}"
                ) from error
            replacement.replace(self._path)
            # A new thread-local, so no thread keeps a cursor from the connection just closed.
            self._local = threading.local()
            self._connection = duckdb.connect(str(self._path))
            self._configure(self._connection)
            self._closed = False

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self._connection.close()
        except duckdb.Error:  # pragma: no cover - nothing useful to do while shutting down
            logger.warning("closing the database raised", exc_info=True)

    # -- migrations ---------------------------------------------------------

    def _ensure_migration_table(self) -> None:
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migration (
                version    INTEGER PRIMARY KEY,
                name       VARCHAR     NOT NULL,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )

    def applied_versions(self) -> tuple[int, ...]:
        self._ensure_migration_table()
        rows = self.query("SELECT version FROM schema_migration ORDER BY version")
        return tuple(int(row[0]) for row in rows)

    def schema_version(self) -> int:
        applied = self.applied_versions()
        return applied[-1] if applied else 0

    def migrate(self, up_to: int | None = None) -> tuple[int, ...]:
        """Apply every migration newer than the recorded version. Returns what was applied.

        *up_to* stops after that version, which is what restoring a backup needs: the Parquet
        files inside it were written against the schema of the version in its manifest, so a
        fresh database has to be brought to exactly that shape and no further before the data is
        loaded. Migrating forward is then a second call with no limit.
        """
        self._ensure_migration_table()
        applied = set(self.applied_versions())
        migrations = available_migrations()
        newest_known = migrations[-1].version if migrations else 0
        current = self.schema_version()
        if current > newest_known:
            raise DatabaseError(
                f"database schema version {current} is newer than this build understands "
                f"({newest_known}). Update open-garmin-insights."
            )
        if up_to is not None and up_to > newest_known:
            raise DatabaseError(
                f"asked for schema version {up_to}, but this build knows only {newest_known}"
            )
        run: list[int] = []
        for migration in migrations:
            if migration.version in applied:
                continue
            if up_to is not None and migration.version > up_to:
                break
            logger.info("applying migration %s", migration.name)
            with self._write_lock, self.transaction() as cursor:
                cursor.execute(migration.sql)
                cursor.execute(
                    "INSERT INTO schema_migration (version, name) VALUES (?, ?)",
                    [migration.version, migration.name],
                )
            run.append(migration.version)
        if run and up_to is None and self.schema_version() != SCHEMA_VERSION:
            logger.warning(
                "schema version %s does not match SCHEMA_VERSION %s",
                self.schema_version(),
                SCHEMA_VERSION,
            )
        return tuple(run)

    # -- seeding ------------------------------------------------------------

    def seed_meal_slots(self, language: Language = "en") -> int:
        """Insert the default meal slots when the table is empty. Returns rows inserted."""
        existing = self.query_one("SELECT count(*) FROM meal_slot")
        if existing and existing[0]:
            return 0
        names = DEFAULT_MEAL_SLOTS.get(language, DEFAULT_MEAL_SLOTS["en"])
        with self.transaction() as cursor:
            for position, name in enumerate(names):
                cursor.execute(
                    "INSERT INTO meal_slot (name, position) VALUES (?, ?)", [name, position]
                )
        return len(names)

    def seed_privacy_key(self, key: bytes | None = None) -> None:
        """Make the privacy key (ADR 0030) when there is none; never replace one.

        *key* is the one to keep when there is a reason to, as a restore of a backup that holds
        none has; otherwise 32 fresh bytes from ``secrets``. A database migrated only part of the
        way, without the table, is left alone.
        """
        present = self.query_one(
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_name = 'privacy_key'"
        )
        if not present or not present[0]:
            return
        self.execute(
            "INSERT INTO privacy_key (id, key, created_at) VALUES (1, ?, current_timestamp) "
            "ON CONFLICT (id) DO NOTHING",
            [key if key is not None else secrets.token_bytes(PRIVACY_KEY_BYTES)],
        )


def initialise(
    path: Path | None,
    language: Language = "en",
    *,
    settings: Settings | None = None,
) -> Database:
    """Open the database, bring the schema up to date and seed first-start rows.

    *path* is required rather than defaulted: a forgotten argument used to mean the application
    silently ran against an in-memory database and lost everything on exit. Pass ``None`` only to
    ask for an in-memory database on purpose, as the test suite does.

    Pass *settings* to protect the database the way the application does: when a migration is
    pending against a schema that already exists, a backup is written first and the migration is
    refused if it cannot be. The argument is optional because a test or a script opening a
    throwaway database has nothing to protect, and writing a backup for one would put a file in
    the user's documents folder for no reason. ``app.py`` always passes it.
    """
    database = Database.in_memory() if path is None else Database.open(path)
    if settings is not None:
        _backup_before_migrating(database, settings)
    database.migrate()
    database.seed_meal_slots(language)
    database.seed_privacy_key()
    return database


def _backup_before_migrating(database: Database, settings: Settings) -> None:
    """Write a backup when a migration is about to change a schema that already holds data.

    Three things decide whether one is written, and each is a deliberate choice:

    *Nothing pending, nothing written.* Most starts apply no migration at all, and a backup on
    every start would fill the folder with copies of a database nobody changed.

    *A database at version 0 is brand new.* Its first migration creates the tables, so there is
    nothing to lose and nothing to export. Writing one would also mean the very first start of
    the application puts a file in the user's documents folder before they own any data.

    *A failure refuses the migration.* A migration cannot be undone, so going ahead when the
    undo could not be written would be the one case where this feature's absence costs exactly
    what it exists to protect. Refusing leaves the database untouched at its old version, which
    an older build still opens, and the message says what to fix.

    The import is local: ``backup.py`` imports this module, so importing it at the top would be
    a cycle. It is also one of the heavier modules, and most starts never reach this line.
    """
    if database.path is None:
        return
    current = database.schema_version()
    if current == 0:
        return
    pending = [m.version for m in available_migrations() if m.version > current]
    if not pending:
        return

    from .backup import (
        BackupError,
        automatic_copy_target,
        other_backup_folders,
        write_backup,
    )

    logger.info("migrations %s pending; backing up schema %s first", pending, current)
    # No password exists here and none can: this runs at start-up with nobody present to type
    # one. So an unencrypted copy into a synchronised folder is not a case to warn about, it is
    # one to avoid, and the target moves instead.
    preferred = settings.resolved_backup_dir
    target = automatic_copy_target(preferred, password=None)
    try:
        written = write_backup(
            database,
            settings,
            target,
            label=f"before-migration-{current}",
            avoid=other_backup_folders(preferred, target),
        )
    except (BackupError, OSError) as error:
        raise DatabaseError(
            f"a backup had to be written before migrating from schema {current} to "
            f"{pending[-1]}, and it could not be: {error}. The database has not been changed. "
            f"Free some space or choose a writable backup folder, then start again."
        ) from error
    logger.info("wrote %s before migrating", written.path.name)
