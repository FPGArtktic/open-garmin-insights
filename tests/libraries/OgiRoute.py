"""Robot keyword library for an activity's route and the privacy radius around its ends.

Nothing here asserts. Every keyword returns plain data and ``route.robot`` decides what it means.

The tracks are synthetic: a made-up "home" in open desert, walked at 3 m/s with one record a
second, east and back, or through home and out the other side. The distance from a returned point
to either end is computed here, in Python, from the stored records -- not by asking the module
under test -- so the check and the thing checked do not share an implementation.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import itertools
import json
import math
import os
import struct
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, ClassVar

import OgiDatabase  # noqa: F401 - redirects the data folders before anything writes settings
from fastapi.testclient import TestClient

from open_garmin_insights import route_export
from open_garmin_insights.analytics import route
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

BASE_URL = "http://127.0.0.1"

#: The made-up front door. Nobody lives here.
HOME_LAT = 23.5
HOME_LON = 10.0

#: The mean Earth radius, written out again rather than imported, so the check is independent.
EARTH_M = 6_371_008.8

#: Walking pace of the synthetic athlete: one record a second, three metres apart.
STEP_M = 3.0


def _great_circle_m(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    phi_a, phi_b = math.radians(lat_a), math.radians(lat_b)
    half = (
        math.sin((phi_b - phi_a) / 2) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(math.radians(lon_b - lon_a) / 2) ** 2
    )
    return 2 * EARTH_M * math.asin(math.sqrt(half))


def _east_of_home(metres: float) -> tuple[float, float]:
    """The position *metres* due east of home (negative: west), on the same parallel."""
    return _from_home(metres, 0.0)


def _from_home(east_m: float, north_m: float) -> tuple[float, float]:
    """The position *east_m* east and *north_m* north of home, on a local flat approximation."""
    per_degree_lon = 111_320.0 * math.cos(math.radians(HOME_LAT))
    return HOME_LAT + north_m / 111_320.0, HOME_LON + east_m / per_degree_lon


def _loop(reach: float) -> list[tuple[float, float]]:
    """A lobed loop that leaves home and comes back to it: something with corners to draw.

    Its centre is *reach* / 2 east of home, and its radius swells and shrinks three times on the
    way round, so the shape is clearly not a circle and a stretched drawing would show.
    """
    radius = reach / 2
    count = max(8, math.ceil(2 * math.pi * radius / STEP_M))
    points = []
    for index in range(count + 1):
        turn = math.pi + 2 * math.pi * index / count
        swell = radius * (1 + 0.25 * math.sin(3 * (turn - math.pi)))
        points.append(_from_home(radius + swell * math.cos(turn), swell * math.sin(turn)))
    return points


class OgiRoute:
    """Plants tracks and reads the route back, directly and over HTTP."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._documents_before: str | None = None
        self._documents: Path | None = None
        self._limit_before: int | None = None
        self._sent: bytes = b""

    # -- lifecycle -----------------------------------------------------

    def open_a_database_with_a_track(self, shape: str, reach_m: float = 2000) -> str:
        """A migrated database holding one running activity whose track has *shape*.

        * ``out and back``: home, *reach_m* east, home again.
        * ``through home``: home, *reach_m* east, back past home to *reach_m* west, home again,
          so the middle of the run passes the front door.
        * ``no positions``: records with time and heart rate and no position, as from a
          treadmill.

        Returns the activity id.
        """
        self.close_everything()
        self._database = initialise(None, "en")
        return self._plant(self._database, shape, float(reach_m))

    @staticmethod
    def write_a_track_into(
        data_dir: str,
        shape: str = "loop",
        reach_m: float = 2000,
        language: str = "en",
        elevation_gain_m: float | None = None,
    ) -> str:
        """Write one activity with a track of *shape* into the database file in *data_dir*.

        For a suite that starts the application as a process afterwards. Besides the shapes
        ``open a database with a track`` takes, ``loop`` leaves home and comes back to it round a
        lobed loop *reach_m* across. *elevation_gain_m* gives the activity a gain of its own, as
        nearly every recorded outdoor activity has. Returns the activity id.
        """
        database = initialise(Path(data_dir) / "open-garmin-insights.duckdb", language)
        try:
            activity_id = OgiRoute._plant(database, shape, float(reach_m))
            if elevation_gain_m is not None:
                database.execute(
                    "UPDATE activity SET elevation_gain_m = ? WHERE activity_id = ?",
                    [float(elevation_gain_m), activity_id],
                )
            return activity_id
        finally:
            database.close()

    @staticmethod
    def _plant(database: Database, shape: str, reach: float) -> str:
        # One fixed privacy key in place of the one the database was made with, so where the
        # shifted circle falls (ADR 0030), and so every guide picture of a route, is the same on
        # every run.
        database.execute(
            "INSERT INTO privacy_key (id, key, created_at) "
            "VALUES (1, unhex(sha256('open-garmin-insights route key')), current_timestamp) "
            "ON CONFLICT (id) DO UPDATE SET key = excluded.key"
        )
        if shape == "loop":
            positions: list[tuple[float | None, float | None]] = list(_loop(reach))
        elif shape == "no positions":
            positions = [(None, None)] * len(OgiRoute._offsets(shape, reach))
        else:
            positions = [_east_of_home(offset) for offset in OgiRoute._offsets(shape, reach)]
        database.execute(
            """
            INSERT INTO activity (activity_id, source, sport, name, start_time, local_date,
                                  duration_s, distance_m, dedupe_key, has_records)
            VALUES ('track', 'fit', 'running', 'Synthetic run',
                    TIMESTAMPTZ '2026-12-20 06:00:00+00', DATE '2026-12-20', ?, ?, 'k', true)
            """,
            [float(len(positions)), STEP_M * len(positions)],
        )
        rows = [
            ("track", float(index), lat, lon, 100.0 + index % 7, STEP_M * index, 150)
            for index, (lat, lon) in enumerate(positions)
        ]
        database.cursor().executemany(
            """
            INSERT INTO activity_record (activity_id, elapsed_s, latitude, longitude,
                                         altitude_m, distance_m, hr_bpm)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        return "track"

    @staticmethod
    def _offsets(shape: str, reach: float) -> list[float]:
        steps = max(1, int(reach / STEP_M))
        out = [STEP_M * i for i in range(steps + 1)]
        if shape in ("out and back", "no positions"):
            return out + out[-2::-1]
        if shape == "through home":
            back_past_home = [STEP_M * i for i in range(steps - 1, -steps - 1, -1)]
            return out + back_past_home + [-STEP_M * i for i in range(steps - 1, -1, -1)]
        raise ValueError(f"unknown track shape: {shape}")

    def open_an_application_with_the_radius(self, radius_m: int) -> None:
        """The application over the open database, its privacy radius set to *radius_m*."""
        assert self._database is not None, "open a database with a track first"
        client = TestClient(
            create_app(self._database, Settings(language="en", privacy_radius_m=int(radius_m))),
            base_url=BASE_URL,
        )
        client.__enter__()
        self._client = client

    def close_everything(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None
        if self._documents is not None:
            if self._documents_before is None:
                os.environ.pop("OGI_DOCUMENTS_DIR", None)
            else:
                os.environ["OGI_DOCUMENTS_DIR"] = self._documents_before
            self._documents = None
        if self._limit_before is not None:
            route_export.MAX_BYTES = self._limit_before
            self._limit_before = None

    # -- reading -------------------------------------------------------

    def route_of(
        self, activity_id: str, radius_m: float = route.DEFAULT_PRIVACY_RADIUS_M, points: int = 2000
    ) -> dict[str, Any] | None:
        assert self._database is not None
        return route.route(self._database, activity_id, float(radius_m), int(points))

    def route_over_http(self, activity_id: str, query: str = "") -> dict[str, Any]:
        """``GET /api/activities/<id>/route`` with *query* appended as it is."""
        assert self._client is not None, "open an application first"
        suffix = f"?{query}" if query else ""
        response = self._client.get(f"/api/activities/{activity_id}/route{suffix}")
        return {"status": response.status_code, "body": response.json()}

    def change_the_radius_over_http(self, value: Any) -> dict[str, Any]:
        """``PUT /api/settings`` with ``privacy_radius_m`` set to *value*, a JSON literal."""
        assert self._client is not None, "open an application first"
        response = self._client.put("/api/settings", json={"privacy_radius_m": json.loads(value)})
        return {"status": response.status_code, "body": response.json()}

    def radius_the_settings_report(self) -> Any:
        assert self._client is not None, "open an application first"
        return self._client.get("/api/settings").json()["privacy_radius_m"]

    @staticmethod
    def radius_a_stored_value_stands_for(literal: str) -> int:
        """What ``privacy_radius`` makes of *literal*, a JSON value as the settings file has."""
        return route.privacy_radius(json.loads(literal))

    # -- measuring what came back ---------------------------------------

    def nearest_point_to_either_end_m(self, answer: dict[str, Any]) -> float | None:
        """The smallest distance from any point sent to the first or last *stored* position."""
        first, last = self._stored_ends()
        track = answer["track"]
        distances = [
            min(_great_circle_m(lat, lon, *first), _great_circle_m(lat, lon, *last))
            for lat, lon in zip(track["latitude_deg"], track["longitude_deg"], strict=True)
        ]
        return min(distances) if distances else None

    def points_that_are_not_stored_records(self, answer: dict[str, Any]) -> int:
        """How many points sent match no stored record exactly: an average would be one.

        Matched on the position alone: with anything hidden, ``elapsed_s`` counts from the first
        drawn point rather than from the start, so it no longer names a stored record.
        """
        assert self._database is not None
        stored = {
            (float(row[0]), float(row[1]))
            for row in self._database.query(
                "SELECT latitude, longitude FROM activity_record WHERE latitude IS NOT NULL"
            )
        }
        track = answer["track"]
        sent = zip(track["latitude_deg"], track["longitude_deg"], strict=True)
        return sum(1 for point in sent if tuple(float(x) for x in point) not in stored)

    @staticmethod
    def lines_drawn(answer: dict[str, Any]) -> int:
        """How many separate lines a drawing makes: one more than the changes of ``segment``."""
        segments = answer["track"]["segment"]
        if not segments:
            return 0
        return 1 + sum(1 for a, b in itertools.pairwise(segments) if a != b)

    def ends_inside_the_bounds(self, answer: dict[str, Any]) -> int:
        """How many of the two stored ends fall inside the box the answer gives."""
        bounds = answer["bounds"]
        if bounds is None:
            return 0
        return sum(
            1
            for lat, lon in self._stored_ends()
            if bounds["south_deg"] <= lat <= bounds["north_deg"]
            and bounds["west_deg"] <= lon <= bounds["east_deg"]
        )

    def _stored_ends(self) -> tuple[tuple[float, float], tuple[float, float]]:
        assert self._database is not None
        rows = self._database.query(
            "SELECT latitude, longitude FROM activity_record WHERE latitude IS NOT NULL "
            "ORDER BY elapsed_s"
        )
        return (float(rows[0][0]), float(rows[0][1])), (float(rows[-1][0]), float(rows[-1][1]))

    # -- what the counters of a route video carry ----------------------

    def give_the_activity_its_own_figures(
        self, moving_s: float | None = None, ascent_m: float | None = None
    ) -> None:
        """Store an activity moving time and climb that differ from what the records add up to."""
        assert self._database is not None
        self._database.execute(
            "UPDATE activity SET moving_duration_s = ?, elevation_gain_m = ?",
            [
                None if moving_s is None else float(moving_s),
                None if ascent_m is None else float(ascent_m),
            ],
        )

    def pause_the_track_halfway(self, seconds: float) -> None:
        """Shift the second half of the records later by *seconds*, as an auto-pause would.

        Moved out and back in, because an UPDATE of the key column collides with itself row by
        row before it has finished.
        """
        assert self._database is not None
        rows = self._database.query("SELECT max(elapsed_s) FROM activity_record")
        half = float(rows[0][0]) / 2
        self._database.execute(
            "CREATE TEMP TABLE moved AS SELECT * FROM activity_record WHERE elapsed_s >= ?", [half]
        )
        self._database.execute("DELETE FROM activity_record WHERE elapsed_s >= ?", [half])
        self._database.execute(
            "INSERT INTO activity_record SELECT * REPLACE (elapsed_s + ? AS elapsed_s) FROM moved",
            [float(seconds)],
        )
        self._database.execute("DROP TABLE moved")

    def stand_still_between(self, first_s: float, last_s: float) -> None:
        """Record 0.2 m/s from *first_s* to *last_s* and a running 3 m/s everywhere else."""
        assert self._database is not None
        self._database.execute(
            "UPDATE activity_record SET speed_mps = CASE WHEN elapsed_s BETWEEN ? AND ? "
            "THEN 0.2 ELSE 3.0 END",
            [float(first_s), float(last_s)],
        )

    def jitter_the_altitude_around_one_climb(self, climb_m: int) -> float:
        """Altitude that wobbles by 0.4 m from record to record, with one real climb halfway.

        The climb rises a metre a record for *climb_m* records and stays up. Returns the
        ``elapsed_s`` of the last record before it starts: everything up to there is noise.
        """
        assert self._database is not None
        rows = self._database.query("SELECT elapsed_s FROM activity_record ORDER BY elapsed_s")
        start = len(rows) // 2
        for index, (elapsed,) in enumerate(rows):
            risen = min(max(index - start, 0), int(climb_m))
            height = 100.0 + risen + (0.4 if index % 2 else 0.0)
            self._database.execute(
                "UPDATE activity_record SET altitude_m = ? WHERE elapsed_s = ?", [height, elapsed]
            )
        return float(rows[start - 1][0])

    def climb_inside_the_start_and_halfway(self, climb_m: int) -> None:
        """Two real climbs of *climb_m* metres each, a metre a record: one over the first
        records, inside the radius round the start, and one halfway, where the route is drawn."""
        assert self._database is not None
        rows = self._database.query("SELECT elapsed_s FROM activity_record ORDER BY elapsed_s")
        halfway = len(rows) // 2
        for index, (elapsed,) in enumerate(rows):
            height = 100.0 + min(index, int(climb_m)) + min(max(index - halfway, 0), int(climb_m))
            self._database.execute(
                "UPDATE activity_record SET altitude_m = ? WHERE elapsed_s = ?", [height, elapsed]
            )

    def counted_here_up_to(self, elapsed_s: float) -> float:
        """Moving time from the start to *elapsed_s*, added up here in Python.

        The rule is written out again rather than imported: an interval of at most 10 s at no
        less than 0.5 m/s, or with no speed recorded, is moving. The module under test computes
        the same in SQL.
        """
        assert self._database is not None
        rows = self._database.query(
            "SELECT elapsed_s, speed_mps FROM activity_record "
            "WHERE elapsed_s <= ? ORDER BY elapsed_s",
            [float(elapsed_s)],
        )
        moving = 0.0
        for (t0, _), (t1, speed) in itertools.pairwise(rows):
            gap = float(t1) - float(t0)
            if 0 < gap <= 10.0 and (speed is None or float(speed) >= 0.5):
                moving += gap
        return moving

    @staticmethod
    def counter_values(answer: dict[str, Any], key: str) -> list[float | None]:
        """Every point's value of one counter, in order."""
        return list(answer["track"][key])

    @staticmethod
    def counter_where(answer: dict[str, Any], key: str, elapsed_s: float) -> float | None:
        """A counter at the last point sent at or before *elapsed_s*."""
        track = answer["track"]
        found: float | None = None
        for elapsed, value in zip(track["elapsed_s"], track[key], strict=True):
            if float(elapsed) <= float(elapsed_s):
                found = value
        return found

    @staticmethod
    def counters_at(answer: dict[str, Any], index: int) -> dict[str, float | None]:
        """The elapsed time, distance, moving time and climb the answer gives at point *index*."""
        track = answer["track"]
        position = int(index)
        return {
            key: None if track[key][position] is None else float(track[key][position])
            for key in ("elapsed_s", "distance_m", "moving_s", "ascent_m")
        }

    @staticmethod
    def counters_across_the_gaps(answer: dict[str, Any]) -> list[float]:
        """How much each counter moves from the last point of one drawn stretch to the first of
        the next, across a hidden gap: anything but zero says how long the gap was."""
        track = answer["track"]
        moves = []
        for index, (a, b) in enumerate(itertools.pairwise(track["segment"])):
            if a != b:
                for key in ("elapsed_s", "distance_m", "moving_s", "ascent_m"):
                    before, after = track[key][index], track[key][index + 1]
                    if before is not None and after is not None:
                        moves.append(float(after) - float(before))
        return moves

    @staticmethod
    def counters_that_fall(answer: dict[str, Any]) -> list[str]:
        """Each counter that goes down anywhere along the track: a counter only ever counts up."""
        track = answer["track"]
        return [
            key
            for key in ("distance_m", "moving_s", "ascent_m")
            if any(
                a is not None and b is not None and b < a for a, b in itertools.pairwise(track[key])
            )
        ]

    # -- writing a route video or image ---------------------------------

    #: What each kind of file begins with, padded to a plausible few kilobytes.
    _PAYLOADS: ClassVar[dict[str, bytes]] = {
        "mp4": b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomavc1" + bytes(4096),
        "png": b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + bytes(4096),
        "webm": b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01" + bytes(4096),
        "text": b"<html>this is not a video of anybody's run</html>" + bytes(64),
        "empty": b"",
    }

    def use_a_throwaway_documents_folder(self) -> str:
        """Point ``<documents>`` at a new empty folder for this test, and back afterwards."""
        self._documents_before = os.environ.get("OGI_DOCUMENTS_DIR")
        self._documents = Path(tempfile.mkdtemp(prefix="ogi-route-export-"))
        os.environ["OGI_DOCUMENTS_DIR"] = str(self._documents)
        return str(self._documents / "open-garmin-insights" / "exports")

    def limit_route_exports_to(self, max_bytes: int) -> None:
        """Lower the size limit for this test, so refusing a large file needs no large file."""
        self._limit_before = route_export.MAX_BYTES
        route_export.MAX_BYTES = int(max_bytes)

    def send_a_route_export(
        self,
        activity_id: str,
        size: str,
        kind: str,
        content_type: str = "application/octet-stream",
        repeat: int = 1,
    ) -> dict[str, Any]:
        """``POST`` a file of *kind* (``mp4``, ``png``, ``webm``, ``text``, ``empty``) as the page
        would, *repeat* times over, declared as *content_type*, which the server must ignore."""
        assert self._client is not None, "open an application first"
        self._sent = self._PAYLOADS[kind] * int(repeat)
        response = self._client.post(
            f"/api/activities/{activity_id}/route-export?size={size}",
            content=self._sent,
            headers={"Content-Type": content_type},
        )
        return {"status": response.status_code, "body": response.json()}

    def files_in_the_exports_folder(self) -> list[str]:
        """Every file in the exports folder, hidden partial files included, sorted."""
        assert self._documents is not None, "use a throwaway documents folder first"
        folder = self._documents / "open-garmin-insights" / "exports"
        return sorted(entry.name for entry in folder.iterdir()) if folder.is_dir() else []

    def export_holds_what_was_sent(self, filename: str) -> bool:
        """Whether *filename* in the exports folder is byte for byte the last file sent."""
        assert self._documents is not None, "use a throwaway documents folder first"
        written = (self._documents / "open-garmin-insights" / "exports" / filename).read_bytes()
        return hashlib.sha256(written).digest() == hashlib.sha256(self._sent).digest()

    # -- reading back what the page wrote ----------------------------------

    def send_a_route_export_that_breaks_off(self, size: str = "portrait") -> dict[str, Any]:
        """The page goes away after the first part of a video: what the writer does then.

        Calls the writer directly with a stream that ends in ``ClientDisconnect``, as Starlette's
        request stream does when the browser closes the connection. Returns the error's code.
        """
        from starlette.requests import ClientDisconnect

        assert self._documents is not None, "use a throwaway documents folder first"
        folder = self._documents / "open-garmin-insights" / "exports"
        folder.mkdir(parents=True, exist_ok=True)

        async def chunks() -> AsyncIterator[bytes]:
            yield self._PAYLOADS["mp4"]
            raise ClientDisconnect()

        try:
            asyncio.run(route_export.write_route_export(chunks(), folder, "2026-12-20", size))
        except route_export.RouteExportError as error:
            return {"code": error.code}
        return {"code": None}

    @staticmethod
    def read_a_route_file(path: str) -> dict[str, Any]:
        """What a written route file is, read here without any of the page's code.

        A PNG gives its size from ``IHDR``; a WebM is recognised by its EBML header; an MP4 is
        walked box by box, and gives its top-level boxes in order, its size from ``tkhd``, its
        frame count from ``stsz``, its key frames from ``stss`` and its length from ``mvhd``.
        """
        data = Path(path).read_bytes()
        if data.startswith(b"\x89PNG\r\n\x1a\n"):
            width, height = struct.unpack(">II", data[16:24])
            return {"kind": "png", "width": width, "height": height, "bytes": len(data)}
        if data.startswith(b"\x1a\x45\xdf\xa3"):
            return {"kind": "webm", "bytes": len(data)}

        def walk(start: int, end: int) -> list[tuple[str, int, int]]:
            found = []
            while start < end:
                size, kind = struct.unpack(">I4s", data[start : start + 8])
                found.append((kind.decode("ascii"), start + 8, start + size))
                start += size
            return found

        def find(boxes: list[tuple[str, int, int]], kind: str) -> tuple[int, int]:
            return next((body, end) for name, body, end in boxes if name == kind)

        top = walk(0, len(data))
        moov = find(top, "moov")
        trak = find(walk(*moov), "trak")
        tkhd_body, _ = find(walk(*trak), "tkhd")
        mdia = find(walk(*trak), "mdia")
        stbl = find(walk(*find(walk(*mdia), "minf")), "stbl")
        stsz_body, _ = find(walk(*stbl), "stsz")
        stss_body, _ = find(walk(*stbl), "stss")
        mvhd_body, _ = find(walk(*moov), "mvhd")
        timescale, duration = struct.unpack(">II", data[mvhd_body + 12 : mvhd_body + 20])
        (keys,) = struct.unpack(">I", data[stss_body + 4 : stss_body + 8])
        return {
            "kind": "mp4",
            "boxes": [name for name, _, _ in top],
            "width": struct.unpack(">I", data[tkhd_body + 76 : tkhd_body + 80])[0] >> 16,
            "height": struct.unpack(">I", data[tkhd_body + 80 : tkhd_body + 84])[0] >> 16,
            "frames": struct.unpack(">I", data[stsz_body + 8 : stsz_body + 12])[0],
            "key_frames": keys,
            "duration_s": duration / timescale,
            "bytes": len(data),
        }

    @staticmethod
    def file_as_base64_pieces(path: str, piece_bytes: int = 1_500_000) -> list[str]:
        """A file's bytes as base64 pieces, to hand to the page so a real decoder can play them.

        Each piece is a whole number of three-byte groups, so the pieces decode one by one.
        """
        data = Path(path).read_bytes()
        size = int(piece_bytes) // 3 * 3
        return [
            base64.b64encode(data[start : start + size]).decode("ascii")
            for start in range(0, len(data), size)
        ]
