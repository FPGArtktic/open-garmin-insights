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

from fastapi import APIRouter, HTTPException, Request, UploadFile

from ..backup import (
    SUFFIX,
    BackupError,
    backup_created_at,
    backup_folders,
    mark_dismissed,
    newest_backup_in,
    restore_backup,
    verify_backup,
    write_backup,
)
from ..cloud import synchronised_folder
from ..config import Settings, unique_path
from ..crypto import CryptoError, check_password, looks_encrypted
from ..db import SCHEMA_VERSION
from ..jobs import JobBusyError
from ..secret_store import BACKUP_PASSWORD, forget, read, remember, state_code
from .deps import (
    DatabaseDep,
    SettingsDep,
    look_for_a_backup_from_elsewhere,
    wake_the_schedule,
)
from .schemas import (
    BackupFile,
    BackupFolder,
    BackupInspectRequest,
    BackupPasswordRequest,
    BackupPasswordState,
    BackupRequest,
    BackupSeenRequest,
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


def _folders(settings: Settings) -> list[Path]:
    """Every folder this screen reads from, the configured one first.

    The list itself is `backup_folders` in ``backup.py``, where the writers are, so that a name
    made unique and a name looked up are made unique and looked up against the same two folders.
    This adds only that they exist on disk, which a listing needs and a write does for itself.
    """
    folders = backup_folders(_folder(settings))
    for folder in folders[1:]:
        folder.mkdir(parents=True, exist_ok=True)
    return folders


def _named(settings: Settings, filename: str, *, elsewhere: bool = False) -> Path:
    """Resolve a filename inside one of those folders, refusing anything that is not one.

    The name arrives in a request, so it is checked rather than trusted: ``../../.ssh/id_rsa``
    must not be readable through this endpoint, and nor must a file outside these folders that
    happens to be named like a backup.

    Every write passes the other folder to `unique_path` as `avoid`, so nothing this application
    writes can take a name the other folder already uses. That is not the whole story: **the
    configured folder is written by a sync client too**, so a file can arrive there under a name
    the fallback is already using, and no care at the writing end prevents it.

    So the caller says which it means. *elsewhere* is what the listing reported for the row, and
    it decides only the order the two folders are tried in -- both are always tried, so a caller
    that sends nothing, an MCP client or a script, still reaches every file. A restore replaces
    every row in the database, and "you got the other one" is not an answer there.
    """
    if not filename or filename != Path(filename).name or not filename.endswith(SUFFIX):
        raise HTTPException(status_code=400, detail="not_a_backup_name")
    folders = _folders(settings)
    if elsewhere:
        folders = list(reversed(folders))
    for directory in folders:
        path = directory / filename
        if path.is_file():
            return path
    raise HTTPException(status_code=404, detail="no_such_backup")


def _refuse(error: BackupError) -> HTTPException:
    logger.warning("backup refused: %s", error)
    return HTTPException(status_code=400, detail=error.code)


@router.get("", response_model=BackupFolder)
def list_backups(settings: SettingsDep) -> BackupFolder:
    """The backup folder and what is in it, described without any password.

    An encrypted backup's age is in its plaintext header on purpose, so this screen can be shown
    and a newer file noticed without the user typing anything.
    """
    folders = _folders(settings)
    directory = folders[0]
    files: list[BackupFile] = []
    for index, folder in enumerate(folders):
        for candidate in sorted(folder.glob(f"*{SUFFIX}")):
            try:
                created_at = backup_created_at(candidate)
            except BackupError:
                # A file that is not a readable backup is left out rather than shown as broken:
                # the folder is the user's own and may hold anything.
                logger.info("ignoring %s: it is not a readable backup", candidate.name)
                continue
            files.append(
                BackupFile(
                    filename=candidate.name,
                    size_bytes=candidate.stat().st_size,
                    created_at=created_at,
                    encrypted=looks_encrypted(candidate),
                    # Named only for the second folder. Repeating the folder shown at the top of
                    # the screen against every row would bury the handful that are elsewhere.
                    directory=None if index == 0 else str(folder),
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


@router.post("/seen", status_code=204)
def dismiss(
    request: BackupSeenRequest, http: Request, database: DatabaseDep, settings: SettingsDep
) -> None:
    """Stop offering a backup that arrived from elsewhere.

    Dismissal is remembered by the file's creation time, not its name: the same offer would
    otherwise return at every start. Marking it also marks everything older, which is what makes
    one dismissal enough rather than one per file.

    The offer is worked out again rather than simply cleared, so that a second backup from
    elsewhere -- an older one under the dismissed file, or one that arrived while the screen was
    open -- is not swallowed by dismissing the first.
    """
    path = _named(settings, request.filename, elsewhere=request.elsewhere)
    try:
        mark_dismissed(backup_created_at(path))
    except BackupError as error:
        raise _refuse(error) from error
    http.app.state.arrived = look_for_a_backup_from_elsewhere(database, settings)
    # A scheduled run into a mirrored folder is held while an offer names one of the rotation's
    # two files, because rotating would destroy it. Dismissing is the user saying they do not want
    # it, so the hold ends now rather than at the next due time, which may be a week away.
    wake_the_schedule(http)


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
        # Unique across both folders, as `_named` explains: a name is how a backup is asked
        # for, and the configured folder is not the only one this file could share a name with.
        written = write_backup(
            database,
            settings,
            folder,
            password=password,
            avoid=[f for f in _folders(settings) if f != folder],
        )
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


@router.get("/password", response_model=BackupPasswordState)
def password_state() -> BackupPasswordState:
    """Whether a password is stored for the schedule, and whether the keyring could be asked.

    **Deliberately not folded into `/api/meta`.** That is asked on every page load, and reading
    a secret can make the platform put an unlock prompt in front of the user; a prompt nobody
    asked for, on every load, is worse than the question it answers. This endpoint is asked by
    the one screen that offers the schedule, when the user is there to answer it.
    """
    stored = read(BACKUP_PASSWORD)
    return BackupPasswordState(state=str(stored.state), stored=stored.secret is not None)


@router.put("/password", response_model=BackupPasswordState)
def remember_password(request: BackupPasswordRequest, http: Request) -> BackupPasswordState:
    """Store the password the schedule will use, after an explicit consent.

    A plain `def`, not `async`: `remember` can block while the platform asks the user to unlock
    the keyring, and on the event loop that would hold up every other request in the process.
    """
    if not request.consent:
        # The password stops being something typed and becomes something kept: it goes into
        # this computer's own credential store, where it stays between sessions so that the
        # schedule can use it while nobody is at the keyboard. That is what the user is agreeing
        # to, and a caller that has not said they agreed has not asked them. `DELETE` on this
        # same path removes it again, so the consent is revocable -- but only by asking.
        raise HTTPException(status_code=400, detail="consent_required")
    try:
        # The one rule, from the one place: `check_password` is what every encrypted backup is
        # already held to, so a password accepted here cannot be refused when it is used.
        check_password(request.password)
    except CryptoError as error:
        raise HTTPException(status_code=400, detail=error.code) from error
    state = remember(request.password, BACKUP_PASSWORD)
    code = state_code(state)
    if code is not None:
        raise HTTPException(status_code=400, detail=code)
    # Without this the schedule stays as it was. Its no-password branch backs off for a whole
    # interval, so a password stored now would leave it reporting `needs_password` for up to a
    # week, and the user would have done everything asked of them and seen nothing change.
    wake_the_schedule(http)
    return BackupPasswordState(state=str(state), stored=True)


@router.delete("/password", response_model=BackupPasswordState)
def forget_password(http: Request) -> BackupPasswordState:
    """Remove the stored password, so the schedule asks for one again.

    Existing backups keep the password they were written with: this removes the application's
    copy, not the files' encryption, which is why it is safe to offer at all.
    """
    state = forget(BACKUP_PASSWORD)
    code = state_code(state)
    if code is not None:
        raise HTTPException(status_code=400, detail=code)
    wake_the_schedule(http)
    return BackupPasswordState(state=str(state), stored=False)


@router.post("/inspect", response_model=BackupSummary)
def inspect(request: BackupInspectRequest, settings: SettingsDep) -> BackupSummary:
    """Read one backup's manifest and check its contents, for the confirmation before a restore.

    The checksums are verified here rather than at restore time as well, so the summary a user
    confirms is a summary of a file that has already been shown to be whole.
    """
    path = _named(settings, request.filename, elsewhere=request.elsewhere)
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
    request: RestoreRequest, http: Request, database: DatabaseDep, settings: SettingsDep
) -> RestoreResponse:
    """Replace every row in the database with the contents of one backup."""
    if not request.acknowledged:
        raise HTTPException(status_code=400, detail="not_acknowledged")
    # Not while a job runs, and no job starts while this does. A restore closes the connection a
    # worker reads through, so an import caught by it would fail halfway for a reason nobody could
    # see; refusing says what is happening and costs a wait. Asked first, before the file is even
    # looked for, so the answer does not depend on which backup was chosen.
    try:
        with http.app.state.jobs.holding("restore"):
            path = _named(settings, request.filename, elsewhere=request.elsewhere)
            result = restore_backup(
                database,
                path,
                settings,
                safety_backup_dir=_folder(settings),
                password=request.password or None,
            )
    except JobBusyError:
        raise HTTPException(status_code=409, detail="job_running") from None
    except BackupError as error:
        raise _refuse(error) from error
    # `restore_backup` records the file as no longer news, but the offer was worked out at
    # start-up and is held in application state, so without this the user is still invited to
    # restore the backup they have just restored.
    http.app.state.arrived = look_for_a_backup_from_elsewhere(database, settings)
    # A held schedule is released here too: the file it was holding for has just been
    # restored, so there is nothing left to protect.
    wake_the_schedule(http)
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
    # Into the folder that is not mirrored, when there is one. The user handed this file over to
    # restore from, not to publish, and dropping it into a synchronised folder would upload a
    # readable copy of somebody's whole history within seconds of them choosing it. Refusing
    # instead would mean a plain backup could not be restored at all on a machine whose Documents
    # are in OneDrive, which is most Windows machines. Both folders are listed and both can be
    # restored from, so putting it in the second one costs the user nothing.
    folders = _folders(settings)
    directory = folders[-1]
    # Unique across both, not just this one: the file is asked for by name afterwards, and two
    # rows with one name would be two rows a restore cannot tell apart.
    target = unique_path(
        directory,
        name[: -len(SUFFIX)],
        SUFFIX,
        avoid=[f for f in folders if f != directory],
    )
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
        directory=None if directory == _folder(settings) else str(directory),
    )
