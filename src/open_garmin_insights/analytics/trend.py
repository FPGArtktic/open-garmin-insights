"""What every trend over days shares: the window, the minimum, the fit, and which day is today.

Lifted out of ``recovery.py`` when the body-weight log needed the same four things. They were
never about recovery: a window has to be counted from a day in the athlete's own zone, a line
through too few points is a drawing rather than a finding, and one bad reading must not swing the
line whatever is being measured.

Describes: this module. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import statistics
from datetime import UTC, date, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

#: Below this many days inside the window no trend line is drawn.
#:
#: A line through three nights is a drawing, not a finding: one bad night moves it further than a
#: month of training does. The individual days are always shown, so the reader sees everything
#: that was measured -- what is withheld is the claim about direction, not the data.
MINIMUM_DAYS_FOR_A_TREND = 7

#: How far back a trend may look. A year of daily rows is 365 points, which is well inside the
#: 2000-point chart budget, so the window is capped by what is meaningful rather than by size.
MAXIMUM_WINDOW_DAYS = 365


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


def theil_sen(points: list[dict[str, Any]]) -> dict[str, float]:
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
