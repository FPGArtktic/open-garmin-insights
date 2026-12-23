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
import re
import tempfile
import zipfile
import zlib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb

from . import SCHEMA_VERSION, __version__
from .cloud import synchronised_folder
from .config import Settings, data_dir, staging_root, unique_path, write_json_atomically
from .crypto import (
    CryptoError,
    decrypt_file,
    encrypt_file,
    looks_encrypted,
    read_header,
)
from .db import Database, DatabaseError
from .export import _IDENTIFIER, backed_up_tables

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
    password: str | None = None,
    now: dt.datetime | None = None,
    staging_dir: Path | None = None,
    chunk_bytes: int | None = None,
    label: str | None = None,
    avoid: Sequence[Path] = (),
) -> BackupWritten:
    """Write one backup into *destination_dir* and return what it holds.

    The archive is assembled under a temporary name and renamed into place only once it is
    complete, so a sync client watching the folder never sees a half-written backup.

    With a *password* the archive is encrypted on the way out, as
    ``docs/adr/0011-backup-encryption.md`` specifies. The file's extension does not change,
    because what tells the two apart is the magic bytes at the front, not the name: a name can be
    changed by anybody and would then be a lie.

    *label* is appended to the name. The copy written before a restore gets one, because it is
    the undo and a person has to be able to find it tomorrow: with the plain timestamp it looked
    like every other row in the list, so the only way back from restoring the wrong file was
    remembering a filename. Nothing parses these names; they are for the person reading them.

    *avoid* is the other folder of :func:`backup_folders`, when this write is going to one of
    them. Backups are asked for by name, so a name that exists in both folders would be two rows
    on screen that no request could tell apart.
    """
    when = (now or dt.datetime.now(dt.UTC)).astimezone(dt.UTC)
    try:
        tables = backed_up_tables(database)
    except (duckdb.Error, DatabaseError) as error:
        # DatabaseError is what a closed database raises, which is exactly the case a backup
        # taken while the application is shutting down would hit.
        raise BackupError("database_unreadable", str(error)) from error

    try:
        destination_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise BackupError("destination_unwritable", str(error)) from error

    stem = f"open-garmin-insights-{when:%Y%m%d-%H%M}"
    if label:
        stem = f"{stem}-{label}"
    final = unique_path(destination_dir, stem, SUFFIX, avoid=avoid)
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

            # Without a password the archive is built straight under the partial name. With one
            # it is built in the staging area and sealed into the partial name, because the two
            # may be on different filesystems and a plain move between them is not atomic.
            assembled = (staging / "archive.zip") if password is not None else partial
            with zipfile.ZipFile(assembled, "w", zipfile.ZIP_DEFLATED) as archive:
                # The manifest first, so a reader can learn what to expect before reading on.
                archive.write(manifest_file, MANIFEST_NAME)
                for name, path in members.items():
                    archive.write(path, name)

            if password is not None:
                encrypt_file(
                    assembled,
                    partial,
                    password,
                    created_at=when,
                    schema_version=int(manifest["schema_version"]),
                    **({} if chunk_bytes is None else {"chunk_bytes": chunk_bytes}),
                )

        partial.replace(final)
    except BackupError:
        _discard(partial)
        raise
    except CryptoError as error:
        _discard(partial)
        raise BackupError(error.code, str(error)) from error
    except Exception as error:
        _discard(partial)
        raise BackupError("write_failed", str(error)) from error

    # Here rather than at each call site: four writers put backups in these folders, and a copy
    # this application made is by definition one it has seen. Doing it per writer means the fifth
    # one forgets and the user is offered their own backup as though it came from elsewhere.
    mark_written(when)
    return BackupWritten(
        path=final, manifest=_manifest_from(manifest), size_bytes=final.stat().st_size
    )


def _discard(partial: Path) -> None:
    """Remove a half-written archive, without letting the cleanup become the failure."""
    try:
        # missing_ok: a write can fail before the partial exists at all - a password refused for
        # being too short never reaches the file - and a traceback for a file that was never
        # created is noise that would hide a cleanup failure that matters.
        partial.unlink(missing_ok=True)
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


@contextmanager
def opened(
    path: Path, password: str | None = None, staging_dir: Path | None = None
) -> Iterator[Path]:
    """Yield a path to the plain ZIP, decrypting into a staging area first if it is encrypted.

    Whether a backup is encrypted is read from the **magic bytes at the front of the file**, not
    from its name. A name can be changed by anybody and would then be a lie, and the user is
    offered encryption as a choice per file, so both kinds carry the same extension.
    """
    if not looks_encrypted(path):
        yield path
        return
    if password is None:
        raise BackupError("password_required", "this backup is encrypted")
    with tempfile.TemporaryDirectory(
        prefix="ogi-open-",
        ignore_cleanup_errors=True,
        dir=str(staging_root(staging_dir)),
    ) as work:
        plain = Path(work) / "archive.zip"
        try:
            decrypt_file(path, plain, password)
        except CryptoError as error:
            raise BackupError(error.code, str(error)) from error
        yield plain


def backup_created_at(path: Path) -> dt.datetime:
    """When a backup was made, with no password even if it is encrypted.

    The creation time is in the plaintext header for exactly this reason: a cloud folder's
    rotation has to know which of two files is newer, and the application may be running with no
    password to hand.
    """
    if looks_encrypted(path):
        try:
            return read_header(path).created_at
        except CryptoError as error:
            raise BackupError(error.code, str(error)) from error
    return read_manifest(path).created_at


def read_manifest(path: Path, password: str | None = None) -> Manifest:
    """Read a backup's manifest without checking a single byte of its contents.

    This is what the interface shows before asking whether to restore: the date, the schema
    version and the row counts. It proves nothing about the data, which is what
    :func:`verify_backup` is for.
    """
    if looks_encrypted(path):
        with opened(path, password) as plain:
            return read_manifest(plain)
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


def verify_backup(path: Path, password: str | None = None) -> Manifest:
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
    if looks_encrypted(path):
        with opened(path, password) as plain:
            return verify_backup(plain)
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


def backups_in(directory: Path) -> list[tuple[Path, dt.datetime]]:
    """Every readable backup in *directory*, newest first, by the creation time it carries.

    Never by the file's modification time: a sync client rewrites that when it downloads a file,
    so a copy that arrived from another computer this morning would look like the newest backup
    there is.

    No password is needed even for an encrypted file, which is the whole reason the creation time
    sits in the plaintext header. The row counts do need one, so they are not offered here: this
    answers which file to ask about, not what is in it.

    The whole list rather than the newest one, because "is there a backup from elsewhere" cannot
    be answered by the newest file alone: a copy this computer wrote a minute ago sits on top of
    one that arrived yesterday, and stopping at the top would miss it.
    """
    found: list[tuple[Path, dt.datetime]] = []
    if not directory.is_dir():
        return found
    for candidate in sorted(directory.glob(f"*{SUFFIX}")):
        try:
            created_at = backup_created_at(candidate)
        except BackupError:
            logger.info("ignoring %s: it is not a readable backup", candidate.name)
            continue
        found.append((candidate, created_at))
    found.sort(key=lambda pair: pair[1], reverse=True)
    return found


def newest_backup_in(directory: Path) -> tuple[Path, dt.datetime] | None:
    """The newest backup in *directory*, or ``None`` if it holds none that can be read."""
    found = backups_in(directory)
    return found[0] if found else None


# -- a backup this computer has not seen before ------------------------------

#: Where the marker lives, under the data directory and **never in the database**. A restore
#: replaces every row in the database, so a marker kept there would arrive from whichever
#: computer wrote the backup and would then describe that machine's history instead of this
#: one's. This file belongs to the installation, not to the data.
SEEN_FILENAME = "backup-seen.json"


@dataclass(frozen=True)
class BackupFromElsewhere:
    """A backup in the folder that this computer did not put there.

    ``too_new`` means its schema version is higher than this build understands. The restore
    endpoint would refuse it, so the offer has to say "update first" rather than invite a
    refusal. Both figures come from the plaintext header, so no password is needed to draw it.
    """

    filename: str
    created_at: dt.datetime
    schema_version: int
    too_new: bool


#: How many of this installation's own backups are remembered. Cloud rotation reuses two names
#: and the local folder keeps the last few, so a handful is already more than enough; the cap is
#: here so that a long-running installation cannot grow the file without bound.
WRITTEN_REMEMBERED = 64


def _seen_path(override: Path | None = None) -> Path:
    return override or (data_dir() / SEEN_FILENAME)


def _parse(stamp: object) -> dt.datetime | None:
    if not isinstance(stamp, str):
        return None
    try:
        return dt.datetime.fromisoformat(stamp).astimezone(dt.UTC)
    except ValueError:
        return None


def _read_seen(path: Path | None = None) -> tuple[dt.datetime | None, set[dt.datetime]]:
    """What this installation has dismissed, and the creation times of the backups it wrote."""
    try:
        raw = json.loads(_seen_path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None, set()
    if not isinstance(raw, dict):
        return None, set()
    # ``seen_through`` is what the first version of this file called the dismissal mark. Reading
    # it keeps an installation that already has one from being offered everything in the folder
    # again after an update.
    dismissed = _parse(raw.get("dismissed_through")) or _parse(raw.get("seen_through"))
    written = raw.get("written")
    stamps = {
        parsed
        for stamp in (written if isinstance(written, list) else [])
        if (parsed := _parse(stamp)) is not None
    }
    return dismissed, stamps


def dismissed_through(path: Path | None = None) -> dt.datetime | None:
    """The creation time of the newest backup this installation has dismissed or restored."""
    return _read_seen(path)[0]


def written_here(path: Path | None = None) -> set[dt.datetime]:
    """The creation times of the backups this installation wrote and still remembers."""
    return _read_seen(path)[1]


def _store(dismissed: dt.datetime | None, written: set[dt.datetime], path: Path | None) -> None:
    target = _seen_path(path)
    # Anything at or before the dismissal mark is already silent, so remembering that we wrote it
    # changes nothing: that is what keeps the list short without a sweeper.
    kept = sorted((w for w in written if dismissed is None or w > dismissed), reverse=True)
    payload: dict[str, object] = {
        "dismissed_through": dismissed.isoformat() if dismissed is not None else None,
        "written": [w.isoformat() for w in kept[:WRITTEN_REMEMBERED]],
    }
    try:
        write_json_atomically(target, payload)
    except OSError as error:
        # Not fatal. The cost of failing to write it is an offer the user dismisses again, which
        # is better than refusing to write a backup because a marker could not be updated.
        logger.warning("could not record which backups have been seen: %s", error)


def mark_written(created_at: dt.datetime, path: Path | None = None) -> None:
    """Record that this installation wrote a backup of this age, so it is never offered back.

    Called from inside :func:`write_backup` rather than at each call site, so that no writer can
    forget: a copy the application made is by definition one it has seen.

    Its own age and nothing else. An earlier version advanced a single "seen through" mark to the
    moment of the write, which also silenced every **older** backup in the folder — including one
    that had arrived from another computer and had never been shown. Measured: a foreign backup
    an hour old stopped being offered the moment this computer wrote a backup of its own. That is
    the silent false negative this design exists to avoid, so what is remembered is the backups
    written here, not a watermark over everything before them.
    """
    dismissed, written = _read_seen(path)
    when = created_at.astimezone(dt.UTC)
    if when in written:
        return
    _store(dismissed, written | {when}, path)


def mark_dismissed(created_at: dt.datetime, path: Path | None = None) -> None:
    """Record that a backup of this age is no longer news. Never moves backwards.

    Dismissal is deliberately coarse: it silences this backup **and everything older**, because
    the name of a rotated cloud file is reused and dismissing one name would otherwise say
    nothing about the next file to carry it. Called when the user dismisses the offer, and when a
    restore finishes.
    """
    when = created_at.astimezone(dt.UTC)
    dismissed, written = _read_seen(path)
    if dismissed is not None and dismissed >= when:
        return
    _store(when, written, path)


def backup_schema_version(path: Path) -> int:
    """The schema version a backup was written against, with no password even if encrypted."""
    if looks_encrypted(path):
        try:
            return read_header(path).schema_version
        except CryptoError as error:
            raise BackupError(error.code, str(error)) from error
    return read_manifest(path).schema_version


def backup_from_elsewhere(
    directory: Path, *, schema_version: int, seen: Path | None = None
) -> BackupFromElsewhere | None:
    """The newest backup in *directory* that this installation neither wrote nor dismissed.

    Only the configured folder is searched. The other folder holds nothing but what this
    application put there, so a file in it is never news.

    The whole folder is considered, newest first, not only the newest file: a backup this
    computer wrote a minute ago sits on top of one that arrived yesterday, and the one
    underneath is the one worth mentioning.

    What this answers is "the folder holds a backup this computer did not write", which is **not**
    "a backup newer than this computer's data". Tracking data changes would mean a stamp every
    future write path has to remember to bump, and one forgotten path would turn a prompt into
    silence. The offer is worded for what it actually knows, the summary names the row counts
    before anything happens, and a restore writes its own undo first.
    """
    dismissed, ours = _read_seen(seen)
    for path, created_at in backups_in(directory):
        if dismissed is not None and created_at <= dismissed:
            # Sorted newest first, so everything left is older still.
            return None
        if created_at in ours:
            continue
        try:
            found = backup_schema_version(path)
        except BackupError:
            logger.info("ignoring %s: its schema version could not be read", path.name)
            continue
        return BackupFromElsewhere(
            filename=path.name,
            created_at=created_at,
            schema_version=found,
            too_new=found > SCHEMA_VERSION,
        )
    return None


#: The label every backup the schedule writes carries, so retention can tell them apart from
#: everything else in the folder by name alone -- and so can the user, looking at the folder.
SCHEDULED_LABEL = "scheduled"

#: A copy the schedule wrote, with or without the ``-2`` a name collision adds.
_SCHEDULED_NAME = re.compile(rf"^open-garmin-insights-\d{{8}}-\d{{4}}-{SCHEDULED_LABEL}(-\d+)?$")


def prunable_backups(directory: Path, seen: Path | None = None) -> list[tuple[Path, dt.datetime]]:
    """The backups in *directory* that keep-last-N is allowed to delete, newest first.

    Deliberately narrow, because the alternative is a glob over the folder and a glob cannot tell
    these five apart from a copy the schedule took:

    - a backup **the user made by hand**, which they asked for and which retention was never
      meant to remove -- measured before this was narrowed: it was prunable, and `keep=1` deleted
      it;
    - ``-before-restore`` and ``-before-migration``, the undo for an operation that destroys data
      on purpose, and the one file a user cannot recreate;
    - a backup the user uploaded from elsewhere, which they put there deliberately;
    - a backup a sync client brought from another computer, which may be the only copy of what
      that computer held;
    - either file of the cloud pair, which the rotation manages by itself.

    So a file qualifies on **two** counts: this installation wrote it, by the creation time in its
    own header against the list in ``backup-seen.json``, *and* its name carries the schedule's own
    label. Either test alone lets something through.
    """
    ours = _read_seen(seen)[1]
    return [
        (path, created_at)
        for path, created_at in backups_in(directory)
        if created_at in ours and _SCHEDULED_NAME.match(path.name[: -len(SUFFIX)])
    ]


def newest_written_here_in(directory: Path, seen: Path | None = None) -> dt.datetime | None:
    """When this installation last wrote a backup **that is still in this folder**.

    Folder-aware on purpose. The bare list in ``backup-seen.json`` says when this computer last
    wrote a backup anywhere, which is the wrong answer twice over: a user who points the setting
    at a new folder would be told they are covered by a backup that is not in it, and a user who
    deletes the folder's contents would be told the same.
    """
    ours = _read_seen(seen)[1]
    here = [created_at for _, created_at in backups_in(directory) if created_at in ours]
    return max(here) if here else None


def prune_backups(directory: Path, keep: int, seen: Path | None = None) -> list[str]:
    """Delete all but the newest *keep* prunable backups. Returns the names it removed.

    A failure to delete one is logged and the rest are still tried: a file the user has open, or a
    sync client is holding, must not stop the folder being tidied.
    """
    if keep < 1:
        return []
    removed: list[str] = []
    for path, _ in prunable_backups(directory, seen)[keep:]:
        try:
            path.unlink()
        except OSError as error:
            logger.warning("could not delete the old backup %s: %s", path.name, error)
            continue
        removed.append(path.name)
    return removed


# -- where a copy nobody asked for is allowed to land ------------------------


def backup_folders(preferred: Path) -> list[Path]:
    """Every folder a backup may be in, *preferred* first.

    At most two, and the second exists only because of the first: when the backup folder is one
    a sync client mirrors, a copy that would be unencrypted is written under the data directory
    instead (:func:`automatic_copy_target`). A file the application put somewhere it will not
    then look for is not a backup but a dead end, and the file in question is the undo for a
    restore.

    An allow-list, never a search. The reason a request's filename is checked at all is that
    nothing outside these folders can be reached, and a folder worked out per request would give
    that back.
    """
    folders = [preferred]
    fallback = automatic_copy_target(preferred, password=None, announce=False)
    if fallback != preferred:
        folders.append(fallback)
    return folders


def other_backup_folders(preferred: Path, target: Path) -> list[Path]:
    """The folders of :func:`backup_folders` that *target* is not, for ``unique_path(avoid=...)``.

    A name has to be free in both folders, because a request names a file without saying which
    folder it is in.
    """
    return [folder for folder in backup_folders(preferred) if folder != target]


def automatic_copy_target(preferred: Path, *, password: str | None, announce: bool = True) -> Path:
    """Where to write a copy the application takes on its own behalf.

    *preferred* normally, which is the user's backup folder. But an unencrypted backup must not
    be written into a folder a sync client mirrors: `POST /api/backup` refuses exactly that, and
    the two copies taken without being asked -- before a restore and before a migration -- would
    otherwise walk straight past the refusal. The migration copy has no password available at
    all, since it runs at start-up with nobody present to type one, so refusing instead would
    lock the user out of their own application.

    So when the copy would be unencrypted and *preferred* is mirrored, it goes to ``backups``
    under the data directory. That directory is a deliberate choice rather than a convenient one:
    `main()` refuses to start when it is itself mirrored, so it is the one folder the application
    knows is not. It is also the right shape for what this is -- an undo, not an archive.

    With a *password* nothing moves: an encrypted backup in a synchronised folder is the case
    the feature is for.

    *announce* is off for a caller that is only asking where to look rather than about to write.
    The endpoints resolve a filename against both folders on every request, and a line in the
    log for each of them would bury the one that says a file actually moved.
    """
    if password:
        return preferred
    if synchronised_folder(preferred) is None:
        return preferred
    fallback = data_dir() / "backups"
    if synchronised_folder(fallback) is not None:
        # Unreachable through `main()`, which refuses to start from a mirrored data directory.
        # Reachable by a caller that bypasses it, and an undo the user cannot get at is worse
        # than one that is uploaded, so this writes it and says so rather than refusing.
        if announce:
            logger.warning(
                "both the backup folder and the data folder look synchronised, so the automatic "
                "copy is being written unencrypted into one of them"
            )
        return preferred
    if announce:
        logger.info(
            "the backup folder is synchronised and this copy has no password, so it is being "
            "written to %s instead",
            fallback,
        )
    return fallback


# -- the two files in a synchronised folder ---------------------------------

CLOUD_LATEST = f"open-garmin-insights-latest{SUFFIX}"
CLOUD_LAST_WEEK = f"open-garmin-insights-last-week{SUFFIX}"
ROTATION_INTERVAL = dt.timedelta(days=7)
ROTATING_LABEL = "rotating"


@dataclass(frozen=True, slots=True)
class Rotation:
    """What one turn of the rotation left in the folder."""

    latest: Path
    last_week: Path | None
    promoted: bool
    """Whether this turn moved the previous `latest` into `last-week`."""


def rotate_cloud_backup(
    database: Database,
    settings: Settings,
    folder: Path,
    *,
    password: str,
    now: dt.datetime | None = None,
    staging_dir: Path | None = None,
    chunk_bytes: int | None = None,
) -> Rotation:
    """Write a backup into a synchronised folder, keeping exactly two files under fixed names.

    A sync client mirrors a folder, so a backup written under a fresh timestamped name every
    night fills the user's cloud quota with copies of a database that mostly did not change.
    [ADR 0012](../adr/0012-the-backup-file.md) therefore keeps `latest` and `last-week`, which
    the client overwrites in place.

    The order is what makes it safe, and it is not the obvious order:

    1. Write the new backup under a name of its own in the same folder.
    2. **Reopen it, decrypt it and verify the manifest** before anything is promoted.
    3. Only then, if `last-week` is missing or `latest` is at least seven days newer, rename
       `latest` to `last-week`.
    4. Rename the new file to `latest`.

    Verifying first is the whole point: promoting and then discovering the new file is unreadable
    would have already destroyed the older of the two copies. **If step 2 fails, the new file is
    deleted and both existing files are kept**, and the error says which.

    *password* is required, not optional. A folder a sync client mirrors is a folder whose
    contents leave the computer, and this application's own rule is that what leaves is
    encrypted. An unencrypted cloud backup would put every GPS position, including the ones at
    the user's front door, into somebody else's storage.

    Promotion is decided on the **creation time in each backup's own header**, never on a file's
    modification time: a sync client rewrites that when it downloads, so a `last-week` copy that
    arrived from another computer this morning would look newer than the `latest` beside it.
    """
    if not password:
        raise BackupError(
            "cloud_needs_password",
            "a backup written to a synchronised folder is always encrypted",
        )
    when = (now or dt.datetime.now(dt.UTC)).astimezone(dt.UTC)
    latest = folder / CLOUD_LATEST
    last_week = folder / CLOUD_LAST_WEEK

    # A crash between writing and renaming leaves a `-rotating` file behind for ever, and the
    # promise of this folder is exactly two files. Clearing them at the start of a turn rather
    # than at the end of the last one means a turn that never finished still gets cleaned up.
    for leftover in folder.glob(f"*-{ROTATING_LABEL}*{SUFFIX}"):
        logger.info("removing %s, left by a rotation that did not finish", leftover.name)
        leftover.unlink(missing_ok=True)

    written = write_backup(
        database,
        settings,
        folder,
        password=password,
        now=when,
        staging_dir=staging_dir,
        chunk_bytes=chunk_bytes,
        label=ROTATING_LABEL,
    )
    try:
        verify_backup(written.path, password)
    except (BackupError, OSError) as error:
        _discard(written.path)
        raise BackupError(
            "rotation_unverified",
            f"the new backup did not verify, so both existing files were kept: {error}",
        ) from error

    promoted = False
    if latest.exists() and _should_promote(latest, last_week):
        last_week.unlink(missing_ok=True)
        latest.replace(last_week)
        promoted = True
    written.path.replace(latest)
    logger.info("rotated %s%s", CLOUD_LATEST, " and promoted the previous one" if promoted else "")
    return Rotation(
        latest=latest,
        last_week=last_week if last_week.exists() else None,
        promoted=promoted,
    )


def _should_promote(latest: Path, last_week: Path) -> bool:
    """Whether the current `latest` is old enough to become `last-week`.

    The two files are read separately and in this order, because what to do depends on *which*
    of them cannot be read:

    * **`latest` unreadable** — never promote it. A half-synced download in that slot is not a
      backup, and moving it into `last-week` would delete a good week-old copy to make room for
      a corrupt one. It is simply overwritten by the new file instead.
    * **`last-week` unreadable or missing** — promote. Leaving a file nobody can open in the one
      slot meant for the older copy would show the user two backups while they have one.
    """
    try:
        latest_at = backup_created_at(latest)
    except BackupError:
        logger.info(
            "%s is not a readable backup; replacing it rather than promoting it", latest.name
        )
        return False
    if not last_week.exists():
        return True
    try:
        last_week_at = backup_created_at(last_week)
    except BackupError:
        logger.info("%s is not a readable backup; replacing it", last_week.name)
        return True
    return latest_at - last_week_at >= ROTATION_INTERVAL


# -- restoring --------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class RestoreResult:
    """What a restore put back, and what it saved first."""

    rows: dict[str, int]
    schema_version_restored: int
    schema_version_now: int
    safety_backup: Path | None

    @property
    def total_rows(self) -> int:
        return sum(self.rows.values())


def _bare_name(name: str) -> str:
    """*name* if it is a plain SQL identifier, else refuse it.

    Checked rather than trusted, because it arrives inside an uploaded file and ends up both as
    a filename and interpolated into SQL that no parameter can carry.
    """
    if not _IDENTIFIER.match(name):
        raise BackupError("unknown_member", f"{name!r} is not a table name")
    return name


def _table_of(member: str) -> str:
    """The table a member belongs to, refusing a name that is not one.

    A member called ``tables/../../etc/passwd.parquet`` must be refused before anything is
    written anywhere, so the name is checked for a path as well as for a shape.
    """
    name = member[len(TABLE_PREFIX) : -len(".parquet")]
    if name != Path(name).name:
        raise BackupError("unknown_member", f"{member!r} points outside the archive")
    return _bare_name(name)


def _sequence_owners(cursor: duckdb.DuckDBPyConnection) -> list[tuple[str, str, str]]:
    """Every (table, column, sequence) whose key comes from a sequence.

    Read from the database rather than written down here, so a migration that adds a sequence is
    covered without anyone remembering to add it.
    """
    rows = cursor.execute(
        """
        SELECT table_name, column_name, column_default
        FROM duckdb_columns()
        WHERE column_default IS NOT NULL AND column_default LIKE 'nextval(%'
        ORDER BY table_name, column_name
        """
    ).fetchall()
    owners: list[tuple[str, str, str]] = []
    for table, column, default in rows:
        sequence = str(default).partition("'")[2].rpartition("'")[0]
        if sequence:
            owners.append((_bare_name(str(table)), _bare_name(str(column)), sequence))
    return owners


def _advance_sequences(cursor: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Move every sequence past the highest key restored.

    A fresh database file starts every sequence at 1, so without this the first row written after
    a restore asks for an identifier a restored row already holds. Measured: adding one food item
    after a restore fails with ``Duplicate key "food_item_id: 1" violates primary key
    constraint``, which means no new food, water, recipe, chart or import-log row can be written
    at all until enough keys have been burned to get past the restored data. It fails loudly only
    because nothing upserts into a sequence-keyed table today; a writer following this project's
    own idempotent-write convention would overwrite the restored row instead, and say nothing.

    ``setval`` is the only way in: DuckDB refuses ``CREATE OR REPLACE SEQUENCE`` while a table
    depends on the sequence, and neither ``ALTER SEQUENCE ... RESTART WITH`` nor ``START WITH`` is
    implemented. The value given is the highest key in use, because the next ``nextval`` returns
    one more than it.
    """
    moved: dict[str, int] = {}
    for table, column, sequence in _sequence_owners(cursor):
        row = cursor.execute(f'SELECT max("{column}") FROM "{table}"').fetchone()  # noqa: S608
        highest = row[0] if row else None
        if highest is None or int(highest) < 1:
            continue
        cursor.execute("SELECT setval(?, ?)", [sequence, int(highest)])
        moved[sequence] = int(highest)
    return moved


def _load_table(
    cursor: duckdb.DuckDBPyConnection, table: str, parquet: Path, expected_rows: int
) -> int:
    """Load one table from its Parquet file, by column name rather than by position."""
    columns = {
        str(row[0])
        for row in cursor.execute(
            "SELECT column_name FROM duckdb_columns() WHERE table_name = ?", [table]
        ).fetchall()
    }
    if not columns:
        raise BackupError("unknown_table", f"this schema has no table {table!r}")
    described = cursor.execute(
        "DESCRIBE SELECT * FROM read_parquet(?)", [parquet.as_posix()]
    ).fetchall()
    in_file = [str(row[0]) for row in described]
    unknown = sorted(set(in_file) - columns)
    if unknown:
        raise BackupError(
            "column_mismatch", f"{table}.{unknown[0]} is in the backup but not in this schema"
        )
    # Named, never ``SELECT *``: a backup written before a column existed has fewer columns than
    # the table does, and positional loading would either fail or put values in the wrong column.
    quoted = ", ".join(f'"{name}"' for name in in_file)
    cursor.execute(
        f'INSERT INTO "{table}" ({quoted}) SELECT {quoted} FROM read_parquet(?)',  # noqa: S608
        [parquet.as_posix()],
    )
    row = cursor.execute(f'SELECT count(*) FROM "{table}"').fetchone()  # noqa: S608
    loaded = int(row[0]) if row else 0
    if loaded != expected_rows:
        raise BackupError(
            "row_count_mismatch",
            f"{table}: the manifest says {expected_rows} rows, {loaded} were loaded",
        )
    return loaded


def restore_backup(
    database: Database,
    path: Path,
    settings: Settings,
    *,
    safety_backup_dir: Path | None,
    password: str | None = None,
    safety_password: str | None = None,
    staging_dir: Path | None = None,
    now: dt.datetime | None = None,
) -> RestoreResult:
    """Replace everything in *database* with the contents of the backup at *path*.

    The order is what makes this safe, and every step of it is there because the step before it
    can fail:

    1. **Verify the archive**, every checksum, before anything is touched.
    2. **Back up the database that is about to be destroyed.** A restore from a file that turns
       out to be the wrong one is otherwise irreversible, and for a single-user application the
       data it destroys exists nowhere else. Pass ``safety_backup_dir=None`` only when there is
       deliberately nothing worth saving, as a test does. When the backup being restored is
       **itself encrypted**, that copy is encrypted with the same password; restoring a plain
       backup writes a plain copy even if a password was passed, because then the password
       belongs to some other file. *safety_password* overrides both.
    3. **Build a whole new database file**, migrated to the backup's own schema version, loaded,
       its sequences advanced, and only then migrated forward.
    4. **Swap it in.** Writing over the live file in place would leave neither the new data nor
       the old behind if it failed halfway.
    """
    with opened(path, password, staging_dir) as archive_path:
        manifest = verify_backup(archive_path)
        if manifest.schema_version > SCHEMA_VERSION:
            raise BackupError(
                "backup_too_new",
                f"the backup holds schema version {manifest.schema_version}; "
                f"this build understands {SCHEMA_VERSION}",
            )

        safety: Path | None = None
        if safety_backup_dir is not None:
            # Restoring an encrypted backup protects the copy it saves with the same password
            # unless told otherwise. Writing a plaintext copy of a database the user chose to
            # encrypt, into the folder their sync client watches, would undo that choice without
            # mentioning it.
            #
            # **Only when the backup being restored is itself encrypted.** ``password`` is the
            # password *of the file being read*, and a caller may hold one for a different file -
            # an interface with a single password box does exactly that. Inheriting it
            # unconditionally locked the safety copy, which is the undo, behind a password the
            # user never chose for it. ``safety_password`` is still obeyed when given, because
            # that one was asked for on purpose.
            # `path`, not `archive_path`: for an encrypted backup `opened()` yields the
            # *decrypted* staging copy, which never looks encrypted. Asking the wrong one would
            # have answered "no" for every file and dropped the protection this paragraph exists
            # to keep.
            inherited = password if looks_encrypted(path) else None
            safety_key = safety_password if safety_password is not None else inherited
            # The relocation is decided here rather than by the caller, because whether this copy
            # will be encrypted is decided here: an endpoint cannot know it before `inherited` is
            # worked out, and it is exactly that answer the target depends on.
            undo_target = automatic_copy_target(safety_backup_dir, password=safety_key)
            safety = write_backup(
                database,
                settings,
                undo_target,
                password=safety_key,
                now=now,
                staging_dir=staging_dir,
                label="before-restore",
                avoid=other_backup_folders(safety_backup_dir, undo_target),
            ).path

        result = _restore_from_archive(
            database, archive_path, manifest, safety, staging_dir=staging_dir
        )
        # The file just restored is no longer news, whoever made it. Without this the offer
        # returns on the next start and invites the user to restore what they have.
        mark_dismissed(manifest.created_at)
        return result


def _privacy_key_in_use(database: Database) -> bytes | None:
    """The live database's privacy key, or ``None`` when it has none to give."""
    try:
        row = database.query_one("SELECT key FROM privacy_key WHERE id = 1")
    except (duckdb.Error, DatabaseError):
        return None
    return bytes(row[0]) if row else None


def _restore_from_archive(
    database: Database,
    path: Path,
    manifest: Manifest,
    safety: Path | None,
    *,
    staging_dir: Path | None,
) -> RestoreResult:
    """Build the new database from an already-verified, already-decrypted archive."""
    with tempfile.TemporaryDirectory(
        prefix="ogi-restore-",
        ignore_cleanup_errors=True,
        dir=str(staging_root(staging_dir)),
    ) as staging_name:
        staging = Path(staging_name)
        unpacked = staging / "tables"
        unpacked.mkdir(parents=True, exist_ok=True)
        wanted = {
            member: _table_of(member)
            for member in sorted(manifest.files)
            if member.startswith(TABLE_PREFIX) and member.endswith(".parquet")
        }
        with zipfile.ZipFile(path) as archive:
            for member, table in wanted.items():
                (unpacked / f"{table}.parquet").write_bytes(archive.read(member))

        fresh = staging / "restored.duckdb"
        restored = Database.open(fresh)
        try:
            restored.migrate(up_to=manifest.schema_version)
            with restored.transaction() as cursor:
                rows = {
                    table: _load_table(
                        cursor,
                        table,
                        unpacked / f"{table}.parquet",
                        manifest.tables.get(table, 0),
                    )
                    for table in sorted(wanted.values())
                }
                _advance_sequences(cursor)
            restored.migrate()
            # A backup from before migration 0005 holds no privacy key. The one in use is kept,
            # so every route keeps its hidden circle where it was (ADR 0030); a key the backup
            # does hold wins, because it is the one its routes were drawn with.
            restored.seed_privacy_key(_privacy_key_in_use(database))
            schema_now = restored.schema_version()
        except BackupError:
            restored.close()
            raise
        except Exception as error:
            restored.close()
            raise BackupError("restore_failed", str(error)) from error
        restored.close()

        database.replace_file(fresh)

    return RestoreResult(
        rows=rows,
        schema_version_restored=manifest.schema_version,
        schema_version_now=schema_now,
        safety_backup=safety,
    )


__all__ = [
    "FORMAT_NAME",
    "FORMAT_VERSION",
    "MANIFEST_NAME",
    "SCHEDULED_LABEL",
    "SETTINGS_NAME",
    "SUFFIX",
    "TABLE_PREFIX",
    "BackupError",
    "BackupWritten",
    "Manifest",
    "RestoreResult",
    "backup_created_at",
    "backups_in",
    "newest_backup_in",
    "newest_written_here_in",
    "opened",
    "prunable_backups",
    "prune_backups",
    "read_manifest",
    "restore_backup",
    "tables_in",
    "verify_backup",
    "write_backup",
]
