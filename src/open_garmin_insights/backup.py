"""The ``.ogibackup`` file: what a backup contains and how it is written and checked.

A backup is a ZIP holding one Parquet file per table, the non-secret settings as JSON, and a
manifest naming every file with its SHA-256. The raw ``.duckdb`` file is never shipped: Parquet
stays readable across DuckDB versions and by other tools, so a backup outlives the version of this
application that wrote it.

This module writes a backup and reads one back. Restoring is a separate concern, because a file
that cannot be verified must never be restored.

Describes: this module. See ``docs/adr/0012-the-backup-file.md`` and ``docs/dev/database.md``.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import tempfile
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from . import __version__
from .config import Settings, staging_root, unique_path
from .db import Database, DatabaseError
from .export import exportable_tables

logger = logging.getLogger(__name__)

#: The extension. One word, so a sync client and a file manager both treat it as one file.
SUFFIX = ".ogibackup"

#: Written into the manifest so a reader can tell this format from any other ZIP.
FORMAT_NAME = "open-garmin-insights-backup"

#: Bumped only when the layout inside the archive changes. A reader refuses a newer one rather
#: than guessing at a layout it does not know.
FORMAT_VERSION = 1

MANIFEST_NAME = "manifest.json"
SETTINGS_NAME = "settings.json"
#: Parquet files live in their own folder, so a table can never be named ``manifest``.
TABLE_PREFIX = "tables/"

#: Read in 1 MiB pieces, so hashing a multi-gigabyte member does not hold it in memory.
HASH_CHUNK = 1024 * 1024

#: Required manifest keys and the type each must have.
_REQUIRED: dict[str, type | tuple[type, ...]] = {
    "format": str,
    "format_version": int,
    "app_version": str,
    "schema_version": int,
    "created_at": str,
    "tables": dict,
    "files": dict,
}


class BackupError(RuntimeError):
    """A backup could not be written or cannot be trusted. ``code`` is what the interface shows."""

    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True, slots=True)
class Manifest:
    """What a backup says about itself, once its shape has been checked."""

    format_version: int
    app_version: str
    schema_version: int
    created_at: dt.datetime
    tables: dict[str, int]
    files: dict[str, str]

    @property
    def total_rows(self) -> int:
        return sum(self.tables.values())


@dataclass(frozen=True, slots=True)
class BackupWritten:
    """The outcome of writing one backup."""

    path: Path
    manifest: Manifest
    size_bytes: int


# -- writing ----------------------------------------------------------------


def _row_counts(cursor: duckdb.DuckDBPyConnection, tables: tuple[str, ...]) -> dict[str, int]:
    """Count every table inside the caller's transaction, so the figures match the export."""
    counts: dict[str, int] = {}
    for table in tables:
        row = cursor.execute(f'SELECT count(*) FROM "{table}"').fetchone()  # noqa: S608
        counts[table] = int(row[0]) if row else 0
    return counts


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def write_backup(
    database: Database,
    settings: Settings,
    destination_dir: Path,
    *,
    now: dt.datetime | None = None,
    staging_dir: Path | None = None,
) -> BackupWritten:
    """Write one backup into *destination_dir* and return what it holds.

    The archive is assembled under a temporary name and renamed into place only once it is
    complete, so a sync client watching the folder never sees a half-written backup.
    """
    when = (now or dt.datetime.now(dt.UTC)).astimezone(dt.UTC)
    try:
        tables = exportable_tables(database)
    except (duckdb.Error, DatabaseError) as error:
        # DatabaseError is what a closed database raises, which is exactly the case a backup
        # taken while the application is shutting down would hit.
        raise BackupError("database_unreadable", str(error)) from error

    try:
        destination_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise BackupError("destination_unwritable", str(error)) from error

    final = unique_path(destination_dir, f"open-garmin-insights-{when:%Y%m%d-%H%M}", SUFFIX)
    partial = final.with_name(final.name + ".partial")

    try:
        with tempfile.TemporaryDirectory(
            prefix="ogi-backup-",
            ignore_cleanup_errors=True,
            dir=str(staging_root(staging_dir)),
        ) as staging_name:
            staging = Path(staging_name)
            exported = staging / "export"
            # One transaction, so the Parquet files and the row counts in the manifest all come
            # from the same snapshot of the database.
            with database.transaction() as cursor:
                cursor.execute(f"EXPORT DATABASE '{exported.as_posix()}' (FORMAT PARQUET)")
                counts = _row_counts(cursor, tables)

            members: dict[str, Path] = {}
            for table in tables:
                source = exported / f"{table}.parquet"
                if not source.exists():  # pragma: no cover - DuckDB writes one per table
                    raise BackupError("write_failed", f"{table}.parquet was not written")
                members[f"{TABLE_PREFIX}{table}.parquet"] = source

            # DuckDB also writes schema.sql and load.sql, and load.sql spells out the absolute
            # staging path of every Parquet file. Neither is shipped: the archive would carry a
            # local path for no reason, and SQL out of an uploaded file is never executed here.
            settings_file = staging / SETTINGS_NAME
            settings_file.write_text(
                json.dumps(settings.to_json_dict(), indent=2, sort_keys=True), encoding="utf-8"
            )
            members[SETTINGS_NAME] = settings_file

            manifest = {
                "format": FORMAT_NAME,
                "format_version": FORMAT_VERSION,
                "app_version": __version__,
                "schema_version": database.schema_version(),
                "created_at": when.isoformat(),
                "tables": counts,
                "files": {name: _sha256(path) for name, path in members.items()},
            }
            manifest_file = staging / MANIFEST_NAME
            manifest_file.write_text(
                json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
            )

            with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED) as archive:
                # The manifest first, so a reader can learn what to expect before reading on.
                archive.write(manifest_file, MANIFEST_NAME)
                for name, path in members.items():
                    archive.write(path, name)

        partial.replace(final)
    except BackupError:
        _discard(partial)
        raise
    except Exception as error:
        _discard(partial)
        raise BackupError("write_failed", str(error)) from error

    return BackupWritten(
        path=final, manifest=_manifest_from(manifest), size_bytes=final.stat().st_size
    )


def _discard(partial: Path) -> None:
    """Remove a half-written archive, without letting the cleanup become the failure."""
    try:
        partial.unlink()
    except OSError:
        logger.warning("could not remove the partial backup %s", partial, exc_info=True)


# -- reading ----------------------------------------------------------------


def _manifest_from(raw: Any) -> Manifest:
    """Check a manifest's shape and return it, or say which way it is wrong."""
    if not isinstance(raw, dict):
        raise BackupError("manifest_unreadable", "the manifest is not an object")
    if raw.get("format") != FORMAT_NAME:
        raise BackupError("not_a_backup", f"the manifest says format {raw.get('format')!r}")
    for key, expected in _REQUIRED.items():
        if key not in raw:
            raise BackupError("manifest_incomplete", f"the manifest has no {key}")
        if not isinstance(raw[key], expected) or isinstance(raw[key], bool):
            raise BackupError("manifest_incomplete", f"the manifest's {key} has the wrong type")
    version = int(raw["format_version"])
    if version > FORMAT_VERSION:
        raise BackupError(
            "backup_too_new",
            f"the backup is written in format version {version}; this build knows {FORMAT_VERSION}",
        )
    try:
        created_at = dt.datetime.fromisoformat(str(raw["created_at"]))
    except ValueError as error:
        raise BackupError("manifest_incomplete", "the creation time is not a date") from error
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=dt.UTC)
    tables = {str(k): int(v) for k, v in raw["tables"].items()}
    files = {str(k): str(v) for k, v in raw["files"].items()}
    return Manifest(
        format_version=version,
        app_version=str(raw["app_version"]),
        schema_version=int(raw["schema_version"]),
        created_at=created_at.astimezone(dt.UTC),
        tables=tables,
        files=files,
    )


def read_manifest(path: Path) -> Manifest:
    """Read a backup's manifest without checking a single byte of its contents.

    This is what the interface shows before asking whether to restore: the date, the schema
    version and the row counts. It proves nothing about the data, which is what
    :func:`verify_backup` is for.
    """
    try:
        with zipfile.ZipFile(path) as archive:
            raw = json.loads(archive.read(MANIFEST_NAME))
    except KeyError as error:
        raise BackupError("not_a_backup", "the archive holds no manifest") from error
    except zipfile.BadZipFile as error:
        raise BackupError("not_a_backup", "the file is not an archive") from error
    except json.JSONDecodeError as error:
        raise BackupError("manifest_unreadable", "the manifest is not JSON") from error
    except OSError as error:
        raise BackupError("not_a_backup", str(error)) from error
    return _manifest_from(raw)


def verify_backup(path: Path) -> Manifest:
    """Check every file in the archive against the manifest, and return the manifest.

    Three things are checked, because a backup that fails any of them is not a backup:

    * every file the manifest names is present, and its SHA-256 matches;
    * the archive holds nothing the manifest does not name, so a file cannot be smuggled in
      beside the ones that are checked;
    * no member escapes the archive, since a name may be absolute or walk upwards.

    What this does **not** prove is that the archive's own bytes are untouched. The manifest
    covers the files inside, not the ZIP structure around them, so a byte changed in the central
    directory's trailing fields can leave every member intact and verification passing. An
    encrypted backup is tamper-evident as a whole, because the cipher authenticates the byte
    stream; a plain one is checked file by file, which is what it can honestly offer.
    """
    manifest = read_manifest(path)
    with zipfile.ZipFile(path) as archive:
        present = {info.filename for info in archive.infolist() if not info.is_dir()}
        expected = set(manifest.files) | {MANIFEST_NAME}
        unlisted = sorted(present - expected)
        if unlisted:
            raise BackupError("unknown_member", f"the archive holds {unlisted[0]!r} as well")
        missing = sorted(expected - present)
        if missing:
            raise BackupError("missing_member", f"the archive has no {missing[0]!r}")
        for name, digest in sorted(manifest.files.items()):
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise BackupError("unknown_member", f"{name!r} points outside the archive")
            running = hashlib.sha256()
            try:
                with archive.open(name) as member:
                    while chunk := member.read(HASH_CHUNK):
                        running.update(chunk)
            except (zipfile.BadZipFile, zlib.error, EOFError, OSError) as error:
                # A flipped bit inside a compressed member does not come back as a different
                # hash: the decompressor fails first. Same answer either way, because either way
                # the file in the archive is not the file that was written.
                raise BackupError("checksum_mismatch", f"{name} could not be read") from error
            if running.hexdigest() != digest:
                raise BackupError("checksum_mismatch", f"{name} is not the file that was written")
    return manifest


def tables_in(manifest: Manifest) -> tuple[str, ...]:
    """The table names a backup carries, in a stable order."""
    prefix = TABLE_PREFIX
    return tuple(
        sorted(
            name[len(prefix) : -len(".parquet")]
            for name in manifest.files
            if name.startswith(prefix) and name.endswith(".parquet")
        )
    )


def newest_backup_in(directory: Path) -> tuple[Path, Manifest] | None:
    """The newest readable backup in *directory*, by the creation time in its own manifest.

    Never by the file's modification time: a sync client rewrites that when it downloads a file,
    so a copy that arrived from another computer this morning would look like the newest backup
    there is.
    """
    best: tuple[Path, Manifest] | None = None
    if not directory.is_dir():
        return None
    for candidate in sorted(directory.glob(f"*{SUFFIX}")):
        try:
            manifest = read_manifest(candidate)
        except BackupError:
            logger.info("ignoring %s: it is not a readable backup", candidate.name)
            continue
        if best is None or manifest.created_at > best[1].created_at:
            best = (candidate, manifest)
    return best


__all__ = [
    "FORMAT_NAME",
    "FORMAT_VERSION",
    "MANIFEST_NAME",
    "SETTINGS_NAME",
    "SUFFIX",
    "TABLE_PREFIX",
    "BackupError",
    "BackupWritten",
    "Manifest",
    "newest_backup_in",
    "read_manifest",
    "tables_in",
    "verify_backup",
    "write_backup",
]
