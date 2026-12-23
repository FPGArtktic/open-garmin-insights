"""Import activity data from FIT files.

Works in both operating modes and needs no network, so it is also the fallback
when the unofficial Garmin API breaks. Every write is idempotent: re-importing a
file changes nothing and is reported as a duplicate.

Built against the files a Fenix 7 actually produces, which is why several fields
are read under two names (``enhanced_avg_speed`` before ``avg_speed``) and why
unknown message types are skipped rather than treated as errors: a real file
carries dozens of them.

Describes: this module. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..db import Database

logger = logging.getLogger(__name__)

Outcome = Literal["imported", "duplicate", "unsupported", "error"]

# A FIT position is in semicircles: a signed 32-bit angle over the full circle.
_SEMICIRCLE_TO_DEGREES = 180.0 / (2**31)

# The archives Garmin exports hold more than activities; these never parse as one.
_SKIPPED_SUFFIXES = (".json", ".csv", ".txt", ".xml", ".html", ".pdf", ".md")


@dataclass(frozen=True, slots=True)
class FileOutcome:
    """What happened to one file, for the per-file result list the UI shows."""

    filename: str
    result: Outcome
    detail: str | None = None
    """Why, in one of two forms, and the interface tells them apart by shape.

    A lowercase code such as ``not_a_fit_file`` is a decision this application made, and the
    interface has a sentence for it in each language. Anything else is the words of a library
    that failed -- a diagnostic, shown as it came, because inventing a translation for an
    exception nobody has seen would be a worse lie than leaving it in English.

    `None` where the result already says everything: a duplicate needs no reason.
    """

    activity_id: str | None = None


@dataclass(slots=True)
class ParsedActivity:
    """One activity, already mapped onto the database's own column names."""

    activity: dict[str, Any]
    laps: list[dict[str, Any]] = field(default_factory=list)
    records: list[dict[str, Any]] = field(default_factory=list)
    hr_zones: list[dict[str, Any]] = field(default_factory=list)
    sets: list[dict[str, Any]] = field(default_factory=list)
    lengths: list[dict[str, Any]] = field(default_factory=list)


class UnsupportedFitFileError(Exception):
    """The file parsed, but holds no activity this application can store.

    Carries a ``code`` as well as a sentence. The sentence is for the log and for a developer
    reading a traceback; the code is what reaches the interface, because the interface is read
    in two languages and the backend has no business choosing which. The sentence is never
    shown to anybody.
    """

    def __init__(self, code: str, message: str | None = None) -> None:
        super().__init__(message or code)
        self.code = code


def _decode(data: bytes) -> dict[str, list[dict[str, Any]]]:
    """Decode FIT bytes into messages. Imported lazily: the SDK is not cheap."""
    from garmin_fit_sdk import Decoder, Stream

    decoder = Decoder(Stream.from_bytes_io(io.BytesIO(data)))
    if not decoder.is_fit():
        raise UnsupportedFitFileError("not_a_fit_file", "not a FIT file")
    messages, errors = decoder.read()
    if errors:
        # A truncated file still yields the messages that came before the fault,
        # so the errors are worth noting without discarding the activity.
        logger.warning("FIT decoding reported %d problem(s): %s", len(errors), errors[0])
    return messages


def _pick(mapping: dict[str, Any], *names: str) -> Any:
    """First of *names* present and not None. FIT spells the same thing twice."""
    for name in names:
        value = mapping.get(name)
        if value is not None:
            return value
    return None


def _degrees(semicircles: Any) -> float | None:
    if not isinstance(semicircles, int):
        return None
    return semicircles * _SEMICIRCLE_TO_DEGREES


def _cadence(mapping: dict[str, Any], whole: str, fractional: str) -> float | None:
    """Cadence, with the fractional part FIT stores separately."""
    base = mapping.get(whole)
    if base is None:
        return None
    extra = mapping.get(fractional) or 0.0
    return float(base) + float(extra)


def _as_int(value: Any) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None


def _as_float(value: Any) -> float | None:
    return float(value) if isinstance(value, (int, float)) else None


def _local_offset(activity_message: dict[str, Any]) -> timedelta | None:
    """The device's own UTC offset, from the activity message.

    ``local_timestamp`` arrives as raw FIT seconds, not a datetime, so it has to
    be compared against the converted ``timestamp`` by hand. Taking the offset
    from the file rather than from the user's settings keeps an activity on the
    day it happened even when it happened in another country.
    """
    from garmin_fit_sdk import FIT_EPOCH_S

    local = activity_message.get("local_timestamp")
    stamp = activity_message.get("timestamp")
    if not isinstance(local, int) or not isinstance(stamp, datetime):
        return None
    offset_s = local - (stamp.timestamp() - FIT_EPOCH_S)
    # Real offsets are whole or half hours; anything else means a misread field.
    if abs(offset_s) > 15 * 3600:
        return None
    return timedelta(seconds=round(offset_s / 60) * 60)


def _local_date(start: datetime, offset: timedelta | None, time_zone: str) -> date:
    if offset is not None:
        return (start + offset).date()
    try:
        return start.astimezone(ZoneInfo(time_zone)).date()
    except (ZoneInfoNotFoundError, ValueError):
        return start.date()


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _dedupe_key(file_id: dict[str, Any], session: dict[str, Any], start: datetime) -> str:
    """A stable identity for the activity.

    The FIT file id is used when it is there, because it identifies the same
    recording even after the file is renamed. It is hashed rather than stored
    plainly: it contains the device's serial number, which the application has no
    reason to keep in readable form.
    """
    serial = file_id.get("serial_number")
    created = file_id.get("time_created")
    if serial is not None and isinstance(created, datetime):
        raw = (
            f"{file_id.get('manufacturer')}:{serial}:{created.timestamp()}:{file_id.get('number')}"
        )
        return f"fit:{_digest(raw)}"
    duration = _as_float(_pick(session, "total_timer_time", "total_elapsed_time")) or 0.0
    raw = f"{start.isoformat()}:{session.get('sport')}:{round(duration)}"
    return f"start:{_digest(raw)}"


def parse_activity(data: bytes, time_zone: str = "UTC") -> ParsedActivity:
    """Map one FIT activity file onto the database's columns.

    Raises :class:`UnsupportedFitFileError` for a file that is not an activity, such
    as the monitoring and device files that sit beside them on the watch.
    """
    messages = _decode(data)
    sessions = messages.get("session_mesgs") or []
    if not sessions:
        raise UnsupportedFitFileError(
            "not_an_activity_file", "no session message: not an activity file"
        )

    session = sessions[0]
    file_id = (messages.get("file_id_mesgs") or [{}])[0]
    activity_message = (messages.get("activity_mesgs") or [{}])[0]

    start = _pick(session, "start_time", "timestamp")
    if not isinstance(start, datetime):
        raise UnsupportedFitFileError("no_start_time", "session has no start time")
    start = start.astimezone(UTC) if start.tzinfo else start.replace(tzinfo=UTC)

    offset = _local_offset(activity_message)
    dedupe_key = _dedupe_key(file_id, session, start)
    activity_id = f"fit-{_digest(dedupe_key)}"

    sport = session.get("sport")
    activity = {
        "activity_id": activity_id,
        "source": "fit",
        "sport": str(sport) if sport is not None else "unknown",
        "sub_sport": _text(session.get("sub_sport")),
        "name": _text(session.get("sport_profile_name")),
        "start_time": start,
        "local_date": _local_date(start, offset, time_zone),
        "duration_s": _as_float(_pick(session, "total_elapsed_time", "total_timer_time")),
        "moving_duration_s": _as_float(session.get("total_timer_time")),
        "distance_m": _as_float(session.get("total_distance")),
        "elevation_gain_m": _as_float(session.get("total_ascent")),
        "elevation_loss_m": _as_float(session.get("total_descent")),
        "avg_hr_bpm": _as_int(session.get("avg_heart_rate")),
        "max_hr_bpm": _as_int(session.get("max_heart_rate")),
        "avg_speed_mps": _as_float(_pick(session, "enhanced_avg_speed", "avg_speed")),
        "max_speed_mps": _as_float(_pick(session, "enhanced_max_speed", "max_speed")),
        "avg_power_w": _as_int(session.get("avg_power")),
        "max_power_w": _as_int(session.get("max_power")),
        "normalized_power_w": _as_int(session.get("normalized_power")),
        "avg_cadence_rpm": _cadence(session, "avg_cadence", "avg_fractional_cadence"),
        "kcal": _as_int(session.get("total_calories")),
        "training_load": _as_float(session.get("training_load_peak")),
        "aerobic_te": _as_float(session.get("total_training_effect")),
        "anaerobic_te": _as_float(session.get("total_anaerobic_training_effect")),
        "avg_temperature_c": _as_float(session.get("avg_temperature")),
        # The pool, in metres whatever it was built in, and the unit it was built in, because a
        # 25 m pool stays 25 m in an imperial interface. The two counts are the session's own,
        # kept to compare with the set and length messages rather than to replace them.
        "pool_length_m": _positive(session.get("pool_length")),
        "pool_length_unit": _text(session.get("pool_length_unit")),
        "num_lengths": _as_int(session.get("num_lengths")),
        "total_reps": _as_int(session.get("total_reps")),
        "dedupe_key": dedupe_key,
        "fit_file_id": dedupe_key if dedupe_key.startswith("fit:") else None,
        "has_records": False,
    }

    parsed = ParsedActivity(activity=activity)
    parsed.laps = _parse_laps(messages, activity_id)
    parsed.records = _parse_records(messages, activity_id, start)
    parsed.hr_zones = _parse_hr_zones(messages, activity_id)
    parsed.sets = _parse_sets(messages, activity_id)
    parsed.lengths = _parse_lengths(messages, activity_id)
    activity["has_records"] = bool(parsed.records)
    return parsed


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _lap_index(lap: dict[str, Any], position: int) -> int:
    """The lap's own number, falling back to its position only when it has none."""
    index = _as_int(lap.get("message_index"))
    return position if index is None else index


def _parse_laps(
    messages: dict[str, list[dict[str, Any]]], activity_id: str
) -> list[dict[str, Any]]:
    laps = []
    for index, lap in enumerate(messages.get("lap_mesgs") or []):
        start = lap.get("start_time")
        laps.append(
            {
                "activity_id": activity_id,
                # Not ``or index``: a legitimate message_index of 0 is falsy, and substituting
                # the position for it gives two laps the same lap_index, which is half the
                # primary key. A file whose laps are not written in index order then fails.
                "lap_index": _lap_index(lap, index),
                "start_time": start if isinstance(start, datetime) else None,
                "duration_s": _as_float(_pick(lap, "total_elapsed_time", "total_timer_time")),
                "distance_m": _as_float(lap.get("total_distance")),
                "avg_hr_bpm": _as_int(lap.get("avg_heart_rate")),
                "max_hr_bpm": _as_int(lap.get("max_heart_rate")),
                "avg_speed_mps": _as_float(_pick(lap, "enhanced_avg_speed", "avg_speed")),
                "avg_power_w": _as_int(lap.get("avg_power")),
                "avg_cadence_rpm": _cadence(lap, "avg_cadence", "avg_fractional_cadence"),
                "elevation_gain_m": _as_float(lap.get("total_ascent")),
                "kcal": _as_int(lap.get("total_calories")),
            }
        )
    return laps


def _parse_records(
    messages: dict[str, list[dict[str, Any]]], activity_id: str, start: datetime
) -> list[dict[str, Any]]:
    """The per-second series, keyed by seconds from the start.

    A pool swim carries no position and no speed, and some files put GPS in a
    separate message entirely, so every field here is optional. Two records
    sharing a second would collide on the primary key, so the later one wins.
    """
    by_elapsed: dict[float, dict[str, Any]] = {}
    for record in messages.get("record_mesgs") or []:
        stamp = record.get("timestamp")
        if not isinstance(stamp, datetime):
            continue
        stamp = stamp.astimezone(UTC) if stamp.tzinfo else stamp.replace(tzinfo=UTC)
        elapsed = round((stamp - start).total_seconds(), 3)
        if elapsed < 0:
            continue
        by_elapsed[elapsed] = {
            "activity_id": activity_id,
            "elapsed_s": elapsed,
            "recorded_at": stamp,
            "hr_bpm": _as_int(record.get("heart_rate")),
            "cadence_rpm": _as_int(record.get("cadence")),
            "speed_mps": _as_float(_pick(record, "enhanced_speed", "speed")),
            "power_w": _as_int(record.get("power")),
            "altitude_m": _as_float(_pick(record, "enhanced_altitude", "altitude")),
            "distance_m": _as_float(record.get("distance")),
            "temperature_c": _as_float(record.get("temperature")),
            "latitude": _degrees(record.get("position_lat")),
            "longitude": _degrees(record.get("position_long")),
        }
    return [by_elapsed[key] for key in sorted(by_elapsed)]


def _parse_hr_zones(
    messages: dict[str, list[dict[str, Any]]], activity_id: str
) -> list[dict[str, Any]]:
    """Time in heart-rate zones, taken from the session row only.

    A real file carries one ``time_in_zone`` message per session *and* one per
    lap. Only the session row describes the whole activity.
    """
    rows = messages.get("time_in_zone_mesgs") or []
    session_rows = [row for row in rows if row.get("reference_mesg") == "session"]
    if not session_rows:
        return []
    row = session_rows[0]
    times = row.get("time_in_hr_zone")
    if not isinstance(times, list):
        return []
    boundaries = row.get("hr_zone_high_boundary")
    boundaries = boundaries if isinstance(boundaries, list) else []

    zones = []
    # Each zone starts where the one below it ended. Carrying the previous upper bound forward
    # rather than reading boundaries[index - 1] matters when a file gives fewer boundaries than
    # zone durations: indexing would reset the lower bound to nought partway up the ladder, and
    # both the colour ramp and "the highest zone held" assume the ladder only climbs.
    lower = 0
    for index, seconds in enumerate(times):
        upper = _as_int(boundaries[index]) if index < len(boundaries) else None
        duration = _as_float(seconds)
        if duration is None:
            if upper is not None:
                lower = upper
            continue
        zones.append(
            {
                "activity_id": activity_id,
                "zone_index": index,
                "lower_bpm": lower,
                "upper_bpm": upper,
                "duration_s": duration,
            }
        )
        if upper is not None:
            lower = upper
    return zones


def _positive(value: Any) -> float | None:
    """A number only when it is above zero.

    For the fields where FIT writes 0 to mean "not entered": a set's ``weight`` is 0.0 on every
    set of every strength file measured, because nobody told the watch a load, and storing that
    zero would make a volume of zero kilograms read as a measurement.
    """
    number = _as_float(value)
    return number if number is not None and number > 0 else None


def _text_list(value: Any) -> list[str | None] | None:
    """An array field as text, in the file's order, gaps kept as ``None``."""
    if value is None:
        return None
    items = value if isinstance(value, list) else [value]
    return [None if item is None else str(item) for item in items]


def _int_list(value: Any) -> list[int | None] | None:
    if value is None:
        return None
    items = value if isinstance(value, list) else [value]
    return [int(item) if isinstance(item, (int, float)) else None for item in items]


def _in_file_order(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    """*rows*, renumbered by their place in the file when the file's own numbers collide.

    Sets and lengths are stored with ``INSERT OR IGNORE``, so two that carried one
    ``message_index`` would lose one of them without a word, where two laps sharing a number
    fail the import loudly. A file like that cannot say which of the two is right, so both are
    kept, in the order the file lists them.
    """
    if len({row[key] for row in rows}) == len(rows):
        return rows
    return [dict(row, **{key: position}) for position, row in enumerate(rows)]


def _parse_sets(
    messages: dict[str, list[dict[str, Any]]], activity_id: str
) -> list[dict[str, Any]]:
    """A strength session's sets, as the watch wrote them.

    ``category`` is kept verbatim. Its order changes between successive sets of one session and
    ``unknown`` sits inside most of it, so it does not identify the exercise and no entry is
    promoted to one: the athlete names the exercise. Raw fields ``2`` and ``14``, in no published
    profile, appear on real sets and are not read.
    """
    sets = []
    for position, message in enumerate(messages.get("set_mesgs") or []):
        start = message.get("start_time")
        sets.append(
            {
                "activity_id": activity_id,
                "set_index": _lap_index(message, position),
                "set_type": _text(message.get("set_type")),
                "start_time": start if isinstance(start, datetime) else None,
                "duration_s": _as_float(message.get("duration")),
                "repetitions": _as_int(message.get("repetitions")),
                "weight_kg": _positive(message.get("weight")),
                "watch_category": _text_list(message.get("category")),
                "watch_category_subtype": _int_list(message.get("category_subtype")),
            }
        )
    return _in_file_order(sets, "set_index")


def _parse_lengths(
    messages: dict[str, list[dict[str, Any]]], activity_id: str
) -> list[dict[str, Any]]:
    """A pool session's lengths, as the watch detected them.

    SWOLF is computed here rather than trusted from the session: a length's seconds plus its
    strokes, for an active length that has both. Checked against real files, the mean of these
    over the active lengths is the session's own ``avg_swolf`` (122.3 against 122, 89.9 against
    90). An idle length is rest and gets none.
    """
    lengths = []
    for position, message in enumerate(messages.get("length_mesgs") or []):
        start = message.get("start_time")
        duration = _as_float(_pick(message, "total_elapsed_time", "total_timer_time"))
        strokes = _as_int(message.get("total_strokes"))
        length_type = _text(message.get("length_type"))
        swolf = None
        if length_type == "active" and duration is not None and strokes is not None:
            swolf = round(duration + strokes, 3)
        lengths.append(
            {
                "activity_id": activity_id,
                "length_index": _lap_index(message, position),
                "length_type": length_type,
                "start_time": start if isinstance(start, datetime) else None,
                "duration_s": duration,
                "strokes": strokes,
                "swim_stroke": _text(message.get("swim_stroke")),
                "cadence_spm": _as_float(message.get("avg_swimming_cadence")),
                "swolf": swolf,
            }
        )
    return _in_file_order(lengths, "length_index")


_IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]*$")


def _identifier(name: str) -> str:
    """Return *name* if it is a plain identifier, so it is safe to interpolate.

    Table and column names cannot be bound as parameters, so they are built into
    the statement. Nothing user-supplied ever reaches here - the names come from
    this module - and this check is what makes that a fact rather than a claim.
    """
    if not _IDENTIFIER.match(name):
        raise ValueError(f"refusing to build SQL with the identifier {name!r}")
    return name


def _insert(cursor: Any, table: str, rows: list[dict[str, Any]], keys: tuple[str, ...]) -> None:
    """Idempotent insert, so a re-import rewrites rather than duplicates.

    For one row, which is all ``activity`` ever needs.
    """
    if not rows:
        return
    table = _identifier(table)
    columns = [_identifier(column) for column in rows[0]]
    conflict = ", ".join(_identifier(key) for key in keys)
    updates = [column for column in columns if column not in keys]
    placeholders = ", ".join("?" for _ in columns)
    head = f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders}) "  # noqa: S608
    if updates:
        assignment = ", ".join(f"{column} = EXCLUDED.{column}" for column in updates)
        sql = f"{head}ON CONFLICT ({conflict}) DO UPDATE SET {assignment}"
    else:
        sql = f"{head}ON CONFLICT ({conflict}) DO NOTHING"
    cursor.executemany(sql, [[row[column] for column in columns] for row in rows])


def _bulk_insert(cursor: Any, table: str, rows: list[dict[str, Any]]) -> None:
    """Insert many rows in one statement, by handing DuckDB a list per column.

    A row-at-a-time ``executemany`` is what makes an import slow: measured on DuckDB 2.0.1, four
    thousand records took 5.6 s through ``executemany`` with an ``ON CONFLICT`` clause, 0.84 s
    without one, and 0.01 s this way. The caller has already deleted this activity's children, so
    there is nothing to conflict with and the conflict clause only cost time.

    Every column is passed as a parameter list and unnested, so no value is ever interpolated into
    the statement; only the validated identifiers are.
    """
    if not rows:
        return
    table = _identifier(table)
    names = [_identifier(column) for column in rows[0]]
    select = ", ".join(f"unnest(?) AS {name}" for name in names)
    columns = [[row[name] for row in rows] for name in names]
    cursor.execute(
        f"INSERT INTO {table} ({', '.join(names)}) SELECT {select}",
        columns,
    )


def _insert_missing(cursor: Any, table: str, rows: list[dict[str, Any]]) -> None:
    """Add the rows whose key is not there yet, and leave every row that is exactly as it is.

    For sets and lengths, which carry the athlete's own label, load and exclusion: those exist
    nowhere else, so nothing that comes from a file may delete or rewrite such a row. The rows
    name the file's columns only, and a row already present is ignored rather than updated.
    """
    if not rows:
        return
    table = _identifier(table)
    names = [_identifier(column) for column in rows[0]]
    select = ", ".join(f"unnest(?) AS {name}" for name in names)
    columns = [[row[name] for row in rows] for name in names]
    cursor.execute(
        f"INSERT OR IGNORE INTO {table} ({', '.join(names)}) SELECT {select}",
        columns,
    )


def store(database: Database, parsed: ParsedActivity) -> None:
    """Write one parsed activity and everything hanging off it, in one go."""
    activity = dict(parsed.activity)
    activity["updated_at"] = datetime.now(UTC)
    with database.transaction() as cursor:
        _insert(cursor, "activity", [activity], ("activity_id",))
        # Replace the children rather than merge: a re-import is the whole truth
        # about this activity, and a lap that vanished must not survive.
        for table in ("activity_lap", "activity_hr_zone", "activity_record"):
            cursor.execute(
                f"DELETE FROM {_identifier(table)} WHERE activity_id = ?",  # noqa: S608
                [activity["activity_id"]],
            )
        _bulk_insert(cursor, "activity_lap", parsed.laps)
        _bulk_insert(cursor, "activity_hr_zone", parsed.hr_zones)
        _bulk_insert(cursor, "activity_record", parsed.records)
        # Not in the loop above, on purpose: sets and lengths carry the athlete's own answers,
        # which a re-import must never touch. Only a missing row is added.
        _insert_missing(cursor, "activity_set", parsed.sets)
        _insert_missing(cursor, "activity_length", parsed.lengths)


#: What a duplicate upload reports when it filled in sets or lengths the activity lacked.
FILLED_IN = "sets_and_lengths_added"


def fill_in(database: Database, activity_id: str, parsed: ParsedActivity) -> bool:
    """Add the sets and lengths an already-stored activity lacks. True if anything was added.

    Activities imported before sets and lengths were stored have none, and the application keeps
    no copy of the uploaded file, so uploading the same file again is the only way to get them.
    That upload is a duplicate, and a duplicate otherwise changes nothing. Only a set or a length
    whose number is not there yet is added: one already stored, with whatever the athlete said
    about it, is left exactly as it is. The pool and the session's own counts are filled only
    where empty.
    """
    sets = [dict(row, activity_id=activity_id) for row in parsed.sets]
    lengths = [dict(row, activity_id=activity_id) for row in parsed.lengths]
    if not sets and not lengths:
        return False
    count = (
        "SELECT (SELECT count(*) FROM activity_set WHERE activity_id = ?) "
        "+ (SELECT count(*) FROM activity_length WHERE activity_id = ?)"
    )
    with database.transaction() as cursor:
        before = cursor.execute(count, [activity_id, activity_id]).fetchone()
        _insert_missing(cursor, "activity_set", sets)
        _insert_missing(cursor, "activity_length", lengths)
        after = cursor.execute(count, [activity_id, activity_id]).fetchone()
        added = bool(before and after and after[0] > before[0])
        if added:
            source = parsed.activity
            cursor.execute(
                "UPDATE activity SET pool_length_m = coalesce(pool_length_m, ?), "
                "pool_length_unit = coalesce(pool_length_unit, ?), "
                "num_lengths = coalesce(num_lengths, ?), total_reps = coalesce(total_reps, ?) "
                "WHERE activity_id = ?",
                [
                    source.get("pool_length_m"),
                    source.get("pool_length_unit"),
                    source.get("num_lengths"),
                    source.get("total_reps"),
                    activity_id,
                ],
            )
    return added


def _log(database: Database, outcome: FileOutcome, kind: str) -> None:
    database.execute(
        "INSERT INTO import_log (kind, filename, result, detail, activity_id, finished_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            kind,
            outcome.filename,
            outcome.result,
            outcome.detail,
            outcome.activity_id,
            datetime.now(UTC),
        ],
    )


def import_fit(
    database: Database,
    filename: str,
    data: bytes,
    time_zone: str = "UTC",
    *,
    kind: str = "fit",
    source: str = "fit",
) -> FileOutcome:
    """Import one FIT file. Never raises: the result is the report.

    *kind* is how ``import_log`` files it and *source* what the activity row says it came from.
    Garmin sync passes ``"garmin"`` for both: the file it downloads is the watch's own original,
    so it goes through here like an upload and deduplicates against one.
    """
    try:
        parsed = parse_activity(data, time_zone=time_zone)
        parsed.activity["source"] = source
        activity_id = parsed.activity["activity_id"]
        existing = database.query_one(
            "SELECT activity_id FROM activity WHERE dedupe_key = ?",
            [parsed.activity["dedupe_key"]],
        )
        if existing:
            # Still a duplicate: the activity was already here. But it may predate the storing
            # of sets and lengths, and this file is the only place they can come from.
            added = fill_in(database, existing[0], parsed)
            outcome = FileOutcome(filename, "duplicate", FILLED_IN if added else None, existing[0])
        else:
            # Inside the try on purpose: the database can refuse a file the parser accepted - a
            # malformed file whose two laps carry one number, a value no column will take - and
            # that must become this file's error row, not an exception out of a batch of 191.
            store(database, parsed)
            outcome = FileOutcome(filename, "imported", None, activity_id)
    except UnsupportedFitFileError as exc:
        outcome = FileOutcome(filename, "unsupported", exc.code)
    except Exception as exc:  # one bad file must not stop the batch
        logger.exception("FIT import failed for %s", filename)
        outcome = FileOutcome(filename, "error", f"{type(exc).__name__}: {exc}")
    _log(database, outcome, kind)
    return outcome


def import_zip(
    database: Database, filename: str, data: bytes, time_zone: str = "UTC"
) -> list[FileOutcome]:
    """Import every FIT file inside an archive, including a Garmin data export.

    Every outcome this returns is also written to ``import_log``: the members it hands to
    :func:`import_fit` log themselves, and the ones it decides about here are logged here. The
    import history is the only place a user can find out why a file produced nothing, so an
    outcome the browser is shown and the history never hears about is worse than useless.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        # The code is what the screen shows; zipfile's own words ("Bad magic number for central
        # directory" and the like) are a diagnostic and go where a developer looks for them.
        logger.warning("archive %s could not be opened: %s", filename, exc)
        outcome = FileOutcome(filename, "error", "archive_unreadable")
        _log(database, outcome, "zip")
        return [outcome]

    outcomes: list[FileOutcome] = []
    with archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            inner = info.filename
            name = inner.rsplit("/", 1)[-1]
            if name.startswith(".") or inner.lower().endswith(_SKIPPED_SUFFIXES):
                continue
            if not inner.lower().endswith(".fit"):
                skipped = FileOutcome(inner, "unsupported", "not_a_fit_file")
                _log(database, skipped, "zip")
                outcomes.append(skipped)
                continue
            try:
                inner_data = archive.read(info)
            except Exception as exc:  # noqa: BLE001 - a damaged entry is one file's problem
                damaged = FileOutcome(inner, "error", f"{type(exc).__name__}: {exc}")
                _log(database, damaged, "zip")
                outcomes.append(damaged)
                continue
            outcomes.append(import_fit(database, inner, inner_data, time_zone=time_zone))
    if not outcomes:
        outcome = FileOutcome(filename, "unsupported", "archive_has_no_fit_file")
        _log(database, outcome, "zip")
        return [outcome]
    return outcomes


def import_uploads(
    database: Database, uploads: list[tuple[str, bytes]], time_zone: str = "UTC"
) -> list[FileOutcome]:
    """Import a batch of uploaded files, each reported separately."""
    outcomes: list[FileOutcome] = []
    for filename, data in uploads:
        if filename.lower().endswith(".zip"):
            outcomes.extend(import_zip(database, filename, data, time_zone=time_zone))
        else:
            outcomes.append(import_fit(database, filename, data, time_zone=time_zone))
    refresh_session_types(database, outcomes)
    return outcomes


def refresh_session_types(database: Database, outcomes: list[FileOutcome]) -> None:
    """Type the sessions a batch brought in, once for the whole batch rather than per file.

    Imported late, because a session's type is compared with the athlete's earlier sessions and a
    batch may hold those too.
    """
    if any(outcome.result == "imported" for outcome in outcomes):
        from ..analytics import classify  # here, not at the top: analytics reads what this writes

        classify.refresh_after_import(database)
