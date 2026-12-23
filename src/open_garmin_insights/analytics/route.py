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
    """
    exists = database.query_one("SELECT 1 FROM activity WHERE activity_id = ?", [activity_id])
    if exists is None:
        return None
    radius = max(0.0, float(privacy_radius_m))
    far_from_start = _distance_sql("lat", "lon", "lat0", "lon0")
    far_from_end = _distance_sql("lat", "lon", "lat1", "lon1")
    judged = f"""
        WITH positioned AS (
            SELECT elapsed_s, latitude AS lat, longitude AS lon, altitude_m, distance_m
            FROM activity_record
            WHERE activity_id = ? AND latitude IS NOT NULL AND longitude IS NOT NULL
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
               (SELECT count(DISTINCT segment) FROM kept)
        """,
        parameters,
    )
    positioned, hidden, kept, segments = (
        (int(value) for value in counts) if counts else (0, 0, 0, 0)
    )
    step = max(1, math.ceil(kept / max(1, points)))
    rows = (
        database.query_dicts(
            judged  # noqa: S608 - the constant text above
            + """
            SELECT elapsed_s, lat, lon, altitude_m, distance_m, segment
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
            "distance_m": [_float(row["distance_m"]) for row in rows],
            "segment": [int(row["segment"]) for row in rows],
        },
    }


def _float(value: Any) -> float | None:
    return None if value is None else float(value)
