"""Activities as stored: the list, one activity's summary, and plain weekly sums.

The Activities screen, the built-in assistant and an external MCP client all read activities
through here, so they cannot disagree about what a session was.

**Nothing here returns a position.** An activity's summary, laps and heart-rate zones say what
the session was; its GPS track says where the athlete lives. The track stays behind the route
endpoints the map uses, and a model is never handed it -- with the Claude backend a tool result
leaves the computer.

``weekly_load`` is **sums and nothing else**: count, time, distance and climb per sport per
week. Not a training-load score, not a fitness figure of this application's own invention: a
sum is a fact about what was recorded, and a score would be a claim about the athlete.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/mcp-tools.md``.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from ..db import Database
from . import classify, sets_and_lengths

#: The columns of an activity summary: what the list shows and what a model may read.
SUMMARY_COLUMNS: tuple[str, ...] = (
    "activity_id",
    "sport",
    "sub_sport",
    "name",
    "start_time",
    "local_date",
    "duration_s",
    "moving_duration_s",
    "distance_m",
    "elevation_gain_m",
    "avg_hr_bpm",
    "max_hr_bpm",
    "avg_speed_mps",
    "max_speed_mps",
    "kcal",
    "has_records",
)

#: The most activities one page may hold.
MAXIMUM_PAGE = 200

#: The most weeks ``weekly_load`` looks back: a year.
MAXIMUM_WEEKS = 53

#: The summary columns, read through the activity's session type where it has one: the type that
#: counts (the athlete's when they set one) and whether it is the athlete's.
_SUMMARY = ", ".join(
    [
        *(f"a.{column}" for column in SUMMARY_COLUMNS),
        "coalesce(t.override_type, t.session_type) AS session_type",
        "t.override_type IS NOT NULL AS session_type_overridden",
    ]
)
_FROM = "FROM activity a LEFT JOIN activity_session_type t ON t.activity_id = a.activity_id"


def list_activities(
    database: Database,
    *,
    limit: int = 50,
    offset: int = 0,
    sport: str | None = None,
    since: date | None = None,
    until: date | None = None,
) -> dict[str, Any]:
    """One page of activities, newest first, and how many match in all.

    *since* and *until* bound ``local_date`` inclusively: the day the athlete would name, not the
    UTC date the session started on.
    """
    classify.current(database)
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
    total = database.query_one(f"SELECT count(*) FROM activity a {where}", parameters)  # noqa: S608
    rows = database.query_dicts(
        f"SELECT {_SUMMARY} {_FROM} {where} "
        "ORDER BY a.start_time DESC, a.activity_id LIMIT ? OFFSET ?",
        [*parameters, min(max(int(limit), 1), MAXIMUM_PAGE), max(int(offset), 0)],
    )
    return {"total": int(total[0]) if total else 0, "items": rows}


def sports(database: Database) -> list[dict[str, Any]]:
    """Each sport present, with its count and totals, most frequent first."""
    return database.query_dicts(
        "SELECT sport, count(*) AS activities, "
        "coalesce(sum(distance_m), 0) AS distance_m, "
        "coalesce(sum(duration_s), 0) AS duration_s "
        "FROM activity GROUP BY sport ORDER BY activities DESC"
    )


def activity_detail(database: Database, activity_id: str) -> dict[str, Any] | None:
    """One activity's summary, its laps and its heart-rate zones; ``None`` if there is none.

    ``has_route`` says whether positions were recorded. The positions themselves are not here.
    ``session_type`` is :func:`classify.session_type_of`: the type with its explanation, or
    ``None`` for a sport the rules do not type. ``strength`` and ``pool`` are
    :mod:`sets_and_lengths`' answers when the file carried sets or lengths, ``None`` otherwise.
    """
    session_type = classify.session_type_of(database, activity_id)
    rows = database.query_dicts(
        f"SELECT {_SUMMARY} {_FROM} WHERE a.activity_id = ?",
        [activity_id],
    )
    if not rows:
        return None
    laps = database.query_dicts(
        "SELECT lap_index, start_time, duration_s, distance_m, avg_hr_bpm, max_hr_bpm, "
        "avg_speed_mps, avg_power_w, avg_cadence_rpm, elevation_gain_m, kcal "
        "FROM activity_lap WHERE activity_id = ? ORDER BY lap_index",
        [activity_id],
    )
    zones = database.query_dicts(
        "SELECT zone_index, lower_bpm, upper_bpm, duration_s "
        "FROM activity_hr_zone WHERE activity_id = ? ORDER BY zone_index",
        [activity_id],
    )
    route = database.query_one(
        "SELECT count(*) FROM activity_record WHERE activity_id = ? AND latitude IS NOT NULL",
        [activity_id],
    )
    return {
        "activity": rows[0],
        "laps": laps,
        "hr_zones": zones,
        "has_route": bool(route and route[0]),
        "session_type": session_type,
        "strength": _present(sets_and_lengths.strength_sets(database, activity_id), "sets"),
        "pool": _present(sets_and_lengths.pool_lengths(database, activity_id), "lengths"),
    }


def _present(answer: dict[str, Any] | None, key: str) -> dict[str, Any] | None:
    """*answer* when its list holds anything: a run has no sets, and saying so takes no block."""
    return answer if answer and answer[key] else None


def week_start(day: date) -> date:
    """The Monday of *day*'s week, as ISO 8601 counts weeks."""
    return day - timedelta(days=day.weekday())


def weekly_load(database: Database, *, weeks: int = 8, today: date) -> dict[str, Any]:
    """Plain sums per week and per sport, for *weeks* weeks ending with the week of *today*.

    Weeks run Monday to Sunday by ``local_date``. Every week of the range is listed, oldest
    first, including one with nothing recorded: no activity stored for a week is a fact about
    the records, and leaving the week out would hide it. ``recorded`` is the word, because a
    session done without the watch is not in them.
    """
    count = min(max(int(weeks), 1), MAXIMUM_WEEKS)
    last = week_start(today)
    first = last - timedelta(weeks=count - 1)
    # Summed per day in SQL and gathered into weeks here: the week is a weekday calculation,
    # and weekdays are computed in Python only (`docs/dev/architecture.md`), because DuckDB's
    # `dayofweek` and Python's `weekday()` number the same Sunday differently.
    rows = database.query_dicts(
        "SELECT local_date, sport, count(*) AS activities, "
        "coalesce(sum(duration_s), 0) AS duration_s, "
        "coalesce(sum(moving_duration_s), 0) AS moving_duration_s, "
        "coalesce(sum(distance_m), 0) AS distance_m, "
        "coalesce(sum(elevation_gain_m), 0) AS elevation_gain_m "
        "FROM activity WHERE local_date >= ? AND local_date < ? "
        "GROUP BY local_date, sport",
        [first, last + timedelta(weeks=1)],
    )
    sums: dict[date, dict[str, dict[str, Any]]] = {}
    for row in rows:
        sport = sums.setdefault(week_start(row["local_date"]), {}).setdefault(
            row["sport"],
            {
                "sport": row["sport"],
                "activities": 0,
                "duration_s": 0.0,
                "moving_duration_s": 0.0,
                "distance_m": 0.0,
                "elevation_gain_m": 0.0,
            },
        )
        sport["activities"] += int(row["activities"])
        for key in ("duration_s", "moving_duration_s", "distance_m", "elevation_gain_m"):
            sport[key] += float(row[key])
    result = []
    for offset in range(count):
        start = first + timedelta(weeks=offset)
        per_sport = sorted(
            sums.get(start, {}).values(), key=lambda item: (-item["activities"], item["sport"])
        )
        result.append(
            {
                "week_start": start,
                "week_end": start + timedelta(days=6),
                "complete": start + timedelta(days=6) < today,
                "activities": sum(item["activities"] for item in per_sport),
                "duration_s": sum(item["duration_s"] for item in per_sport),
                "distance_m": sum(item["distance_m"] for item in per_sport),
                "elevation_gain_m": sum(item["elevation_gain_m"] for item in per_sport),
                "sports": per_sport,
            }
        )
    return {"first_day": first, "last_day": last + timedelta(days=6), "weeks": result}
