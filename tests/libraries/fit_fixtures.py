"""Builds FIT files in memory, so the suite needs no committed binary.

**Why generate rather than commit a file.** The only real FIT files this project has are the
author's own, and they carry genuine GPS positions and the watch's serial number. Committing one
would publish both, so `.gitignore` refuses `*.fit` outright. A file built here is synthetic by
construction: its coordinates are in the empty Sahara, its serial is a round number, and nothing
in it came off a device.

Everything below was verified against the installed `garmin-fit-sdk`: a file written with
``Encoder`` decodes with zero errors, ``time_in_zone`` round-trips with both of its arrays,
``local_timestamp`` comes back as the raw integer ``_local_offset`` expects, and semicircles,
``enhanced_*`` fields and a string ``sport`` all survive the trip.

This module is not a Robot library. It holds no keywords and makes no assertions; it only returns
bytes.
"""

from __future__ import annotations

import datetime as dt
import io
import math
import zipfile
from typing import Any

#: Semicircles per degree. FIT stores a position as a 32-bit integer of these.
SEMICIRCLES_PER_DEGREE = 2**31 / 180.0

#: A fixed start, so a test never depends on the clock. Summer in Europe, which makes the
#: device's own UTC offset +2 h and so exercises the local-date path rather than skipping it.
DEFAULT_START = dt.datetime(2026, 5, 10, 4, 46, 49, tzinfo=dt.UTC)

#: Obviously synthetic coordinates: empty desert, nowhere anyone trains, so no reader can mistake
#: a fixture for a real route.
DEFAULT_LATITUDE = 23.5
DEFAULT_LONGITUDE = 12.25

#: A round, invented serial. Tests search the database for it to prove it is never stored.
DEFAULT_SERIAL = 987654321

#: Seven zone durations and the six boundaries between them, the shape a Fenix writes. The
#: durations do not add up to the activity's length on purpose: nothing in the importer assumes
#: they do, and a test that relied on it would be testing the fixture.
DEFAULT_ZONE_TIMES = [11.0, 10.0, 137.0, 3492.8, 73.0, 0.0, 0.0]
DEFAULT_ZONE_BOUNDARIES = [94, 113, 132, 153, 172, 192]


def degrees_to_semicircles(degrees: float) -> int:
    return round(degrees * SEMICIRCLES_PER_DEGREE)


def _encoder() -> Any:
    from garmin_fit_sdk import Encoder

    return Encoder()


def _mesg_num(name: str) -> int:
    from garmin_fit_sdk import Profile

    return Profile["mesg_num"][name]


def _clean(fields: dict[str, Any]) -> dict[str, Any]:
    """Drop the keys whose value is None, so a caller can switch a field off by passing None."""
    return {key: value for key, value in fields.items() if value is not None}


#: What the SDK does with the plain/enhanced field pairs, measured rather than assumed:
#: writing only ``avg_speed`` makes the decoder expand it into ``enhanced_avg_speed`` as well,
#: and writing BOTH makes the plain one's expansion overwrite the enhanced one whichever order
#: they go in. A file whose two fields disagree therefore cannot be built with this encoder, so
#: do not write a test that needs one. The case that IS reachable, and the reason the pair exists
#: at all, is a value above the plain field's 65.535 m/s ceiling: write only the enhanced field.


def build_activity(
    *,
    start: dt.datetime = DEFAULT_START,
    sport: str | None = "running",
    sub_sport: str | None = "generic",
    name: str | None = "Bieg",
    duration_s: float = 3723.854,
    distance_m: float | None = 8987.17,
    avg_hr: int | None = 141,
    max_hr: int | None = 155,
    avg_speed_mps: float | None = 2.413,
    max_speed_mps: float = 3.751,
    use_enhanced_speed: bool = True,
    plain_avg_speed_mps: float | None = None,
    total_ascent: int | None = 38,
    kcal: int | None = 982,
    avg_cadence: int | None = 83,
    avg_fractional_cadence: float | None = None,
    serial: int | None = DEFAULT_SERIAL,
    time_created: dt.datetime | None = DEFAULT_START,
    file_number: int | None = 0,
    records: int = 3,
    record_interval_s: float = 1.0,
    record_offsets_s: list[float] | None = None,
    record_values: list[tuple[float, int]] | None = None,
    with_position: bool = True,
    latitude: float = DEFAULT_LATITUDE,
    longitude: float = DEFAULT_LONGITUDE,
    loop_m: float | None = None,
    laps: int = 2,
    lap_message_index: bool = True,
    lap_message_indexes: list[int] | None = None,
    lap_start_time: bool = True,
    lap_timer_time_s: float | None = None,
    with_zones: bool = True,
    zone_field: str = "time_in_hr_zone",
    zone_times: list[float] | None = None,
    zone_boundaries: list[int] | None = None,
    lap_zone_times: list[float] | None = None,
    with_activity_message: bool = True,
    local_offset_h: float | None = 2.0,
    with_session: bool = True,
    extra_session: dict[str, Any] | None = None,
    extra_messages: list[tuple[str, dict[str, Any]]] | None = None,
) -> bytes:
    """One activity file, every part of it optional.

    The defaults make a plausible hour-long run with a lap structure, heart-rate zones, GPS and a
    device UTC offset of +2 h. Every argument exists so one test can switch one thing off and see
    what the importer does without it.

    *record_values* gives each record its own speed (m/s) and heart rate (bpm), one pair per
    record, for a session with a shape -- repeats, a block, an even easy run. Distance then
    accumulates from those speeds and altitude stays level, and the laps' averages and the time
    in each zone are taken from the same samples unless *zone_times* is given, so a picture made
    from the file never shows an hour in one zone of a 44-minute run. Without it the records
    ramp, which is all a test of the importer needs.

    *loop_m* moves the positions with the distance: round a circle of that circumference that
    starts and ends at *latitude*, *longitude*, so a route drawn from the file has a shape and
    leaves home. Without it every record sits on that one point, which is all a test of the
    importer needs and which a privacy radius hides entirely.
    """
    encoder = _encoder()

    encoder.on_mesg(
        _mesg_num("FILE_ID"),
        _clean(
            {
                "type": "activity",
                "manufacturer": "garmin",
                "serial_number": serial,
                "time_created": time_created,
                "number": file_number,
            }
        ),
    )

    offsets = (
        record_offsets_s
        if record_offsets_s is not None
        else [index * record_interval_s for index in range(records)]
    )
    travelled = 0.0
    for index, offset in enumerate(offsets):
        stamp = start + dt.timedelta(seconds=offset)
        fields: dict[str, Any] = {
            "timestamp": stamp,
            "heart_rate": 120 + index,
            "cadence": 84,
            "enhanced_speed": 2.4 + index / 100,
            "enhanced_altitude": 80.0 + index,
            "distance": round(2.4 * max(offset, 0), 2),
            "power": 200 + index,
            "temperature": 18,
        }
        if record_values is not None:
            speed, heart = record_values[index]
            if index:
                travelled += speed * (offset - offsets[index - 1])
            fields.update(
                heart_rate=int(heart),
                enhanced_speed=round(speed, 3),
                enhanced_altitude=80.0,
                distance=round(travelled, 2),
            )
            del fields["power"]
        if with_position:
            north_m = east_m = 0.0
            if loop_m:
                along = travelled if record_values is not None else fields["distance"]
                turn = 2.0 * math.pi * along / loop_m
                radius = loop_m / (2.0 * math.pi)
                east_m, north_m = radius * math.sin(turn), radius * (1.0 - math.cos(turn))
            metres_per_degree = 6_371_008.8 * math.pi / 180.0
            fields["position_lat"] = degrees_to_semicircles(latitude + north_m / metres_per_degree)
            fields["position_long"] = degrees_to_semicircles(
                longitude + east_m / (metres_per_degree * math.cos(math.radians(latitude)))
            )
        encoder.on_mesg(_mesg_num("RECORD"), fields)

    # What the samples say, for the laps and the zones, when the samples were given a shape.
    shaped: list[tuple[float, float, float, int]] = []
    if record_values is not None:
        for index in range(1, len(offsets)):
            interval = offsets[index] - offsets[index - 1]
            speed, heart = record_values[index]
            shaped.append((offsets[index], interval, speed * interval, int(heart)))
        if zone_times is None:
            boundaries = DEFAULT_ZONE_BOUNDARIES if zone_boundaries is None else zone_boundaries
            zone_times = [0.0] * (len(boundaries) + 1)
            for _, interval, _, heart in shaped:
                zone = next((i for i, high in enumerate(boundaries) if heart <= high), -1)
                zone_times[zone] += interval
            zone_times = [round(seconds, 1) for seconds in zone_times]

    def lap_figures(first_s: float, last_s: float) -> dict[str, Any]:
        inside = [row for row in shaped if first_s < row[0] <= last_s]
        seconds = sum(row[1] for row in inside)
        if not seconds:
            return {}
        return {
            "avg_heart_rate": round(sum(row[1] * row[3] for row in inside) / seconds),
            "max_heart_rate": max(row[3] for row in inside),
            "enhanced_avg_speed": round(sum(row[2] for row in inside) / seconds, 3),
        }

    lap_duration = duration_s / laps if laps else duration_s
    if lap_message_indexes is not None:
        laps = len(lap_message_indexes)
    for index in range(laps):
        lap_begin = start + dt.timedelta(seconds=index * lap_duration)
        if lap_message_indexes is not None:
            message_index: int | None = lap_message_indexes[index]
        else:
            message_index = index if lap_message_index else None
        encoder.on_mesg(
            _mesg_num("LAP"),
            _clean(
                {
                    "timestamp": lap_begin + dt.timedelta(seconds=lap_duration),
                    "start_time": lap_begin if lap_start_time else None,
                    "message_index": message_index,
                    "total_elapsed_time": lap_duration,
                    "total_timer_time": (
                        lap_duration if lap_timer_time_s is None else lap_timer_time_s
                    ),
                    "total_distance": (distance_m / laps) if distance_m else None,
                    "avg_heart_rate": 131 + index,
                    "max_heart_rate": 139 + index,
                    "enhanced_avg_speed": 2.438,
                    "avg_power": 380,
                    "avg_cadence": 84,
                    "avg_fractional_cadence": 0.75,
                    "total_ascent": 8,
                    "total_calories": 108,
                    **lap_figures(index * lap_duration, (index + 1) * lap_duration),
                }
            ),
        )
        # A real file carries a per-lap time_in_zone as well as the session's. Writing it is how
        # the suite proves the importer takes the session row and not whichever came first.
        if lap_zone_times is not None:
            encoder.on_mesg(
                _mesg_num("TIME_IN_ZONE"),
                {
                    "timestamp": lap_begin,
                    "reference_mesg": "lap",
                    "reference_index": index,
                    "time_in_hr_zone": lap_zone_times,
                    "hr_zone_high_boundary": zone_boundaries or DEFAULT_ZONE_BOUNDARIES,
                },
            )

    if with_zones:
        encoder.on_mesg(
            _mesg_num("TIME_IN_ZONE"),
            _clean(
                {
                    "timestamp": start,
                    "reference_mesg": "session",
                    "reference_index": 0,
                    zone_field: (DEFAULT_ZONE_TIMES if zone_times is None else zone_times),
                    zone_field.replace("time_in_", "").replace("_zone", "_zone_high_boundary"): (
                        DEFAULT_ZONE_BOUNDARIES if zone_boundaries is None else zone_boundaries
                    ),
                }
            ),
        )

    # Sets and lengths sit between the records and the session, as a watch writes them.
    for message_name, message_fields in extra_messages or []:
        encoder.on_mesg(_mesg_num(message_name), message_fields)

    if with_session:
        session: dict[str, Any] = {
            "timestamp": start + dt.timedelta(seconds=duration_s),
            "start_time": start,
            "sport": sport,
            "sub_sport": sub_sport,
            "sport_profile_name": name,
            "total_elapsed_time": duration_s,
            "total_timer_time": duration_s,
            "total_distance": distance_m,
            "total_ascent": total_ascent,
            "total_descent": 35,
            "avg_heart_rate": avg_hr,
            "max_heart_rate": max_hr,
            "avg_power": 250,
            "max_power": 420,
            "avg_cadence": avg_cadence,
            "avg_fractional_cadence": avg_fractional_cadence,
            "total_calories": kcal,
            "avg_temperature": 18,
        }
        if avg_speed_mps is not None:
            key = "enhanced_avg_speed" if use_enhanced_speed else "avg_speed"
            session[key] = avg_speed_mps
            session["enhanced_max_speed"] = max_speed_mps
        if plain_avg_speed_mps is not None:
            session["avg_speed"] = plain_avg_speed_mps
        if extra_session:
            session.update(extra_session)
        encoder.on_mesg(_mesg_num("SESSION"), _clean(session))

    if with_activity_message:
        end = start + dt.timedelta(seconds=duration_s)
        local = end + dt.timedelta(hours=local_offset_h) if local_offset_h is not None else None
        encoder.on_mesg(
            _mesg_num("ACTIVITY"),
            _clean(
                {
                    "timestamp": end,
                    "local_timestamp": local,
                    "num_sessions": 1,
                    "type": "manual",
                    "event": "activity",
                }
            ),
        )

    return encoder.close()


#: A FIT array's "no value" for a uint16 entry: the SDK writes it and the decoder reads it back as
#: None, which is how a real file's `category_subtype` reaches the importer ([2, None, None]).
NO_UINT16 = 65535

#: Sets modelled on the measured strength files: a set of 20 reps in 3.5 s, a single set left
#: running for 8 392 s, `weight` 0.0 on most and absent on one, and a `category` array whose
#: order changes from set to set. One set carries a load, as 68 of 320 sets in a public corpus
#: did, so a load from the file is exercised too. (type, seconds, reps, weight, category)
STRENGTH_SETS: list[tuple[str, float, int | None, float | None, list[str] | None]] = [
    ("active", 3.471, 20, 0.0, ["unknown", "curl", "bench_press"]),
    ("rest", 36.3, None, None, None),
    ("active", 35.0, 18, 0.0, ["curl", "unknown", "bench_press"]),
    ("rest", 24.4, None, None, None),
    ("active", 30.0, 8, 40.0, ["unknown", "unknown", "unknown"]),
    ("rest", 30.0, None, None, None),
    ("active", 8392.137, 4, None, ["sit_up", "crunch", "unknown"]),
]

#: Lengths modelled on the measured pool files: freestyle lengths of about 20 strokes beside one
#: of 9 (a phantom turn) and one of 40 (a missed one), two breaststroke lengths, and an idle
#: length of 714.6 s mid-session. (type, seconds, strokes, stroke, cadence)
POOL_LENGTHS: list[tuple[str, float, int | None, str | None, int | None]] = [
    ("active", 40.0, 20, "freestyle", 30),
    ("active", 42.0, 21, "freestyle", 30),
    ("idle", 714.6, None, None, None),
    ("active", 41.0, 20, "freestyle", 29),
    ("active", 17.1, 9, "freestyle", 32),
    ("active", 80.0, 40, "freestyle", 30),
    ("active", 88.2, 48, "breaststroke", 33),
    ("active", 91.8, 45, "breaststroke", 29),
]


def build_strength_session(
    *,
    sets: list[tuple[str, float, int | None, float | None, list[str] | None]] | None = None,
    total_reps: int | None = None,
    start: dt.datetime = DEFAULT_START,
    time_created: dt.datetime | None = DEFAULT_START,
    file_number: int | None = 0,
) -> bytes:
    """A gym session, as a watch writes one: no laps, no distance, no position, and sets.

    *total_reps* defaults to the sum of the active sets' reps, which is what the watch writes.
    """
    chosen = STRENGTH_SETS if sets is None else sets
    clock = start
    messages: list[tuple[str, dict[str, Any]]] = []
    for index, (kind, seconds, reps, weight, category) in enumerate(chosen):
        fields: dict[str, Any] = {
            "timestamp": clock,
            "start_time": clock,
            "duration": seconds,
            "set_type": kind,
            "message_index": index,
            "repetitions": reps,
            "weight": weight,
            "category": category,
        }
        if category is not None:
            fields["category_subtype"] = [2] + [NO_UINT16] * (len(category) - 1)
        messages.append(("SET", _clean(fields)))
        clock += dt.timedelta(seconds=seconds)
    if total_reps is None:
        total_reps = sum(reps or 0 for kind, _, reps, _, _ in chosen if kind == "active")
    return build_activity(
        start=start,
        sport="training",
        sub_sport="strength_training",
        name="Siłownia",
        duration_s=(clock - start).total_seconds() or 60.0,
        distance_m=None,
        avg_speed_mps=None,
        with_position=False,
        laps=0,
        with_zones=False,
        time_created=time_created,
        file_number=file_number,
        extra_messages=messages,
        # `total_reps` is a sub-field of `total_cycles`, chosen by sub_sport: the decoder names
        # it, but the encoder has to be given the field it lives in.
        extra_session={"total_cycles": total_reps},
    )


def build_pool_session(
    *,
    lengths: list[tuple[str, float, int | None, str | None, int | None]] | None = None,
    pool_length_m: float = 25.0,
    pool_length_unit: str = "metric",
    num_lengths: int | None = 10,
    start: dt.datetime = DEFAULT_START,
    time_created: dt.datetime | None = DEFAULT_START,
    file_number: int | None = 0,
) -> bytes:
    """A pool swim: lengths, the pool's size, and no position.

    *num_lengths* is the session's own count and defaults to one that disagrees with the length
    messages, as it did in 81 of 124 pool files surveyed.
    """
    chosen = POOL_LENGTHS if lengths is None else lengths
    clock = start
    messages: list[tuple[str, dict[str, Any]]] = []
    for index, (kind, seconds, strokes, stroke, cadence) in enumerate(chosen):
        fields: dict[str, Any] = {
            "timestamp": clock + dt.timedelta(seconds=seconds),
            "start_time": clock,
            "total_elapsed_time": seconds,
            "total_timer_time": seconds,
            "length_type": kind,
            "message_index": index,
            "total_strokes": strokes,
            "swim_stroke": stroke,
            "avg_swimming_cadence": cadence,
            "avg_speed": round(pool_length_m / seconds, 3) if kind == "active" else None,
            "event": "length",
            "event_type": "stop",
        }
        messages.append(("LENGTH", _clean(fields)))
        clock += dt.timedelta(seconds=seconds)
    active = sum(1 for kind, *_ in chosen if kind == "active")
    return build_activity(
        start=start,
        sport="swimming",
        sub_sport="lap_swimming",
        name="Basen",
        duration_s=(clock - start).total_seconds(),
        distance_m=active * pool_length_m,
        avg_speed_mps=None,
        with_position=False,
        laps=0,
        with_zones=False,
        time_created=time_created,
        file_number=file_number,
        extra_messages=messages,
        extra_session={
            "pool_length": pool_length_m,
            "pool_length_unit": pool_length_unit,
            "num_lengths": num_lengths,
            "num_active_lengths": active,
        },
    )


def build_monitoring_file() -> bytes:
    """A FIT file with no session, as the watch's ``device.fit`` and monitoring files are.

    The importer must call this unsupported rather than an error: it is a normal file to find in
    a folder of activities, not a fault.
    """
    encoder = _encoder()
    encoder.on_mesg(
        _mesg_num("FILE_ID"),
        {
            "type": "monitoring_b",
            "manufacturer": "garmin",
            "serial_number": DEFAULT_SERIAL,
            "time_created": DEFAULT_START,
        },
    )
    encoder.on_mesg(
        _mesg_num("MONITORING"),
        {"timestamp": DEFAULT_START, "heart_rate": 58, "cycles": 1234},
    )
    return encoder.close()


def build_not_fit_bytes() -> bytes:
    """Bytes that are not FIT at all. A JPEG header, as a dropped photo would be."""
    return b"\xff\xd8\xff\xe0\x00\x10JFIF" + b"\x00" * 64


def build_truncated_activity(keep: float = 0.5) -> bytes:
    """A FIT file cut short, as a half-copied file off a watch is."""
    data = build_activity()
    return data[: max(16, int(len(data) * keep))]


def build_zip(entries: list[tuple[str, bytes]], *, directories: list[str] | None = None) -> bytes:
    """A ZIP holding the given entries, optionally with directory entries as an export has."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in directories or []:
            archive.writestr(zipfile.ZipInfo(name.rstrip("/") + "/"), b"")
        for name, payload in entries:
            archive.writestr(name, payload)
    return buffer.getvalue()


def build_not_a_zip() -> bytes:
    return b"PK-not-really" + b"\x00" * 32
