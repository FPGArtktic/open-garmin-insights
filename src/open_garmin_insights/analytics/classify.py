"""Session types, derived from what was recorded and never from a name.

A single trend through every run is meaningless: an easy run and an interval session differ by
design, not by form. So before any progress is measured, each session is given a type, and every
trend is drawn inside one type (``progress.py``).

The type comes from ``activity_record``, the samples the watch wrote, compared with **the athlete's
own earlier sessions of the same sport** -- never with an absolute pace. 6:00/km is an easy run for
one person and a threshold run for another. Three choices follow from that, each measured on the
author's own files before it was made (see ``docs/adr/0024-session-types.md``):

* **Thresholds come only from sessions before this one**, in a window of :data:`WINDOW_DAYS`.
  Below :data:`MIN_HISTORY_SESSIONS` there is no "usual" to compare with, and the answer is
  ``unclassified`` with that reason -- not a guess.
* **The answer does not depend on the order files arrived in.** :func:`refresh` reclassifies a
  sport from its earliest new or changed session onward, so an archive imported newest-first ends
  in exactly the state a from-scratch run would reach.
* **Laps are not used.** The stored laps carry no trigger and no intensity, and most are 1 km
  auto-laps, so their count and regularity say nothing about structure. Work segments are found
  in the samples instead.

**Rule-based and explainable.** Every answer stores the features it read, the thresholds it
compared them with, the window those came from and the rule that fired, so the interface can say
"6 work segments of about 400 m at 4:05/km, 1:30 recoveries, so: intervals". No model assigns a
type here, and none ever does.

**The athlete's override wins for ever.** It lives in ``override_type``; the rules' upsert names
its own columns only, so reclassifying cannot touch it.

Describes: this module. See ``docs/adr/0024-session-types.md`` and ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import json
import logging
import math
import threading
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import duckdb

from ..db import Database

logger = logging.getLogger(__name__)

#: Bumped whenever a rule or a constant below changes, so every stored answer is recomputed.
CLASSIFIER_VERSION = 1

#: Every type a session can have. ``unclassified`` is a real answer, shown as one.
SESSION_TYPES: tuple[str, ...] = (
    "recovery",
    "easy",
    "long",
    "tempo",
    "threshold",
    "intervals",
    "sprint",
    "race",
    "unclassified",
)

#: The FIT sports the rules know, and what measures intensity in each.
#:
#: * Running: speed.
#: * Cycling: power where a meter recorded it, otherwise speed.
#: * Paddling: **heart rate only.** On the author's 47 paddles the second half was up to 79%
#:   faster or 35% slower than the first, and the efficiency change followed the speed change
#:   (r = -0.86): current and wind move a boat far more than form does. Speed is stored as a
#:   feature and never decides a paddling type.
INTENSITY_BY_SPORT: dict[str, str] = {
    "running": "speed",
    "cycling": "power",
    "kayaking": "heart_rate",
    "paddling": "heart_rate",
    "stand_up_paddleboarding": "heart_rate",
}

#: Sub-sports recorded indoors: no wind, no hills, and on a treadmill a speed the belt set.
INDOOR_SUB_SPORTS = frozenset(
    {"treadmill", "indoor_running", "indoor_cycling", "virtual_activity", "spin"}
)

#: A gap between two samples longer than this is a stopped watch or an auto-pause, not training.
#: Such an interval is excluded from every sum and every mean, never bridged. Measured: the median
#: interval is 3 s and the 95th percentile 6 s.
MAX_SAMPLE_GAP_S = 10.0

#: Slower than this, a sample is standing still rather than moving.
MIN_MOVING_SPEED_MPS = 0.5

#: Shorter than this, a session says too little to be typed.
MIN_SESSION_MOVING_S = 600.0

#: How far back the athlete's own earlier sessions are read. Ninety days, not more: measured on the
#: author's runs, a 180-day window reached back over a four-month break to a block of run-walk
#: sessions at 9:50/km, and every run after the break came out "threshold" against them.
WINDOW_DAYS = 90

#: Below this many earlier sessions there is no "usual" to compare with.
MIN_HISTORY_SESSIONS = 5

#: Each sample is replaced by the mean of the samples within this many seconds either side
#: before stretches are found, so one fast GPS fix is not a work segment.
SMOOTHING_HALF_WIDTH_S = 7.5

#: The pooled percentiles of the athlete's own moving samples that rules compare with.
TYPICAL_QUANTILE = 0.50
FAST_QUANTILE = 0.80
FASTER_QUANTILE = 0.90
FASTEST_QUANTILE = 0.95

#: Work segments: stretches at or above the athlete's fast threshold.
WORK_MIN_S = 15.0
WORK_MERGE_GAP_S = 10.0
INTERVALS_MIN_SEGMENTS = 3
#: A planned set is regular: the work segments' durations, or their distances, vary less than
#: this (coefficient of variation). Downhill stretches of an easy hilly run do not.
INTERVALS_MAX_CV = 0.5
#: More than this share of the moving time above the fast threshold is a fast run, not a set.
INTERVALS_MAX_WORK_SHARE = 0.6
#: The work must stand clear of the recovery, or the "segments" are noise around one pace.
INTERVALS_MIN_CONTRAST = 1.15
SPRINT_MAX_SEGMENT_S = 30.0

#: Sustained blocks: one stretch held at a pace, dips shorter than the merge gap forgiven.
BLOCK_MERGE_GAP_S = 30.0
THRESHOLD_MIN_BLOCK_S = 900.0
TEMPO_MIN_BLOCK_S = 1200.0

#: A long session: in the top fifth of the athlete's own durations and well above the middle.
LONG_DURATION_QUANTILE = 0.80
LONG_MIN_RATIO = 1.25

#: A recovery session: no longer than the athlete's middle duration, and among their slowest.
RECOVERY_INTENSITY_QUANTILE = 0.25

#: The column each intensity measure is read from.
_COLUMN = {"speed": "speed_mps", "power": "power_w", "heart_rate": "hr_bpm"}


#: Every code a :class:`ClassifyError` carries. Declared because they reach an HTTP answer through
#: a variable, where a search of the source for ``detail="..."`` cannot see them.
CLASSIFY_CODES: tuple[str, ...] = (
    "session_type_unknown",
    "activity_not_found",
    "session_type_not_for_sport",
)


class ClassifyError(ValueError):
    """A request this module will not take. Carries a code, never a sentence."""

    def __init__(self, code: str, status: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class _Session:
    activity_id: str
    sport: str
    sub_sport: str | None
    start_time: datetime
    local_date: Any
    moving_duration_s: float | None
    distance_m: float | None
    elevation_gain_m: float | None


# -- reading the samples ------------------------------------------------------------------


def _moving_samples_sql(ids_parameter: str) -> str:
    """The moving samples of the activities in *ids_parameter*, each weighted by its interval.

    A sample stands for the interval that ends at it. An interval longer than
    :data:`MAX_SAMPLE_GAP_S` is a pause and is dropped, so a two-hour gap never becomes two hours
    of whatever value happened to follow it.
    """
    return f"""
        WITH ordered AS (
            SELECT activity_id, elapsed_s, speed_mps, hr_bpm, power_w,
                   elapsed_s - lag(elapsed_s) OVER (
                       PARTITION BY activity_id ORDER BY elapsed_s) AS dt
            FROM activity_record
            WHERE list_contains({ids_parameter}, activity_id)
        )
        SELECT activity_id, elapsed_s, speed_mps, hr_bpm, power_w, dt
        FROM ordered
        WHERE dt > 0 AND dt <= {MAX_SAMPLE_GAP_S}
          AND (speed_mps IS NULL OR speed_mps >= {MIN_MOVING_SPEED_MPS})
    """  # noqa: S608 - module constants and a fixed column name only


def _weighted_quantiles(
    cursor: duckdb.DuckDBPyConnection, ids: list[str], column: str, quantiles: tuple[float, ...]
) -> dict[float, float | None]:
    """Time-weighted quantiles of *column* over the moving samples of *ids*, pooled.

    Weighted by each sample's interval, because the samples are not evenly spaced: a stretch
    recorded every second would otherwise count three times what a stretch recorded every three
    seconds does.
    """
    picks = ", ".join(
        f"min(v) FILTER (WHERE cw >= {q!r} * tw) AS q{index}" for index, q in enumerate(quantiles)
    )
    row = cursor.execute(
        f"""
        WITH moving AS ({_moving_samples_sql("?")}),
        valued AS (
            SELECT {column} AS v, dt, elapsed_s, activity_id FROM moving
            WHERE {column} IS NOT NULL AND {column} > 0
        ),
        cumulative AS (
            SELECT v,
                   sum(dt) OVER (ORDER BY v, activity_id, elapsed_s) AS cw,
                   sum(dt) OVER () AS tw
            FROM valued
        )
        SELECT {picks} FROM cumulative
        """,  # noqa: S608 - module constants and a fixed column name only
        [ids],
    ).fetchone()
    return {
        q: (float(row[index]) if row and row[index] is not None else None)
        for index, q in enumerate(quantiles)
    }


def _session_figures(cursor: duckdb.DuckDBPyConnection, ids: list[str]) -> dict[str, dict]:
    """Per session: moving time, and the time-weighted median and coverage of each measure."""
    rows = cursor.execute(
        f"""
        WITH moving AS ({_moving_samples_sql("?")}),
        totals AS (
            SELECT activity_id, sum(dt) AS moving_s,
                   sum(dt) FILTER (WHERE speed_mps IS NOT NULL) AS speed_s,
                   sum(dt) FILTER (WHERE hr_bpm > 0) AS hr_s,
                   sum(dt) FILTER (WHERE power_w > 0) AS power_s,
                   sum(speed_mps * dt) FILTER (WHERE speed_mps IS NOT NULL) AS speed_dt,
                   sum(hr_bpm * dt) FILTER (WHERE hr_bpm > 0) AS hr_dt,
                   sum(power_w * dt) FILTER (WHERE power_w > 0) AS power_dt
            FROM moving GROUP BY activity_id
        )
        SELECT activity_id, moving_s, speed_s, hr_s, power_s, speed_dt, hr_dt, power_dt
        FROM totals
        """,  # noqa: S608 - module constants and a fixed column name only
        [ids],
    ).fetchall()
    figures: dict[str, dict] = {}
    for activity_id, moving_s, speed_s, hr_s, power_s, speed_dt, hr_dt, power_dt in rows:
        moving = float(moving_s or 0.0)
        figures[activity_id] = {
            "moving_s": moving,
            "speed_coverage": (speed_s or 0.0) / moving if moving else 0.0,
            "hr_coverage": (hr_s or 0.0) / moving if moving else 0.0,
            "power_coverage": (power_s or 0.0) / moving if moving else 0.0,
            "mean_speed_mps": speed_dt / speed_s if speed_s else None,
            "mean_hr_bpm": hr_dt / hr_s if hr_s else None,
            "mean_power_w": power_dt / power_s if power_s else None,
        }
    return figures


def _stretches(
    cursor: duckdb.DuckDBPyConnection, activity_id: str, column: str, threshold: float
) -> list[dict[str, Any]]:
    """The activity cut into alternating stretches above and below *threshold*.

    The measure is smoothed over :data:`SMOOTHING_HALF_WIDTH_S` either side first. A pause longer
    than :data:`MAX_SAMPLE_GAP_S` is never part of a stretch above the threshold and counts no
    time at all, so a stopped watch cannot join two segments into one.
    """
    rows = cursor.execute(
        f"""
        WITH ordered AS (
            SELECT elapsed_s, speed_mps, hr_bpm, {column} AS v,
                   elapsed_s - lag(elapsed_s) OVER (ORDER BY elapsed_s) AS dt
            FROM activity_record WHERE activity_id = ?
        ),
        smoothed AS (
            SELECT elapsed_s, speed_mps, hr_bpm, coalesce(dt, 0) AS dt,
                   avg(CASE WHEN v > 0 THEN v END) OVER (
                       ORDER BY elapsed_s RANGE BETWEEN {SMOOTHING_HALF_WIDTH_S} PRECEDING
                       AND {SMOOTHING_HALF_WIDTH_S} FOLLOWING) AS vs
            FROM ordered
        ),
        flagged AS (
            SELECT *, coalesce(vs >= ?, false) AND dt <= {MAX_SAMPLE_GAP_S} AS hot FROM smoothed
        ),
        changes AS (
            SELECT *, CASE WHEN hot IS DISTINCT FROM lag(hot) OVER (ORDER BY elapsed_s)
                      THEN 1 ELSE 0 END AS change
            FROM flagged
        ),
        grouped AS (
            SELECT *, sum(change) OVER (ORDER BY elapsed_s) AS stretch FROM changes
        )
        SELECT stretch, bool_and(hot) AS hot,
               min(elapsed_s - dt) AS start_s, max(elapsed_s) AS end_s,
               coalesce(sum(dt) FILTER (WHERE dt <= {MAX_SAMPLE_GAP_S}), 0) AS duration_s,
               coalesce(sum(speed_mps * dt) FILTER (WHERE dt <= {MAX_SAMPLE_GAP_S}), 0)
                   AS distance_m,
               sum(hr_bpm * dt) FILTER (WHERE dt <= {MAX_SAMPLE_GAP_S} AND hr_bpm > 0)
                   / nullif(sum(dt) FILTER (WHERE dt <= {MAX_SAMPLE_GAP_S} AND hr_bpm > 0), 0)
                   AS mean_hr_bpm
        FROM grouped GROUP BY stretch ORDER BY start_s
        """,  # noqa: S608 - module constants and a fixed column name only
        [activity_id, threshold],
    ).fetchall()
    return [
        {
            "hot": bool(hot),
            "start_s": float(start_s),
            "end_s": float(end_s),
            "duration_s": float(duration_s),
            "distance_m": float(distance_m),
            "mean_hr_bpm": float(mean_hr) if mean_hr is not None else None,
        }
        for _, hot, start_s, end_s, duration_s, distance_m, mean_hr in rows
    ]


def _merge(stretches: list[dict[str, Any]], gap_s: float) -> list[dict[str, Any]]:
    """Forgive a dip below the threshold shorter than *gap_s* between two stretches above it."""
    merged: list[dict[str, Any]] = []
    for stretch in stretches:
        if (
            merged
            and stretch["hot"]
            and len(merged) >= 2
            and not merged[-1]["hot"]
            and merged[-2]["hot"]
            and merged[-1]["duration_s"] < gap_s
        ):
            dip = merged.pop()
            previous = merged[-1]
            for key in ("duration_s", "distance_m"):
                previous[key] += dip[key] + stretch[key]
            previous["end_s"] = stretch["end_s"]
            previous["mean_hr_bpm"] = _mean_of(previous, stretch)
            continue
        merged.append(dict(stretch))
    return merged


def _mean_of(first: dict[str, Any], second: dict[str, Any]) -> float | None:
    values = [(s["mean_hr_bpm"], s["duration_s"]) for s in (first, second) if s["mean_hr_bpm"]]
    total = sum(weight for _, weight in values)
    return sum(value * weight for value, weight in values) / total if total else None


# -- small arithmetic ------------------------------------------------------------------------


def _quantile(values: list[float], q: float) -> float | None:
    """Linear-interpolated quantile of a short list, or ``None`` for an empty one."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = math.floor(position)
    high = math.ceil(position)
    return ordered[low] + (ordered[high] - ordered[low]) * (position - low)


def _cv(values: list[float]) -> float | None:
    if len(values) < 2:
        return None
    mean = sum(values) / len(values)
    if mean <= 0:
        return None
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return math.sqrt(variance) / mean


def _rounded(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(value, digits)


# -- the rules ---------------------------------------------------------------------------


def _intensity_of(sport: str, figures: dict[str, Any]) -> str:
    """What measures intensity for this session: cycling falls back to speed without power."""
    wanted = INTENSITY_BY_SPORT[sport]
    if wanted == "power" and figures.get("power_coverage", 0.0) < 0.5:
        return "speed"
    return wanted


def _mean_measure(intensity: str, figures: dict[str, Any]) -> float | None:
    return {
        "speed": figures.get("mean_speed_mps"),
        "power": figures.get("mean_power_w"),
        "heart_rate": figures.get("mean_hr_bpm"),
    }[intensity]


def _coverage(intensity: str, figures: dict[str, Any]) -> float:
    return {
        "speed": figures.get("speed_coverage", 0.0),
        "power": figures.get("power_coverage", 0.0),
        "heart_rate": figures.get("hr_coverage", 0.0),
    }[intensity]


def classify_session(cursor: duckdb.DuckDBPyConnection, session: _Session) -> dict[str, Any]:
    """The rules' answer for one session, with everything needed to explain it.

    Pure in the sense that matters: it reads the database and writes nothing, and its answer
    depends only on this session and the athlete's sessions of the same sport before it.
    """
    window_first = session.start_time - timedelta(days=WINDOW_DAYS)
    history = cursor.execute(
        "SELECT activity_id, local_date FROM activity "
        "WHERE sport = ? AND has_records AND start_time < ? AND start_time >= ? "
        "ORDER BY start_time",
        [session.sport, session.start_time, window_first],
    ).fetchall()
    own = _session_figures(cursor, [session.activity_id]).get(session.activity_id, {})
    intensity = _intensity_of(session.sport, own) if own else INTENSITY_BY_SPORT[session.sport]
    features: dict[str, Any] = {
        "intensity": intensity,
        "moving_s": _rounded(own.get("moving_s"), 1),
        "distance_m": _rounded(session.distance_m, 1),
        "mean_speed_mps": _rounded(own.get("mean_speed_mps")),
        "mean_hr_bpm": _rounded(own.get("mean_hr_bpm"), 1),
        # The share of moving time with a heart rate. Below half, the rules judge effort by speed
        # or power instead, and an explanation must not then say the heart rate decided it.
        "hr_coverage": _rounded(own.get("hr_coverage")),
        "mean_power_w": _rounded(own.get("mean_power_w"), 1),
        "elevation_gain_per_km_m": (
            _rounded(session.elevation_gain_m / (session.distance_m / 1000.0), 1)
            if session.elevation_gain_m is not None and session.distance_m
            else None
        ),
        "indoor": (session.sub_sport or "") in INDOOR_SUB_SPORTS,
    }
    answer: dict[str, Any] = {
        "features": features,
        "thresholds": {},
        "window_first_day": None,
        "window_last_day": None,
        "window_sessions": 0,
    }

    def decided(session_type: str, rule: str, **details: Any) -> dict[str, Any]:
        answer["session_type"] = session_type
        answer["rule"] = rule
        features.update(details)
        return answer

    if not own or own["moving_s"] < MIN_SESSION_MOVING_S:
        return decided("unclassified", "too_short", needed_s=MIN_SESSION_MOVING_S)
    if _coverage(intensity, own) < 0.5:
        return decided("unclassified", f"no_{intensity}")

    # The athlete's own earlier sessions, long enough to say something about what is usual.
    earlier = _session_figures(cursor, [row[0] for row in history])
    usable = [
        (activity_id, day)
        for activity_id, day in history
        if earlier.get(activity_id, {}).get("moving_s", 0.0) >= MIN_SESSION_MOVING_S
        and _coverage(intensity, earlier[activity_id]) >= 0.5
    ]
    answer["window_sessions"] = len(usable)
    if usable:
        answer["window_first_day"] = usable[0][1]
        answer["window_last_day"] = usable[-1][1]
    if len(usable) < MIN_HISTORY_SESSIONS:
        return decided(
            "unclassified", "no_history", sessions=len(usable), needed=MIN_HISTORY_SESSIONS
        )

    ids = [activity_id for activity_id, _ in usable]
    column = _COLUMN[intensity]
    pooled = _weighted_quantiles(
        cursor,
        ids,
        column,
        (TYPICAL_QUANTILE, FAST_QUANTILE, FASTER_QUANTILE, FASTEST_QUANTILE),
    )
    durations = [earlier[i]["moving_s"] for i in ids]
    means = [m for i in ids if (m := _mean_measure(intensity, earlier[i])) is not None]
    thresholds = {
        "typical": _rounded(pooled[TYPICAL_QUANTILE]),
        "fast": _rounded(pooled[FAST_QUANTILE]),
        "faster": _rounded(pooled[FASTER_QUANTILE]),
        "fastest": _rounded(pooled[FASTEST_QUANTILE]),
        "duration_median_s": _rounded(_quantile(durations, 0.5), 1),
        "duration_long_s": _rounded(_quantile(durations, LONG_DURATION_QUANTILE), 1),
        "slow_session": _rounded(_quantile(means, RECOVERY_INTENSITY_QUANTILE)),
    }
    answer["thresholds"] = thresholds
    fast = pooled[FAST_QUANTILE]
    if fast is None or thresholds["duration_median_s"] is None:
        return decided(
            "unclassified", "no_history", sessions=len(usable), needed=MIN_HISTORY_SESSIONS
        )
    moving_s = own["moving_s"]
    session_mean = _mean_measure(intensity, own)

    # Intervals and sprints: repeated work segments above the fast threshold with real recovery
    # between them. Only where intensity is speed or power: heart rate lags a rep by most of a
    # minute and would smear a set into one block.
    if intensity in ("speed", "power"):
        stretches = _merge(_stretches(cursor, session.activity_id, column, fast), WORK_MERGE_GAP_S)
        work = [s for s in stretches if s["hot"] and s["duration_s"] >= WORK_MIN_S]
        if len(work) >= INTERVALS_MIN_SEGMENTS:
            first, last = work[0]["start_s"], work[-1]["end_s"]
            between = [
                s for s in stretches if not s["hot"] and first < s["start_s"] and s["end_s"] < last
            ]
            work_s = sum(s["duration_s"] for s in work)
            recovery_s = sum(s["duration_s"] for s in between)
            work_speed = sum(s["distance_m"] for s in work) / work_s if work_s else 0.0
            recovery_speed = (
                sum(s["distance_m"] for s in between) / recovery_s if recovery_s else None
            )
            duration_cv = _cv([s["duration_s"] for s in work])
            distance_cv = _cv([s["distance_m"] for s in work])
            regular = (
                min(cv for cv in (duration_cv, distance_cv, math.inf) if cv is not None)
                <= INTERVALS_MAX_CV
            )
            if intensity == "speed":
                contrast = work_speed / recovery_speed if recovery_speed else math.inf
            else:
                contrast = INTERVALS_MIN_CONTRAST
            details = {
                "segments": len(work),
                "segment_s": _rounded(_quantile([s["duration_s"] for s in work], 0.5), 1),
                "segment_m": _rounded(_quantile([s["distance_m"] for s in work], 0.5), 1),
                "segment_speed_mps": _rounded(work_speed),
                "recovery_s": _rounded(recovery_s / max(len(work) - 1, 1), 1),
                "work_share": _rounded(work_s / moving_s),
                "segment_cv": _rounded(
                    min(c for c in (duration_cv, distance_cv, 9.0) if c is not None)
                ),
            }
            if (
                regular
                and work_s / moving_s <= INTERVALS_MAX_WORK_SHARE
                and contrast >= INTERVALS_MIN_CONTRAST
            ):
                fastest = pooled[FASTEST_QUANTILE]
                if (
                    details["segment_s"] is not None
                    and details["segment_s"] <= SPRINT_MAX_SEGMENT_S
                    and intensity == "speed"
                    and fastest is not None
                    and work_speed >= fastest
                ):
                    return decided("sprint", "short_fast_segments", **details)
                return decided("intervals", "work_segments", **details)

    # Effort, as distinct from speed: heart rate where it was recorded. An athlete who is getting
    # fitter runs faster at the same effort, so against the pooled speeds of their own earlier
    # sessions every run looks fast; against their heart rate it does not.
    heart = _weighted_quantiles(cursor, ids, "hr_bpm", (FAST_QUANTILE, FASTER_QUANTILE))
    hr_fast, hr_faster = heart[FAST_QUANTILE], heart[FASTER_QUANTILE]
    session_hr = own.get("mean_hr_bpm") if own.get("hr_coverage", 0.0) >= 0.5 else None
    session_hrs = [
        earlier[i]["mean_hr_bpm"]
        for i in ids
        if earlier[i].get("hr_coverage", 0.0) >= 0.5 and earlier[i]["mean_hr_bpm"] is not None
    ]
    zones = _numbered_zones(cursor, session.activity_id)
    thresholds.update(
        {
            "hr_fast": _rounded(hr_fast, 1),
            "hr_faster": _rounded(hr_faster, 1),
            "hr_slow_session": _rounded(_quantile(session_hrs, RECOVERY_INTENSITY_QUANTILE), 1),
            "zone_upper_bpm": zones[-2] if len(zones) >= 2 else None,
            "zone_middle_bpm": zones[-3] if len(zones) >= 3 else None,
        }
    )
    hard = session_hr >= hr_fast if session_hr is not None and hr_fast else session_mean >= fast

    long_s = thresholds["duration_long_s"]
    median_s = thresholds["duration_median_s"]
    if (
        long_s is not None
        and moving_s >= long_s
        and moving_s >= LONG_MIN_RATIO * median_s
        and not hard
    ):
        return decided("long", "long_duration")

    # Threshold and tempo: one stretch held at a pace the athlete reaches only rarely, at a heart
    # rate that agrees. Two checks on the heart rate: above the athlete's own usual for the sport,
    # and inside the upper zones of their own boundaries as the watch recorded them. The second
    # is what stops 110 bpm in a kayak -- above that paddler's usual, and 57% of their maximum --
    # from being called a threshold session.
    for session_type, rule, quantile, minimum_s, hr_level, zone_floor in (
        (
            "threshold",
            "sustained_faster",
            FASTER_QUANTILE,
            THRESHOLD_MIN_BLOCK_S,
            hr_faster,
            thresholds["zone_upper_bpm"],
        ),
        (
            "tempo",
            "sustained_fast",
            FAST_QUANTILE,
            TEMPO_MIN_BLOCK_S,
            hr_fast,
            thresholds["zone_middle_bpm"],
        ),
    ):
        level = pooled[quantile]
        if level is None:
            continue
        blocks = _merge(_stretches(cursor, session.activity_id, column, level), BLOCK_MERGE_GAP_S)
        held = [b for b in blocks if b["hot"]]
        longest = max(held, key=lambda b: b["duration_s"], default=None)
        if not longest or longest["duration_s"] < minimum_s:
            continue
        block_hr = longest["mean_hr_bpm"]
        if block_hr is not None and (
            (hr_level is not None and block_hr < hr_level)
            or (zone_floor is not None and block_hr < zone_floor)
        ):
            continue
        return decided(
            session_type,
            rule,
            block_s=_rounded(longest["duration_s"], 1),
            block_m=_rounded(longest["distance_m"], 1),
            block_hr_bpm=_rounded(block_hr, 1),
            block_speed_mps=_rounded(
                longest["distance_m"] / longest["duration_s"] if longest["duration_s"] else None
            ),
        )

    # A recovery session is easy on both counts. Low heart rate alone is not enough: on the
    # author's runs it picked the fastest run of a fortnight, because a fitter heart beats slower.
    slow = thresholds["slow_session"]
    low = slow is not None and session_mean is not None and session_mean <= slow
    if session_hr is not None and thresholds["hr_slow_session"] is not None:
        low_heart = session_hr <= thresholds["hr_slow_session"]
        low = low_heart and (low or intensity == "heart_rate")
    if low and moving_s <= median_s:
        return decided("recovery", "short_and_low")

    if not hard:
        return decided("easy", "below_usual_effort")

    return decided("unclassified", "no_rule")


def _numbered_zones(cursor: duckdb.DuckDBPyConnection, activity_id: str) -> list[int]:
    """The lower boundaries of the athlete's numbered heart-rate zones, as this file recorded them.

    The watch writes the zone below the first boundary and the one above the last as well; those
    two are not numbered zones, so only rows with both a lower and an upper boundary count. No
    rule names a zone by its index: files differ in how many they report.
    """
    rows = cursor.execute(
        "SELECT lower_bpm FROM activity_hr_zone WHERE activity_id = ? "
        "AND lower_bpm > 0 AND upper_bpm IS NOT NULL ORDER BY lower_bpm",
        [activity_id],
    ).fetchall()
    return [int(row[0]) for row in rows]


# -- storing and refreshing -----------------------------------------------------------------

_UPSERT = (
    "INSERT INTO activity_session_type (activity_id, sport, session_type, rule, features, "
    "thresholds, window_first_day, window_last_day, window_sessions, classifier_version, "
    "classified_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, now()) "
    "ON CONFLICT (activity_id) DO UPDATE SET sport = excluded.sport, "
    "session_type = excluded.session_type, rule = excluded.rule, "
    "features = excluded.features, thresholds = excluded.thresholds, "
    "window_first_day = excluded.window_first_day, window_last_day = excluded.window_last_day, "
    "window_sessions = excluded.window_sessions, "
    "classifier_version = excluded.classifier_version, classified_at = excluded.classified_at"
)


def _sessions_from(
    cursor: duckdb.DuckDBPyConnection, sport: str, first: datetime
) -> list[_Session]:
    rows = cursor.execute(
        "SELECT activity_id, sport, sub_sport, start_time, local_date, moving_duration_s, "
        "distance_m, elevation_gain_m FROM activity "
        "WHERE sport = ? AND start_time >= ? ORDER BY start_time, activity_id",
        [sport, first],
    ).fetchall()
    return [_Session(*row) for row in rows]


#: Held while sessions are being classified. :func:`refresh` waits for it; :func:`current`, which
#: runs on a read, does not: a read that finds another thread already bringing the types up to
#: date serves what is stored rather than queueing behind it.
_refreshing = threading.Lock()

_STALE = f"""
    SELECT a.sport, min(a.start_time)
    FROM activity a LEFT JOIN activity_session_type t USING (activity_id)
    WHERE a.sport IN ({", ".join("?" for _ in INTENSITY_BY_SPORT)})
      AND (t.activity_id IS NULL OR t.session_type IS NULL
           OR t.classifier_version IS DISTINCT FROM ?
           OR t.classified_at < a.updated_at)
    GROUP BY a.sport
"""  # noqa: S608 - module constants only
_STALE_PARAMETERS = [*INTENSITY_BY_SPORT, CLASSIFIER_VERSION]


def refresh(database: Database) -> int:
    """Classify every session that is new, changed or classified by older rules. Returns how many.

    For each sport, everything from the earliest such session onward is classified again,
    because a newly imported older session is part of the history every later one was compared
    with. That is what makes the final state independent of the order files arrived in.

    Called after an import batch or a sync, and before types are read -- never at start-up.
    """
    with _refreshing:
        return _refresh(database)


def _refresh(database: Database) -> int:
    with database.transaction() as cursor:
        stale = cursor.execute(_STALE, _STALE_PARAMETERS).fetchall()
        count = 0
        for sport, first in stale:
            for session in _sessions_from(cursor, sport, first):
                answer = classify_session(cursor, session)
                cursor.execute(
                    _UPSERT,
                    [
                        session.activity_id,
                        session.sport,
                        answer["session_type"],
                        answer["rule"],
                        json.dumps(answer["features"], default=str),
                        json.dumps(answer["thresholds"]),
                        answer["window_first_day"],
                        answer["window_last_day"],
                        answer["window_sessions"],
                        CLASSIFIER_VERSION,
                    ],
                )
                count += 1
    return count


def refresh_after_import(database: Database) -> int | None:
    """:func:`refresh`, for the end of an import: a failure is logged, never raised.

    The files were imported when this runs, and a session type is derived from them. An upload
    must not be reported as failed because the derivation broke; the types are refreshed again
    before they are next read.
    """
    try:
        return refresh(database)
    except Exception:
        logger.exception("session types were not refreshed after an import")
        return None


def current(database: Database) -> None:
    """:func:`refresh` before types are read. A failure is logged, and what is stored is served.

    With nothing stale this is one query, about 2 ms on the author's 193 activities, and it takes
    no lock, so an ordinary read never waits behind a write. After an upgrade that bumps
    :data:`CLASSIFIER_VERSION` the first read reclassifies everything: 2.4-3.0 s for 72 sessions,
    about 35 ms each, once, on a read, rather than on every start-up. While another thread is
    classifying, this returns at once and the read serves what is stored.
    """
    try:
        if not database.query(_STALE, _STALE_PARAMETERS):
            return
        if not _refreshing.acquire(blocking=False):
            return
        try:
            _refresh(database)
        finally:
            _refreshing.release()
    except Exception:
        logger.exception("session types were not refreshed before a read")


#: What every answer is relative to, so a reader can state the basis.
BASIS: dict[str, int] = {
    "window_days": WINDOW_DAYS,
    "min_sessions": MIN_HISTORY_SESSIONS,
    "classifier_version": CLASSIFIER_VERSION,
}

#: The most answers one page of :func:`session_types` holds.
MAXIMUM_PAGE = 200

_READ = """
    SELECT t.activity_id, a.sport, a.local_date, a.name,
           coalesce(t.override_type, t.session_type) AS session_type,
           t.session_type AS rules_type, t.override_type, t.rule, t.features, t.thresholds,
           t.window_first_day, t.window_last_day, t.window_sessions, t.classifier_version
    FROM activity_session_type t JOIN activity a ON a.activity_id = t.activity_id
"""


def _decoded(row: dict[str, Any]) -> dict[str, Any]:
    for key in ("features", "thresholds"):
        row[key] = json.loads(row[key]) if row[key] else {}
    return row


def session_type_of(database: Database, activity_id: str) -> dict[str, Any] | None:
    """One session's type, the rules' own answer beside the athlete's, and why.

    ``session_type`` is the type that counts: the athlete's when they set one, else the rules'.
    ``rules_type``, ``rule``, ``features``, ``thresholds`` and the window are the rules' answer
    and its explanation, kept even when the athlete's type wins. ``None`` for a sport the rules
    do not type.
    """
    current(database)
    rows = database.query_dicts(f"{_READ} WHERE t.activity_id = ?", [activity_id])
    return {**_decoded(rows[0]), **BASIS} if rows else None


def session_types(
    database: Database,
    *,
    sport: str | None = None,
    since: date | None = None,
    until: date | None = None,
    session_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Typed sessions, newest first, with how many of each type match the other filters.

    ``counts`` ignores *session_type* on purpose, so a reader filtering by one type still sees
    how the rest of the sessions divide. *since* and *until* bound ``local_date`` inclusively.
    """
    if session_type is not None and session_type not in SESSION_TYPES:
        raise ClassifyError("session_type_unknown")
    current(database)
    conditions: list[str] = []
    parameters: list[Any] = []
    if sport:
        conditions.append("a.sport = ?")
        parameters.append(sport)
    if since is not None:
        conditions.append("a.local_date >= ?")
        parameters.append(since)
    if until is not None:
        conditions.append("a.local_date <= ?")
        parameters.append(until)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    counts = {
        row[0]: int(row[1])
        for row in database.query(
            "SELECT coalesce(t.override_type, t.session_type), count(*) "  # noqa: S608
            f"FROM activity_session_type t JOIN activity a ON a.activity_id = t.activity_id "
            f"{where} GROUP BY 1 ORDER BY 1",
            parameters,
        )
    }
    if session_type is not None:
        conditions.append("coalesce(t.override_type, t.session_type) = ?")
        parameters.append(session_type)
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    total = sum(counts.values()) if session_type is None else counts.get(session_type, 0)
    rows = database.query_dicts(
        f"{_READ} {where} ORDER BY a.start_time DESC, t.activity_id LIMIT ? OFFSET ?",
        [*parameters, min(max(int(limit), 1), MAXIMUM_PAGE), max(int(offset), 0)],
    )
    return {
        "total": total,
        "counts": counts,
        "items": [_decoded(row) for row in rows],
        **BASIS,
    }


def set_override(database: Database, activity_id: str, session_type: str | None) -> None:
    """Store the athlete's own type for a session, or clear it with ``None``.

    It wins over the rules for ever: :func:`refresh` writes the rule columns only.
    """
    if session_type is not None and session_type not in SESSION_TYPES:
        raise ClassifyError("session_type_unknown")
    with database.transaction() as cursor:
        found = cursor.execute(
            "SELECT sport FROM activity WHERE activity_id = ?", [activity_id]
        ).fetchone()
        if found is None:
            raise ClassifyError("activity_not_found", status=404)
        if found[0] not in INTENSITY_BY_SPORT:
            raise ClassifyError("session_type_not_for_sport")
        cursor.execute(
            "INSERT INTO activity_session_type (activity_id, sport, override_type, overridden_at) "
            "VALUES (?, ?, ?, CASE WHEN ? IS NULL THEN NULL ELSE now() END) "
            "ON CONFLICT (activity_id) DO UPDATE SET override_type = excluded.override_type, "
            "overridden_at = excluded.overridden_at",
            [activity_id, found[0], session_type, session_type],
        )
