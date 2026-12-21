"""Robot keyword library for the recovery figures: sleep, variability, resting pulse, stress.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides what it
means, so a failure names the behaviour that broke rather than a helper that noticed.

Two ways in, on purpose:

* the analytics functions directly, with *today* fixed, which is the only way to test a window
  without waiting for the clock;
* the HTTP endpoints over an in-process application, where today is the real one, exactly as a
  running application sees it.

Nothing writes these three tables yet -- no sync, and an activity file carries none of them --
so a test puts the rows in itself. That is not a backdoor in the product: the rows are inserted
into a fresh in-memory database before the application is handed it.
"""

from __future__ import annotations

import datetime as dt
import inspect
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.analytics import RECOVERY_METRICS, local_today, recovery_trend
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

BASE_URL = "http://testserver"

#: The day every fixed-clock test counts back from. A fixed date, so a window is reproducible
#: and a test does not change its meaning at midnight.
FIXED_TODAY = dt.date(2026, 12, 21)


class OgiRecovery:
    """Seeds recovery days and reads them back, through the analytics and over HTTP."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None

    # -- lifecycle -----------------------------------------------------

    def open_a_database_with_no_recovery_data(self) -> None:
        """A migrated, empty database. The state a new installation is actually in."""
        self.close_everything()
        self._database = initialise(None, "en")

    def open_an_application(self, offline: bool = False) -> None:
        """Build the application over the open database and enter its lifespan.

        The database is opened first and seeded first, because one process owns it: once the
        application holds the file nothing else may write to it.
        """
        if self._database is None:
            self.open_a_database_with_no_recovery_data()
        assert self._database is not None
        client = TestClient(
            create_app(self._database, Settings(language="en", offline=offline)),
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

    # -- seeding -------------------------------------------------------

    def seed_sleep_days(
        self,
        days: int,
        *,
        first_day: str = "",
        duration_s: float = 27000.0,
        per_day_s: float = 0.0,
        score: int = 75,
        stages: bool = False,
    ) -> int:
        """*days* consecutive nights ending on the fixed today, newest last.

        *per_day_s* drifts the duration by that many seconds a day, so a test can plant a trend
        and check the fit recovers it.
        """
        start = dt.date.fromisoformat(first_day) if first_day else None
        inserted = 0
        for index, day in enumerate(self._span(int(days), start)):
            duration = float(duration_s) + float(per_day_s) * index
            columns = ["day", "duration_s", "sleep_score", "source"]
            values: list[Any] = [day, duration, int(score), "garmin"]
            if stages:
                columns[2:2] = ["deep_s", "light_s", "rem_s", "awake_s"]
                values[2:2] = [
                    duration * 0.20,
                    duration * 0.55,
                    duration * 0.20,
                    duration * 0.05,
                ]
            self._insert("sleep", columns, values)
            inserted += 1
        return inserted

    def seed_hrv_days(
        self,
        days: int,
        *,
        first_day: str = "",
        last_night_avg_ms: float = 60.0,
        per_day_ms: float = 0.0,
        status: str = "balanced",
        baseline: bool = True,
    ) -> int:
        inserted = 0
        start = dt.date.fromisoformat(first_day) if first_day else None
        for index, day in enumerate(self._span(int(days), start)):
            columns = ["day", "last_night_avg_ms", "weekly_avg_ms", "status", "source"]
            values: list[Any] = [
                day,
                float(last_night_avg_ms) + float(per_day_ms) * index,
                float(last_night_avg_ms),
                status,
                "garmin",
            ]
            if baseline:
                columns[2:2] = ["baseline_low_ms", "baseline_high_ms"]
                values[2:2] = [float(last_night_avg_ms) - 12.0, float(last_night_avg_ms) + 12.0]
            self._insert("hrv", columns, values)
            inserted += 1
        return inserted

    def seed_daily_days(
        self,
        days: int,
        *,
        first_day: str = "",
        resting_hr_bpm: int = 52,
        per_day_bpm: float = 0.0,
        avg_stress: int = 30,
        outlier_on_day: int = -1,
        outlier_resting_hr_bpm: int = 90,
    ) -> int:
        """All-day figures, optionally with one wild day planted at *outlier_on_day*.

        The outlier is what tells a robust fit from a least-squares one: a single forgotten
        watch must not move the line, and the only way to show that is to plant one.
        """
        inserted = 0
        start = dt.date.fromisoformat(first_day) if first_day else None
        for index, day in enumerate(self._span(int(days), start)):
            pulse = round(float(resting_hr_bpm) + float(per_day_bpm) * index)
            if index == int(outlier_on_day):
                pulse = int(outlier_resting_hr_bpm)
            self._insert(
                "daily_summary",
                ["day", "steps", "resting_hr_bpm", "avg_stress", "max_stress", "source"],
                [day, 8000 + index, pulse, int(avg_stress), int(avg_stress) + 40, "garmin"],
            )
            inserted += 1
        return inserted

    def seed_daily_days_ending_days_ago(self, days: int, days_ago: int) -> str:
        """All-day rows ending *days_ago* days before the fixed today.

        The only fixture that tells "counted from today" apart from "counted from the newest
        row": in every other one the newest row *is* today, so the two agree and a test over
        them proves nothing about which was implemented.

        Returns the newest day seeded.
        """
        last = FIXED_TODAY - dt.timedelta(days=int(days_ago))
        first = last - dt.timedelta(days=int(days) - 1)
        self.seed_daily_days(int(days), first_day=first.isoformat())
        return last.isoformat()

    def seed_one_day_far_outside_any_window(self, metric: str = "resting_hr_bpm") -> str:
        """A row from four hundred days ago: inside the table, outside every window."""
        day = FIXED_TODAY - dt.timedelta(days=400)
        definition = RECOVERY_METRICS[metric]
        self._insert(definition.table, ["day", definition.column, "source"], [day, 99.0, "garmin"])
        return day.isoformat()

    def seed_recovery_into(
        self,
        data_dir: str,
        days: int = 40,
        *,
        resting_hr_bpm: int = 56,
        per_day_bpm: float = -0.2,
        outlier_on_day: int = 12,
    ) -> dict[str, Any]:
        """Write *days* of sleep, variability and all-day rows into a database file, then close it.

        For the interface suite, which starts the real application as a subprocess: that process
        owns the file, so anything a screen must show has to be there first. The days end on the
        real today, not the fixed one, because the running application counts its window from the
        clock and a fixture dated last year would render as an empty screen.

        Returns what was written, so the suite asserts against the figures it asked for rather
        than against whatever the screen happens to say.
        """
        self.close_everything()
        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        self._database = initialise(root / "open-garmin-insights.duckdb", "en")
        today = local_today("UTC")
        count = int(days)
        first = today - dt.timedelta(days=count - 1)
        try:
            self.seed_sleep_days(
                count, first_day=first.isoformat(), duration_s=27000.0, per_day_s=60.0, stages=True
            )
            self.seed_hrv_days(count, first_day=first.isoformat(), last_night_avg_ms=58.0)
            self.seed_daily_days(
                count,
                first_day=first.isoformat(),
                resting_hr_bpm=resting_hr_bpm,
                per_day_bpm=per_day_bpm,
                outlier_on_day=int(outlier_on_day),
            )
            newest = self._database.query_one("SELECT max(day) FROM sleep")
        finally:
            self.close_everything()
        return {
            "days": count,
            "first_day": first.isoformat(),
            "newest_day": newest[0].isoformat() if newest and newest[0] else "",
            "resting_hr_bpm_first": resting_hr_bpm,
            "resting_hr_bpm_last": round(resting_hr_bpm + per_day_bpm * (count - 1)),
        }

    # -- reading -------------------------------------------------------

    def trend_for(self, metric: str, days: int = 90) -> dict[str, Any]:
        """One metric straight from the analytics, counted back from the fixed today."""
        assert self._database is not None, "open a database first"
        answer = recovery_trend(self._database, metric, days=int(days), today=FIXED_TODAY)
        # Robot compares strings; a date object would print as one and compare as another.
        return {
            **answer,
            "points": [
                {"day": point["day"].isoformat(), "value": point["value"]}
                for point in answer["points"]
            ],
        }

    def trend_was_rejected(self, metric: str) -> dict[str, str]:
        """Ask for a metric that does not exist and report how the refusal arrived."""
        assert self._database is not None, "open a database first"
        try:
            recovery_trend(self._database, metric, days=90, today=FIXED_TODAY)
        except ValueError as error:
            return {"outcome": "rejected", "message": str(error)}
        return {"outcome": "answered", "message": ""}

    def known_metrics(self) -> list[str]:
        return list(RECOVERY_METRICS)

    def metric_direction(self, metric: str) -> str:
        """Which way is better for this metric, as the interface must not get backwards."""
        return RECOVERY_METRICS[metric].better or ""

    def today_in(self, time_zone: str) -> str:
        return local_today(time_zone).isoformat()

    def recovery_json(self, days: int = 90) -> dict[str, Any]:
        return self._get(f"/api/recovery?days={int(days)}")

    def recovery_metric_json(self, metric: str, days: int = 90) -> dict[str, Any]:
        return self._get(f"/api/recovery/{metric}?days={int(days)}")

    def recovery_status(self, path: str) -> int:
        assert self._client is not None, "open an application first"
        return self._client.get(path).status_code

    def recovery_error(self, path: str) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.get(path)
        body: Any = {}
        try:
            body = response.json()
        except ValueError:
            body = {}
        return {"status": response.status_code, "body": body}

    def table_behind(self, metric: str) -> str:
        """The one table a metric's column lives in."""
        return RECOVERY_METRICS[metric].table

    def seeded_value_for(self, metric: str) -> float:
        """What the seeder above plants on the first day of its span.

        Read out of the seeder's own signature rather than written down a second time, so a
        default that changes cannot leave the test asserting a number nobody seeds any more.
        """
        seeder, parameter = {
            "sleep_duration_s": (self.seed_sleep_days, "duration_s"),
            "sleep_score": (self.seed_sleep_days, "score"),
            "hrv_last_night_ms": (self.seed_hrv_days, "last_night_avg_ms"),
            "resting_hr_bpm": (self.seed_daily_days, "resting_hr_bpm"),
            "avg_stress": (self.seed_daily_days, "avg_stress"),
        }[metric]
        return float(inspect.signature(seeder).parameters[parameter].default)

    def seed_daily_days_ending_on_the_real_today(self, days: int, **named: object) -> str:
        """All-day rows ending on the day the application itself would call today.

        For the tests that go over HTTP. Those cannot fix the clock -- the endpoint resolves its
        own today from the settings -- so a fixture ending on ``FIXED_TODAY`` agrees with the
        endpoint on the day it was written and on no other.
        """
        # The endpoint resolves today from `Settings.timezone`, so the fixture reads the same
        # default rather than naming a zone of its own: a default that moved would otherwise
        # leave the two disagreeing for part of every night, which is the fault this keyword
        # exists to prevent.
        last = local_today(Settings().timezone)
        first = last - dt.timedelta(days=int(days) - 1)
        self.seed_daily_days(int(days), first_day=first.isoformat(), **named)  # type: ignore[arg-type]
        return last.isoformat()

    def today_in_at(self, time_zone: str, instant: str) -> str:
        """The date *time_zone* was on at a fixed instant, given as ISO-8601 with an offset."""
        return local_today(time_zone, now=dt.datetime.fromisoformat(instant)).isoformat()

    def days_today_and_back(self, days: int) -> list[str]:
        """The days a window of *days* ought to cover, counted from the real today.

        Used by the HTTP tests, which cannot fix the clock: they seed against the real today and
        this says which days that was.
        """
        today = local_today("UTC")
        return [(today - dt.timedelta(days=offset)).isoformat() for offset in range(int(days))]

    # -- internals -----------------------------------------------------

    def _span(self, days: int, first_day: dt.date | None) -> list[dt.date]:
        """*days* consecutive dates, oldest first, ending on the fixed today by default."""
        if first_day is not None:
            return [first_day + dt.timedelta(days=offset) for offset in range(days)]
        return [FIXED_TODAY - dt.timedelta(days=days - 1 - offset) for offset in range(days)]

    def _insert(self, table: str, columns: list[str], values: list[Any]) -> None:
        assert self._database is not None, "open a database first"
        placeholders = ", ".join("?" for _ in values)
        self._database.execute(
            f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
            values,
        )

    def _get(self, path: str) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.get(path)
        response.raise_for_status()
        return dict(response.json())
