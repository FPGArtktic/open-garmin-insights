"""Keywords for selecting a range on a chart: planted records in, the stretch's figures out.

Every activity here is written straight into an in-memory database with records whose answer is
known before the code runs: a stretch sampled every second beside one sampled every three, a
watch stopped for ten minutes while its owner walked fifty metres, a standstill at a crossing, a
pool length slower than a walk, a climb under a noisy barometer, heart rates on a zone's
boundary, and laps. The shapes are the author's measured facts (36.5% of intervals are one
second, the median is three, the longest gap nearly two hours), never the author's records.

No assertions here: keywords return plain data and the suite asserts.
"""

from __future__ import annotations

import datetime as dt
import itertools
import math
import random
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.analytics import selection
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

START = dt.datetime(2026, 6, 1, 6, 0, tzinfo=dt.UTC)

#: Three boundaries, four zones: up to 100, up to 140, up to 170, above.
ZONES = ((0, 100), (100, 140), (140, 170), (170, None))


class OgiSelection:
    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None

    # -- lifecycle -----------------------------------------------------------------------

    def open_an_empty_database(self) -> None:
        self.close_the_database()
        self._database = initialise(None, "en")

    def close_the_database(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None

    def _db(self) -> Database:
        if self._database is None:
            raise RuntimeError("open a database first")
        return self._database

    # -- writing ---------------------------------------------------------------------------

    def _activity(
        self,
        activity_id: str,
        rows: list[dict[str, Any]],
        *,
        sport: str = "running",
        sub_sport: str = "generic",
        elevation_gain_m: float | None = None,
        zones: bool = False,
        laps: list[float] | None = None,
    ) -> str:
        database = self._db()
        last = max(row["elapsed_s"] for row in rows)
        database.execute(
            "INSERT INTO activity (activity_id, source, sport, sub_sport, start_time, local_date, "
            "duration_s, moving_duration_s, distance_m, dedupe_key, has_records, "
            "elevation_gain_m) VALUES (?, 'fit', ?, ?, ?, ?, ?, ?, ?, ?, true, ?)",
            [
                activity_id,
                sport,
                sub_sport,
                START,
                START.date(),
                last,
                last,
                max((row.get("distance_m") or 0.0) for row in rows),
                f"key-{activity_id}",
                elevation_gain_m,
            ],
        )
        for row in rows:
            database.execute(
                "INSERT INTO activity_record (activity_id, elapsed_s, recorded_at, hr_bpm, "
                "cadence_rpm, speed_mps, power_w, altitude_m, distance_m, temperature_c) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    activity_id,
                    row["elapsed_s"],
                    START + dt.timedelta(seconds=row["elapsed_s"]),
                    row.get("hr_bpm"),
                    row.get("cadence_rpm"),
                    row.get("speed_mps"),
                    row.get("power_w"),
                    row.get("altitude_m"),
                    row.get("distance_m"),
                    row.get("temperature_c"),
                ],
            )
        if zones:
            for index, (lower, upper) in enumerate(ZONES):
                database.execute(
                    "INSERT INTO activity_hr_zone (activity_id, zone_index, lower_bpm, upper_bpm, "
                    "duration_s) VALUES (?, ?, ?, ?, 0)",
                    [activity_id, index, lower, upper],
                )
        for index, offset in enumerate(laps or []):
            database.execute(
                "INSERT INTO activity_lap (activity_id, lap_index, start_time, duration_s) "
                "VALUES (?, ?, ?, 1)",
                [activity_id, index, START + dt.timedelta(seconds=offset)],
            )
        return activity_id

    def write_an_unevenly_sampled_run(self) -> str:
        """300 s every second at 120 bpm and 3 m/s, then 300 s every three seconds at 160 and 2.

        Time-weighted, the heart rate is 140 and the speed 2.5 m/s. A plain mean of the samples
        says 130 and 2.75, because the first half has three times as many of them.
        """
        rows: list[dict[str, Any]] = []
        distance = 0.0
        for second in range(0, 301):
            distance = 3.0 * second
            rows.append(
                {
                    "elapsed_s": float(second),
                    "hr_bpm": 120,
                    "speed_mps": 3.0,
                    "distance_m": distance,
                    "cadence_rpm": 90,
                    "power_w": 250,
                    "temperature_c": 20.0,
                }
            )
        for second in range(303, 601, 3):
            distance += 6.0
            rows.append(
                {
                    "elapsed_s": float(second),
                    "hr_bpm": 160,
                    "speed_mps": 2.0,
                    "distance_m": distance,
                    "cadence_rpm": 80,
                    "power_w": 0,
                    "temperature_c": 24.0,
                }
            )
        return self._activity("uneven", rows)

    def write_a_run_with_a_stopped_watch(self) -> str:
        """300 s at 3 m/s, ten minutes with the watch stopped, then 300 s more at 3 m/s.

        The owner walked fifty metres while it was stopped, so the distance jumps across the gap.
        """
        rows = [
            {"elapsed_s": float(s), "hr_bpm": 150, "speed_mps": 3.0, "distance_m": 3.0 * s}
            for s in range(0, 301)
        ]
        rows += [
            {
                "elapsed_s": float(s),
                "hr_bpm": 150,
                "speed_mps": 3.0,
                "distance_m": 950.0 + 3.0 * (s - 900),
            }
            for s in range(900, 1201)
        ]
        return self._activity("stopped", rows)

    def write_a_run_with_a_standstill(self) -> str:
        """300 s at 3 m/s and 150 bpm, 120 s at a crossing at 0 m/s and 100 bpm, 300 s more."""
        rows = []
        distance = 0.0
        for second in range(0, 721):
            standing = 300 < second <= 420
            if second and not standing:
                distance += 3.0
            rows.append(
                {
                    "elapsed_s": float(second),
                    "hr_bpm": 100 if standing else 150,
                    "speed_mps": 0.0 if standing else 3.0,
                    "distance_m": distance,
                }
            )
        return self._activity("standstill", rows)

    def write_a_slow_length(self, sport: str) -> str:
        """100 s swimming at 0.3 m/s, then 30 s resting at the wall at 0 m/s."""
        rows = []
        for second in range(0, 131):
            resting = second > 100
            rows.append(
                {
                    "elapsed_s": float(second),
                    "hr_bpm": 130,
                    "speed_mps": 0.0 if resting else 0.3,
                    "distance_m": 0.3 * min(second, 100),
                }
            )
        sub_sport = "lap_swimming" if sport == "swimming" else "generic"
        return self._activity(f"slow-{sport}", rows, sport=sport, sub_sport=sub_sport)

    def write_a_climb_under_a_noisy_barometer(self, gain: Any = None) -> str:
        """Up 100 m over 1 000 s, then down 60 m over 600 s, each reading off by up to 0.4 m.

        *gain* is the figure the watch wrote for the whole activity, or nothing.
        """
        noise = random.Random(7)
        rows = []
        for second in range(0, 1601):
            true = second * 0.1 if second <= 1000 else 100.0 - (second - 1000) * 0.1
            rows.append(
                {
                    "elapsed_s": float(second),
                    "speed_mps": 1.0,
                    "distance_m": float(second),
                    "altitude_m": 500.0 + true + noise.uniform(-0.4, 0.4),
                }
            )
        figure = None if gain in (None, "", "None") else float(gain)
        return self._activity("climb", rows, elevation_gain_m=figure)

    def write_a_descent_under_a_noisy_barometer(self) -> str:
        """Down 100 m over 1 000 s, each reading off by up to 0.4 m, and a watch that says it
        climbed nought: a walk off a hill after a lift up."""
        noise = random.Random(11)
        rows = [
            {
                "elapsed_s": float(second),
                "speed_mps": 1.0,
                "distance_m": float(second),
                "altitude_m": 600.0 - second * 0.1 + noise.uniform(-0.4, 0.4),
            }
            for second in range(0, 1001)
        ]
        return self._activity("descent", rows, elevation_gain_m=0.0)

    def write_heart_rates_on_the_boundaries(self) -> str:
        """Ten seconds at each of 90, 100, 120, 140, 141, 170 and 185 bpm, every second."""
        rows = []
        second = 0
        rows.append({"elapsed_s": 0.0, "hr_bpm": 90, "speed_mps": 3.0, "distance_m": 0.0})
        for hr in (90, 100, 120, 140, 141, 170, 185):
            for _ in range(10):
                second += 1
                rows.append(
                    {
                        "elapsed_s": float(second),
                        "hr_bpm": hr,
                        "speed_mps": 3.0,
                        "distance_m": 3.0 * second,
                    }
                )
        return self._activity("zones", rows, zones=True)

    def write_three_laps(self) -> str:
        """600 s every second, with laps starting at 0, 200 and 400 s."""
        rows = [
            {"elapsed_s": float(s), "hr_bpm": 140, "speed_mps": 3.0, "distance_m": 3.0 * s}
            for s in range(0, 601)
        ]
        return self._activity("laps", rows, laps=[0.0, 200.0, 400.0])

    # -- reading -------------------------------------------------------------------------

    def summarise(self, activity_id: str, start_s: Any, end_s: Any) -> dict[str, Any] | None:
        return selection.summarise(self._db(), activity_id, float(start_s), float(end_s))

    def zone_seconds(self, answer: dict[str, Any]) -> list[float]:
        return [round(zone["duration_s"], 6) for zone in answer["hr_zones"]]

    def plain_mean_of_samples(self, activity_id: str, column: str) -> float:
        """What a mean over the samples says, for the suite to show the answer is not that."""
        if column not in {"hr_bpm", "speed_mps"}:
            raise ValueError(column)
        row = self._db().query_one(
            f"SELECT avg({column}) FROM activity_record WHERE activity_id = ?",
            [activity_id],
        )
        return float(row[0])

    def sum_of_every_rise(self, activity_id: str) -> float:
        """A plain sum of every rise between neighbouring records: mostly the barometer's noise."""
        rows = self._db().query(
            "SELECT altitude_m FROM activity_record WHERE activity_id = ? ORDER BY elapsed_s",
            [activity_id],
        )
        heights = [float(row[0]) for row in rows]
        return sum(max(0.0, b - a) for a, b in itertools.pairwise(heights))

    def record_times(self, activity_id: str) -> list[float]:
        rows = self._db().query(
            "SELECT elapsed_s FROM activity_record WHERE activity_id = ? ORDER BY elapsed_s",
            [activity_id],
        )
        return [float(row[0]) for row in rows]

    # -- the HTTP endpoint ----------------------------------------------------------------

    def _http(self) -> TestClient:
        if self._client is None:
            client = TestClient(create_app(self._db(), Settings()), base_url="http://127.0.0.1")
            client.__enter__()
            self._client = client
        return self._client

    def ask_the_server_for(self, path: str) -> dict[str, Any]:
        response = self._http().get(path)
        try:
            body = response.json()
        except ValueError:
            body = response.text
        return {"status": response.status_code, "body": body}

    def is_close(self, value: Any, expected: Any, tolerance: Any = 1e-6) -> bool:
        return value is not None and math.isclose(
            float(value), float(expected), abs_tol=float(tolerance)
        )
