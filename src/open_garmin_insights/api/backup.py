"""HTTP endpoints for backup and restore.

Thin, like every router here: everything happens in ``backup.py`` and every figure comes from
there, so the Data screen and an MCP client could never be told different things.

Three decisions are enforced in the contract rather than left to the interface:

* **A backup is named, never pathed.** Every request names a file inside the configured backup
  folder, so no request can read or write anywhere else on the disk.
* **An unencrypted backup needs an acknowledgement.** Its Parquet files are readable by anything,
  GPS positions included, so the warning the plain export carries applies here too. An encrypted
  backup is the safe case and needs none.
* **A restore always needs one**, whatever the file. It replaces every row in the database, and
  for a single-user application the rows it replaces exist nowhere else.
"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from ..backup import (
    SUFFIX,
    BackupError,
    backup_created_at,
    newest_backup_in,
    restore_backup,
    verify_backup,
    write_backup,
)
from ..cloud import synchronised_folder
from ..config import Settings, unique_path
from ..crypto import looks_encrypted
from ..db import SCHEMA_VERSION
from .deps import DatabaseDep, SettingsDep
from .schemas import (
    BackupFile,
    BackupFolder,
    BackupInspectRequest,
    BackupRequest,
    BackupSummary,
    BackupWrittenResponse,
    RestoreRequest,
    RestoreResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/backup", tags=["backup"])

#: How much of an upload is accepted. A backup of one person's training history is megabytes, not
#: gigabytes, and an unbounded upload into the backup folder is a way to fill the disk.
MAX_UPLOAD_BYTES = 512 * 1024 * 1024
UPLOAD_CHUNK = 1024 * 1024


def _folder(settings: Settings) -> Path:
    directory = settings.resolved_backup_dir
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _named(settings: Settings, filename: str) -> Path:
    """Resolve a filename inside the backup folder, refusing anything that is not one.

    The name arrives in a request, so it is checked rather than trusted: ``../../.ssh/id_rsa``
    must not be readable through this endpoint, and nor must a file outside the folder that
    happens to be named like a backup.
    """
    if not filename or filename != Path(filename).name or not filename.endswith(SUFFIX):
        raise HTTPException(status_code=400, detail="not_a_backup_name")
    path = _folder(settings) / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="no_such_backup")
    return path


def _refuse(error: BackupError) -> HTTPException:
    logger.warning("backup refused: %s", error)
    return HTTPException(status_code=400, detail=error.code)


@router.get("", response_model=BackupFolder)
def list_backups(settings: SettingsDep) -> BackupFolder:
    """The backup folder and what is in it, described without any password.

    An encrypted backup's age is in its plaintext header on purpose, so this screen can be shown
    and a newer file noticed without the user typing anything.
    """
    directory = _folder(settings)
    files: list[BackupFile] = []
    for candidate in sorted(directory.glob(f"*{SUFFIX}")):
        try:
            created_at = backup_created_at(candidate)
        except BackupError:
            # A file that is not a readable backup is left out rather than shown as broken: the
            # folder is the user's own and may hold anything.
            logger.info("ignoring %s: it is not a readable backup", candidate.name)
            continue
        files.append(
            BackupFile(
                filename=candidate.name,
                size_bytes=candidate.stat().st_size,
                created_at=created_at,
                encrypted=looks_encrypted(candidate),
            )
        )
    newest = newest_backup_in(directory)
    synced = synchronised_folder(directory)
    return BackupFolder(
        directory=str(directory),
        files=files,
        newest=newest[0].name if newest else None,
        schema_version=SCHEMA_VERSION,
        synchronised_by=synced.service if synced else None,
        synchronised_because=synced.evidence if synced else None,
    )


@router.post("", response_model=BackupWrittenResponse)
def write_one(
    request: BackupRequest, database: DatabaseDep, settings: SettingsDep
) -> BackupWrittenResponse:
    """Write one backup into the backup folder."""
    password = request.password or None
    folder = _folder(settings)
    if password is None:
        # An unencrypted backup written into a folder a sync client mirrors is uploaded, and the
        # user is never asked. An acknowledgement covers a file that stays on this computer; it
        # cannot cover one that leaves it, because the dialog it answered did not say so.
        synced = synchronised_folder(folder)
        if synced is not None:
            raise HTTPException(status_code=400, detail="cloud_needs_password")
        if not request.acknowledged:
            # A readable copy of everything, this user's GPS positions included. A caller that
            # has not said the user was told has not told them.
            raise HTTPException(status_code=400, detail="not_acknowledged")
    try:
        written = write_backup(database, settings, folder, password=password)
    except BackupError as error:
        raise _refuse(error) from error
    return BackupWrittenResponse(
        filename=written.path.name,
        directory=str(written.path.parent),
        size_bytes=written.size_bytes,
        encrypted=password is not None,
        schema_version=written.manifest.schema_version,
        created_at=written.manifest.created_at,
        total_rows=written.manifest.total_rows,
        tables=dict(written.manifest.tables),
    )


@router.post("/inspect", response_model=BackupSummary)
def inspect(request: BackupInspectRequest, settings: SettingsDep) -> BackupSummary:
    """Read one backup's manifest and check its contents, for the confirmation before a restore.

    The checksums are verified here rather than at restore time as well, so the summary a user
    confirms is a summary of a file that has already been shown to be whole.
    """
    path = _named(settings, request.filename)
    password = request.password or None
    try:
        manifest = verify_backup(path, password)
    except BackupError as error:
        raise _refuse(error) from error
    return BackupSummary(
        filename=path.name,
        encrypted=looks_encrypted(path),
        app_version=manifest.app_version,
        schema_version=manifest.schema_version,
        created_at=manifest.created_at,
        total_rows=manifest.total_rows,
        tables=dict(manifest.tables),
        verified=True,
    )


@router.post("/restore", response_model=RestoreResponse)
def restore(
    request: RestoreRequest, database: DatabaseDep, settings: SettingsDep
) -> RestoreResponse:
    """Replace every row in the database with the contents of one backup."""
    if not request.acknowledged:
        raise HTTPException(status_code=400, detail="not_acknowledged")
    path = _named(settings, request.filename)
    try:
        result = restore_backup(
            database,
            path,
            settings,
            safety_backup_dir=_folder(settings),
            password=request.password or None,
        )
    except BackupError as error:
        raise _refuse(error) from error
    moved = result.safety_backup is not None and result.safety_backup.parent != _folder(settings)
    return RestoreResponse(
        total_rows=result.total_rows,
        tables=dict(result.rows),
        schema_version_restored=result.schema_version_restored,
        schema_version_now=result.schema_version_now,
        safety_backup=result.safety_backup.name if result.safety_backup else None,
        # Only when it is somewhere else. Repeating the folder already on screen would be noise,
        # and noise is what makes the one case that matters invisible.
        safety_backup_directory=str(result.safety_backup.parent) if moved else None,  # type: ignore[union-attr]
    )


@router.post("/upload", response_model=BackupFile)
async def upload(file: UploadFile, settings: SettingsDep) -> BackupFile:
    """Put a backup from elsewhere into the backup folder, so it can be inspected and restored.

    Nothing is restored here. The file is only placed where the rest of these endpoints can see
    it, under a name that is checked and that never replaces a file already there, and it is
    read back once to confirm it is a backup at all.
    """
    name = Path(file.filename or "").name
    if not name.endswith(SUFFIX):
        raise HTTPException(status_code=400, detail="not_a_backup_name")
    directory = _folder(settings)
    target = unique_path(directory, name[: -len(SUFFIX)], SUFFIX)
    written = 0
    try:
        with target.open("wb") as handle:
            while chunk := await file.read(UPLOAD_CHUNK):
                written += len(chunk)
                if written > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=400, detail="upload_too_large")
                handle.write(chunk)
        created_at = backup_created_at(target)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    except BackupError as error:
        target.unlink(missing_ok=True)
        raise _refuse(error) from error
    except OSError as error:
        target.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="upload_failed") from error
    return BackupFile(
        filename=target.name,
        size_bytes=target.stat().st_size,
        created_at=created_at,
        encrypted=looks_encrypted(target),
    )
