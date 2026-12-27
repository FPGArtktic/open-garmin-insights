"""HTTP endpoints for activities.

Thin: the list, the summary, the laps and the zones come from ``analytics.training``, which
the MCP tools read as well, so the interface, the assistant and an external MCP client cannot
disagree. The chart series stay here: they are a drawing aid, downsampled for a screen, and no
tool needs them.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

import math
from datetime import date
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile

from .. import route_export
from ..analytics import classify, progress, route, selection, sets_and_lengths, training
from ..config import change_settings, exports_dir
from ..garmin import fit_import, watch
from .deps import DatabaseDep, SettingsDep, set_settings
from .schemas import (
    ActivityDetail,
    ActivityLap,
    ActivityPage,
    ActivityRecordSeries,
    ActivitySummary,
    HeartRateZone,
    ImportedFile,
    ImportHistory,
    ImportLogEntry,
    ImportReport,
    LengthChange,
    PoolLengths,
    ProgressAnswer,
    ProgressCatalogue,
    RangeSummary,
    RouteAnswer,
    RouteExportResponse,
    SessionTypeAnswer,
    SessionTypeChange,
    SessionTypeItem,
    SessionTypePage,
    SetChange,
    StrengthSets,
    WatchFolders,
    WatchImport,
)

router = APIRouter(prefix="/api", tags=["activities"])

# A chart may not receive more than about this many points per series, so the
# aggregation happens in DuckDB and never in the browser.
MAX_SERIES_POINTS = 2000


@router.get("/activities", summary="List activities, newest first")
def list_activities(
    database: DatabaseDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sport: Annotated[str | None, Query(max_length=64)] = None,
) -> ActivityPage:
    """One page of activities. The API paginates; the table never loads everything."""
    page = training.list_activities(database, limit=limit, offset=offset, sport=sport)
    return ActivityPage(
        total=page["total"],
        limit=limit,
        offset=offset,
        items=[ActivitySummary(**row) for row in page["items"]],
    )


@router.get("/session-types", summary="Typed sessions, newest first, with how many of each")
def session_types(
    database: DatabaseDep,
    limit: Annotated[int, Query(ge=1, le=classify.MAXIMUM_PAGE)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sport: Annotated[str | None, Query(max_length=64)] = None,
    since: date | None = None,
    until: date | None = None,
    session_type: Annotated[str | None, Query(max_length=32)] = None,
) -> SessionTypePage:
    """The same answer as the MCP tool ``session_types``: one function behind both."""
    try:
        page = classify.session_types(
            database,
            sport=sport,
            since=since,
            until=until,
            session_type=session_type,
            limit=limit,
            offset=offset,
        )
    except classify.ClassifyError as error:
        raise HTTPException(status_code=error.status, detail=error.code) from None
    return SessionTypePage(
        **{**page, "items": [SessionTypeItem(**row) for row in page["items"]]},
        limit=limit,
        offset=offset,
    )


@router.get("/progress/catalogue", summary="Typed sports, sessions per type, metrics per type")
def progress_catalogue(database: DatabaseDep) -> ProgressCatalogue:
    """What the progress view can offer, so it never asks for a series that cannot exist."""
    return ProgressCatalogue(**progress.progress_catalogue(database))


@router.get("/progress", summary="One metric across the sessions of one type, with its basis")
def progress_trend(
    database: DatabaseDep,
    sport: Annotated[str, Query(max_length=64)],
    session_type: Annotated[str, Query(max_length=32)],
    metric: Annotated[str | None, Query(max_length=32)] = None,
    since: date | None = None,
    until: date | None = None,
) -> ProgressAnswer:
    """The same answer as the MCP tool ``progress_trend``: one function behind both."""
    try:
        answer = progress.progress_trend(
            database,
            sport=sport,
            session_type=session_type,
            metric=metric,
            since=since,
            until=until,
        )
    except progress.ProgressError as error:
        raise HTTPException(status_code=error.status, detail=error.code) from None
    return ProgressAnswer(**answer)


@router.put(
    "/activities/{activity_id}/session-type",
    summary="Set the athlete's own session type, or clear it with null",
)
def set_session_type(
    activity_id: str, change: SessionTypeChange, database: DatabaseDep
) -> SessionTypeAnswer:
    """The athlete's type wins over the rules for ever: a reclassification never writes it.

    Only the athlete sets it. No MCP tool does, so a model can describe a session but never
    decide what it was.
    """
    try:
        classify.set_override(database, activity_id, change.session_type)
    except classify.ClassifyError as error:
        raise HTTPException(status_code=error.status, detail=error.code) from None
    answer = classify.session_type_of(database, activity_id)
    if answer is None:  # pragma: no cover - set_override refuses a sport without types
        raise HTTPException(status_code=400, detail="session_type_not_for_sport")
    return SessionTypeAnswer(**answer)


def _strength(database: DatabaseDep, activity_id: str) -> StrengthSets:
    answer = sets_and_lengths.strength_sets(database, activity_id)
    if answer is None:
        raise HTTPException(status_code=404, detail="not_found")
    return StrengthSets(**answer)


def _pool(database: DatabaseDep, activity_id: str) -> PoolLengths:
    answer = sets_and_lengths.pool_lengths(database, activity_id)
    if answer is None:
        raise HTTPException(status_code=404, detail="not_found")
    return PoolLengths(**answer)


@router.get("/activities/{activity_id}/sets", summary="A strength session's sets")
def strength_sets(activity_id: str, database: DatabaseDep) -> StrengthSets:
    """Every set as the watch wrote it, with flags, beside the athlete's label and load."""
    return _strength(database, activity_id)


@router.put(
    "/activities/{activity_id}/sets/{set_index}",
    summary="Set the athlete's own exercise, load and exclusion for one set",
)
def edit_set(
    activity_id: str, set_index: int, change: SetChange, database: DatabaseDep
) -> StrengthSets:
    """The athlete's answers win over the watch for ever: a re-import never writes them.

    No MCP tool does this, so a model can read a set but never decide what was lifted.
    """
    try:
        sets_and_lengths.edit_set(
            database,
            activity_id,
            set_index,
            exercise_label=change.exercise_label,
            load_kg=change.load_kg,
            excluded=change.excluded,
        )
    except sets_and_lengths.SetsAndLengthsError as error:
        raise HTTPException(status_code=error.status, detail=error.code) from None
    return _strength(database, activity_id)


@router.get("/activities/{activity_id}/lengths", summary="A pool session's lengths")
def pool_lengths(activity_id: str, database: DatabaseDep) -> PoolLengths:
    """Every length as the watch detected it, with flags, a summary and a breakdown by stroke."""
    return _pool(database, activity_id)


@router.put(
    "/activities/{activity_id}/lengths/{length_index}",
    summary="Leave one length out of the figures, or put it back",
)
def edit_length(
    activity_id: str, length_index: int, change: LengthChange, database: DatabaseDep
) -> PoolLengths:
    try:
        sets_and_lengths.edit_length(database, activity_id, length_index, excluded=change.excluded)
    except sets_and_lengths.SetsAndLengthsError as error:
        raise HTTPException(status_code=error.status, detail=error.code) from None
    return _pool(database, activity_id)


@router.get("/activities/sports", summary="Sports present, with counts")
def list_sports(database: DatabaseDep) -> list[dict[str, Any]]:
    """What the filter can offer, taken from the data rather than a fixed list."""
    return training.sports(database)


@router.get("/activities/imports", summary="What has been imported, newest first")
def import_history(
    database: DatabaseDep,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
) -> ImportHistory:
    """The import log.

    Every upload writes a line here whatever it did, so the history is the only place that
    remembers a file that was a duplicate or failed: an activity row exists only for the files
    that became one. The counts are over the **whole** log rather than the page returned, because
    "3 of your uploads failed" is a fact about the log and not about the last fifty lines of it.
    """
    totals = database.query_dicts("SELECT result, count(*) AS n FROM import_log GROUP BY result")
    counted = {str(row["result"]): int(row["n"]) for row in totals}
    rows = database.query_dicts(
        "SELECT import_log_id, kind, filename, result, detail, activity_id, finished_at "
        "FROM import_log ORDER BY import_log_id DESC LIMIT ?",
        [limit],
    )
    return ImportHistory(
        entries=[ImportLogEntry(**row) for row in rows],
        total=sum(counted.values()),
        imported=counted.get("imported", 0),
        duplicates=counted.get("duplicate", 0),
        unsupported=counted.get("unsupported", 0),
        errors=counted.get("error", 0),
    )


@router.post("/activities/import", summary="Upload FIT files or ZIP archives")
async def import_activities(
    database: DatabaseDep,
    settings: SettingsDep,
    files: Annotated[list[UploadFile], File()],
) -> ImportReport:
    """Import uploaded files and report what happened to each one."""
    uploads: list[tuple[str, bytes]] = []
    for upload in files:
        uploads.append((upload.filename or "unnamed", await upload.read()))
    outcomes = fit_import.import_uploads(database, uploads, time_zone=settings.timezone)
    return _report(outcomes)


def _report(outcomes: list[fit_import.FileOutcome]) -> ImportReport:
    """The per-file result list, built the same way whatever route produced the outcomes."""
    return ImportReport(
        files=[
            ImportedFile(
                filename=outcome.filename,
                result=outcome.result,
                detail=outcome.detail,
                activity_id=outcome.activity_id,
            )
            for outcome in outcomes
        ],
        imported=sum(1 for outcome in outcomes if outcome.result == "imported"),
        duplicates=sum(1 for outcome in outcomes if outcome.result == "duplicate"),
        unsupported=sum(1 for outcome in outcomes if outcome.result == "unsupported"),
        errors=sum(1 for outcome in outcomes if outcome.result == "error"),
    )


@router.get("/activities/watch", summary="Where a mounted watch might be")
def watch_folders(settings: SettingsDep) -> WatchFolders:
    """Folders that hold ``GARMIN/Activity``, plus the one imported from last time.

    The suggestions are guesses offered to save typing, and an empty list is an ordinary answer:
    the watch speaks MTP, so until a desktop service mounts it there is nothing on the filesystem
    to find. The interface must say that rather than "no watch connected", which this process
    cannot know.
    """
    return WatchFolders(
        suggestions=[str(folder) for folder in watch.likely_folders()],
        last_used=settings.watch_folder,
    )


@router.post("/activities/watch", summary="Import from a mounted watch folder")
def import_from_watch(
    http_request: Request, database: DatabaseDep, settings: SettingsDep, request: WatchImport
) -> ImportReport:
    """Import every activity file in a watch folder.

    Read-only, always: files are opened for reading and nothing on the watch is written, moved or
    deleted, so a failed import can never cost data that exists nowhere else.

    Each file goes through the same importer and the same deduplication as a drag-and-drop, so
    importing the same folder twice reports every file as a duplicate and changes nothing. The
    folder is remembered on success only -- a path that turned out to be wrong is not worth
    offering again.
    """
    folder = Path(request.folder.strip())
    try:
        outcomes = watch.import_folder(database, folder, time_zone=settings.timezone)
    except watch.WatchError as error:
        raise HTTPException(status_code=422, detail=error.code) from error
    # Through `change_settings` and not by saving the running object: the two differ by the
    # one-off flags -- `--offline`, `--port`, `--no-browser` and the free port the application
    # picked for itself -- and saving the running object makes every one of them permanent.
    # `set_settings` as well, because the live object is what the next request is answered from;
    # without it the remembered folder would only appear after a restart.
    updated = change_settings({"watch_folder": str(folder)})
    set_settings(
        http_request, settings.with_values(watch_folder=updated.watch_folder), changed=set()
    )
    return _report(outcomes)


@router.get("/activities/{activity_id}/route", summary="The route, without the ends")
def activity_route(
    activity_id: str,
    database: DatabaseDep,
    settings: SettingsDep,
    points: Annotated[int, Query(ge=10, le=route.MAX_ROUTE_POINTS)] = route.MAX_ROUTE_POINTS,
) -> RouteAnswer:
    """Every point within the privacy radius of either end is gone before this answers.

    The radius is the setting and nothing else: there is no parameter that asks for less, so a
    page cannot get the hidden stretch by asking differently.
    """
    answer = route.route(
        database, activity_id, route.privacy_radius(settings.privacy_radius_m), points
    )
    if answer is None:
        raise HTTPException(status_code=404, detail="not_found")
    return RouteAnswer(**answer)


#: The furthest a range may reach, in seconds: well past any recording a watch can hold, and
#: finite, so a request cannot ask for infinity or for a value that is not a number at all.
MAX_RANGE_S = 10_000_000.0


@router.get(
    "/activities/{activity_id}/range",
    summary="What a stretch of an activity was, from its stored records",
)
def activity_range(
    activity_id: str,
    database: DatabaseDep,
    start_s: Annotated[float, Query(ge=0, le=MAX_RANGE_S)],
    end_s: Annotated[float, Query(ge=0, le=MAX_RANGE_S)],
) -> RangeSummary:
    """The figures behind a selection on a chart, computed over the real records.

    Never over the points a chart drew: those are bucket means for a long activity, and a mean of
    them would weigh each bucket alike whatever stretch of time it covered. The stretch snaps to
    the records inside it, and the answer says which.
    """
    answer = selection.summarise(database, activity_id, start_s, end_s)
    if answer is None:
        raise HTTPException(status_code=404, detail="not_found")
    return RangeSummary(**answer)


@router.post(
    "/activities/{activity_id}/route-export",
    summary="Write a route video or image the page drew into the exports folder",
)
async def write_route_export(
    activity_id: str,
    size: route_export.Size,
    request: Request,
    database: DatabaseDep,
    settings: SettingsDep,
) -> RouteExportResponse:
    """The body is the finished file, PNG, MP4 or WebM, as the page rendered it (ADR 0028).

    Nothing is rendered here and nothing is read beyond the first bytes. Refused for an activity
    whose whole route lies inside the privacy radius, because then there is no route to show and
    a file made anyway could only have been drawn from positions this server never sent.
    """
    # A page on another site may send a "simple" request here without asking first, and the
    # three content types a form can send are exactly the ones that need no permission. The page
    # this application serves always declares the file, so anything else is not from it.
    declared = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if declared not in route_export.ACCEPTED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="unsupported_media_type")
    row = database.query_one(
        "SELECT CAST(local_date AS VARCHAR) FROM activity WHERE activity_id = ?", [activity_id]
    )
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    visible = route.route(
        database, activity_id, route.privacy_radius(settings.privacy_radius_m), points=10
    )
    if not visible or not visible["track"]["latitude_deg"]:
        raise HTTPException(status_code=409, detail="nothing_visible")
    try:
        written = await route_export.write_route_export(
            request.stream(), exports_dir(), str(row[0]), size
        )
    except route_export.RouteExportError as error:
        status = {"too_large": 413}.get(error.code, 400)
        raise HTTPException(status_code=status, detail=error.code) from error
    return RouteExportResponse(
        filename=written.path.name,
        directory=str(written.path.parent),
        kind=written.kind,
        bytes=written.bytes,
    )


# Every literal path under /activities must be declared **above** the one that ends in
# `{activity_id}`: FastAPI matches routes in the order they are declared and a path parameter
# matches any single segment, so a route added below it is never reached. Adding
# `/activities/imports` at the end of this file made it a request for an activity named
# "imports", which failed deep inside a query rather than as a 404.
@router.get("/activities/{activity_id}", summary="One activity, with laps and series")
def activity_detail(
    activity_id: str,
    database: DatabaseDep,
    points: Annotated[int, Query(ge=10, le=MAX_SERIES_POINTS)] = MAX_SERIES_POINTS,
) -> ActivityDetail:
    detail = training.activity_detail(database, activity_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="not_found")
    return ActivityDetail(
        activity=ActivitySummary(**detail["activity"]),
        laps=[ActivityLap(**lap) for lap in detail["laps"]],
        hr_zones=[HeartRateZone(**zone) for zone in detail["hr_zones"]],
        series=_series(database, activity_id, points),
        has_route=detail["has_route"],
        session_type=(
            SessionTypeAnswer(**detail["session_type"]) if detail["session_type"] else None
        ),
        strength=StrengthSets(**detail["strength"]) if detail["strength"] else None,
        pool=PoolLengths(**detail["pool"]) if detail["pool"] else None,
    )


def _series(database: DatabaseDep, activity_id: str, points: int) -> ActivityRecordSeries:
    """The time series, aggregated down to at most *points* samples in DuckDB.

    A two-hour ride is seven thousand records. Sending them all would blow the
    per-screen budget for no visible gain, so the averaging happens in the
    database, where it costs nothing.
    """
    total_row = database.query_one(
        "SELECT count(*), max(elapsed_s) FROM activity_record WHERE activity_id = ?",
        [activity_id],
    )
    total = int(total_row[0]) if total_row else 0
    if not total:
        return ActivityRecordSeries()
    last_elapsed = float(total_row[1]) if total_row and total_row[1] is not None else None

    step = max(1, math.ceil(total / points))
    rows = database.query_dicts(
        """
        WITH numbered AS (
            SELECT *, (row_number() OVER (ORDER BY elapsed_s) - 1) // ? AS bucket
            FROM activity_record WHERE activity_id = ?
        )
        SELECT
            min(elapsed_s)      AS elapsed_s,
            avg(hr_bpm)         AS hr_bpm,
            avg(speed_mps)      AS speed_mps,
            avg(altitude_m)     AS altitude_m,
            max(distance_m)     AS distance_m,
            avg(cadence_rpm)    AS cadence_rpm,
            avg(power_w)        AS power_w
        FROM numbered GROUP BY bucket ORDER BY bucket
        """,
        [step, activity_id],
    )
    return ActivityRecordSeries(
        elapsed_s=[row["elapsed_s"] for row in rows],
        hr_bpm=_column(rows, "hr_bpm"),
        speed_mps=_column(rows, "speed_mps"),
        altitude_m=_column(rows, "altitude_m"),
        distance_m=_column(rows, "distance_m"),
        cadence_rpm=_column(rows, "cadence_rpm"),
        power_w=_column(rows, "power_w"),
        sampled_from=total,
        last_elapsed_s=last_elapsed,
    )


def _column(rows: list[dict[str, Any]], name: str) -> list[float | None] | None:
    """A column, or nothing at all when the sport did not record it."""
    values = [row[name] for row in rows]
    return values if any(value is not None for value in values) else None
