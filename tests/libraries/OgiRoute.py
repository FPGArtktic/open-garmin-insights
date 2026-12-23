"""Robot keyword library for an activity's route and the privacy radius around its ends.

Nothing here asserts. Every keyword returns plain data and ``route.robot`` decides what it means.

The tracks are synthetic: a made-up "home" in open desert, walked at 3 m/s with one record a
second, east and back, or through home and out the other side. The distance from a returned point
to either end is computed here, in Python, from the stored records -- not by asking the module
under test -- so the check and the thing checked do not share an implementation.
"""

from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
from typing import Any

import OgiDatabase  # noqa: F401 - redirects the data folders before anything writes settings
from fastapi.testclient import TestClient

from open_garmin_insights.analytics import route
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

BASE_URL = "http://testserver"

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
        data_dir: str, shape: str = "loop", reach_m: float = 2000, language: str = "en"
    ) -> str:
        """Write one activity with a track of *shape* into the database file in *data_dir*.

        For a suite that starts the application as a process afterwards. Besides the shapes
        ``open a database with a track`` takes, ``loop`` leaves home and comes back to it round a
        lobed loop *reach_m* across. Returns the activity id.
        """
        database = initialise(Path(data_dir) / "open-garmin-insights.duckdb", language)
        try:
            return OgiRoute._plant(database, shape, float(reach_m))
        finally:
            database.close()

    @staticmethod
    def _plant(database: Database, shape: str, reach: float) -> str:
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
        """How many points sent match no stored record exactly: an average would be one."""
        assert self._database is not None
        stored = {
            (float(row[0]), float(row[1]), float(row[2]))
            for row in self._database.query(
                "SELECT elapsed_s, latitude, longitude FROM activity_record "
                "WHERE latitude IS NOT NULL"
            )
        }
        track = answer["track"]
        sent = zip(track["elapsed_s"], track["latitude_deg"], track["longitude_deg"], strict=True)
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
