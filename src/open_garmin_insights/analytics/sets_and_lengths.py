"""A gym session's sets and a pool session's lengths, as the watch recorded them.

See docs/adr/0010-sets-and-lengths.md. Both are per-session detail: nothing here draws a trend,
because two pool sessions and no real gym session are not one.

Two rules run through every figure:

* **What the file says and what the athlete says are kept apart.** Reps, time under load, rest and
  the work-to-rest ratio are the watch's. A load, and the volume made from it, exists only where
  a number was recorded or typed, and ``load_source`` says which. A session with no load anywhere
  gets no volume, not a volume of zero.
* **An impossible recording is flagged with its reason, never silently averaged.** A flagged set or
  length still counts until the athlete excludes it, and the summary says how many it holds.
  Thresholds are this module's constants, each returned beside the value it was compared with.

The API and the MCP tools both call these functions, so the interface, the assistant and an
external client get the same numbers.
"""

from __future__ import annotations

import statistics
from typing import Any

from ..db import Database

#: Faster than this many repetitions a second, a set was counted rather than lifted: the
#: measured files hold a set of 20 reps in 3.5 s.
MAX_REPS_PER_S = 2.0

#: Slower than this many seconds a repetition, the set's timer was left running: the measured
#: files hold 4 reps in 8 392 s. A slow tempo rep is ten or twenty seconds, not a minute.
MAX_S_PER_REP = 60.0

#: An active set with no reps counted (a hold, a carry) longer than this was left running too.
MAX_UNCOUNTED_SET_S = 600.0

#: A rest longer than half an hour is a session that was paused and forgotten, not a rest: the
#: measured files hold one of 3 375 s. It is the rest, not the work, that it would distort.
MAX_REST_S = 1800.0

#: A length is compared with the session's other lengths of the same stroke, and only when there
#: are enough of them to have a typical one.
MIN_LENGTHS_TO_COMPARE = 4

#: Strokes outside this band around the session median for that stroke mark a length the watch
#: most likely split or merged: a missed turn doubles the strokes, a phantom one halves them.
STROKES_LOW = 0.6
STROKES_HIGH = 1.6

#: The longest exercise label the athlete may type.
MAX_LABEL_CHARS = 80

#: The heaviest load the athlete may enter for one set, in kg. A typing slip, not a limit on anyone.
MAX_LOAD_KG = 1000.0

#: The watch's word for "this entry says nothing".
_UNKNOWN = "unknown"


class SetsAndLengthsError(ValueError):
    """A request this module will not take. Carries a code, never a sentence."""

    def __init__(self, code: str, status: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


def _activity(database: Database, activity_id: str) -> dict[str, Any] | None:
    rows = database.query_dicts(
        "SELECT activity_id, sport, sub_sport, pool_length_m, pool_length_unit, num_lengths, "
        "total_reps FROM activity WHERE activity_id = ?",
        [activity_id],
    )
    return rows[0] if rows else None


def watch_suggestion(category: list[str | None] | None) -> list[str]:
    """What the watch's ``category`` array hints at, worded later as a guess and never as fact.

    The entries that say something, in the file's order, each once. ``unknown`` and the gaps say
    nothing, and the order of the rest is not stable between sets, so this is a hint to show and
    not an exercise to file the set under.
    """
    seen: list[str] = []
    for entry in category or []:
        if entry and entry != _UNKNOWN and entry not in seen:
            seen.append(entry)
    return seen


def _set_flags(row: dict[str, Any]) -> list[dict[str, Any]]:
    duration = row["duration_s"]
    reps = row["repetitions"]
    if duration is None or duration <= 0:
        return []
    if row["set_type"] == "rest":
        if duration > MAX_REST_S:
            return [{"code": "rest_too_long", "value": duration, "limit": MAX_REST_S}]
        return []
    if reps:
        rate = reps / duration
        if rate > MAX_REPS_PER_S:
            return [{"code": "reps_too_fast", "value": round(rate, 2), "limit": MAX_REPS_PER_S}]
        per_rep = duration / reps
        if per_rep > MAX_S_PER_REP:
            return [{"code": "reps_too_slow", "value": round(per_rep, 1), "limit": MAX_S_PER_REP}]
        return []
    if duration > MAX_UNCOUNTED_SET_S:
        return [{"code": "set_too_long", "value": duration, "limit": MAX_UNCOUNTED_SET_S}]
    return []


def strength_sets(database: Database, activity_id: str) -> dict[str, Any] | None:
    """One session's sets, each with its flags, and a summary that names what it rests on.

    ``None`` when the activity does not exist. An activity with no sets answers with an empty
    list: that is a fact about the file, and also what an activity imported before sets were
    stored looks like until its file is uploaded again.
    """
    activity = _activity(database, activity_id)
    if activity is None:
        return None
    rows = database.query_dicts(
        "SELECT set_index, set_type, start_time, duration_s, repetitions, weight_kg, "
        "watch_category, exercise_label, load_kg, excluded, edited_at "
        "FROM activity_set WHERE activity_id = ? ORDER BY set_index",
        [activity_id],
    )
    sets = []
    for row in rows:
        if row["load_kg"] is not None:
            load, source = row["load_kg"], "athlete"
        elif row["weight_kg"] is not None:
            load, source = row["weight_kg"], "watch"
        else:
            load, source = None, None
        sets.append(
            {
                **row,
                "watch_suggestion": watch_suggestion(row["watch_category"]),
                "effective_load_kg": load,
                "load_source": source,
                "flags": _set_flags(row),
            }
        )
    counted = [item for item in sets if not item["excluded"]]
    active = [item for item in counted if item["set_type"] == "active"]
    rests = [item for item in counted if item["set_type"] == "rest"]
    under_load = round(sum(item["duration_s"] or 0.0 for item in active), 3)
    rest = round(sum(item["duration_s"] or 0.0 for item in rests), 3)
    loaded = [item for item in active if item["effective_load_kg"] and item["repetitions"]]
    summary = {
        "sets": len(sets),
        "active_sets": len(active),
        "repetitions": sum(item["repetitions"] or 0 for item in active),
        "time_under_load_s": under_load,
        "rest_s": rest,
        "work_to_rest_ratio": round(under_load / rest, 3) if rest > 0 else None,
        "total_reps_reported": activity["total_reps"],
        # A volume only from sets that carry a load, and none at all when no set does: a volume
        # of zero kilograms would read as a measurement of nothing lifted.
        "volume_kg": (
            round(sum(item["effective_load_kg"] * item["repetitions"] for item in loaded), 3)
            if loaded
            else None
        ),
        "loaded_sets": len(loaded),
        "unloaded_sets": len(active) - len(loaded),
        "flagged_sets": sum(1 for item in counted if item["flags"]),
        "excluded_sets": len(sets) - len(counted),
    }
    return {
        "activity_id": activity_id,
        "sport": activity["sport"],
        "sub_sport": activity["sub_sport"],
        "sets": sets,
        "summary": summary,
        "basis": {
            "from_watch": ["repetitions", "time_under_load_s", "rest_s", "work_to_rest_ratio"],
            "from_load": ["volume_kg"],
            "thresholds": {
                "max_reps_per_s": MAX_REPS_PER_S,
                "max_s_per_rep": MAX_S_PER_REP,
                "max_uncounted_set_s": MAX_UNCOUNTED_SET_S,
                "max_rest_s": MAX_REST_S,
            },
        },
    }


def _length_flags(row: dict[str, Any], medians: dict[str, float]) -> list[dict[str, Any]]:
    if row["length_type"] != "active" or row["strokes"] is None:
        return []
    median = medians.get(row["swim_stroke"] or "")
    if not median:
        return []
    ratio = row["strokes"] / median
    if ratio < STROKES_LOW:
        code = "strokes_far_below_session"
    elif ratio > STROKES_HIGH:
        code = "strokes_far_above_session"
    else:
        return []
    return [{"code": code, "value": row["strokes"], "median": median, "ratio": round(ratio, 2)}]


def _stroke_medians(rows: list[dict[str, Any]]) -> dict[str, float]:
    """The median strokes per active length for each stroke with enough lengths to have one."""
    by_stroke: dict[str, list[int]] = {}
    for row in rows:
        if row["length_type"] == "active" and row["strokes"] is not None and row["swim_stroke"]:
            by_stroke.setdefault(row["swim_stroke"], []).append(row["strokes"])
    return {
        stroke: float(statistics.median(strokes))
        for stroke, strokes in by_stroke.items()
        if len(strokes) >= MIN_LENGTHS_TO_COMPARE
    }


def _swim_figures(lengths: list[dict[str, Any]], pool_m: float | None) -> dict[str, Any]:
    """Seconds, strokes, SWOLF and, with a pool length, distance and speed over *lengths*."""
    seconds = round(sum(item["duration_s"] or 0.0 for item in lengths), 3)
    swolfs = [item["swolf"] for item in lengths if item["swolf"] is not None]
    strokes = [item["strokes"] for item in lengths if item["strokes"] is not None]
    distance = len(lengths) * pool_m if pool_m else None
    return {
        "lengths": len(lengths),
        "duration_s": seconds,
        "strokes": sum(strokes),
        "avg_strokes": round(statistics.fmean(strokes), 1) if strokes else None,
        "avg_swolf": round(statistics.fmean(swolfs), 1) if swolfs else None,
        "distance_m": distance,
        "speed_mps": round(distance / seconds, 4) if distance and seconds > 0 else None,
    }


def pool_lengths(database: Database, activity_id: str) -> dict[str, Any] | None:
    """One pool session's lengths, each with its flags, a summary and a breakdown by stroke.

    Every distance here is the watch's count of lengths times the pool length it was told, not a
    measurement, and the ``basis`` says so. Idle lengths are rest: they appear in the list and in
    ``rest_s``, and never in a pace, a SWOLF or a distance.
    """
    activity = _activity(database, activity_id)
    if activity is None:
        return None
    rows = database.query_dicts(
        "SELECT length_index, length_type, start_time, duration_s, strokes, swim_stroke, "
        "cadence_spm, swolf, excluded, edited_at "
        "FROM activity_length WHERE activity_id = ? ORDER BY length_index",
        [activity_id],
    )
    pool_m = activity["pool_length_m"]
    medians = _stroke_medians([row for row in rows if not row["excluded"]])
    lengths = []
    for row in rows:
        speed = None
        if row["length_type"] == "active" and pool_m and row["duration_s"]:
            speed = round(pool_m / row["duration_s"], 4)
        lengths.append({**row, "speed_mps": speed, "flags": _length_flags(row, medians)})
    counted = [item for item in lengths if not item["excluded"]]
    active = [item for item in counted if item["length_type"] == "active"]
    idle = [item for item in counted if item["length_type"] != "active"]
    strokes_seen: list[str] = []
    for item in active:
        stroke = item["swim_stroke"] or _UNKNOWN
        if stroke not in strokes_seen:
            strokes_seen.append(stroke)
    by_stroke = [
        {
            "swim_stroke": stroke,
            **_swim_figures(
                [item for item in active if (item["swim_stroke"] or _UNKNOWN) == stroke], pool_m
            ),
        }
        for stroke in strokes_seen
    ]
    summary = {
        **_swim_figures(active, pool_m),
        "idle_lengths": len(idle),
        "rest_s": round(sum(item["duration_s"] or 0.0 for item in idle), 3),
        "length_messages": len(lengths),
        "num_lengths_reported": activity["num_lengths"],
        "flagged_lengths": sum(1 for item in counted if item["flags"]),
        "excluded_lengths": len(lengths) - len(counted),
    }
    return {
        "activity_id": activity_id,
        "sport": activity["sport"],
        "sub_sport": activity["sub_sport"],
        "pool_length_m": pool_m,
        "pool_length_unit": activity["pool_length_unit"],
        "lengths": lengths,
        "summary": summary,
        "by_stroke": by_stroke,
        "basis": {
            "distance": "counted_lengths_times_pool_length",
            "swolf": "length_seconds_plus_strokes",
            "compare_within": ["pool_length_m", "swim_stroke"],
            "thresholds": {
                "min_lengths_to_compare": MIN_LENGTHS_TO_COMPARE,
                "strokes_low": STROKES_LOW,
                "strokes_high": STROKES_HIGH,
            },
        },
    }


def _clean_label(label: str | None) -> str | None:
    if label is None:
        return None
    text = " ".join(label.split())
    if len(text) > MAX_LABEL_CHARS:
        raise SetsAndLengthsError("label_too_long")
    return text or None


def edit_set(
    database: Database,
    activity_id: str,
    set_index: int,
    *,
    exercise_label: str | None,
    load_kg: float | None,
    excluded: bool,
) -> None:
    """Store the athlete's own label, load and exclusion for one set, replacing all three.

    These win over the watch for ever: a re-import never names these columns.
    """
    label = _clean_label(exercise_label)
    if load_kg is not None and not (0 < load_kg <= MAX_LOAD_KG):
        raise SetsAndLengthsError("load_out_of_range")
    with database.transaction() as cursor:
        found = cursor.execute(
            "SELECT 1 FROM activity_set WHERE activity_id = ? AND set_index = ?",
            [activity_id, set_index],
        ).fetchone()
        if found is None:
            raise SetsAndLengthsError("set_not_found", status=404)
        cursor.execute(
            "UPDATE activity_set SET exercise_label = ?, load_kg = ?, excluded = ?, "
            "edited_at = now() WHERE activity_id = ? AND set_index = ?",
            [label, load_kg, bool(excluded), activity_id, set_index],
        )


def edit_length(database: Database, activity_id: str, length_index: int, *, excluded: bool) -> None:
    """Store the athlete's decision to leave one length out of the figures, or to put it back."""
    with database.transaction() as cursor:
        found = cursor.execute(
            "SELECT 1 FROM activity_length WHERE activity_id = ? AND length_index = ?",
            [activity_id, length_index],
        ).fetchone()
        if found is None:
            raise SetsAndLengthsError("length_not_found", status=404)
        cursor.execute(
            "UPDATE activity_length SET excluded = ?, edited_at = now() "
            "WHERE activity_id = ? AND length_index = ?",
            [bool(excluded), activity_id, length_index],
        )
