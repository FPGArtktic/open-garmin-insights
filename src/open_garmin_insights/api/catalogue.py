"""HTTP endpoints for the imported Open Food Facts catalogue, and the stream every job reports on.

Thin, like every router here: reading a dump is ``nutrition.off_import``, and running it in the
background is ``jobs``. Nothing here reaches the network. The catalogue is read from a file on
this computer, so every endpoint works the same in offline mode, which is what the catalogue is
for. See docs/adr/0018-the-open-food-facts-dump.md and
docs/adr/0019-background-jobs-and-the-progress-stream.md.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

from .. import config
from ..config import change_settings
from ..jobs import Job, JobBoard, JobBusyError
from ..nutrition import off_import
from .deps import DatabaseDep, SettingsDep, set_settings
from .schemas import (
    CatalogueCleared,
    CatalogueDump,
    CataloguePath,
    CatalogueStatus,
    JobState,
    OffCandidate,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["catalogue"])

#: The job kind of an import, as the progress stream names it.
IMPORT = "catalogue_import"


def _board(request: Request) -> JobBoard:
    return request.app.state.jobs  # type: ignore[no-any-return]


def _refuse(error: off_import.CatalogueError) -> HTTPException:
    """The status that matches what went wrong, keeping the code the interface translates."""
    # Everything a check or a removal can say is about the file asked for, except "busy".
    status = 409 if error.code == "catalogue_busy" else 422
    return HTTPException(status_code=status, detail=error.code)


def _is_file(path: str) -> bool:
    try:
        return bool(path) and Path(path).is_file()
    except OSError:
        return False


def _job(snapshot: Any) -> JobState | None:
    return None if snapshot is None else JobState(**snapshot.as_dict())


@router.get("/catalogue", summary="What the catalogue holds, and its import")
def status(request: Request, database: DatabaseDep, settings: SettingsDep) -> CatalogueStatus:
    """How many products, when the newest was imported, and the running or last import.

    ``job`` is the one running now or the last to run since the application started, so a page
    opened after an import finished still says how it ended. ``last_file`` and ``suggestions``
    exist to spare the user typing a path, which is the hardest part of this for the person the
    application is written for: the file last imported, and the Parquet files in Downloads.
    """
    held = off_import.catalogue_status(database)
    return CatalogueStatus(
        **held,
        job=_job(_board(request).latest(IMPORT)),
        # Only while it is still there: a remembered file the user has since deleted would be put
        # in the field ahead of the download that replaced it.
        last_file=settings.catalogue_file if _is_file(settings.catalogue_file) else "",
        suggestions=[str(path) for path in off_import.likely_dumps(config.downloads_dir())],
    )


@router.post("/catalogue/check", summary="Check that a file is a dump this can import")
def check(body: CataloguePath, database: DatabaseDep) -> CatalogueDump:
    """Reads only the file's footer: its row count and the types of the columns used."""
    try:
        info = off_import.check_dump(database, body.path)
    except off_import.CatalogueError as error:
        raise _refuse(error) from None
    return CatalogueDump(path=str(info.path), rows=info.rows, size_bytes=info.size_bytes)


@router.post(
    "/catalogue/import",
    status_code=202,
    summary="Start importing a dump; progress arrives on the job stream",
)
def start_import(
    body: CataloguePath, request: Request, database: DatabaseDep, settings: SettingsDep
) -> JobState:
    """Checks the file here, so a wrong path is an answer to this request and not a stream event.

    Product names are taken in the interface language at the time of the import, falling back
    to the dump's main language and then to the first readable name.
    """
    try:
        info = off_import.check_dump(database, body.path)
    except off_import.CatalogueError as error:
        raise _refuse(error) from None
    language = settings.language
    chunk_rows = int(request.app.state.catalogue_chunk_rows)

    def work(job: Job) -> dict[str, Any]:
        # This thread's own cursor, which is the one the import reads through: interrupting it
        # stops the statement running now instead of the slice after it.
        job.stop_with(database.cursor().interrupt)
        result = off_import.import_dump(
            database,
            str(info.path),
            language=language,
            now=dt.datetime.now(dt.UTC),
            chunk_rows=chunk_rows,
            progress=job.progress,
            cancelled=lambda: job.cancel_requested,
        )
        return asdict(result)

    try:
        snapshot = _board(request).start(IMPORT, work, total=info.rows)
    except JobBusyError as error:
        raise HTTPException(status_code=409, detail=_busy_code(error)) from None
    logger.info("importing the catalogue from %s (%s rows)", info.path.name, info.rows)
    # Remembered once the file has passed the check and the import is under way, so a path that
    # turned out to be wrong is never offered again. Through `change_settings` and `set_settings`
    # for the reasons `import_from_watch` gives: never save the running object.
    # A convenience, so a failure to write it must not turn an accepted import into an error
    # while the import runs on: the settings file can be briefly unwritable on Windows.
    try:
        updated = change_settings({"catalogue_file": str(info.path)})
    except OSError:
        logger.warning("could not remember the catalogue file", exc_info=True)
    else:
        set_settings(
            request, settings.with_values(catalogue_file=updated.catalogue_file), changed=set()
        )
    return JobState(**snapshot.as_dict())


def _busy_code(error: JobBusyError) -> str:
    if error.holder == IMPORT:
        return "catalogue_busy"
    if error.holder == "shutdown":
        return "shutting_down"
    return "job_running"


@router.delete("/catalogue/import", summary="Cancel the running import")
def cancel_import(request: Request) -> JobState:
    """Asks the import to stop. It stops within the statement it is running, and the catalogue is
    left exactly as it was; the stream reports the moment it has.
    """
    snapshot = _board(request).cancel(IMPORT)
    if snapshot is None:
        raise HTTPException(status_code=409, detail="no_import_running")
    return JobState(**snapshot.as_dict())


@router.delete("/catalogue", summary="Remove every product from the catalogue")
def clear(request: Request, database: DatabaseDep) -> CatalogueCleared:
    """The user's own products stay, including every one first chosen from the catalogue."""
    latest = _board(request).latest(IMPORT)
    if latest is not None and latest.state == "running":
        raise HTTPException(status_code=409, detail="catalogue_busy")
    try:
        removed = off_import.clear_catalogue(database)
    except off_import.CatalogueError as error:
        raise _refuse(error) from None
    _board(request).forget(IMPORT)
    return CatalogueCleared(removed=removed)


@router.get("/catalogue/search", summary="Search the catalogue by name or brand")
def search(
    database: DatabaseDep,
    query: Annotated[str, Query(max_length=200)] = "",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> list[OffCandidate]:
    """Candidates, as an online search returns them; choosing one goes through the barcode lookup,
    which copies the product into the user's own products.
    """
    return [OffCandidate(**row) for row in off_import.search_catalogue(database, query, limit)]


@router.get(
    "/jobs/events",
    summary="Progress of every running job, as server-sent events",
    response_class=StreamingResponse,
    responses={204: {"description": "No job is running, so there is nothing to stream"}},
)
async def job_events(request: Request) -> Response:
    """Open only while a job runs. With none running the answer is 204, which an `EventSource`
    takes as the end, rather than a stream that ends at once, which it would reconnect to.

    Each event is ``job`` with a job's state as JSON, then ``idle`` once none runs, after which
    the stream ends. A page that opens this halfway through a job gets its state at once.
    """
    board = _board(request)
    if not board.any_running():
        return Response(status_code=204)
    return StreamingResponse(
        board.events(lambda snapshot: JobState(**snapshot.as_dict()).model_dump_json()),
        media_type="text/event-stream",
        # No proxy sits between the browser and a loopback server, but a buffered stream is no
        # stream at all, so neither a cache nor a buffer is invited to hold one.
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
