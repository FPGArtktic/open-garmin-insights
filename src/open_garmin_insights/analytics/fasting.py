"""The fasting counter's log: start a fast, end it, correct it, and read what was kept.

One table, ``fast``, one row per fast: the span it covered, an optional goal in hours and an
optional note. The span is stored rather than a running timer, so elapsed time is the current
instant minus ``started_at``, computed by whoever reads it. Nothing here counts.

Two rules the table cannot hold are held here, inside one transaction, because DuckDB refuses a
partial unique index: **at most one fast runs at a time**, and **fasts do not overlap**. Every
time this module is given carries a zone and every time it returns is an instant in UTC, so a
fast across a clock change lasts the hours that passed, not the hours the clock showed.

Every function that needs the present takes it as *now*, as ``log_weight`` takes *today*, so a
test can plant a clock instead of racing the real one.

Describes: this module. See ``docs/adr/0032-a-fasting-counter.md`` and ``docs/dev/api.md``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from ..db import Database

#: The goal's bounds, mirrored from the table rather than tightened, for the reason
#: ``analytics.weight`` gives: a bound the database does not share is a second rule.
SHORTEST_GOAL_HOURS = 1.0
LONGEST_GOAL_HOURS = 168.0

#: How far ahead of the server's clock a time may be and still count as now. The browser that
#: sends a start time reads its own clock, a moment earlier or later than the server's.
FUTURE_SLACK = timedelta(minutes=1)

#: The longest note, as the table declares it.
LONGEST_NOTE = 500

#: Most fasts one page of the history returns.
LARGEST_PAGE = 100

#: Every code :class:`FastingError` can carry. The contract test that every code has a sentence
#: in both languages reads this set.
FASTING_CODES: frozenset[str] = frozenset(
    {
        "fast_already_ended",
        "fast_ends_before_it_starts",
        "fast_in_the_future",
        "fast_overlaps_another",
        "fast_running",
        "goal_out_of_range",
        "note_too_long",
        "time_without_zone",
        "unknown_fast",
    }
)


class FastingError(ValueError):
    """A fast, or a change to one, the log will not take. Carries a code, never a sentence."""

    def __init__(self, code: str) -> None:
        if code not in FASTING_CODES:
            raise ValueError(f"undeclared fasting code: {code}")
        super().__init__(code)
        self.code = code


_COLUMNS = (
    "fast_id, started_at, ended_at, goal_hours, note, "
    "CASE WHEN ended_at IS NULL THEN NULL "
    "ELSE epoch(ended_at) - epoch(started_at) END AS duration_s"
)


def _instant(value: datetime) -> datetime:
    """*value* in UTC. A time with no zone is refused: which instant it means is unknowable."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise FastingError("time_without_zone")
    return value.astimezone(UTC)


def _check_goal(goal_hours: float | None) -> float | None:
    if goal_hours is None:
        return None
    goal = float(goal_hours)
    if not SHORTEST_GOAL_HOURS <= goal <= LONGEST_GOAL_HOURS:
        raise FastingError("goal_out_of_range")
    return goal


def _check_note(note: str | None) -> str | None:
    if note is None:
        return None
    cleaned = note.strip()
    if len(cleaned) > LONGEST_NOTE:
        raise FastingError("note_too_long")
    return cleaned or None


def _not_ahead(moment: datetime, now: datetime) -> None:
    if moment > now + FUTURE_SLACK:
        raise FastingError("fast_in_the_future")


def _row(cursor: Any, fast_id: int) -> dict[str, Any] | None:
    found = cursor.execute(
        f"SELECT {_COLUMNS} FROM fast WHERE fast_id = ?",  # noqa: S608 - a fixed column list
        [fast_id],
    ).fetchone()
    if found is None:
        return None
    return _as_dict(found)


def _as_dict(row: tuple[Any, ...]) -> dict[str, Any]:
    fast_id, started_at, ended_at, goal_hours, note, duration_s = row
    return {
        "fast_id": int(fast_id),
        "started_at": started_at.astimezone(UTC),
        "ended_at": None if ended_at is None else ended_at.astimezone(UTC),
        "goal_hours": None if goal_hours is None else float(goal_hours),
        "note": note,
        "duration_s": None if duration_s is None else float(duration_s),
    }


def _neighbours_allow(
    cursor: Any, *, fast_id: int | None, started_at: datetime, ended_at: datetime | None
) -> None:
    """Refuse a span that would overlap any other fast.

    Two spans may touch -- one ending at the instant the next begins -- and may not share any
    time. A running fast reaches to the present for this test, which is also what keeps a second
    fast from being started, or a past one moved, into the stretch it is still counting.
    """
    clash = cursor.execute(
        """
        SELECT count(*) FROM fast
        WHERE fast_id IS DISTINCT FROM CAST(? AS BIGINT)
          AND started_at < coalesce(CAST(? AS TIMESTAMPTZ), CAST('infinity' AS TIMESTAMPTZ))
          AND coalesce(ended_at, CAST('infinity' AS TIMESTAMPTZ)) > CAST(? AS TIMESTAMPTZ)
        """,
        [fast_id, ended_at, started_at],
    ).fetchone()
    if clash and clash[0]:
        raise FastingError("fast_overlaps_another")


def start_fast(
    database: Database,
    *,
    now: datetime,
    started_at: datetime | None = None,
    goal_hours: float | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """Start a fast, now or at a time already past, with a goal or without one.

    Refused while another fast runs: one person keeps one fast at a time, and a second would make
    "how long since I last ate" have two answers. A start earlier than the end of the previous
    fast is refused as an overlap, which is the usual way to say "you were eating then".
    """
    now = _instant(now)
    start = now if started_at is None else _instant(started_at)
    _not_ahead(start, now)
    goal = _check_goal(goal_hours)
    text = _check_note(note)
    with database.transaction() as cursor:
        running = cursor.execute("SELECT count(*) FROM fast WHERE ended_at IS NULL").fetchone()
        if running and running[0]:
            raise FastingError("fast_running")
        _neighbours_allow(cursor, fast_id=None, started_at=start, ended_at=None)
        created = cursor.execute(
            "INSERT INTO fast (started_at, goal_hours, note) VALUES (?, ?, ?) RETURNING fast_id",
            [start, goal, text],
        ).fetchone()
        assert created is not None
        written = _row(cursor, int(created[0]))
    assert written is not None
    return written


def end_fast(
    database: Database, *, fast_id: int, now: datetime, ended_at: datetime | None = None
) -> dict[str, Any]:
    """End a running fast, now or at a time already past but after it began."""
    now = _instant(now)
    end = now if ended_at is None else _instant(ended_at)
    _not_ahead(end, now)
    with database.transaction() as cursor:
        current = _row(cursor, fast_id)
        if current is None:
            raise FastingError("unknown_fast")
        if current["ended_at"] is not None:
            raise FastingError("fast_already_ended")
        if end <= current["started_at"]:
            raise FastingError("fast_ends_before_it_starts")
        cursor.execute(
            "UPDATE fast SET ended_at = ?, updated_at = now() WHERE fast_id = ?", [end, fast_id]
        )
        written = _row(cursor, fast_id)
    assert written is not None
    return written


_UNCHANGED: Any = object()


def change_fast(
    database: Database,
    *,
    fast_id: int,
    now: datetime,
    started_at: datetime | None = None,
    ended_at: datetime | None = None,
    goal_hours: float | Any | None = _UNCHANGED,
    note: str | Any | None = _UNCHANGED,
) -> dict[str, Any]:
    """Correct a fast: its start, its end, its goal or its note. What is not given is kept.

    The goal and the note can be cleared, so ``None`` means "no goal" and "no note" for them and
    leaving them out means "as they were". The start and the end cannot be cleared, so ``None``
    means "unchanged": an ended fast stays ended, and a running one is ended with
    :func:`end_fast`, never here, so ending is always the one deliberate act.
    """
    now = _instant(now)
    with database.transaction() as cursor:
        current = _row(cursor, fast_id)
        if current is None:
            raise FastingError("unknown_fast")
        start = current["started_at"] if started_at is None else _instant(started_at)
        if ended_at is not None and current["ended_at"] is None:
            raise FastingError("fast_running")
        end = current["ended_at"] if ended_at is None else _instant(ended_at)
        _not_ahead(start, now)
        if end is not None:
            _not_ahead(end, now)
            if end <= start:
                raise FastingError("fast_ends_before_it_starts")
        goal = current["goal_hours"] if goal_hours is _UNCHANGED else _check_goal(goal_hours)
        text = current["note"] if note is _UNCHANGED else _check_note(note)
        _neighbours_allow(cursor, fast_id=fast_id, started_at=start, ended_at=end)
        cursor.execute(
            "UPDATE fast SET started_at = ?, ended_at = ?, goal_hours = ?, note = ?, "
            "updated_at = now() WHERE fast_id = ?",
            [start, end, goal, text, fast_id],
        )
        written = _row(cursor, fast_id)
    assert written is not None
    return written


def delete_fast(database: Database, *, fast_id: int) -> None:
    """Remove a fast, running or ended. The only way to undo one started by mistake."""
    with database.transaction() as cursor:
        if _row(cursor, fast_id) is None:
            raise FastingError("unknown_fast")
        cursor.execute("DELETE FROM fast WHERE fast_id = ?", [fast_id])


def fasting_log(database: Database, *, limit: int = 20, offset: int = 0) -> dict[str, Any]:
    """The running fast, if any, and one page of the ended ones, newest first.

    ``last_goal_hours`` is the goal of the most recent fast, ended or running, so the screen can
    offer the person's own last choice again. ``has_fasted`` tells "no goal last time" apart
    from "no fast yet", which ``None`` alone cannot.
    """
    limit = max(1, min(int(limit), LARGEST_PAGE))
    offset = max(0, int(offset))
    running = database.query(
        f"SELECT {_COLUMNS} FROM fast WHERE ended_at IS NULL"  # noqa: S608 - a fixed column list
    )
    ended = database.query(
        f"SELECT {_COLUMNS} FROM fast WHERE ended_at IS NOT NULL "  # noqa: S608 - fixed columns
        "ORDER BY started_at DESC LIMIT ? OFFSET ?",
        [limit, offset],
    )
    total = database.query_one("SELECT count(*) FROM fast WHERE ended_at IS NOT NULL")
    latest = database.query_one("SELECT goal_hours FROM fast ORDER BY started_at DESC LIMIT 1")
    return {
        "running": _as_dict(running[0]) if running else None,
        "ended": [_as_dict(row) for row in ended],
        "ended_total": int(total[0]) if total else 0,
        "limit": limit,
        "offset": offset,
        "has_fasted": latest is not None,
        "last_goal_hours": None if latest is None or latest[0] is None else float(latest[0]),
    }
