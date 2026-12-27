"""What one stretch of one activity was: the figures behind selecting a range on a chart.

The browser never computes these. It holds at most about 2 000 points per series, and for a long
activity those are bucket means over buckets equal in sample count and unequal in duration, so any
average taken over what it drew would be wrong twice over. It sends the time range it selected and
this module reads the stored records.

The rules, each one the same as elsewhere in the application:

* **The range snaps to records.** The stretch runs from the first record at or after the start
  asked for to the last record at or before the end, and the answer says which records those were.
* **A record stands for the interval that ends at it**, so the stretch from record *a* to record *b*
  is the intervals ending at the records after *a* up to *b*. Two adjacent stretches therefore add
  up to the stretch that spans both, and a single record is no stretch at all.
* **A pause counts for nothing.** An interval longer than :data:`classify.MAX_SAMPLE_GAP_S` is a
  stopped watch or an auto-pause, and so is one at a standstill, which is
  :data:`classify.MIN_MOVING_SPEED_MPS` -- except in a swim, where a length can be slower than that
  and only a speed of nought is standing still. Such an interval is left out of the numerator and
  the denominator alike, exactly as moving time leaves it out.
* **Every mean is time-weighted.** Only 36.5% of the author's record intervals are one second; a
  plain mean of the samples would lean toward whatever the watch happened to sample densely.
* **Speed is distance over time**, both taken over the same kept intervals, never a mean of the
  speed samples, which differs from it whenever the sampling is uneven.
* **Altitude has no mean.** The stretch reports its gain and loss, counted with the hysteresis the
  route already uses (a plain sum of every rise is mostly the barometer's noise) and scaled by the
  same factor that brings the whole activity's climb to the watch's own figure, plus the altitude
  at either end.
* **Heart-rate zones are the athlete's own boundaries** from the file, read as the field's name
  says: a zone's boundary is its *high* boundary, so a reading on it belongs to the zone below.

Describes: this module. See ``docs/dev/api.md`` (``GET /api/activities/{id}/range``).
"""

from __future__ import annotations

from typing import Any

from ..db import Database
from .classify import MAX_SAMPLE_GAP_S, MIN_MOVING_SPEED_MPS
from .route import CLIMB_THRESHOLD_M

#: The furthest a stretch may reach, in seconds from the start: well past any recording a watch
#: can hold, and finite, so a request cannot ask for infinity or for a value that is not a number.
MAX_RANGE_S = 10_000_000.0

#: Sports in which a slow interval is still movement: a length of the pool can be swum at
#: 0.23 m/s, which the floor every other sport uses would read as a standstill.
SLOW_MOVING_SPORTS = frozenset({"swimming"})

#: Each series a mean is reported for, with the condition a sample must meet to count. A heart
#: rate of nought is a missing reading, not a pulse; a cadence or a power of nought is real -- the
#: pedals stopped while the bike rolled -- so it counts.
_MEANS: tuple[tuple[str, str], ...] = (
    ("hr_bpm", "hr_bpm > 0"),
    ("cadence_rpm", "cadence_rpm IS NOT NULL"),
    ("power_w", "power_w IS NOT NULL"),
    ("temperature_c", "temperature_c IS NOT NULL"),
)


def summarise(
    database: Database, activity_id: str, start_s: float, end_s: float
) -> dict[str, Any] | None:
    """The figures for the records of *activity_id* between *start_s* and *end_s*.

    ``None`` when there is no such activity. A stretch that holds fewer than two records has no
    interval in it, so every figure that needs one is ``None`` and ``record_count`` says why.
    """
    activity = database.query_one(
        "SELECT sport, start_time, elevation_gain_m FROM activity WHERE activity_id = ?",
        [activity_id],
    )
    if activity is None:
        return None
    sport, started_at, watch_gain = activity
    low, high = (start_s, end_s) if start_s <= end_s else (end_s, start_s)

    ends = database.query_one(
        "SELECT min(elapsed_s), max(elapsed_s), count(*) FROM activity_record "
        "WHERE activity_id = ? AND elapsed_s >= ? AND elapsed_s <= ?",
        [activity_id, low, high],
    )
    first, last, count = ends or (None, None, 0)
    answer: dict[str, Any] = {
        "activity_id": activity_id,
        "requested_start_s": float(low),
        "requested_end_s": float(high),
        "start_s": _float(first),
        "end_s": _float(last),
        "record_count": int(count or 0),
        "elapsed_s": None,
        "moving_s": None,
        "distance_m": None,
        "moving_distance_m": None,
        "avg_speed_mps": None,
        "avg_hr_bpm": None,
        "avg_cadence_rpm": None,
        "avg_power_w": None,
        "avg_temperature_c": None,
        "start_altitude_m": None,
        "end_altitude_m": None,
        "elevation_gain_m": None,
        "elevation_loss_m": None,
        "hr_zones": [],
        "lap_indexes": [],
    }
    if first is None or last is None or answer["record_count"] < 2:
        return answer

    floor = 0.0 if sport in SLOW_MOVING_SPORTS else MIN_MOVING_SPEED_MPS
    answer.update(_kept_intervals(database, activity_id, float(first), float(last), floor))
    answer.update(_altitude(database, activity_id, float(first), float(last), watch_gain))
    answer["hr_zones"] = _zones(database, activity_id, float(first), float(last), floor)
    answer["lap_indexes"] = _laps_touched(
        database, activity_id, started_at, float(first), float(last)
    )
    return answer


def _kept_intervals(
    database: Database, activity_id: str, first: float, last: float, floor: float
) -> dict[str, Any]:
    """Durations, distance, speed and the means, over the intervals ending in (first, last]."""
    sums = ", ".join(
        f"sum({column} * dt) FILTER (WHERE kept AND {condition}) AS {column}_dt, "
        f"sum(dt) FILTER (WHERE kept AND {condition}) AS {column}_s"
        for column, condition in _MEANS
    )
    row = database.query_dicts(
        f"""
        WITH ordered AS (
            SELECT elapsed_s, speed_mps, distance_m, hr_bpm, cadence_rpm, power_w, temperature_c,
                   elapsed_s - lag(elapsed_s) OVER (ORDER BY elapsed_s) AS dt,
                   distance_m - lag(distance_m) OVER (ORDER BY elapsed_s) AS step_m
            FROM activity_record
            WHERE activity_id = ? AND elapsed_s >= ? AND elapsed_s <= ?
        ),
        flagged AS (
            SELECT *, dt > 0 AND dt <= {MAX_SAMPLE_GAP_S}
                      AND (speed_mps IS NULL OR speed_mps > ? OR (? > 0 AND speed_mps >= ?))
                      AS kept
            FROM ordered WHERE dt IS NOT NULL
        )
        SELECT sum(dt) FILTER (WHERE kept) AS moving_s,
               sum(step_m) FILTER (WHERE kept AND step_m IS NOT NULL) AS moving_distance_m,
               sum(dt) FILTER (WHERE kept AND step_m IS NOT NULL) AS distance_s,
               {sums}
        FROM flagged
        """,  # noqa: S608 - module constants and fixed column names only
        [activity_id, first, last, floor, floor, floor],
    )[0]
    distance = database.query_one(
        """
        SELECT arg_max(distance_m, elapsed_s) - arg_min(distance_m, elapsed_s)
        FROM activity_record
        WHERE activity_id = ? AND elapsed_s >= ? AND elapsed_s <= ? AND distance_m IS NOT NULL
        """,
        [activity_id, first, last],
    )
    moving = float(row["moving_s"] or 0.0)
    moving_distance = row["moving_distance_m"]
    distance_s = float(row["distance_s"] or 0.0)
    figures: dict[str, Any] = {
        "elapsed_s": last - first,
        "moving_s": moving,
        "distance_m": _float(distance[0]) if distance else None,
        "moving_distance_m": _float(moving_distance),
        # Over the intervals that carried a distance, so a stretch where the watch wrote none is
        # not counted as time spent covering nothing.
        "avg_speed_mps": (
            float(moving_distance) / distance_s
            if moving_distance is not None and distance_s > 0
            else None
        ),
    }
    for column, _ in _MEANS:
        weight = row[f"{column}_s"]
        total = row[f"{column}_dt"]
        figures[f"avg_{column}"] = (
            float(total) / float(weight) if weight and total is not None else None
        )
    return figures


def _altitude(
    database: Database, activity_id: str, first: float, last: float, watch_gain: Any
) -> dict[str, Any]:
    """Altitude at either end, and the climb and the descent in between.

    One walk over the whole activity's altitudes, with the route's hysteresis. It has to start at
    the activity's first record, not the stretch's: where the reference height stands when the
    stretch begins depends on everything before it, and a stretch summed from a fresh reference
    would not add up with the one before it. The same walk gives the whole activity's climb,
    which sets the factor that brings it to the watch's own figure.

    That factor is the climb's, and it is applied to the descent only when it exists. A watch
    that wrote a climb of nought is trusted, as the route's counter trusts it: on the author's
    data the one such activity spans 1.4 m. But nought is no factor, so the descent is then left
    as the hysteresis counted it -- an activity that only went down, a walk off a hill after a
    lift up, keeps its descent instead of losing it to a multiplication by zero.
    """
    rows = database.query(
        "SELECT elapsed_s, altitude_m FROM activity_record WHERE activity_id = ? "
        "ORDER BY elapsed_s",
        [activity_id],
    )
    climbed = descended = 0.0
    reference: float | None = None
    at_first: tuple[float, float] | None = None
    at_last: tuple[float, float] | None = None
    start_altitude: float | None = None
    end_altitude: float | None = None
    for elapsed, altitude in rows:
        moment = float(elapsed)
        if altitude is not None:
            height = float(altitude)
            if reference is None:
                reference = height
            elif height - reference >= CLIMB_THRESHOLD_M:
                climbed += height - reference
                reference = height
            elif reference - height >= CLIMB_THRESHOLD_M:
                descended += reference - height
                reference = height
            if first <= moment <= last:
                if start_altitude is None:
                    start_altitude = height
                end_altitude = height
        if at_first is None and moment >= first:
            at_first = (climbed, descended)
        if moment <= last:
            at_last = (climbed, descended)
    if reference is None or at_first is None or at_last is None:
        return {}
    gain = at_last[0] - at_first[0]
    loss = at_last[1] - at_first[1]
    if watch_gain is not None and float(watch_gain) == 0:
        gain_scale, loss_scale = 0.0, 1.0
    elif watch_gain is not None and climbed > 0:
        gain_scale = loss_scale = float(watch_gain) / climbed
    else:
        gain_scale = loss_scale = 1.0
    return {
        "start_altitude_m": start_altitude,
        "end_altitude_m": end_altitude,
        "elevation_gain_m": gain * gain_scale,
        "elevation_loss_m": loss * loss_scale,
    }


def _zones(
    database: Database, activity_id: str, first: float, last: float, floor: float
) -> list[dict[str, Any]]:
    """Time in each of the activity's own zones over the kept intervals of the stretch."""
    zones = database.query_dicts(
        "SELECT zone_index, lower_bpm, upper_bpm FROM activity_hr_zone "
        "WHERE activity_id = ? ORDER BY zone_index",
        [activity_id],
    )
    if not zones:
        return []
    rows = database.query(
        f"""
        WITH ordered AS (
            SELECT hr_bpm, speed_mps,
                   elapsed_s - lag(elapsed_s) OVER (ORDER BY elapsed_s) AS dt
            FROM activity_record
            WHERE activity_id = ? AND elapsed_s >= ? AND elapsed_s <= ?
        )
        SELECT hr_bpm, dt FROM ordered
        WHERE dt > 0 AND dt <= {MAX_SAMPLE_GAP_S} AND hr_bpm > 0
          AND (speed_mps IS NULL OR speed_mps > ? OR (? > 0 AND speed_mps >= ?))
        """,  # noqa: S608 - a module constant only
        [activity_id, first, last, floor, floor, floor],
    )
    seconds = [0.0] * len(zones)
    for hr, dt in rows:
        seconds[_zone_of(zones, float(hr))] += float(dt)
    return [
        {
            "zone_index": zone["zone_index"],
            "lower_bpm": zone["lower_bpm"],
            "upper_bpm": zone["upper_bpm"],
            "duration_s": seconds[index],
        }
        for index, zone in enumerate(zones)
    ]


def _zone_of(zones: list[dict[str, Any]], hr: float) -> int:
    """The position in *zones* of the first zone whose high boundary *hr* does not exceed."""
    for index, zone in enumerate(zones):
        upper = zone["upper_bpm"]
        if upper is None or hr <= upper:
            return index
    return len(zones) - 1


def _laps_touched(
    database: Database, activity_id: str, started_at: Any, first: float, last: float
) -> list[int]:
    """The laps whose span shares some time with the stretch, not merely an instant.

    A lap runs from its own start to the next lap's start, and the last one to the last record:
    its ``duration_s`` is timer time, which a pause shortens, so it cannot place the lap's end. A
    stretch that ends on the second the next lap starts has not touched that lap.
    """
    if started_at is None:
        return []
    laps = database.query(
        """
        SELECT lap_index, epoch(start_time) - epoch(?::TIMESTAMPTZ) AS offset_s
        FROM activity_lap WHERE activity_id = ? AND start_time IS NOT NULL
        ORDER BY lap_index
        """,
        [started_at, activity_id],
    )
    if not laps:
        return []
    final = database.query_one(
        "SELECT max(elapsed_s) FROM activity_record WHERE activity_id = ?", [activity_id]
    )
    touched = []
    for position, (lap_index, offset) in enumerate(laps):
        begins = float(offset)
        ends = (
            float(laps[position + 1][1])
            if position + 1 < len(laps)
            else float(final[0] if final and final[0] is not None else begins)
        )
        if begins < last and ends > first:
            touched.append(int(lap_index))
    return touched


def _float(value: Any) -> float | None:
    return None if value is None else float(value)
