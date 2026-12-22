"""Robot keyword library for the chart builder: the catalogue, one chart's points, layouts.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides what it
means, so a failure names the behaviour that broke rather than a helper that noticed.

Two ways in, as in :mod:`OgiWeight`:

* :func:`charts.series` directly, with *today* fixed, which is the only way to test a window of
  weeks without waiting for the calendar;
* the HTTP endpoints over an in-process application, where today is the real one.

Rows a sync would bring in -- an activity, a resting pulse, a burned-energy figure -- are
inserted into a fresh in-memory database before the application is handed it, because the
chart reads what is stored and does not care how it got there.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.analytics import charts, local_today, recovery_trend, weight_trend
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.nutrition import diary

BASE_URL = "http://testserver"

#: A Monday, so "this week" starts on it and is not over: the fixed-clock tests count from here.
FIXED_TODAY = dt.date(2026, 12, 21)


class OgiCharts:
    """Seeds what a chart reads, and reads the charts back."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._activities = 0
        self._products = 0

    # -- lifecycle -----------------------------------------------------

    def open_an_empty_database(self) -> None:
        self.close_everything()
        self._database = initialise(None, "en")

    def open_an_application(self) -> None:
        if self._database is None:
            self.open_an_empty_database()
        assert self._database is not None
        client = TestClient(create_app(self._database, Settings(language="en")), base_url=BASE_URL)
        client.__enter__()
        self._client = client

    def close_everything(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None

    def fixed_today(self) -> str:
        return FIXED_TODAY.isoformat()

    def day_before_today(self, days: int, today: str = "") -> str:
        """*days* days before *today* (the fixed one if left out), as ISO text."""
        start = dt.date.fromisoformat(today) if today else FIXED_TODAY
        return (start - dt.timedelta(days=int(days))).isoformat()

    # -- seeding -------------------------------------------------------

    def _db(self) -> Database:
        assert self._database is not None, "open a database first"
        return self._database

    def seed_activity(
        self,
        day: str,
        sport: str = "running",
        duration_s: float = 1800.0,
        distance_m: float | None = 5000.0,
        elevation_gain_m: float | None = 40.0,
    ) -> str:
        """One stored activity on *day*. Only what a weekly sum reads is filled in."""
        self._activities += 1
        activity_id = f"chart-{self._activities}"
        local = dt.date.fromisoformat(day)
        start = dt.datetime.combine(local, dt.time(7, 0), tzinfo=dt.UTC)
        self._db().execute(
            "INSERT INTO activity (activity_id, source, sport, start_time, local_date, "
            "duration_s, moving_duration_s, distance_m, elevation_gain_m, dedupe_key) "
            "VALUES (?, 'fit', ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                activity_id,
                sport,
                start,
                local,
                float(duration_s),
                float(duration_s),
                None if distance_m is None else float(distance_m),
                None if elevation_gain_m is None else float(elevation_gain_m),
                activity_id,
            ],
        )
        return activity_id

    def seed_resting_pulse_days(self, days: int, ending: str = "", bpm: float = 50.0) -> int:
        """*days* consecutive days of a resting pulse, ending on *ending*, falling a beat a week."""
        last = dt.date.fromisoformat(ending) if ending else FIXED_TODAY
        for offset in range(int(days)):
            day = last - dt.timedelta(days=offset)
            self._db().execute(
                "INSERT INTO daily_summary (day, resting_hr_bpm, source) VALUES (?, ?, 'garmin')",
                [day, round(float(bpm) + offset / 7)],
            )
        return int(days)

    def seed_weights(self, days: int, ending: str = "", kg: float = 80.0) -> int:
        last = dt.date.fromisoformat(ending) if ending else FIXED_TODAY
        for offset in range(int(days)):
            self._db().execute(
                "INSERT INTO weight (day, source, kg) VALUES (?, 'manual', ?)",
                [last - dt.timedelta(days=offset), float(kg) + offset * 0.05],
            )
        return int(days)

    def eat_on(self, day: str, kcal: float, estimated: bool = False) -> None:
        """A diary entry of *kcal*.

        A measured one goes through the diary, as 100 g of a product carrying *kcal* per 100 g;
        an estimate is stored the way a model's guess is, unconfirmed.
        """
        database = self._db()
        slot = database.query_one("SELECT min(meal_slot_id) FROM meal_slot")
        assert slot is not None
        if estimated:
            database.execute(
                "INSERT INTO food_log (day, meal_slot_id, name, grams, kcal, estimated, "
                "estimate_basis, confirmed) VALUES (?, ?, 'A guessed dish', 100, ?, true, "
                "'described in words', false)",
                [dt.date.fromisoformat(day), slot[0], float(kcal)],
            )
            return
        self._products += 1
        product = diary.create_food(
            database,
            name=f"Product {self._products}",
            kcal_100g=float(kcal),
            protein_100g=0.0,
            carbs_100g=0.0,
            fat_100g=0.0,
        )
        diary.log_food(
            database,
            day=dt.date.fromisoformat(day),
            meal_slot_id=int(slot[0]),
            food_item_id=int(product["food_item_id"]),
            grams=100.0,
        )

    def burned_on(self, day: str, total_kcal: int) -> None:
        self._db().execute(
            "INSERT INTO daily_summary (day, total_kcal, source) VALUES (?, ?, 'garmin')",
            [dt.date.fromisoformat(day), int(total_kcal)],
        )

    def store_a_raw_layout(self, name: str, layout: str) -> int:
        """A row written by anything but this application: an old seed, a hand, a newer build."""
        row = self._db().query_one(
            "INSERT INTO chart_layout (name, layout) VALUES (?, ?) RETURNING chart_layout_id",
            [name, layout],
        )
        assert row is not None
        return int(row[0])

    def stored_layout_text(self, layout_id: int) -> dict[str, Any]:
        """The JSON as it sits in the row, parsed, so the suite can see what was kept."""
        row = self._db().query_one(
            "SELECT layout FROM chart_layout WHERE chart_layout_id = ?", [int(layout_id)]
        )
        assert row is not None
        return dict(json.loads(row[0]))

    def seed_a_season_into(self, data_dir: str, *, empty: bool = False) -> dict[str, Any]:
        """Write twelve weeks of a plausible athlete into a database file, then close it.

        For the interface suite, which starts the real application as a subprocess: that process
        owns the file, so whatever a screen must show has to be there first. The days end on the
        real today in the application's own zone, because the running application counts its
        windows from the clock. *empty* writes nothing but the schema: a new installation.

        Every figure is synthetic and regular, so a screenshot shows a shape and the suite can
        assert against the figures it asked for.
        """
        self.close_everything()
        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        self._database = initialise(root / "open-garmin-insights.duckdb", "en")
        today = local_today(Settings().timezone)
        written = {"activities": 0, "today": today.isoformat()}
        try:
            if empty:
                return written
            plan = [
                (1, "running", 2700.0, 8000.0),
                (3, "cycling", 5400.0, 42000.0),
                (5, "running", 3600.0, 11000.0),
                (6, "swimming", 1800.0, 1500.0),
            ]
            for week in range(12):
                for weekday_offset, sport, duration, distance in plan:
                    day = today - dt.timedelta(days=7 * week + weekday_offset)
                    stretch = 1 + (11 - week) * 0.03
                    self.seed_activity(
                        day.isoformat(),
                        sport,
                        duration_s=duration * stretch,
                        distance_m=distance * stretch,
                        elevation_gain_m=60.0 if sport != "swimming" else 0.0,
                    )
                    written["activities"] += 1
            for offset in range(60):
                day = today - dt.timedelta(days=offset)
                self._db().execute(
                    "INSERT INTO daily_summary (day, resting_hr_bpm, total_kcal, avg_stress, "
                    "source) VALUES (?, ?, ?, ?, 'garmin')",
                    [day, 52 + offset // 10, 2600 + (offset % 7) * 40, 28 + offset % 5],
                )
                self._db().execute(
                    "INSERT INTO sleep (day, duration_s, sleep_score, source) "
                    "VALUES (?, ?, ?, 'garmin')",
                    [day, 26_000.0 + (offset % 5) * 600.0, 72 + offset % 9],
                )
                self._db().execute(
                    "INSERT INTO hrv (day, last_night_avg_ms, source) VALUES (?, ?, 'garmin')",
                    [day, 61.0 - offset * 0.05],
                )
                self._db().execute(
                    "INSERT INTO weight (day, source, kg) VALUES (?, 'garmin', ?)",
                    [day, 78.0 + offset * 0.03],
                )
            self._db().execute(
                "INSERT INTO nutrition_target (weekday, kcal, water_ml) VALUES (-1, 2500, 2500)"
            )
            for offset in range(1, 21):
                day = (today - dt.timedelta(days=offset)).isoformat()
                self.eat_on(day, 2300 + (offset % 4) * 90)
            self.eat_on(today.isoformat(), 1350)
            self.eat_on(today.isoformat(), 250, estimated=True)
            self._db().execute("INSERT INTO water_log (day, ml) VALUES (?, 1250)", [today])
            # Two rows no version of this application wrote: an old test seed, and a layout one
            # chart of which a newer version would know. The screen must open regardless.
            self.store_a_raw_layout("Old layout", '{"charts": ["hr", "pace"]}')
            self.store_a_raw_layout(
                "Partly readable",
                '{"version": 1, "charts": [{"metric": "vo2max", "range": 90}, '
                '{"metric": "resting_hr_bpm", "range": 90, "sport": null}]}',
            )
            # A layout this version wrote, so every browser test can open one on its own rather
            # than depending on an earlier test having saved it.
            charts.create_layout(
                self._db(),
                name="Season",
                charts=[
                    {"metric": "weekly_distance_m", "range": 12, "sport": "running"},
                    {"metric": "resting_hr_bpm", "range": 90, "sport": None},
                    {"metric": "intake_kcal", "range": 30, "sport": None},
                ],
            )
        finally:
            self.close_everything()
        return written

    # -- the module, with today fixed ------------------------------------

    def catalogue(self) -> list[dict[str, Any]]:
        return charts.catalogue()

    def series(
        self, metric: str, range_: int, sport: str | None = None, today: str = ""
    ) -> dict[str, Any]:
        """One chart. A refusal comes back as ``{"code": ...}`` instead of raising."""
        try:
            return charts.series(
                self._db(),
                metric,
                range_=int(range_),
                sport=sport or None,
                today=dt.date.fromisoformat(today) if today else FIXED_TODAY,
            )
        except charts.ChartError as error:
            return {"code": error.code, "status": error.status}

    def series_with_an_added_range(self, metric: str, days: int) -> dict[str, Any]:
        """The series for a range the catalogue does not offer, added for one call.

        The catalogue's own ranges stay far inside the point budget, so the check that enforces
        the budget can only be reached by widening one. It is restored afterwards whatever
        happens, so a failure here cannot leak into the next test.
        """
        original = charts.CATALOGUE[metric]
        charts.CATALOGUE[metric] = dataclasses.replace(
            original, ranges=(*original.ranges, int(days))
        )
        try:
            return self.series(metric, int(days))
        finally:
            charts.CATALOGUE[metric] = original

    def resting_pulse_trend(self, days: int) -> dict[str, Any]:
        """What the Recovery screen draws for the same window, for comparison."""
        return recovery_trend(self._db(), "resting_hr_bpm", days=int(days), today=FIXED_TODAY)

    def weight_trend_now(self, days: int) -> dict[str, Any]:
        """What the Body weight screen draws for the same window, for comparison."""
        return weight_trend(self._db(), days=int(days), today=FIXED_TODAY)

    # -- HTTP ------------------------------------------------------------

    def _http(self) -> TestClient:
        assert self._client is not None, "open an application first"
        return self._client

    @staticmethod
    def _answer(response: Any) -> dict[str, Any]:
        try:
            body = response.json() if response.content else None
        except ValueError:
            body = response.text
        return {"status": response.status_code, "body": body}

    def get_charts(self, path: str) -> dict[str, Any]:
        return self._answer(self._http().get(f"/api/charts{path}"))

    def save_a_layout(self, name: str, charts_: list[dict[str, Any]]) -> dict[str, Any]:
        return self._answer(
            self._http().post("/api/charts/layouts", json={"name": name, "charts": charts_})
        )

    def change_a_layout(
        self, layout_id: int, name: str, charts_: list[dict[str, Any]]
    ) -> dict[str, Any]:
        return self._answer(
            self._http().put(
                f"/api/charts/layouts/{int(layout_id)}", json={"name": name, "charts": charts_}
            )
        )

    def delete_a_layout(self, layout_id: int) -> dict[str, Any]:
        return self._answer(self._http().delete(f"/api/charts/layouts/{int(layout_id)}"))

    def a_chart(self, metric: str, range_: int, sport: str | None = None) -> dict[str, Any]:
        """One chart of a layout as a request carries it."""
        return {"metric": metric, "range": int(range_), "sport": sport or None}

    def charts_of(self, count: int) -> list[dict[str, Any]]:
        """*count* charts, all valid, for a layout that is too long."""
        return [self.a_chart("weekly_distance_m", 12) for _ in range(int(count))]
