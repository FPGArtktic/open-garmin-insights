"""An activity's route, with the stretches near home taken out before anything else.

A route starts and ends at the athlete's front door far more often than not, so every point
within the privacy radius of the first or the last recorded position is removed here, on the
real records, **before** the track is thinned for drawing. Thinning first and hiding after
would judge a thinned point, which may stand for records on both sides of the radius; hiding
first means a point that reaches the browser is a real record that was judged on its own.

The rule is "within the radius of either end", not "the first and last stretch": a run that
passes the front door halfway round loses that stretch too, and the line is broken there
rather than drawn straight across it, because a straight line across the gap would point at
the place it hides.

Positions leave this module for one reader, the route endpoint, and for nothing else: no MCP
tool returns them, so an assistant or an external client never receives a coordinate.

Describes: this module. See ``docs/dev/api.md`` and ADR 0027.
"""

from __future__ import annotations

import math
from typing import Any

from ..db import Database
from .classify import MAX_SAMPLE_GAP_S, MIN_MOVING_SPEED_MPS

#: The default privacy radius, in metres, around the first and the last recorded position.
DEFAULT_PRIVACY_RADIUS_M = 300

#: The largest radius the setting accepts. Past this the route is mostly gone anyway.
MAX_PRIVACY_RADIUS_M = 5000

#: A drawn route gets no more points than a chart series does.
MAX_ROUTE_POINTS = 2000

#: The mean Earth radius (IUGG), in metres, for the great-circle distance.
EARTH_RADIUS_M = 6_371_008.8


def privacy_radius(value: Any) -> int:
    """The radius a stored setting stands for: a whole number of metres from 0 to the maximum.

    The settings file is plain JSON a person can edit, so anything else -- text, a negative
    number, a fraction, ``true`` -- is read as the default rather than refused or taken as 0.
    A damaged setting must not turn the radius off: off is a choice, made on the Settings
    screen after it says what is then shown, and never the result of a typo.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        return DEFAULT_PRIVACY_RADIUS_M
    if 0 <= value <= MAX_PRIVACY_RADIUS_M:
        return value
    return DEFAULT_PRIVACY_RADIUS_M


def _distance_sql(lat: str, lon: str, lat0: str, lon0: str) -> str:
    """The great-circle distance in metres between two positions given in degrees."""
    return (
        f"2 * {EARTH_RADIUS_M} * asin(sqrt("
        f"power(sin(radians({lat} - {lat0}) / 2), 2) + "
        f"cos(radians({lat0})) * cos(radians({lat})) * "
        f"power(sin(radians({lon} - {lon0}) / 2), 2)))"
    )


#: How far the altitude must rise above its last low before the rise counts as climbing.
CLIMB_THRESHOLD_M = 1.0


def route(
    database: Database,
    activity_id: str,
    privacy_radius_m: float = DEFAULT_PRIVACY_RADIUS_M,
    points: int = MAX_ROUTE_POINTS,
) -> dict[str, Any] | None:
    """The activity's positions, with the privacy radius applied, at most *points* of them.

    ``None`` when there is no such activity. Every list in ``track`` has one entry per point;
    ``segment`` numbers the unbroken stretches from zero, so a drawing starts a new line where it
    changes; a stretch too short to keep a point after thinning leaves a gap in the numbering,
    and ``segments`` counts the stretches before thinning. ``hidden_records`` counts the
    positioned records the radius took out, so the screen can say how much is not shown and an
    activity that lies entirely inside the radius is told apart from one with no positions.

    ``moving_s`` and ``ascent_m`` are the moving time and the climb from the start of the
    activity to each point, over every record, the hidden ones included, so a counter on a video
    shows what had been covered when the marker is there (ADR 0028). Moving follows the session
    types' rule: an interval of at most :data:`MAX_SAMPLE_GAP_S` at no less than
    :data:`MIN_MOVING_SPEED_MPS`. Climb counts a rise only once it reaches
    :data:`CLIMB_THRESHOLD_M` (see :func:`_climbed`). ``distance_m``, ``moving_s`` and
    ``ascent_m`` are each scaled so the last record carries the activity's own figure, the one in
    ``totals`` and on the activity screen; between start and finish their shape is the records'.
    An activity with no elevation gain of its own gets no climb counter at all: the records alone
    are not trusted to say how much was climbed.
    """
    activity = database.query_one(
        "SELECT distance_m, moving_duration_s, elevation_gain_m, avg_speed_mps FROM activity"
        " WHERE activity_id = ?",
        [activity_id],
    )
    if activity is None:
        return None
    radius = max(0.0, float(privacy_radius_m))
    far_from_start = _distance_sql("lat", "lon", "lat0", "lon0")
    far_from_end = _distance_sql("lat", "lon", "lat1", "lon1")
    judged = f"""
        WITH everything AS (
            SELECT elapsed_s, latitude AS lat, longitude AS lon, altitude_m, distance_m,
                   speed_mps,
                   elapsed_s - lag(elapsed_s) OVER (ORDER BY elapsed_s) AS dt
            FROM activity_record
            WHERE activity_id = ?
        ),
        progressed AS (
            SELECT *,
                   sum(CASE WHEN dt > 0 AND dt <= {MAX_SAMPLE_GAP_S}
                             AND (speed_mps IS NULL OR speed_mps >= {MIN_MOVING_SPEED_MPS})
                            THEN dt ELSE 0 END)
                       OVER (ORDER BY elapsed_s ROWS UNBOUNDED PRECEDING) AS moving_raw
            FROM everything
        ),
        positioned AS (
            SELECT elapsed_s, lat, lon, altitude_m, distance_m, moving_raw
            FROM progressed
            WHERE lat IS NOT NULL AND lon IS NOT NULL
        ),
        ends AS (
            SELECT arg_min(lat, elapsed_s) AS lat0, arg_min(lon, elapsed_s) AS lon0,
                   arg_max(lat, elapsed_s) AS lat1, arg_max(lon, elapsed_s) AS lon1
            FROM positioned
        ),
        judged AS (
            SELECT positioned.*,
                   ({far_from_start} < ? OR {far_from_end} < ?) AS hidden
            FROM positioned, ends
        ),
        segmented AS (
            SELECT *,
                   sum(CASE WHEN hidden THEN 1 ELSE 0 END)
                       OVER (ORDER BY elapsed_s ROWS UNBOUNDED PRECEDING) AS gap_count
            FROM judged
        ),
        kept AS (
            SELECT *,
                   dense_rank() OVER (ORDER BY gap_count) - 1 AS segment,
                   row_number() OVER (ORDER BY elapsed_s) - 1 AS position_index
            FROM segmented
            WHERE NOT hidden
        )
    """  # noqa: S608 - module constants and fixed column names only; values are parameters
    parameters: list[Any] = [activity_id, radius, radius]
    counts = database.query_one(
        judged  # noqa: S608 - the constant text above
        + """
        SELECT (SELECT count(*) FROM judged),
               (SELECT count(*) FROM judged WHERE hidden),
               (SELECT count(*) FROM kept),
               (SELECT count(DISTINCT segment) FROM kept),
               (SELECT max(distance_m) FROM progressed),
               (SELECT max(moving_raw) FROM progressed)
        """,
        parameters,
    )
    positioned, hidden, kept, segments = (
        (int(value) for value in counts[:4]) if counts else (0, 0, 0, 0)
    )
    last_distance, last_moving = counts[4:] if counts else (None, None)
    total_distance, total_moving, total_ascent, average_speed = (
        _float(value) for value in activity
    )
    scale_distance = _scale(total_distance, last_distance)
    scale_moving = _scale(total_moving, last_moving)
    climbed = _climbed(database, activity_id, total_ascent)
    step = max(1, math.ceil(kept / max(1, points)))
    rows = (
        database.query_dicts(
            judged  # noqa: S608 - the constant text above
            + """
            SELECT elapsed_s, lat, lon, altitude_m, distance_m, moving_raw, segment
            FROM kept
            WHERE position_index % ? = 0
            ORDER BY elapsed_s
            """,
            [*parameters, step],
        )
        if kept
        else []
    )
    latitudes = [float(row["lat"]) for row in rows]
    longitudes = [float(row["lon"]) for row in rows]
    return {
        "activity_id": activity_id,
        "privacy_radius_m": radius,
        "positioned_records": positioned,
        "hidden_records": hidden,
        "sampled_from": kept,
        "segments": segments,
        "bounds": (
            {
                "south_deg": min(latitudes),
                "west_deg": min(longitudes),
                "north_deg": max(latitudes),
                "east_deg": max(longitudes),
            }
            if rows
            else None
        ),
        "track": {
            "latitude_deg": latitudes,
            "longitude_deg": longitudes,
            "elapsed_s": [float(row["elapsed_s"]) for row in rows],
            "altitude_m": [_float(row["altitude_m"]) for row in rows],
            "distance_m": [_scaled(row["distance_m"], scale_distance) for row in rows],
            "moving_s": [_scaled(row["moving_raw"], scale_moving) for row in rows],
            "ascent_m": [climbed.get(float(row["elapsed_s"])) for row in rows],
            "segment": [int(row["segment"]) for row in rows],
        },
        "totals": {
            "distance_m": total_distance if total_distance is not None else _float(last_distance),
            "moving_s": total_moving if total_moving is not None else _float(last_moving),
            "ascent_m": total_ascent,
            "avg_speed_mps": average_speed,
        },
    }


def _float(value: Any) -> float | None:
    return None if value is None else float(value)


def _scale(activity_figure: float | None, records_figure: Any) -> float:
    """What turns the records' figure at the last record into the activity's own.

    0 when the activity's own figure is 0, so a counter finishes where the activity screen does.
    1 when either is missing or the records' is not positive, so a figure the activity does not
    have, or one the records cannot carry, leaves the records' own values as they are.
    """
    if activity_figure is None or records_figure is None:
        return 1.0
    if activity_figure == 0:
        return 0.0
    records = float(records_figure)
    if records <= 0 or activity_figure < 0:
        return 1.0
    return activity_figure / records


def _climbed(database: Database, activity_id: str, gain_m: float | None) -> dict[float, float]:
    """The climb from the start to each record, by its ``elapsed_s``, finishing on *gain_m*.

    Empty, so every point's counter is ``None``, when the activity carries no gain of its own,
    or when the records show no climb to give the gain a shape.

    A plain sum of every rise between neighbouring records is mostly the barometer's noise:
    measured over the author's 183 activities with a gain, it came to 3.3 times the watch's own
    figure at the median and 25 times at the worst (2026-12-23). So a rise counts only once the
    altitude stands :data:`CLIMB_THRESHOLD_M` above a reference height, which then moves up to it,
    and the reference follows a fall only once the fall reaches the same threshold. That brought
    the same activities to 1.22 times the watch's figure at the median (1.05 to 1.72 from the
    tenth to the ninetieth percentile). Scaled to the activity's figure, the counter then
    climbs where the athlete climbed rather than steadily with time.
    """
    if gain_m is None:
        return {}
    rows = database.query(
        "SELECT elapsed_s, altitude_m FROM activity_record WHERE activity_id = ?"
        " ORDER BY elapsed_s",
        [activity_id],
    )
    if gain_m == 0:
        return {float(elapsed): 0.0 for elapsed, _ in rows}
    climbed: list[tuple[float, float]] = []
    total = 0.0
    reference: float | None = None
    for elapsed, altitude in rows:
        if altitude is not None:
            height = float(altitude)
            if reference is None:
                reference = height
            elif height - reference >= CLIMB_THRESHOLD_M:
                total += height - reference
                reference = height
            elif reference - height >= CLIMB_THRESHOLD_M:
                reference = height
        climbed.append((float(elapsed), total))
    if total <= 0:
        return {}
    scale = gain_m / total
    return {elapsed: value * scale for elapsed, value in climbed}


def _scaled(value: Any, scale: float) -> float | None:
    return None if value is None else float(value) * scale
