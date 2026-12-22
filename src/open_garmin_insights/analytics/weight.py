"""The body-weight log: what was recorded, which figure stands for a day, and where it is going.

One table, ``weight``, keyed on ``(day, source)``. That key is the whole design problem here and
the reason this module exists rather than a query in ``api/``: a smart scale syncing through
Garmin and the athlete typing a figure both write the same day, so a day can hold more than one
weight and something has to decide which one the day *is*.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/database.md``.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from ..db import Database
from .trend import MAXIMUM_WINDOW_DAYS, MINIMUM_DAYS_FOR_A_TREND, theil_sen

#: The only source this application writes. Garmin and FIT rows arrive from an import.
OWN_SOURCE = "manual"

#: The table's own bounds, mirrored rather than tightened.
#:
#: ``weight`` declares ``kg > 0 AND kg < 500`` and ``body_fat_pct`` between 0 and 100. They are
#: repeated here so a typed figure is refused with a message that says which figure and why,
#: instead of arriving as a constraint violation the interface can only call "invalid". They are
#: **not** narrowed to something more human -- 30 to 250, say -- because a bound the database
#: does not share is a second rule: a sync could then store a row this screen refuses to accept,
#: and the log would hold a figure the user cannot edit.
LIGHTEST_KG = 0.0
HEAVIEST_KG = 500.0

#: How a day with more than one recorded weight is settled, best first.
#:
#: The athlete's own entry wins, which is the rule this project already follows for an exercise
#: label and for a session type: a figure somebody typed on purpose outranks one that arrived by
#: itself. A FIT file comes last because it is the least deliberate of the three.
#:
#: **The winning row is taken whole, never field by field.** On a day where the scale recorded
#: 79.4 kg with 18% fat and the athlete typed 79.0 with no fat figure, the answer is 79.0 and no
#: fat figure -- not 79.0 with the scale's 18%, which is a row nobody ever measured. What the
#: other sources recorded is returned alongside, under ``others``, so choosing one hides nothing.
SOURCE_ORDER = ("manual", "garmin", "fit")

#: Every code :class:`WeightError` can carry, declared for the same reason the diary declares its
#: own: the contract test that checks each code has a sentence in both languages reads the
#: backend for ``detail="..."``, and the router hands ``detail`` a variable.
WEIGHT_CODES: frozenset[str] = frozenset(
    {
        "body_fat_out_of_range",
        "day_in_the_future",
        "unknown_weight_entry",
        "weight_out_of_range",
    }
)


class WeightError(ValueError):
    """A figure or a day the log will not take. Carries a code, never a sentence."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _chosen_rows(database: Database, *, since: date, until: date) -> list[dict[str, Any]]:
    """One row per day in the window, settled by :data:`SOURCE_ORDER`.

    ``QUALIFY`` with a window function, verified against the installed DuckDB rather than
    assumed. The ordering is written as a ``CASE`` over the three known sources instead of being
    interpolated from :data:`SOURCE_ORDER`, because a column's values do not belong in SQL text
    built in Python -- and because the table's own ``CHECK`` already names exactly these three.
    """
    return database.query_dicts(
        "SELECT day, kg, body_fat_pct, muscle_mass_kg, body_water_pct, bmi, source "
        "FROM weight WHERE day >= CAST(? AS DATE) AND day <= CAST(? AS DATE) "
        "QUALIFY row_number() OVER ("
        "  PARTITION BY day"
        "  ORDER BY CASE source WHEN 'manual' THEN 0 WHEN 'garmin' THEN 1 ELSE 2 END"
        ") = 1 ORDER BY day",
        [since, until],
    )


def _others(database: Database, *, since: date, until: date) -> dict[date, list[dict[str, Any]]]:
    """Every row a day holds that did not win, so the screen can say a figure was set aside."""
    rows = database.query_dicts(
        "SELECT day, kg, source FROM weight "
        "WHERE day >= CAST(? AS DATE) AND day <= CAST(? AS DATE) "
        "QUALIFY row_number() OVER ("
        "  PARTITION BY day"
        "  ORDER BY CASE source WHEN 'manual' THEN 0 WHEN 'garmin' THEN 1 ELSE 2 END"
        ") > 1 ORDER BY day, source",
        [since, until],
    )
    out: dict[date, list[dict[str, Any]]] = {}
    for row in rows:
        out.setdefault(row["day"], []).append({"source": row["source"], "kg": float(row["kg"])})
    return out


def _window(days: int) -> int:
    return max(1, min(int(days), MAXIMUM_WINDOW_DAYS))


def weight_log(database: Database, *, days: int = 90, today: date) -> dict[str, Any]:
    """What was recorded in the window, newest day first, one entry per day.

    *today* is required for the same reason it is in ``recovery_trend``: a window has to be
    counted from a day, and only the caller knows which zone that day belongs to.
    """
    window = _window(days)
    since = date.fromordinal(today.toordinal() - window + 1)
    chosen = _chosen_rows(database, since=since, until=today)
    others = _others(database, since=since, until=today)

    entries = [
        {
            "day": row["day"],
            "kg": float(row["kg"]),
            "body_fat_pct": None if row["body_fat_pct"] is None else float(row["body_fat_pct"]),
            "muscle_mass_kg": (
                None if row["muscle_mass_kg"] is None else float(row["muscle_mass_kg"])
            ),
            "body_water_pct": (
                None if row["body_water_pct"] is None else float(row["body_water_pct"])
            ),
            "bmi": None if row["bmi"] is None else float(row["bmi"]),
            "source": row["source"],
            "editable": row["source"] == OWN_SOURCE,
            "others": others.get(row["day"], []),
        }
        for row in reversed(chosen)
    ]
    return {"window_days": window, "entries": entries}


def weight_trend(database: Database, *, days: int = 90, today: date) -> dict[str, Any]:
    """Weight over the window: every measured day, and a line only when one is earned.

    The same contract as a recovery trend, and the same restraint: below
    :data:`MINIMUM_DAYS_FOR_A_TREND` measured days ``trend`` is ``None`` rather than a line
    through too few points. Day-to-day body weight moves with water far more than with anything
    the athlete did, so a line through four days would be a drawing of the last four showers.

    ``better`` is ``None``. Neither direction is good in itself: the same half-kilogram is a win
    to one person and a loss to another, and this application does not decide which.
    """
    window = _window(days)
    since = date.fromordinal(today.toordinal() - window + 1)
    points = [
        {"day": row["day"], "value": float(row["kg"])}
        for row in _chosen_rows(database, since=since, until=today)
    ]
    return {
        "metric": "weight_kg",
        "unit": "kg",
        "better": None,
        "window_days": window,
        "days_with_data": len(points),
        "days_needed": MINIMUM_DAYS_FOR_A_TREND,
        "points": points,
        "trend": theil_sen(points) if len(points) >= MINIMUM_DAYS_FOR_A_TREND else None,
    }


def log_weight(
    database: Database,
    *,
    day: date,
    kg: float,
    body_fat_pct: float | None = None,
    today: date,
) -> dict[str, Any]:
    """Record or replace the athlete's own figure for a day.

    Always ``(day, 'manual')``: this application writes nothing else, so an entry made here can
    never overwrite what a sync brought in. Writing the same day twice replaces, which is what
    makes a correction possible and what makes the write idempotent.

    A day after *today* is refused. The windows above end at today, so a figure for tomorrow
    would save and then be invisible, which reads as the save having failed.
    """
    if day > today:
        raise WeightError("day_in_the_future")
    if not LIGHTEST_KG < float(kg) < HEAVIEST_KG:
        raise WeightError("weight_out_of_range")
    if body_fat_pct is not None and not 0.0 <= float(body_fat_pct) <= 100.0:
        raise WeightError("body_fat_out_of_range")

    database.execute(
        "INSERT INTO weight (day, source, kg, body_fat_pct) VALUES (?, ?, ?, ?) "
        "ON CONFLICT (day, source) DO UPDATE SET kg = excluded.kg, "
        "body_fat_pct = excluded.body_fat_pct, updated_at = now()",
        [day, OWN_SOURCE, float(kg), None if body_fat_pct is None else float(body_fat_pct)],
    )
    return {
        "day": day,
        "kg": float(kg),
        "body_fat_pct": None if body_fat_pct is None else float(body_fat_pct),
        "source": OWN_SOURCE,
    }


def delete_weight(database: Database, *, day: date) -> None:
    """Remove the athlete's own entry for a day. A synced row is never deleted from here.

    Deleting a Garmin row would be undone by the next sync and would read as the application
    losing data; the figure to change is the one this application owns.
    """
    rows = database.query_dicts(
        "SELECT day FROM weight WHERE day = CAST(? AS DATE) AND source = ?", [day, OWN_SOURCE]
    )
    if not rows:
        raise WeightError("unknown_weight_entry")
    database.execute(
        "DELETE FROM weight WHERE day = CAST(? AS DATE) AND source = ?", [day, OWN_SOURCE]
    )
