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

**The hidden circle is not centred on the end it hides** (ADR 0030). Centred there, every point
where a drawn track begins lies exactly one radius from the front door, so a few shared videos
are enough to draw that circle and read off its middle. The circle is therefore moved by a shift
of at most half the radius and made larger by the same half, so everything within the radius of
the end is still hidden, whichever way it moved. The shift comes from a secret kept in the
database (:func:`privacy_key`) and from the place, never from the activity: activities that start
at the same door get the same shift, so their circles agree and averaging many of them leads back
to the shifted middle, not to the door. Between nearby places the shift changes smoothly, so a
door that happens to sit on a face of the grid the shift is drawn on is not special either.

Positions leave this module for one reader, the route endpoint, and for nothing else: no MCP
tool returns them, so an assistant or an external client never receives a coordinate. Neither
the shift nor the middle of a circle leaves it at all.

Describes: this module. See ``docs/dev/api.md``, ADR 0027 and ADR 0030.
"""

from __future__ import annotations

import bisect
import hashlib
import hmac
import itertools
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

#: How far the hidden circle's middle may be moved from the end it hides, as a share of the
#: radius. The circle grows by the same share, so the hidden area reaches ``1 + SHIFT_SHARE``
#: radii from its middle and never less than one radius from the end.
SHIFT_SHARE = 0.5

#: The edge, in metres, of the cubes of the grid the shift is drawn on. The grid is laid in
#: Earth-centred coordinates rather than in degrees, so a cell is the same size at the equator,
#: in the far north and across the antimeridian. Two things pull against each other here, both
#: measured on synthetic runs (ADR 0030): one door's starts scatter by 44 m in nine cases out of
#: ten and 100 m at most on the author's 184 activities, and across that the shift must barely
#: move, or their middles would scatter round the door; but a place the viewer knows nearby must
#: tell them as little as possible about the door's shift. At 200 m, a known place 300 m away
#: tells them almost nothing and one 100 m away still a good deal.
SHIFT_CELL_M = 200.0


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


def privacy_key(database: Database) -> bytes:
    """The secret the shifts are drawn from: made with the database (``db.initialise``), kept.

    Never replaced: a new key would move every circle to a new, unrelated place, and a viewer who
    had videos from before and after could overlap the two. It travels in the backup for the same
    reason, a restore of a backup without one keeps the key in use, and it is kept out of the
    plain export and out of ``query_sql``. A database opened without ``initialise`` gets one here.
    """
    row = database.query_one("SELECT key FROM privacy_key WHERE id = 1")
    if row is None:
        database.seed_privacy_key()
        row = database.query_one("SELECT key FROM privacy_key WHERE id = 1")
    assert row is not None
    return bytes(row[0])


def _node(key: bytes, radius_mm: int, x: int, y: int, z: int) -> tuple[float, float]:
    """Two independent standard normal numbers for one grid node, from the key alone.

    The radius is part of what is hashed, so a different radius gives an unrelated shift. Scaling
    one shift with the radius instead would let two videos made at two radii be solved for the
    door exactly.
    """
    digest = hmac.new(key, f"route-shift:{radius_mm}:{x}:{y}:{z}".encode(), hashlib.sha256).digest()
    uniform = (int.from_bytes(digest[:8], "big") + 1) / 2.0**64  # (0, 1]
    turn = int.from_bytes(digest[8:16], "big") / 2.0**64  # [0, 1)
    length = math.sqrt(-2.0 * math.log(uniform))
    return length * math.cos(2 * math.pi * turn), length * math.sin(2 * math.pi * turn)


def shift_m(key: bytes, radius_m: float, latitude: float, longitude: float) -> tuple[float, float]:
    """How far, north and east in metres, the circle hiding this place moves off it.

    The place is put in Earth-centred coordinates, in cells of :data:`SHIFT_CELL_M`. The eight
    nodes of its cell each give a normal pair; they are blended trilinearly and divided by the
    root of the summed squared weights, which leaves the blend a standard normal pair at every
    place while letting it change smoothly from one place to the next. Its length is then mapped
    so the shift is spread evenly over the disc of ``SHIFT_SHARE`` radii: a viewer who has found
    the middle of the circle learns from it only that the door is somewhere in that disc, every
    part of it as likely as any other.
    """
    phi, lam = math.radians(latitude), math.radians(longitude)
    scale = EARTH_RADIUS_M / SHIFT_CELL_M
    position = (
        scale * math.cos(phi) * math.cos(lam),
        scale * math.cos(phi) * math.sin(lam),
        scale * math.sin(phi),
    )
    corner = [math.floor(axis) for axis in position]
    along = [axis - low for axis, low in zip(position, corner, strict=True)]
    radius_mm = round(radius_m * 1000)
    north = east = squares = 0.0
    for step in itertools.product((0, 1), repeat=3):
        weight = math.prod(part if up else 1.0 - part for part, up in zip(along, step, strict=True))
        node_north, node_east = _node(
            key, radius_mm, *(low + up for low, up in zip(corner, step, strict=True))
        )
        north += weight * node_north
        east += weight * node_east
        squares += weight * weight
    spread = math.sqrt(squares)
    north, east = north / spread, east / spread
    squared = north * north + east * east
    if squared == 0.0:
        return 0.0, 0.0
    # For a standard normal pair, 1 - exp(-|u|^2 / 2) is uniform on [0, 1); its square root is
    # the distance from the middle of a unit disc of a point spread evenly over it.
    length = radius_m * SHIFT_SHARE * math.sqrt(-math.expm1(-squared / 2.0))
    norm = math.sqrt(squared)
    return length * north / norm, length * east / norm


def _moved(latitude: float, longitude: float, north_m: float, east_m: float) -> tuple[float, float]:
    """The position *north_m* and *east_m* away along a great circle, so the distance is exact."""
    distance = math.hypot(north_m, east_m)
    if distance == 0.0:
        return latitude, longitude
    bearing = math.atan2(east_m, north_m)
    angle = distance / EARTH_RADIUS_M
    phi = math.radians(latitude)
    moved_phi = math.asin(
        math.sin(phi) * math.cos(angle) + math.cos(phi) * math.sin(angle) * math.cos(bearing)
    )
    moved_lambda = math.radians(longitude) + math.atan2(
        math.sin(bearing) * math.sin(angle) * math.cos(phi),
        math.cos(angle) - math.sin(phi) * math.sin(moved_phi),
    )
    return math.degrees(moved_phi), (math.degrees(moved_lambda) + 540.0) % 360.0 - 180.0


def hidden_middle(
    key: bytes, radius_m: float, latitude: float, longitude: float
) -> tuple[float, float]:
    """The middle of the circle that hides the end at *latitude*, *longitude*."""
    north, east = shift_m(key, radius_m, latitude, longitude)
    return _moved(latitude, longitude, north, east)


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

    ``distance_m``, ``moving_s`` and ``ascent_m`` are what a counter on a video shows at each
    point (ADR 0028). **When the radius hides anything, they count the drawn stretches only**
    (the owner's decision of 2026-12-24, ADR 0030): each starts at zero on the first drawn point,
    adds nothing across a hidden gap, and ``totals`` are the drawn stretches' sums, so neither a
    counter nor a total says how long a hidden stretch was. ``elapsed_s`` then counts the drawn
    stretches' time the same way. With the radius off, nothing is hidden and they count from the
    start of the activity, over every record, finishing on the activity's own figures.

    Moving follows the session types' rule: an interval of at most :data:`MAX_SAMPLE_GAP_S` at
    no less than :data:`MIN_MOVING_SPEED_MPS`. Climb counts a rise only once it reaches
    :data:`CLIMB_THRESHOLD_M` (see :func:`_climbed`). Distance, moving time and climb are each
    scaled by the activity's own figure over the records' figure for the whole activity, so the
    watch's totals, not the records' sums, set the scale; between points their shape is the
    records'. An activity with no elevation gain of its own gets no climb counter at all: the
    records alone are not trusted to say how much was climbed.
    """
    activity = database.query_one(
        "SELECT distance_m, moving_duration_s, elevation_gain_m, avg_speed_mps FROM activity"
        " WHERE activity_id = ?",
        [activity_id],
    )
    if activity is None:
        return None
    radius = max(0.0, float(privacy_radius_m))
    ends = database.query_one(
        "SELECT arg_min(latitude, elapsed_s), arg_min(longitude, elapsed_s), "
        "arg_max(latitude, elapsed_s), arg_max(longitude, elapsed_s) FROM activity_record "
        "WHERE activity_id = ? AND latitude IS NOT NULL AND longitude IS NOT NULL",
        [activity_id],
    )
    middles: list[float | None] = list(ends) if ends else [None] * 4
    reach = radius
    if radius > 0 and ends and None not in ends:
        key = privacy_key(database)
        middles = [
            *hidden_middle(key, radius, float(ends[0]), float(ends[1])),
            *hidden_middle(key, radius, float(ends[2]), float(ends[3])),
        ]
        reach = radius * (1 + SHIFT_SHARE)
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
            SELECT ?::DOUBLE AS lat0, ?::DOUBLE AS lon0, ?::DOUBLE AS lat1, ?::DOUBLE AS lon1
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
        ),
        spans AS (
            SELECT segment,
                   min(elapsed_s) AS elapsed_from, max(elapsed_s) AS elapsed_to,
                   min(distance_m) AS distance_from, max(distance_m) - min(distance_m) AS distance,
                   min(moving_raw) AS moving_from, max(moving_raw) - min(moving_raw) AS moving
            FROM kept
            GROUP BY segment
        ),
        before AS (
            SELECT spans.*,
                   coalesce(sum(distance) OVER earlier, 0) AS distance_before,
                   coalesce(sum(moving) OVER earlier, 0) AS moving_before,
                   coalesce(sum(elapsed_to - elapsed_from) OVER earlier, 0) AS elapsed_before
            FROM spans
            WINDOW earlier AS (ORDER BY segment ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
        ),
        shown AS (
            SELECT kept.*,
                   before.distance_before + kept.distance_m - before.distance_from
                       AS distance_shown,
                   before.moving_before + kept.moving_raw - before.moving_from AS moving_shown,
                   before.elapsed_before + kept.elapsed_s - before.elapsed_from AS elapsed_shown
            FROM kept JOIN before USING (segment)
        )
    """  # noqa: S608 - module constants and fixed column names only; values are parameters
    parameters: list[Any] = [activity_id, *middles, reach, reach]
    counts = database.query_one(
        judged  # noqa: S608 - the constant text above
        + """
        SELECT (SELECT count(*) FROM judged),
               (SELECT count(*) FROM judged WHERE hidden),
               (SELECT count(*) FROM kept),
               (SELECT count(DISTINCT segment) FROM kept),
               (SELECT max(distance_m) FROM progressed),
               (SELECT max(moving_raw) FROM progressed),
               (SELECT sum(distance) FROM spans),
               (SELECT sum(moving) FROM spans)
        """,
        parameters,
    )
    positioned, hidden, kept, segments = (
        (int(value) for value in counts[:4]) if counts else (0, 0, 0, 0)
    )
    last_distance, last_moving, drawn_distance, drawn_moving = (
        counts[4:] if counts else (None, None, None, None)
    )
    drawn_only = hidden > 0
    total_distance, total_moving, total_ascent, average_speed = (
        _float(value) for value in activity
    )
    scale_distance = _scale(total_distance, last_distance)
    scale_moving = _scale(total_moving, last_moving)
    climbed = _climbed(database, activity_id, total_ascent)
    step = max(1, math.ceil(kept / max(1, points)))
    distance_column, moving_column, elapsed_column = (
        ("distance_shown", "moving_shown", "elapsed_shown")
        if drawn_only
        else ("distance_m", "moving_raw", "elapsed_s")
    )
    rows = (
        database.query_dicts(
            judged  # noqa: S608 - the constant text above
            + """
            SELECT elapsed_s, lat, lon, altitude_m, segment,
                   distance_m, moving_raw, distance_shown, moving_shown, elapsed_shown
            FROM shown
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
    if drawn_only:
        spans = database.query(
            judged  # noqa: S608 - the constant text above
            + "SELECT segment, elapsed_from, elapsed_to FROM spans ORDER BY segment",
            parameters,
        )
        climbed, drawn_ascent = _climbed_on(climbed, spans)
        totals = {
            "distance_m": _scaled(drawn_distance, scale_distance),
            "moving_s": _scaled(drawn_moving, scale_moving),
            "ascent_m": drawn_ascent,
        }
        average_speed = (
            totals["distance_m"] / totals["moving_s"]
            if totals["distance_m"] and totals["moving_s"]
            else None
        )
    else:
        totals = {
            "distance_m": total_distance if total_distance is not None else _float(last_distance),
            "moving_s": total_moving if total_moving is not None else _float(last_moving),
            "ascent_m": total_ascent,
        }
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
            "elapsed_s": [float(row[elapsed_column]) for row in rows],
            "altitude_m": [_float(row["altitude_m"]) for row in rows],
            "distance_m": [_scaled(row[distance_column], scale_distance) for row in rows],
            "moving_s": [_scaled(row[moving_column], scale_moving) for row in rows],
            "ascent_m": [climbed.get(float(row["elapsed_s"])) for row in rows],
            "segment": [int(row["segment"]) for row in rows],
        },
        "totals": {**totals, "avg_speed_mps": average_speed},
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


def _climbed_on(
    climbed: dict[float, float], spans: list[tuple[Any, ...]]
) -> tuple[dict[float, float], float | None]:
    """The climb counted over the drawn stretches only, and its total.

    *climbed* is the climb from the start to every record (:func:`_climbed`), *spans* each drawn
    stretch's segment and first and last ``elapsed_s``, in order. A record's new figure is the
    climb on the stretches before its own plus the climb since its own stretch began, so nothing
    climbed inside the radius is counted. Records before the first stretch get none; they are
    hidden. Empty and ``None`` when there is no climb counter at all.
    """
    if not climbed or not spans:
        return {}, None
    beginnings: list[float] = []
    bases: list[tuple[float, float]] = []
    before = 0.0
    for _, elapsed_from, elapsed_to in spans:
        start = climbed.get(float(elapsed_from), 0.0)
        beginnings.append(float(elapsed_from))
        bases.append((start, before))
        before += climbed.get(float(elapsed_to), start) - start
    shown: dict[float, float] = {}
    for elapsed, value in climbed.items():
        index = bisect.bisect_right(beginnings, elapsed) - 1
        if index >= 0:
            start, earlier = bases[index]
            shown[elapsed] = earlier + value - start
    return shown, before


def _scaled(value: Any, scale: float) -> float | None:
    return None if value is None else float(value) * scale
