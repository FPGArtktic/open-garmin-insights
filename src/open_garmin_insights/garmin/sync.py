"""Incremental sync from Garmin Connect: activities, daily summaries, sleep and HRV.

Read-only: it reaches Garmin only through :class:`~.auth.GarminSession`, which has nothing that
writes. Every activity is the watch's original file handed to ``import_fit``, the function an
upload goes through, so the two deduplicate against each other. See
docs/adr/0020-garmin-connect-sync.md.

**The field names are the library's, not measured.** Nothing in this repository can reach the
real service, so every key read below is a field ``garminconnect.typed`` models, listed in
:data:`READ_FIELDS`; a test checks each against the installed library's models. A field Garmin
does not send reads as missing, and its column stays ``NULL``: nothing is guessed.

Progress is committed **per day**, with the stream's ``sync_state`` row in the same transaction,
so a run stopped by a rate limit, a cancel or a closed laptop resumes from the last stored day.

Describes: this module. See ``docs/dev/database.md`` for ``sync_state``.
"""

from __future__ import annotations

import datetime as dt
import io
import logging
import math
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .auth import (
    AUTH_REJECTED,
    NOT_CONNECTED,
    NOT_FOUND,
    OFFLINE,
    RATE_LIMITED,
    Factory,
    GarminError,
    GarminSession,
    OfflineCheck,
    open_session,
)
from .fit_import import FileOutcome, import_fit
from .fit_import import _log as log_outcome

if TYPE_CHECKING:  # pragma: no cover - imported for types only
    from ..db import Database
    from ..jobs import Job

logger = logging.getLogger(__name__)

#: The streams, in the order a run takes them. Weigh-ins are not one: the library models no
#: weigh-in answer, and a mapper written from memory is what ADR 0020 refuses.
DAILY_STREAMS = ("daily_summary", "sleep", "hrv")
STREAMS = ("activities", *DAILY_STREAMS)
#: The `sync_state` row that says how the account itself stands.
ACCOUNT = "account"
#: How many already-stored days every run fetches again, before today.
REFETCH_DAYS = 3
#: The job kind on the board and the progress stream.
JOB_KIND = "garmin_sync"
CANCELLED = "garmin_sync_cancelled"
#: Why an activity produced nothing, as `import_log.detail` holds it.
NO_ORIGINAL_FILE = "garmin_no_original_file"

#: Every field read here, by the `garminconnect.typed` model that declares it.
READ_FIELDS: dict[str, tuple[str, ...]] = {
    "DailyStats": (
        "calendarDate",
        "totalSteps",
        "totalDistanceMeters",
        "floorsAscended",
        "activeKilocalories",
        "bmrKilocalories",
        "totalKilocalories",
        "restingHeartRate",
        "minHeartRate",
        "maxHeartRate",
        "averageStressLevel",
        "maxStressLevel",
        "bodyBatteryLowestValue",
        "bodyBatteryHighestValue",
        "moderateIntensityMinutes",
        "vigorousIntensityMinutes",
    ),
    "SleepData": ("dailySleepDTO",),
    "DailySleepDTO": (
        "calendarDate",
        "sleepTimeSeconds",
        "deepSleepSeconds",
        "lightSleepSeconds",
        "remSleepSeconds",
        "awakeSleepSeconds",
        "sleepStartTimestampGMT",
        "sleepEndTimestampGMT",
        "avgSleepHRV",
        "avgSpO2",
        "averageRespirationValue",
        "sleepScores",
    ),
    "SleepScores": ("overall",),
    "SleepScoreValue": ("value",),
    "HrvData": ("hrvSummary",),
    "HrvSummary": (
        "calendarDate",
        "weeklyAvg",
        "lastNightAvg",
        "lastNight5MinHigh",
        "status",
        "baseline",
    ),
    "HrvBaseline": ("balancedLow", "balancedUpper"),
    "Activity": ("activityId",),
}


# -- reading one answer -----------------------------------------------------------------------


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _whole(value: Any, *, lowest: float = 0) -> int | None:
    """A count, or ``None``. Garmin's own "no reading" values are negative, never a count."""
    number = _number(value)
    if number is None or number < lowest:
        return None
    return round(number)


def _amount(value: Any) -> float | None:
    number = _number(value)
    return number if number is not None and number >= 0 else None


def _same_day(answer: dict[str, Any], day: dt.date) -> bool:
    """An answer for another day than the one asked is not filed under this one."""
    stated = answer.get("calendarDate")
    return stated is None or stated == day.isoformat()


def _from_epoch_ms(value: Any) -> dt.datetime | None:
    """The library documents its sleep timestamps as epoch milliseconds (``health.py``)."""
    number = _number(value)
    if number is None:
        return None
    moment = dt.datetime.fromtimestamp(number / 1000, tz=dt.UTC)
    return moment if 2000 <= moment.year <= 2100 else None


def daily_summary_row(answer: dict[str, Any] | None, day: dt.date) -> dict[str, Any] | None:
    if not answer or not _same_day(answer, day):
        return None
    row = {
        "steps": _whole(answer.get("totalSteps")),
        "distance_m": _amount(answer.get("totalDistanceMeters")),
        "floors_climbed": _whole(answer.get("floorsAscended")),
        "active_kcal": _whole(answer.get("activeKilocalories")),
        "bmr_kcal": _whole(answer.get("bmrKilocalories")),
        "total_kcal": _whole(answer.get("totalKilocalories")),
        "resting_hr_bpm": _whole(answer.get("restingHeartRate"), lowest=1),
        "min_hr_bpm": _whole(answer.get("minHeartRate"), lowest=1),
        "max_hr_bpm": _whole(answer.get("maxHeartRate"), lowest=1),
        "avg_stress": _whole(answer.get("averageStressLevel")),
        "max_stress": _whole(answer.get("maxStressLevel")),
        "body_battery_min": _whole(answer.get("bodyBatteryLowestValue")),
        "body_battery_max": _whole(answer.get("bodyBatteryHighestValue")),
        "intensity_minutes_moderate": _whole(answer.get("moderateIntensityMinutes")),
        "intensity_minutes_vigorous": _whole(answer.get("vigorousIntensityMinutes")),
    }
    if all(value is None for value in row.values()):
        return None
    return {"day": day, **row}


def sleep_row(answer: dict[str, Any] | None, day: dt.date) -> dict[str, Any] | None:
    night = (answer or {}).get("dailySleepDTO")
    if not isinstance(night, dict) or not _same_day(night, day):
        return None
    duration = _amount(night.get("sleepTimeSeconds"))
    start = _from_epoch_ms(night.get("sleepStartTimestampGMT"))
    if not duration and start is None:
        return None  # a day with no recorded night is not a night of zero seconds
    scores = night.get("sleepScores")
    overall = scores.get("overall") if isinstance(scores, dict) else None
    score = overall.get("value") if isinstance(overall, dict) else None
    return {
        "day": day,
        "start_time": start,
        "end_time": _from_epoch_ms(night.get("sleepEndTimestampGMT")),
        "duration_s": duration,
        "deep_s": _amount(night.get("deepSleepSeconds")),
        "light_s": _amount(night.get("lightSleepSeconds")),
        "rem_s": _amount(night.get("remSleepSeconds")),
        "awake_s": _amount(night.get("awakeSleepSeconds")),
        "sleep_score": _whole(score),
        "avg_spo2_pct": _amount(night.get("avgSpO2")),
        "avg_respiration_brpm": _amount(night.get("averageRespirationValue")),
        "avg_hrv_ms": _amount(night.get("avgSleepHRV")),
    }


def hrv_row(answer: dict[str, Any] | None, day: dt.date) -> dict[str, Any] | None:
    summary = (answer or {}).get("hrvSummary")
    if not isinstance(summary, dict) or not _same_day(summary, day):
        return None
    baseline = summary.get("baseline") if isinstance(summary.get("baseline"), dict) else {}
    status = summary.get("status")
    row = {
        "last_night_avg_ms": _amount(summary.get("lastNightAvg")),
        "last_night_5min_high_ms": _amount(summary.get("lastNight5MinHigh")),
        "weekly_avg_ms": _amount(summary.get("weeklyAvg")),
        "baseline_low_ms": _amount(baseline.get("balancedLow")),
        "baseline_high_ms": _amount(baseline.get("balancedUpper")),
        # A code, not a sentence. Stored lower-case, as the Recovery screen's labels are keyed:
        # the library does not say which case Garmin sends, and reports say upper.
        "status": status.strip().lower() if isinstance(status, str) and status.strip() else None,
    }
    if all(value is None for value in row.values()):
        return None
    return {"day": day, **row}


# -- sync_state -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StreamState:
    stream: str
    last_synced_through: dt.date | None = None
    last_run_at: dt.datetime | None = None
    last_status: str | None = None
    last_error_code: str | None = None
    cursor: str | None = None


def read_state(database: Database) -> dict[str, StreamState]:
    rows = database.query(
        "SELECT stream, last_synced_through, last_run_at, last_status, last_error_code, cursor "
        "FROM sync_state"
    )
    return {row[0]: StreamState(*row) for row in rows}


_UPSERT_STATE = (
    "INSERT INTO sync_state (stream, last_synced_through, last_run_at, last_status, "
    "last_error_code, cursor) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (stream) DO UPDATE SET "
    "last_synced_through = excluded.last_synced_through, last_run_at = excluded.last_run_at, "
    "last_status = excluded.last_status, last_error_code = excluded.last_error_code, "
    "cursor = excluded.cursor"
)


def _write_state(cursor: Any, state: StreamState) -> None:
    cursor.execute(
        _UPSERT_STATE,
        [
            state.stream,
            state.last_synced_through,
            state.last_run_at,
            state.last_status,
            state.last_error_code,
            state.cursor,
        ],
    )


def forget_account_state(database: Database) -> None:
    """A new login clears a refused one, so the schedule may run again."""
    database.execute("DELETE FROM sync_state WHERE stream = ?", [ACCOUNT])


def first_day(state: StreamState | None, today: dt.date, backfill_days: int) -> dt.date:
    """Where a stream starts: the backfill on a first run, else the last stored days again."""
    if state is None or state.last_synced_through is None:
        return today - dt.timedelta(days=max(1, backfill_days) - 1)
    return min(state.last_synced_through - dt.timedelta(days=REFETCH_DAYS - 1), today)


# -- writing ----------------------------------------------------------------------------------

_TABLES = {"daily_summary": daily_summary_row, "sleep": sleep_row, "hrv": hrv_row}


def _upsert(cursor: Any, table: str, row: dict[str, Any]) -> None:
    columns = [*row, "source", "updated_at"]
    values = [*row.values(), "garmin", dt.datetime.now(dt.UTC)]
    updates = ", ".join(f"{name} = excluded.{name}" for name in columns if name != "day")
    cursor.execute(
        f"INSERT INTO {table} ({', '.join(columns)}) "  # noqa: S608 - fixed names, see _TABLES
        f"VALUES ({', '.join('?' for _ in columns)}) ON CONFLICT (day) DO UPDATE SET {updates}",
        values,
    )


def _fetch(session: GarminSession, stream: str, day: dt.date) -> dict[str, Any] | None:
    try:
        if stream == "daily_summary":
            return session.daily_summary(day)
        if stream == "sleep":
            return session.sleep(day)
        return session.hrv(day)
    except GarminError as error:
        if error.code == NOT_FOUND:
            return None  # nothing recorded that day
        raise


def _already_fetched(database: Database, activity_id: str) -> bool:
    row = database.query_one(
        "SELECT 1 FROM import_log WHERE kind = 'garmin' AND filename LIKE ? "
        "AND result <> 'error' LIMIT 1",
        [f"garmin-{activity_id}.%"],
    )
    return row is not None


def _import_original(
    database: Database, activity_id: str, data: bytes, time_zone: str
) -> list[FileOutcome]:
    """Every FIT file in what Garmin sent, through the upload path's own `import_fit`."""
    name = f"garmin-{activity_id}.fit"
    if data[8:12] == b".FIT":
        return [import_fit(database, name, data, time_zone, kind="garmin", source="garmin")]
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        outcome = FileOutcome(name, "unsupported", NO_ORIGINAL_FILE)
        log_outcome(database, outcome, "garmin")
        return [outcome]
    with archive:
        members = [i for i in archive.infolist() if i.filename.lower().endswith(".fit")]
        if not members:
            outcome = FileOutcome(name, "unsupported", NO_ORIGINAL_FILE)
            log_outcome(database, outcome, "garmin")
            return [outcome]
        outcomes = []
        for index, member in enumerate(members):
            member_name = name if len(members) == 1 else f"garmin-{activity_id}.{index + 1}.fit"
            outcomes.append(
                import_fit(
                    database,
                    member_name,
                    archive.read(member),
                    time_zone,
                    kind="garmin",
                    source="garmin",
                )
            )
        return outcomes


# -- one run ----------------------------------------------------------------------------------


@dataclass
class _Tally:
    done: int = 0
    total: int = 0
    days: dict[str, int] = field(default_factory=lambda: dict.fromkeys(DAILY_STREAMS, 0))
    activities: dict[str, int] = field(
        default_factory=lambda: dict.fromkeys(
            ("imported", "duplicate", "unsupported", "error", "skipped"), 0
        )
    )

    def as_dict(self) -> dict[str, Any]:
        return {"days": dict(self.days), "activities": dict(self.activities)}


def run(
    database: Database,
    session: GarminSession,
    *,
    today: dt.date,
    backfill_days: int,
    time_zone: str = "UTC",
    job: Job | None = None,
    now: Callable[[], dt.datetime] | None = None,
) -> dict[str, Any]:
    """One sync. Returns what it stored; raises :class:`GarminError` when it had to stop.

    Whatever stopped it, every day already stored stays stored, and the ``account`` row says why.
    """
    clock = now or (lambda: dt.datetime.now(dt.UTC))
    yesterday = today - dt.timedelta(days=1)
    states = read_state(database)
    tally = _Tally()

    def step() -> None:
        tally.done += 1
        if job is not None:
            job.progress(tally.done, tally.total)

    def stop_if_asked() -> None:
        """Before every request, so a cancel stops the sync before Garmin is asked again."""
        if job is not None and job.cancel_requested:
            raise GarminError(CANCELLED)

    try:
        start = first_day(states.get("activities"), today, backfill_days)
        listed = session.activities_between(start, today)
        waiting = []
        for item in listed:
            activity_id = item.get("activityId")
            if isinstance(activity_id, bool) or not isinstance(activity_id, int):
                continue
            if _already_fetched(database, str(activity_id)):
                tally.activities["skipped"] += 1
            else:
                waiting.append(str(activity_id))
        plans = {
            stream: _days(first_day(states.get(stream), today, backfill_days), today)
            for stream in DAILY_STREAMS
        }
        tally.total = len(waiting) + sum(len(days) for days in plans.values())
        if job is not None:
            job.progress(0, tally.total)

        for activity_id in waiting:
            stop_if_asked()
            try:
                data = session.original_file(int(activity_id))
            except GarminError as error:
                if error.code != NOT_FOUND:
                    raise
                data = b""
            for outcome in _import_original(database, activity_id, data, time_zone):
                tally.activities[outcome.result] += 1
            step()
        _advance(database, "activities", yesterday, clock())

        for stream, days in plans.items():
            for day in days:
                stop_if_asked()
                row = _TABLES[stream](_fetch(session, stream, day), day)
                with database.transaction() as cursor:
                    if row is not None:
                        _upsert(cursor, stream, row)
                        tally.days[stream] += 1
                    current = _through(cursor, stream)
                    _write_state(
                        cursor,
                        StreamState(
                            stream,
                            _later(current, min(day, yesterday)),
                            clock(),
                            "ok",
                            None,
                        ),
                    )
                step()
    except GarminError as error:
        _record_account(database, states.get(ACCOUNT), error.code, clock())
        raise
    _record_account(database, states.get(ACCOUNT), None, clock())
    return tally.as_dict()


def sync_now(
    database: Database,
    *,
    offline: OfflineCheck,
    today: dt.date,
    backfill_days: int,
    time_zone: str = "UTC",
    factory: Factory | None = None,
    job: Job | None = None,
    now: Callable[[], dt.datetime] | None = None,
) -> dict[str, Any]:
    """Open a session from the stored tokens and run. What every way of starting a sync calls.

    A refusal at sign-in is recorded like one during the run: a token Garmin rejects when the
    session opens is the commonest way a login ends, and the schedule must hear about it.
    """
    clock = now or (lambda: dt.datetime.now(dt.UTC))
    try:
        session = open_session(offline, factory)
    except GarminError as error:
        if error.code != NOT_CONNECTED:
            _record_account(database, read_state(database).get(ACCOUNT), error.code, clock())
        raise
    result = run(
        database,
        session,
        today=today,
        backfill_days=backfill_days,
        time_zone=time_zone,
        job=job,
        now=clock,
    )
    # Once for the whole run: every activity it brought in went through import_fit one at a time.
    from ..analytics import classify  # here, not at the top: analytics reads what this writes

    classify.refresh_after_import(database)
    return result


def _days(first: dt.date, last: dt.date) -> list[dt.date]:
    return [first + dt.timedelta(days=n) for n in range((last - first).days + 1)]


def _through(cursor: Any, stream: str) -> dt.date | None:
    row = cursor.execute(
        "SELECT last_synced_through FROM sync_state WHERE stream = ?", [stream]
    ).fetchone()
    return row[0] if row else None


def _later(current: dt.date | None, candidate: dt.date) -> dt.date:
    """Refetching an older day must never move a stream backwards."""
    return candidate if current is None or candidate > current else current


def _advance(database: Database, stream: str, through: dt.date, at: dt.datetime) -> None:
    with database.transaction() as cursor:
        current = _through(cursor, stream)
        _write_state(cursor, StreamState(stream, _later(current, through), at, "ok", None))


def _record_account(
    database: Database, previous: StreamState | None, code: str | None, at: dt.datetime
) -> None:
    """How the account stands after a run, which is what the schedule decides from."""
    if code == OFFLINE:
        return  # offline mode stopped it; that says nothing about the account
    if code == CANCELLED:
        status, error, cursor = "cancelled", None, previous.cursor if previous else None
    elif code is None:
        status, error, cursor = "ok", None, None
    elif code == RATE_LIMITED:
        again = previous is not None and previous.last_status == "rate_limited"
        count = int(previous.cursor or 0) + 1 if again and previous is not None else 1
        status, error, cursor = "rate_limited", code, str(count)
    elif code == AUTH_REJECTED:
        status, error, cursor = "auth_rejected", code, None
    else:
        status, error, cursor = "unreachable", code, None
    with database.transaction() as transaction:
        _write_state(transaction, StreamState(ACCOUNT, None, at, status, error, cursor))


# -- the schedule's question ------------------------------------------------------------------

#: The first wait after a rate limit, doubled each time it happens again, up to a day.
BACKOFF = dt.timedelta(hours=1)
BACKOFF_CAP = dt.timedelta(hours=24)


def due_at(
    database: Database, *, interval_hours: int, connected: bool, offline: bool
) -> dt.datetime | None:
    """When the next scheduled sync may run, or ``None`` while it must not run at all.

    Not in offline mode, not without a login, and **never after a refused login**: retrying a
    token Garmin rejected is how an account gets locked, so only a new login clears that.
    """
    if offline or not connected:
        return None
    account = read_state(database).get(ACCOUNT)
    if account is None or account.last_run_at is None:
        return dt.datetime.min.replace(tzinfo=dt.UTC)
    if account.last_status == "auth_rejected":
        return None
    if account.last_status == "rate_limited":
        times = max(1, int(account.cursor or 1))
        wait = min(BACKOFF_CAP, BACKOFF * 2 ** (times - 1))
        return account.last_run_at + wait
    return account.last_run_at + dt.timedelta(hours=max(1, interval_hours))
