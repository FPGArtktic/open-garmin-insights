"""Robot keyword library for the body-weight log.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides what it
means, so a failure names the behaviour that broke rather than a helper that noticed.

Two ways in, as in :mod:`OgiRecovery` and for the same reason:

* the analytics functions directly, with *today* fixed, which is the only way to test a window
  without waiting for the clock;
* the HTTP endpoints over an in-process application, where today is the real one.

A ``garmin`` or ``fit`` row cannot be written through the product -- there is no sync yet and a
FIT activity carries no body weight -- so a test inserts one itself, into a fresh in-memory
database before the application is handed it. That is the only way to set up the case this
module exists for: a day that holds two figures from two sources.
"""

from __future__ import annotations

import datetime as dt
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.analytics import (
    MINIMUM_DAYS_FOR_A_TREND,
    WeightError,
    delete_weight,
    local_today,
    log_weight,
    weight_log,
    weight_trend,
)
from open_garmin_insights.analytics.weight import OWN_SOURCE, SOURCE_ORDER
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

BASE_URL = "http://testserver"

#: The day every fixed-clock test counts back from, as in :mod:`OgiRecovery`.
FIXED_TODAY = dt.date(2026, 12, 21)


class OgiWeight:
    """Seeds weights and reads them back, through the analytics and over HTTP."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None

    # -- lifecycle -----------------------------------------------------

    def open_a_database_with_no_weights(self) -> None:
        """A migrated, empty database. The state a new installation is actually in."""
        self.close_everything()
        self._database = initialise(None, "en")

    def open_an_application(self, offline: bool = False) -> None:
        if self._database is None:
            self.open_a_database_with_no_weights()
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

    def seed_weight(
        self,
        day: str,
        kg: float,
        *,
        source: str = "garmin",
        body_fat_pct: float | None = None,
        muscle_mass_kg: float | None = None,
        bmi: float | None = None,
    ) -> str:
        """One row, source and all. The only way to plant what a sync would have brought in."""
        self._insert(
            "weight",
            ["day", "source", "kg", "body_fat_pct", "muscle_mass_kg", "bmi"],
            [
                dt.date.fromisoformat(day),
                source,
                float(kg),
                None if body_fat_pct is None else float(body_fat_pct),
                None if muscle_mass_kg is None else float(muscle_mass_kg),
                None if bmi is None else float(bmi),
            ],
        )
        return day

    def seed_weight_days(
        self,
        days: int,
        *,
        first_day: str = "",
        kg: float = 80.0,
        per_day_kg: float = 0.0,
        source: str = "garmin",
        outlier_on_day: int = -1,
        outlier_kg: float = 120.0,
    ) -> int:
        """*days* consecutive days ending on the fixed today, newest last.

        *per_day_kg* drifts the figure so a test can plant a trend and check the fit recovers
        it; *outlier_on_day* plants one wild day, which is what tells a robust fit from a
        least-squares one.
        """
        inserted = 0
        start = dt.date.fromisoformat(first_day) if first_day else None
        for index, day in enumerate(self._span(int(days), start)):
            value = float(kg) + float(per_day_kg) * index
            if index == int(outlier_on_day):
                value = float(outlier_kg)
            self._insert("weight", ["day", "source", "kg"], [day, source, value])
            inserted += 1
        return inserted

    def seed_weight_days_ending_on_the_real_today(self, days: int, **named: object) -> str:
        """Days ending on the day the application itself would call today.

        For the tests that go over HTTP: those cannot fix the clock, because the endpoint
        resolves its own today from the settings, so a fixture ending on ``FIXED_TODAY`` would
        agree with the endpoint on the day it was written and on no other.
        """
        last = local_today(Settings().timezone)
        first = last - dt.timedelta(days=int(days) - 1)
        self.seed_weight_days(int(days), first_day=first.isoformat(), **named)  # type: ignore[arg-type]
        return last.isoformat()

    def seed_weights_into(
        self,
        data_dir: str,
        days: int = 40,
        *,
        typed_kg: float | None = None,
        **named: object,
    ) -> dict[str, Any]:
        """Write *days* of weights into a database file, then close it.

        For the interface suite, which starts the real application as a subprocess: that process
        owns the file, so anything a screen must show has to be there first.

        *typed_kg* adds the athlete's own figure on the newest day, beside the synced one. That
        is the case this screen exists for -- a day holding two sources -- and it cannot be set
        up by seeding alone afterwards, because the file is closed once this returns.
        """
        self.close_everything()
        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        self._database = initialise(root / "open-garmin-insights.duckdb", "en")
        today = local_today(Settings().timezone)
        count = int(days)
        first = today - dt.timedelta(days=count - 1)
        try:
            self.seed_weight_days(count, first_day=first.isoformat(), **named)  # type: ignore[arg-type]
            if typed_kg is not None:
                self._insert(
                    "weight",
                    ["day", "source", "kg"],
                    [today, OWN_SOURCE, float(typed_kg)],
                )
            newest = self._database.query_one("SELECT max(day), count(*) FROM weight")
        finally:
            self.close_everything()
        return {
            "days": count,
            "first_day": first.isoformat(),
            "newest_day": newest[0].isoformat() if newest and newest[0] else "",
            "rows": int(newest[1]) if newest else 0,
        }

    # -- reading -------------------------------------------------------

    def weight_log_now(self, days: int = 90) -> dict[str, Any]:
        """The log straight from the analytics, counted back from the fixed today."""
        assert self._database is not None, "open a database first"
        answer = weight_log(self._database, days=int(days), today=FIXED_TODAY)
        return {**answer, "entries": [self._plain(entry) for entry in answer["entries"]]}

    def weight_trend_now(self, days: int = 90) -> dict[str, Any]:
        assert self._database is not None, "open a database first"
        answer = weight_trend(self._database, days=int(days), today=FIXED_TODAY)
        return {
            **answer,
            "points": [
                {"day": point["day"].isoformat(), "value": point["value"]}
                for point in answer["points"]
            ],
        }

    def log_a_weight(
        self,
        day: str,
        kg: float,
        body_fat_pct: float | None = None,
        today: str = "",
    ) -> dict[str, Any]:
        """Write through the analytics, and report how it went rather than raising.

        A keyword that raised would make the suite assert on an exception type; reporting the
        outcome lets the ``.robot`` file say in its own words what should have happened.
        """
        assert self._database is not None, "open a database first"
        when = dt.date.fromisoformat(today) if today else FIXED_TODAY
        try:
            written = log_weight(
                self._database,
                day=dt.date.fromisoformat(day),
                kg=float(kg),
                body_fat_pct=None if body_fat_pct is None else float(body_fat_pct),
                today=when,
            )
        except WeightError as error:
            return {"outcome": "refused", "code": error.code}
        return {"outcome": "written", "code": "", **self._plain(written)}

    def delete_a_weight(self, day: str) -> dict[str, str]:
        assert self._database is not None, "open a database first"
        try:
            delete_weight(self._database, day=dt.date.fromisoformat(day))
        except WeightError as error:
            return {"outcome": "refused", "code": error.code}
        return {"outcome": "deleted", "code": ""}

    def rows_for_day(self, day: str) -> list[dict[str, Any]]:
        """Every row the table holds for a day, so a test can see what a write really did."""
        assert self._database is not None, "open a database first"
        return [
            {"source": row["source"], "kg": float(row["kg"])}
            for row in self._database.query_dicts(
                "SELECT source, kg FROM weight WHERE day = CAST(? AS DATE) ORDER BY source",
                [dt.date.fromisoformat(day)],
            )
        ]

    def days_needed_for_a_trend(self) -> int:
        return MINIMUM_DAYS_FOR_A_TREND

    def source_order(self) -> list[str]:
        return list(SOURCE_ORDER)

    # -- over HTTP -----------------------------------------------------

    def weight_json(self, days: int = 90) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.get(f"/api/weight?days={int(days)}")
        response.raise_for_status()
        return dict(response.json())

    def put_weight(self, body: dict[str, Any]) -> dict[str, Any]:
        """``PUT`` a figure and report the status and body, whatever they are."""
        assert self._client is not None, "open an application first"
        response = self._client.put("/api/weight", json=body)
        return {"status": response.status_code, "body": self._body(response)}

    def delete_weight_over_http(self, day: str) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.delete(f"/api/weight/{day}")
        return {"status": response.status_code, "body": self._body(response)}

    def weight_status(self, path: str) -> int:
        assert self._client is not None, "open an application first"
        return self._client.get(path).status_code

    def forget_the_typed_weight_at(self, base: str, day: str) -> int:
        """``DELETE /api/weight/{day}`` against a **running application**, 404 and all.

        For the interface suite, where one application serves every test: a figure one test
        types is still there for the next, and a log that grows as the suite runs makes the
        order of the tests part of what they assert. Returns the status rather than raising,
        because "there was nothing to remove" is the ordinary case and not a failure.
        """
        request = urllib.request.Request(f"{base}/api/weight/{day}", method="DELETE")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return int(response.status)
        except urllib.error.HTTPError as exc:
            return int(exc.code)

    def today_over_http(self) -> str:
        """The day the endpoint itself counts from, read the way the endpoint reads it."""
        return local_today(Settings().timezone).isoformat()

    # -- internals -----------------------------------------------------

    @staticmethod
    def _plain(entry: dict[str, Any]) -> dict[str, Any]:
        """Robot compares strings, and a date prints as one and compares as another."""
        return {
            **entry,
            "day": entry["day"].isoformat() if isinstance(entry["day"], dt.date) else entry["day"],
        }

    @staticmethod
    def _body(response: Any) -> Any:
        try:
            return response.json()
        except ValueError:
            return {}

    def _span(self, days: int, first_day: dt.date | None) -> list[dt.date]:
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
