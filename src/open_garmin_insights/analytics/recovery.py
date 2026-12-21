"""Sleep, heart-rate variability, resting pulse and stress, as days and as trends.

Three tables hold this: ``sleep``, ``hrv`` and ``daily_summary``, one row per day
each. Nothing here knows where those rows came from, so the same code serves a
Garmin sync and a hand-entered figure.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..db import Database

#: Below this many days inside the window no trend line is drawn.
#:
#: A line through three nights is a drawing, not a finding: one bad night moves it further than a
#: month of training does. The individual days are always shown, so the reader sees everything
#: that was measured -- what is withheld is the claim about direction, not the data.
MINIMUM_DAYS_FOR_A_TREND = 7

#: How far back a trend may look. A year of daily rows is 365 points, which is well inside the
#: 2000-point chart budget, so the window is capped by what is meaningful rather than by size.
MAXIMUM_WINDOW_DAYS = 365

MetricName = Literal[
    "sleep_duration_s",
    "sleep_score",
    "hrv_last_night_ms",
    "resting_hr_bpm",
    "avg_stress",
]


@dataclass(frozen=True)
class Metric:
    """Where one recovery metric lives, and which way is better.

    *better* is not decoration: a rising resting pulse and a rising heart-rate variability mean
    opposite things, and the interface must not colour both green. ``None`` is for a metric that
    is neither good nor bad in itself.
    """

    table: str
    column: str
    unit: str
    better: Literal["higher", "lower"] | None


#: The only columns a trend may read. The metric name arrives from the network, so it is matched
#: against this mapping and the column is taken from here -- a column name is never interpolated
#: from a request.
RECOVERY_METRICS: dict[str, Metric] = {
    "sleep_duration_s": Metric("sleep", "duration_s", "s", "higher"),
    "sleep_score": Metric("sleep", "sleep_score", "", "higher"),
    "hrv_last_night_ms": Metric("hrv", "last_night_avg_ms", "ms", "higher"),
    "resting_hr_bpm": Metric("daily_summary", "resting_hr_bpm", "bpm", "lower"),
    "avg_stress": Metric("daily_summary", "avg_stress", "", "lower"),
}


def latest_recovery(database: Database) -> dict[str, Any]:
    """The most recent row of each table, whatever day each one happens to be.

    They are read separately on purpose. Sleep arrives in the morning and a daily summary fills
    up as the day goes on, so demanding one shared day would blank the whole screen whenever one
    stream is a day behind -- which, with three streams, is most days.
    """
    return {
        "sleep": _latest_row(
            database,
            "sleep",
            "day, start_time, end_time, duration_s, deep_s, light_s, rem_s, awake_s, "
            "sleep_score, avg_hr_bpm, avg_spo2_pct, avg_respiration_brpm, avg_hrv_ms, "
            "restless_count, source",
        ),
        "hrv": _latest_row(
            database,
            "hrv",
            "day, last_night_avg_ms, last_night_5min_high_ms, weekly_avg_ms, "
            "baseline_low_ms, baseline_high_ms, status, source",
        ),
        "daily": _latest_row(
            database,
            "daily_summary",
            "day, steps, distance_m, floors_climbed, active_kcal, total_kcal, "
            "resting_hr_bpm, min_hr_bpm, max_hr_bpm, avg_stress, max_stress, "
            "body_battery_min, body_battery_max, intensity_minutes_moderate, "
            "intensity_minutes_vigorous, spo2_avg_pct, respiration_avg_brpm, source",
        ),
    }


def _latest_row(database: Database, table: str, columns: str) -> dict[str, Any] | None:
    rows = database.query_dicts(
        f"SELECT {columns} FROM {table} ORDER BY day DESC LIMIT 1"  # noqa: S608
    )
    return rows[0] if rows else None


def local_today(time_zone: str = "UTC", *, now: datetime | None = None) -> date:
    """Today, in the athlete's own time zone.

    There is no such thing as "today" without a zone, and the server's own is not the answer: a
    window counted from the machine's date would start and end on the wrong day for anyone whose
    computer sits in a different zone from the one their watch records in. An unknown zone name
    falls back to UTC rather than failing, exactly as the importer does.

    *now* fixes the instant, for a test. Without it the zones differ by at most a day and only a
    relationship can be asserted, which holds just as well if the zone were ignored altogether;
    given an instant, the answer is one date and a wrong zone is a wrong answer.
    """
    instant = now if now is not None else datetime.now(UTC)
    try:
        return instant.astimezone(ZoneInfo(time_zone)).date()
    except (ZoneInfoNotFoundError, ValueError):
        return instant.astimezone(UTC).date()


def recovery_trend(
    database: Database,
    metric: str,
    *,
    days: int = 90,
    today: date,
) -> dict[str, Any]:
    """One metric over the last *days* days: every measured day, and a line only if earned.

    *today* is required, and that is deliberate: a window has to be counted from a day, the
    caller is the only one who knows which zone that day belongs to, and a test needs to fix it.
    `local_today` resolves it from the settings.

    It is counted back from today and not from the newest row, because "the last 90 days" must
    shrink when the watch has not been worn. Reporting a 90-day trend over three rows from last
    spring would be the same lie the minimum sample size exists to prevent.

    Returns the points, how many days carry a value, how many are needed, and the fit when there
    are enough. ``trend`` is ``None`` rather than a flat line when there are not.
    """
    definition = RECOVERY_METRICS.get(metric)
    if definition is None:
        raise ValueError(f"unknown recovery metric: {metric}")
    window = max(1, min(int(days), MAXIMUM_WINDOW_DAYS))

    # The column comes from RECOVERY_METRICS, never from the caller; the dates are bound.
    # Verified against DuckDB 2.0.1: the alias is visible in WHERE, and a date minus an integer
    # is a date, so the window needs no arithmetic in Python.
    rows = database.query_dicts(
        f"SELECT day, {definition.column} AS value FROM {definition.table} "  # noqa: S608
        "WHERE value IS NOT NULL AND day > (CAST(? AS DATE) - CAST(? AS INTEGER)) "
        "AND day <= CAST(? AS DATE) ORDER BY day",
        [today, window, today],
    )
    points = [{"day": row["day"], "value": float(row["value"])} for row in rows]

    return {
        "metric": metric,
        "unit": definition.unit,
        "better": definition.better,
        "window_days": window,
        "days_with_data": len(points),
        "days_needed": MINIMUM_DAYS_FOR_A_TREND,
        "points": points,
        "trend": _theil_sen(points) if len(points) >= MINIMUM_DAYS_FOR_A_TREND else None,
    }


def _theil_sen(points: list[dict[str, Any]]) -> dict[str, float]:
    """A robust straight line through the points: the median of all pairwise slopes.

    Least squares would let one sleepless night pull the line a long way; the median of the
    slopes ignores it, which is what makes the figure worth showing at all. x is days since the
    first point, so the slope is per day and the dates need no arithmetic of their own.
    """
    zero = points[0]["day"]
    xs = [float((point["day"] - zero).days) for point in points]
    ys = [point["value"] for point in points]

    slopes = [
        (ys[j] - ys[i]) / (xs[j] - xs[i])
        for i in range(len(xs))
        for j in range(i + 1, len(xs))
        if xs[j] != xs[i]
    ]
    slope = statistics.median(slopes) if slopes else 0.0
    intercept = statistics.median([y - slope * x for x, y in zip(xs, ys, strict=True)])
    # *span_days* is the distance between the first and last measured day, which is what the
    # change is computed across -- not the window asked for. A 90-day window over forty days of
    # data covers 39 days, and reporting the change as "over 90 days" would overstate it by more
    # than twice. The field is named for what it is so the mistake cannot be made downstream.
    return {
        "slope_per_day": slope,
        "first_value": intercept,
        "last_value": intercept + slope * xs[-1],
        "span_days": int(xs[-1]),
        "change_over_span": slope * xs[-1],
    }
