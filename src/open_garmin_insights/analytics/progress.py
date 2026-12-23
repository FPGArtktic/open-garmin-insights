"""Progress inside one session type, with a metric that suits the type.

A single line through every run is meaningless: an easy run and an interval session differ by
design, not by form. So a trend here is always drawn inside **one sport and one session type**
(``classify.py``), over sessions comparable within it, and every answer states its basis: the
type, the dates, how many sessions, and what was held constant.

The metric depends on the type, as the brief sets out:

* ``easy``, ``long``, ``recovery`` -- **efficiency** (metres per heartbeat, or watts per beat per
  minute with a power meter) and **decoupling** (how much efficiency fell from the first half of
  the moving time to the second). Rising efficiency at an equal heart rate is the clearest
  aerobic progress signal there is, and it needs no maximal effort.
* ``tempo``, ``threshold`` -- **block efficiency**: the pace or power held through the longest
  sustained block, per heartbeat.
* ``intervals``, ``sprint`` -- **work rate**, the mean speed or power of the work segments, in a
  series of its own for each length of rep, because 8x400 m and 5x1000 m are not one series; and
  **heart-rate recovery**, the drop in the 60 seconds after a rep.
* ``race`` -- **race time**, scaled to the matched distance, in a series of its own per distance.

Every figure is computed here from ``activity_record`` and the thresholds the classification
stored with the session, so a session the athlete typed by hand is measured exactly as one the
rules typed. A session that cannot be measured is **listed with the reason**, never dropped.

Three rules hold for every trend:

* **Below** :data:`MIN_SESSIONS_FOR_A_TREND` **no line is drawn**, and the answer says how many
  there are and how many are needed. The sessions are always returned, so the reader sees what
  was measured; what is withheld is the claim about direction.
* **The fit is Theil-Sen** (``trend.theil_sen``), so one bad day does not swing it.
* **Confounders are shown, not hidden**: each session carries its climbing per kilometre and
  whether it was indoors, and indoor and outdoor sessions never share a line. An outdoor run
  also carries its **grade-adjusted speed** beside its moving speed (``grade.py``, Minetti's
  curve): what the same effort would have covered on the level. It is shown, never fitted.
  On the water no line is drawn from anything speed-derived at all: current and wind move a
  boat more than form does, and on the author's own paddles the change in efficiency followed
  the change in speed at r = -0.86. Heart-rate recovery is the one paddling figure that may
  carry a line.

Describes: this module. See ``docs/adr/0025-progress.md`` and ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import bisect
import math
import statistics
from datetime import date, timedelta
from typing import Any

import duckdb

from ..db import Database
from . import classify, grade
from .trend import theil_sen

#: Below this many comparable sessions in a series no line is drawn.
#:
#: The line is the median of the pairwise slopes, so it holds while the pairs between good
#: sessions are the majority. With seven sessions and one bad one -- a cold, a hot afternoon --
#: 15 of the 21 pairs are clean, which is the brief's "one bad day does not swing it". Two bad
#: sessions in seven leave 10 clean pairs of 21, a minority, and *can* move it; that takes eight
#: (15 of 28). Seven is kept because it is the brief's rule and the same minimum the daily
#: trends use (``trend.MINIMUM_DAYS_FOR_A_TREND``), so the two screens do not disagree about
#: when a line is worth drawing.
MIN_SESSIONS_FOR_A_TREND = 7

#: Without dates, the window is the year that ends at the newest session of the type. Anchored to
#: the data rather than to today, so a year off does not empty the chart and a test does not
#: change its answer with the calendar.
DEFAULT_WINDOW_DAYS = 365

#: Heart-rate recovery: the drop over this many seconds after a rep ends.
HR_RECOVERY_S = 60.0
#: The peak a recovery is measured from: the highest heart rate from this long before a rep's end
#: to :data:`HR_SAMPLE_TOLERANCE_S` after it. A rep's end is where the smoothed speed crossed the
#: threshold, a couple of seconds either side of the real one, and the heart peaks at the end of
#: the effort; reading the single sample at the boundary would move the figure by several beats.
HR_PEAK_BEFORE_S = 10.0
#: How far from the exact second a sample may be and still count as that second's heart rate.
HR_SAMPLE_TOLERANCE_S = 5.0
#: A session's recovery figure needs at least this many reps with a full minute after them.
MIN_RECOVERY_REPS = 2

#: Below this share of moving time with both a heart rate and the measure, no efficiency.
MIN_PAIRED_SHARE = 0.5

#: Rep lengths a series is matched on: distance for a speed sport, duration for power.
#: A rep within :data:`MATCH_TOLERANCE` of a rung belongs to it; any other is matched with reps of
#: its own length rounded to two significant figures.
REP_DISTANCES_M = (100, 150, 200, 300, 400, 500, 600, 800, 1000, 1200, 1500, 2000, 3000, 5000)
REP_DURATIONS_S = (15, 30, 60, 120, 180, 240, 300, 480, 600, 900, 1200, 1800)
#: Race distances, the mile among them; any other race is matched on its own whole kilometres.
RACE_DISTANCES_M = (1609.344, 3000.0, 5000.0, 10000.0, 15000.0, 21097.5, 42195.0)
MATCH_TOLERANCE = 0.15
RACE_TOLERANCE = 0.05

#: Sports whose speed says more about the water than about the athlete.
ON_THE_WATER = frozenset({"kayaking", "paddling", "stand_up_paddleboarding"})

#: Each metric, the types it is measured for, and which way is better.
METRICS: dict[str, dict[str, Any]] = {
    "efficiency": {"types": ("easy", "long", "recovery"), "better": "higher"},
    "decoupling": {"types": ("easy", "long", "recovery"), "better": "lower"},
    "block_efficiency": {"types": ("tempo", "threshold"), "better": "higher"},
    "work_rate": {"types": ("intervals", "sprint"), "better": "higher"},
    "hr_recovery": {"types": ("intervals", "sprint"), "better": "higher"},
    "race_time": {"types": ("race",), "better": "lower"},
}

#: Metrics with no speed in them: the only ones that may carry a line on the water.
HEART_ONLY = frozenset({"hr_recovery"})

#: Why a session of the type could not be measured. Every reason the code below gives is one of
#: these, the API declares exactly these, and each has a sentence in both languages; a test reads
#: all four and fails on any difference, so a new reason cannot reach the screen as a raw key.
EXCLUSION_REASONS = (
    "too_little_heart_rate",
    "no_threshold",
    "no_sustained_block",
    "segments_need_speed_or_power",
    "no_work_segments",
    "too_few_recoveries",
    "no_distance",
)

PROGRESS_CODES = (
    "sport_not_typed",
    "session_type_unknown",
    "session_type_not_comparable",
    "metric_not_for_type",
    "date_range_invalid",
)


class ProgressError(ValueError):
    """A request that cannot be answered, with a code the interface translates."""

    def __init__(self, code: str, status: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def metrics_for(session_type: str) -> list[str]:
    """The metrics measured for *session_type*, in the order the interface offers them."""
    return [name for name, metric in METRICS.items() if session_type in metric["types"]]


# -- the sessions ----------------------------------------------------------------------------

_SESSIONS = """
    SELECT a.activity_id, a.local_date, a.name, a.sub_sport, a.distance_m, a.duration_s,
           a.moving_duration_s, a.elevation_gain_m,
           t.override_type IS NOT NULL AS overridden, t.features, t.thresholds
    FROM activity_session_type t JOIN activity a ON a.activity_id = t.activity_id
    WHERE a.sport = ? AND coalesce(t.override_type, t.session_type) = ?
      AND a.local_date >= ? AND a.local_date <= ?
    ORDER BY a.start_time, a.activity_id
"""


def _window(
    database: Database, sport: str, session_type: str, since: date | None, until: date | None
) -> tuple[date | None, date | None]:
    if since is not None and until is not None and since > until:
        raise ProgressError("date_range_invalid")
    if until is None:
        row = database.query_one(
            "SELECT max(a.local_date) FROM activity_session_type t "
            "JOIN activity a ON a.activity_id = t.activity_id "
            "WHERE a.sport = ? AND coalesce(t.override_type, t.session_type) = ? "
            "AND a.local_date >= coalesce(?, DATE '0001-01-01')",
            [sport, session_type, since],
        )
        until = row[0] if row and row[0] is not None else None
        if until is None:
            return since, None
    if since is None:
        since = until - timedelta(days=DEFAULT_WINDOW_DAYS - 1)
    return since, until


def _confounders(row: dict[str, Any], graded: dict[str, Any] | None = None) -> dict[str, Any]:
    """What differs between sessions besides form. Every key is always present.

    ``speed_mps`` and ``grade_adjusted_speed_mps`` are both over the same moving samples, so the
    two can be read against each other; both are ``None`` where no grade adjustment applies -- a
    sport the curve was not measured for, an indoor session, or too little altitude.
    """
    distance = row["distance_m"]
    gain = row["elevation_gain_m"]
    indoor = (row["sub_sport"] or "") in classify.INDOOR_SUB_SPORTS
    usable = graded if graded is not None and not indoor else None
    return {
        "elevation_gain_per_km_m": (
            round(gain / (distance / 1000.0), 1) if gain is not None and distance else None
        ),
        "indoor": indoor,
        "speed_mps": _rounded(usable["speed_mps"]) if usable else None,
        "grade_adjusted_speed_mps": (
            _rounded(usable["grade_adjusted_speed_mps"]) if usable else None
        ),
    }


# -- efficiency and decoupling, for every session at once -------------------------------------


def _paired(cursor: duckdb.DuckDBPyConnection, ids: list[str]) -> dict[str, dict[str, float]]:
    """Per session, the moving samples that carry a heart rate beside speed and beside power.

    Time-weighted, as everywhere: a sample counts for the interval that ends at it, and a pause
    longer than ``classify.MAX_SAMPLE_GAP_S`` counts for nothing. Halves are halves of the moving
    time, not of the elapsed time, so a stop at the turn does not move the split.
    """
    if not ids:
        return {}
    sums = []
    for measure, value, present in (
        ("speed", "speed_mps", "speed_mps IS NOT NULL"),
        ("power", "power_w", "power_w > 0"),
    ):
        for half, where in (
            ("all", "true"),
            ("first", "t <= total / 2"),
            ("second", "t > total / 2"),
        ):
            paired = f"hr_bpm > 0 AND {present} AND {where}"
            sums.append(f"sum(dt) FILTER (WHERE {paired}) AS {measure}_{half}_s")
            sums.append(f"sum({value} * dt) FILTER (WHERE {paired}) AS {measure}_{half}_v")
            sums.append(f"sum(hr_bpm * dt) FILTER (WHERE {paired}) AS {measure}_{half}_hr")
    cursor_rows = cursor.execute(
        f"""
        WITH moving AS ({classify._moving_samples_sql("?")}),
        timed AS (
            SELECT *, sum(dt) OVER (PARTITION BY activity_id ORDER BY elapsed_s) AS t,
                      sum(dt) OVER (PARTITION BY activity_id) AS total
            FROM moving
        )
        SELECT activity_id, max(total) AS moving_s, {", ".join(sums)}
        FROM timed GROUP BY activity_id
        """,  # noqa: S608 - module constants and fixed column names only
        [ids],
    )
    columns = [column[0] for column in cursor_rows.description or []]
    return {
        row[0]: {
            name: float(value or 0.0) for name, value in zip(columns[1:], row[1:], strict=True)
        }
        for row in cursor_rows.fetchall()
    }


def _efficiency(sums: dict[str, float], measure: str, half: str) -> float | None:
    seconds = sums.get(f"{measure}_{half}_s", 0.0)
    heart = sums.get(f"{measure}_{half}_hr", 0.0)
    if not seconds or not heart:
        return None
    ratio = sums[f"{measure}_{half}_v"] / heart
    # Speed is m/s and the heart rate beats per minute, so 60 * v / hr is metres per beat.
    return ratio * 60.0 if measure == "speed" else ratio


def _measure_of(sport: str, sums: dict[str, float]) -> str:
    """Power for a ride that has it for half its moving time, speed for everything else."""
    moving = sums.get("moving_s", 0.0)
    if sport == "cycling" and moving and sums.get("power_all_s", 0.0) / moving >= MIN_PAIRED_SHARE:
        return "power"
    return "speed"


# -- blocks and work segments, one session at a time ------------------------------------------


def _intensity(row: dict[str, Any], sport: str) -> str:
    return (row["features"] or {}).get("intensity") or classify.INTENSITY_BY_SPORT[sport]


def _hot(
    cursor: duckdb.DuckDBPyConnection, activity_id: str, column: str, level: float, gap_s: float
) -> list[dict[str, Any]]:
    stretches = classify._stretches(cursor, activity_id, column, level)
    return classify._merge(stretches, gap_s)


def _block(cursor: duckdb.DuckDBPyConnection, row: dict[str, Any], sport: str, session_type: str):
    level_name = "faster" if session_type == "threshold" else "fast"
    level = (row["thresholds"] or {}).get(level_name)
    if level is None:
        return None, "no_threshold"
    intensity = _intensity(row, sport)
    stretches = _hot(
        cursor, row["activity_id"], classify._COLUMN[intensity], level, classify.BLOCK_MERGE_GAP_S
    )
    held = [s for s in stretches if s["hot"] and s["duration_s"] > 0]
    longest = max(held, key=lambda s: s["duration_s"], default=None)
    minimum = (
        classify.THRESHOLD_MIN_BLOCK_S
        if session_type == "threshold"
        else classify.TEMPO_MIN_BLOCK_S
    )
    if longest is None or longest["duration_s"] < minimum:
        return None, "no_sustained_block"
    if longest["mean_hr_bpm"] is None:
        return None, "too_little_heart_rate"
    return longest, None


def _work(cursor: duckdb.DuckDBPyConnection, row: dict[str, Any], sport: str):
    intensity = _intensity(row, sport)
    if intensity == "heart_rate":
        # Heart rate lags a rep by most of a minute, so it smears a set into one block. The
        # rules never find segments in it either.
        return None, "segments_need_speed_or_power"
    level = (row["thresholds"] or {}).get("fast")
    if level is None:
        return None, "no_threshold"
    stretches = _hot(
        cursor, row["activity_id"], classify._COLUMN[intensity], level, classify.WORK_MERGE_GAP_S
    )
    work = [s for s in stretches if s["hot"] and s["duration_s"] >= classify.WORK_MIN_S]
    if len(work) < classify.INTERVALS_MIN_SEGMENTS:
        return None, "no_work_segments"
    return {"intensity": intensity, "segments": work}, None


def _heart_rates(cursor: duckdb.DuckDBPyConnection, activity_id: str) -> tuple[list, list]:
    rows = cursor.execute(
        "SELECT elapsed_s, hr_bpm FROM activity_record "
        "WHERE activity_id = ? AND hr_bpm > 0 ORDER BY elapsed_s",
        [activity_id],
    ).fetchall()
    return [float(row[0]) for row in rows], [float(row[1]) for row in rows]


def _heart_at(times: list[float], beats: list[float], second: float) -> float | None:
    """The heart rate of the sample nearest *second*, if one lies within the tolerance."""
    index = bisect.bisect_left(times, second)
    best = None
    for candidate in (index - 1, index):
        if 0 <= candidate < len(times):
            distance = abs(times[candidate] - second)
            if distance <= HR_SAMPLE_TOLERANCE_S and (best is None or distance < best[0]):
                best = (distance, beats[candidate])
    return best[1] if best else None


def _recovery(cursor: duckdb.DuckDBPyConnection, activity_id: str, segments: list[dict]) -> dict:
    """The median drop in heart rate over the minute after each rep that had a full minute.

    From the peak at the end of the rep to the heart rate a minute after it. A rep followed by
    the next one sooner than that has no recovery to measure and is skipped.
    """
    times, beats = _heart_rates(cursor, activity_id)
    drops = []
    for index, segment in enumerate(segments):
        end = segment["end_s"]
        following = segments[index + 1]["start_s"] if index + 1 < len(segments) else math.inf
        if following - end < HR_RECOVERY_S:
            continue
        first = bisect.bisect_left(times, end - HR_PEAK_BEFORE_S)
        last = bisect.bisect_right(times, end + HR_SAMPLE_TOLERANCE_S)
        peak = max(beats[first:last], default=None)
        after = _heart_at(times, beats, end + HR_RECOVERY_S)
        if peak is not None and after is not None:
            drops.append(peak - after)
    return {"reps_measured": len(drops), "drop_bpm": statistics.median(drops) if drops else None}


# -- matching --------------------------------------------------------------------------------


def _matched(value: float, ladder: tuple[float, ...], tolerance: float) -> float:
    """The rung of *ladder* within *tolerance* of *value*, else *value* to two figures."""
    nearest = min(ladder, key=lambda rung: abs(math.log(value / rung)))
    if abs(math.log(value / nearest)) <= math.log1p(tolerance):
        return float(nearest)
    digits = 1 - math.floor(math.log10(abs(value)))
    return float(round(value, digits))


# -- the answer ------------------------------------------------------------------------------


def _rounded(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(value, digits)


def progress_trend(
    database: Database,
    *,
    sport: str,
    session_type: str,
    metric: str | None = None,
    since: date | None = None,
    until: date | None = None,
) -> dict[str, Any]:
    """One metric across the sessions of one sport and one type, in comparable series.

    ``series`` holds one entry per group of sessions comparable with each other -- indoor apart
    from outdoor, speed apart from power, each rep length and each race distance apart. Each
    carries its points, what was held constant, and a ``trend`` only when it has at least
    :data:`MIN_SESSIONS_FOR_A_TREND` sessions and the metric may be fitted for the sport;
    otherwise ``trend`` is ``None`` and ``withheld`` names why. ``excluded`` lists every session
    of the type that could not be measured, with the reason.
    """
    if sport not in classify.INTENSITY_BY_SPORT:
        raise ProgressError("sport_not_typed")
    if session_type not in classify.SESSION_TYPES:
        raise ProgressError("session_type_unknown")
    available = metrics_for(session_type)
    if not available:
        raise ProgressError("session_type_not_comparable")
    metric = metric or available[0]
    if metric not in available:
        raise ProgressError("metric_not_for_type")
    classify.current(database)
    first_day, last_day = _window(database, sport, session_type, since, until)

    answer: dict[str, Any] = {
        "sport": sport,
        "session_type": session_type,
        "metric": metric,
        "metrics": available,
        "better": METRICS[metric]["better"],
        "first_day": first_day,
        "last_day": last_day,
        "min_sessions": MIN_SESSIONS_FOR_A_TREND,
        "series": [],
        "excluded": [],
    }
    if last_day is None:
        return answer

    rows = [
        classify._decoded(row)
        for row in database.query_dicts(_SESSIONS, [sport, session_type, first_day, last_day])
    ]
    groups: dict[tuple, dict[str, Any]] = {}

    def exclude(row: dict[str, Any], reason: str) -> None:
        answer["excluded"].append(
            {
                "activity_id": row["activity_id"],
                "local_date": row["local_date"],
                "name": row["name"],
                "overridden": bool(row["overridden"]),
                "reason": reason,
            }
        )

    def add(row, key: tuple, held: dict[str, Any], unit: str, value: float, figures: dict) -> None:
        group = groups.setdefault(key, {"held_constant": held, "unit": unit, "points": []})
        group["points"].append(
            {
                "activity_id": row["activity_id"],
                "local_date": row["local_date"],
                "name": row["name"],
                "overridden": bool(row["overridden"]),
                "value": round(value, 4),
                "figures": figures,
                "confounders": _confounders(row, graded.get(row["activity_id"])),
            }
        )

    with database.separate_cursor() as cursor:
        graded = (
            grade.grade_adjusted(cursor, [row["activity_id"] for row in rows])
            if sport in grade.GRADE_ADJUSTED_SPORTS
            else {}
        )
        sums = (
            _paired(cursor, [row["activity_id"] for row in rows])
            if metric
            in (
                "efficiency",
                "decoupling",
            )
            else {}
        )
        for row in rows:
            indoor = _confounders(row)["indoor"]
            if metric in ("efficiency", "decoupling"):
                own = sums.get(row["activity_id"], {})
                measure = _measure_of(sport, own)
                moving = own.get("moving_s", 0.0)
                if not moving or own.get(f"{measure}_all_s", 0.0) / moving < MIN_PAIRED_SHARE:
                    exclude(row, "too_little_heart_rate")
                    continue
                overall = _efficiency(own, measure, "all")
                first = _efficiency(own, measure, "first")
                second = _efficiency(own, measure, "second")
                unit = "m_per_beat" if measure == "speed" else "w_per_bpm"
                figures = {
                    "moving_s": _rounded(moving, 1),
                    "mean_hr_bpm": _rounded(own[f"{measure}_all_hr"] / own[f"{measure}_all_s"], 1),
                    f"mean_{'speed_mps' if measure == 'speed' else 'power_w'}": _rounded(
                        own[f"{measure}_all_v"] / own[f"{measure}_all_s"]
                    ),
                    "efficiency_first_half": _rounded(first, 4),
                    "efficiency_second_half": _rounded(second, 4),
                }
                if metric == "efficiency":
                    add(
                        row,
                        (measure, indoor),
                        {"measure": measure, "indoor": indoor},
                        unit,
                        overall,
                        figures,
                    )
                else:
                    if not first or second is None:
                        exclude(row, "too_little_heart_rate")
                        continue
                    add(
                        row,
                        (measure, indoor),
                        {"measure": measure, "indoor": indoor},
                        "pct",
                        (first - second) / first * 100.0,
                        figures,
                    )
            elif metric == "block_efficiency":
                block, reason = _block(cursor, row, sport, session_type)
                if block is None:
                    exclude(row, reason)
                    continue
                speed = block["distance_m"] / block["duration_s"]
                figures = {
                    "block_s": _rounded(block["duration_s"], 1),
                    "block_m": _rounded(block["distance_m"], 1),
                    "block_speed_mps": _rounded(speed),
                    "block_hr_bpm": _rounded(block["mean_hr_bpm"], 1),
                }
                add(
                    row,
                    ("speed", indoor),
                    {"measure": "speed", "indoor": indoor},
                    "m_per_beat",
                    speed * 60.0 / block["mean_hr_bpm"],
                    figures,
                )
            elif metric in ("work_rate", "hr_recovery"):
                work, reason = _work(cursor, row, sport)
                if work is None:
                    exclude(row, reason)
                    continue
                segments = work["segments"]
                seconds = sum(s["duration_s"] for s in segments)
                metres = sum(s["distance_m"] for s in segments)
                by_power = work["intensity"] == "power"
                rep = (
                    statistics.median(s["duration_s"] for s in segments)
                    if by_power
                    else statistics.median(s["distance_m"] for s in segments)
                )
                matched = _matched(
                    rep, REP_DURATIONS_S if by_power else REP_DISTANCES_M, MATCH_TOLERANCE
                )
                held = {
                    "measure": work["intensity"],
                    "indoor": indoor,
                    ("rep_s" if by_power else "rep_m"): matched,
                }
                figures = {
                    "segments": len(segments),
                    "rep_s": _rounded(statistics.median(s["duration_s"] for s in segments), 1),
                    "rep_m": _rounded(statistics.median(s["distance_m"] for s in segments), 1),
                    "work_speed_mps": _rounded(metres / seconds) if seconds else None,
                }
                key = (work["intensity"], indoor, matched)
                if metric == "work_rate":
                    if by_power:
                        # The stretches carry distance and heart rate, not power; a ride's work
                        # power is read from its samples over the same seconds.
                        value = _work_power(cursor, row["activity_id"], segments)
                        if value is None:
                            exclude(row, "no_work_segments")
                            continue
                        figures["work_power_w"] = _rounded(value, 1)
                        add(row, key, held, "w", value, figures)
                    else:
                        add(row, key, held, "mps", metres / seconds, figures)
                else:
                    recovered = _recovery(cursor, row["activity_id"], segments)
                    figures.update(recovered)
                    if recovered["reps_measured"] < MIN_RECOVERY_REPS:
                        exclude(row, "too_few_recoveries")
                        continue
                    add(row, key, held, "bpm", recovered["drop_bpm"], figures)
            else:  # race_time
                distance = row["distance_m"]
                elapsed = row["duration_s"] or row["moving_duration_s"]
                if not distance or not elapsed:
                    exclude(row, "no_distance")
                    continue
                matched = _matched(distance, RACE_DISTANCES_M, RACE_TOLERANCE)
                if matched not in RACE_DISTANCES_M:
                    matched = float(max(1, round(distance / 1000.0)) * 1000)
                figures = {"distance_m": _rounded(distance, 1), "duration_s": _rounded(elapsed, 1)}
                add(
                    row,
                    ("speed", indoor, matched),
                    {"indoor": indoor, "distance_m": matched},
                    "s",
                    elapsed * matched / distance,
                    figures,
                )

    for key in sorted(groups, key=str):
        group = groups[key]
        points = group["points"]
        withheld = None
        if sport in ON_THE_WATER and metric not in HEART_ONLY:
            withheld = "water_moves_the_boat"
        elif len(points) < MIN_SESSIONS_FOR_A_TREND:
            withheld = "too_few_sessions"
        fit = None
        if withheld is None:
            fit = theil_sen([{"day": p["local_date"], "value": p["value"]} for p in points])
        answer["series"].append(
            {
                **group,
                "sessions": len(points),
                "first_day": points[0]["local_date"],
                "last_day": points[-1]["local_date"],
                "trend": fit,
                "withheld": withheld,
            }
        )
    return answer


def _work_power(
    cursor: duckdb.DuckDBPyConnection, activity_id: str, segments: list[dict]
) -> float | None:
    """Time-weighted mean power over the work segments' own seconds."""
    spans = " OR ".join("(elapsed_s > ? AND elapsed_s <= ?)" for _ in segments)
    bounds = [bound for s in segments for bound in (s["start_s"], s["end_s"])]
    row = cursor.execute(
        f"""
        WITH moving AS ({classify._moving_samples_sql("?")})
        SELECT sum(power_w * dt) / nullif(sum(dt), 0) FROM moving
        WHERE power_w > 0 AND ({spans})
        """,  # noqa: S608 - placeholders only
        [[activity_id], *bounds],
    ).fetchone()
    return float(row[0]) if row and row[0] is not None else None


def progress_catalogue(database: Database) -> dict[str, Any]:
    """What a progress view can offer: sessions per type for each typed sport, metrics per type.

    Only sports the rules type, and only sports with at least one typed session. Counts use the
    type that counts -- the athlete's own where they set one.
    """
    classify.current(database)
    sports: dict[str, dict[str, int]] = {}
    for sport, session_type, count in database.query(
        "SELECT a.sport, coalesce(t.override_type, t.session_type), count(*) "
        "FROM activity_session_type t JOIN activity a ON a.activity_id = t.activity_id "
        "GROUP BY 1, 2 ORDER BY 1, 2"
    ):
        if sport in classify.INTENSITY_BY_SPORT and session_type:
            sports.setdefault(sport, {})[session_type] = int(count)
    return {
        "sports": [
            {"sport": sport, "counts": counts}
            for sport, counts in sorted(sports.items(), key=lambda item: -sum(item[1].values()))
        ],
        "metrics": {
            session_type: metrics_for(session_type)
            for session_type in classify.SESSION_TYPES
            if metrics_for(session_type)
        },
        "better": {name: metric["better"] for name, metric in METRICS.items()},
        "min_sessions": MIN_SESSIONS_FOR_A_TREND,
    }
