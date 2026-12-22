"""HTTP endpoints for activities.

Thin: every number comes from a query here or from ``garmin.fit_import``, so the
interface, the assistant and an external MCP client cannot disagree.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, HTTPException, Query, Request, UploadFile

from ..config import change_settings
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
    WatchFolders,
    WatchImport,
)

router = APIRouter(prefix="/api", tags=["activities"])

# A chart may not receive more than about this many points per series, so the
# aggregation happens in DuckDB and never in the browser.
MAX_SERIES_POINTS = 2000

_SUMMARY_COLUMNS = """
    activity_id, sport, sub_sport, name, start_time, local_date,
    duration_s, moving_duration_s, distance_m, elevation_gain_m,
    avg_hr_bpm, max_hr_bpm, avg_speed_mps, max_speed_mps, kcal, has_records
"""


@router.get("/activities", summary="List activities, newest first")
def list_activities(
    database: DatabaseDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sport: Annotated[str | None, Query(max_length=64)] = None,
) -> ActivityPage:
    """One page of activities. The API paginates; the table never loads everything."""
    where = "WHERE sport = ?" if sport else ""
    parameters: list[Any] = [sport] if sport else []
    total = database.query_one(f"SELECT count(*) FROM activity {where}", parameters)  # noqa: S608
    rows = database.query_dicts(
        f"SELECT {_SUMMARY_COLUMNS} FROM activity {where} "  # noqa: S608
        "ORDER BY start_time DESC LIMIT ? OFFSET ?",
        [*parameters, limit, offset],
    )
    return ActivityPage(
        total=int(total[0]) if total else 0,
        limit=limit,
        offset=offset,
        items=[ActivitySummary(**row) for row in rows],
    )


@router.get("/activities/sports", summary="Sports present, with counts")
def list_sports(database: DatabaseDep) -> list[dict[str, Any]]:
    """What the filter can offer, taken from the data rather than a fixed list."""
    return database.query_dicts(
        "SELECT sport, count(*) AS activities, "
        "coalesce(sum(distance_m), 0) AS distance_m, "
        "coalesce(sum(duration_s), 0) AS duration_s "
        "FROM activity GROUP BY sport ORDER BY activities DESC"
    )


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
    rows = database.query_dicts("SELECT * FROM activity WHERE activity_id = ?", [activity_id])
    if not rows:
        raise HTTPException(status_code=404, detail="not_found")
    activity = rows[0]

    laps = database.query_dicts(
        "SELECT lap_index, start_time, duration_s, distance_m, avg_hr_bpm, max_hr_bpm, "
        "avg_speed_mps, avg_power_w, avg_cadence_rpm, elevation_gain_m, kcal "
        "FROM activity_lap WHERE activity_id = ? ORDER BY lap_index",
        [activity_id],
    )
    zones = database.query_dicts(
        "SELECT zone_index, lower_bpm, upper_bpm, duration_s "
        "FROM activity_hr_zone WHERE activity_id = ? ORDER BY zone_index",
        [activity_id],
    )
    return ActivityDetail(
        activity=ActivitySummary(**{key: activity[key] for key in _summary_keys()}),
        laps=[ActivityLap(**lap) for lap in laps],
        hr_zones=[HeartRateZone(**zone) for zone in zones],
        series=_series(database, activity_id, points),
        has_route=_has_route(database, activity_id),
    )


def _summary_keys() -> list[str]:
    return [
        column.strip() for column in _SUMMARY_COLUMNS.replace("\n", "").split(",") if column.strip()
    ]


def _has_route(database: DatabaseDep, activity_id: str) -> bool:
    row = database.query_one(
        "SELECT count(*) FROM activity_record WHERE activity_id = ? AND latitude IS NOT NULL",
        [activity_id],
    )
    return bool(row and row[0])


def _series(database: DatabaseDep, activity_id: str, points: int) -> ActivityRecordSeries:
    """The time series, aggregated down to at most *points* samples in DuckDB.

    A two-hour ride is seven thousand records. Sending them all would blow the
    per-screen budget for no visible gain, so the averaging happens in the
    database, where it costs nothing.
    """
    total_row = database.query_one(
        "SELECT count(*) FROM activity_record WHERE activity_id = ?", [activity_id]
    )
    total = int(total_row[0]) if total_row else 0
    if not total:
        return ActivityRecordSeries()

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
    )


def _column(rows: list[dict[str, Any]], name: str) -> list[float | None] | None:
    """A column, or nothing at all when the sport did not record it."""
    values = [row[name] for row in rows]
    return values if any(value is not None for value in values) else None
