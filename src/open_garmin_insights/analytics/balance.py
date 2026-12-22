"""Energy eaten against energy burned, one day at a time.

**Eaten** is the diary's own sum for the day: what ``food_log`` stored when each entry was
written, the guessed part kept apart exactly as the diary keeps it. **Burned** is
``daily_summary.total_kcal``, the figure Garmin stores for the day, resting and active together.
That figure is the watch's estimate from heart rate, movement and the athlete's profile, not a
measurement, and every place this module's answer is shown says so.

The rules are what keep the answer from saying something nobody measured:

- **A day with nothing in the diary is not logged, not a day on which nothing was eaten.** Its
  intake is ``None``, never zero, and it has no balance. Water is not energy, so a day holding
  only drinks is not logged either.
- **A day without Garmin's figure has no expenditure**, and the application does not make one up:
  no formula of its own for a resting rate, no average of other days. Only Garmin sync fills
  ``daily_summary``, so offline, or without a login, every day is like this.
- **Today is not over**, and neither is a day after it. Garmin's figure for today grows until
  midnight and meals are not spread evenly through a day, so a balance taken at noon would read
  as a deficit nobody ran. Both figures are reported for such a day; the balance is not.
- **The range's summary covers only the days that have a balance**, says how many those are, and
  counts every other day under the reason it was left out. A mean over three days of seven is a
  different statement from a mean over seven, and the answer has to show which one it is.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from ..db import Database

#: The diary has no entry for the day.
NOT_LOGGED = "not_logged"
#: Garmin stored no energy figure for the day.
NO_EXPENDITURE = "no_expenditure"
#: The day is today or later, so neither figure is final.
DAY_NOT_OVER = "day_not_over"

#: Every reason a day can lack a balance, in the order a reader would look for them.
BALANCE_GAPS: tuple[str, ...] = (NOT_LOGGED, NO_EXPENDITURE, DAY_NOT_OVER)


def daily_balance(database: Database, *, last: date, days: int, today: date) -> dict[str, Any]:
    """Each day from ``last - days + 1`` to *last*, oldest first, and a summary of the range.

    *today* is the athlete's own, in their time zone; it decides which days are over. Every
    energy figure is in kilocalories, and ``balance_kcal`` is eaten minus burned, so a deficit is
    negative. The guessed part of the energy eaten is reported beside it as
    ``intake_estimated_kcal``, never subtracted from it and never hidden in it.
    """
    if days < 1:
        raise ValueError("days must be at least 1")
    first = last - timedelta(days=days - 1)
    eaten = {
        row[0]: row[1:]
        for row in database.query(
            "SELECT day, sum(kcal), sum(CASE WHEN estimated THEN kcal ELSE 0 END), count(*), "
            "count(*) FILTER (WHERE NOT confirmed) "
            "FROM food_log WHERE day BETWEEN ? AND ? GROUP BY day",
            [first, last],
        )
    }
    burned = {
        row[0]: row[1:]
        for row in database.query(
            "SELECT day, total_kcal, active_kcal, bmr_kcal FROM daily_summary "
            "WHERE day BETWEEN ? AND ?",
            [first, last],
        )
    }

    rows: list[dict[str, Any]] = []
    for offset in range(days):
        day = first + timedelta(days=offset)
        intake, estimated, entries, unconfirmed = eaten.get(day, (None, None, 0, 0))
        total, active, bmr = burned.get(day, (None, None, None))
        gaps = []
        if not entries:
            gaps.append(NOT_LOGGED)
        if total is None:
            gaps.append(NO_EXPENDITURE)
        if day >= today:
            gaps.append(DAY_NOT_OVER)
        intake_kcal = float(intake) if entries else None
        rows.append(
            {
                "day": day,
                "intake_kcal": intake_kcal,
                "intake_estimated_kcal": float(estimated) if entries else None,
                "entries": int(entries),
                "unconfirmed": int(unconfirmed),
                "expenditure_kcal": None if total is None else int(total),
                "active_kcal": None if active is None else int(active),
                "bmr_kcal": None if bmr is None else int(bmr),
                "balance_kcal": (
                    None if gaps or intake_kcal is None else intake_kcal - float(total)
                ),
                "gaps": gaps,
            }
        )
    return {
        "first_day": first,
        "last_day": last,
        "days": rows,
        "summary": _summary(rows),
    }


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """The range in a few figures, over the days that have a balance and no others.

    ``gap_days`` counts each reason separately, so a day that is both unlogged and without
    Garmin's figure counts under both: it answers "how many days lacked a diary", which a single
    reason per day could not.
    """
    counted = [row for row in rows if row["balance_kcal"] is not None]
    total = sum(row["balance_kcal"] for row in counted)
    return {
        "days": len(rows),
        "counted_days": len(counted),
        "total_balance_kcal": total if counted else None,
        "mean_balance_kcal": total / len(counted) if counted else None,
        "intake_kcal": sum(row["intake_kcal"] for row in counted) if counted else None,
        "intake_estimated_kcal": (
            sum(row["intake_estimated_kcal"] for row in counted) if counted else None
        ),
        "expenditure_kcal": sum(row["expenditure_kcal"] for row in counted) if counted else None,
        "unconfirmed": sum(row["unconfirmed"] for row in counted),
        "gap_days": {gap: sum(gap in row["gaps"] for row in rows) for gap in BALANCE_GAPS},
    }
