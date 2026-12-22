"""Robot keyword library for the energy balance.

Nothing here asserts. Every keyword returns plain data and the ``.robot`` suite decides what it
means, so a failure names the behaviour that broke rather than a helper that noticed.

Two ways in, as in :mod:`OgiWeight`: the analytics function with *today* fixed, which is the only
way to test which days are over without waiting for the clock, and the HTTP endpoint over an
in-process application, where today is the real one.

A measured entry is written through the diary's own ``create_food`` and ``log_food``, so the
energy it carries is the one the product gives. A guessed one is inserted directly, as an
external client's estimate would arrive, because the tool that writes those belongs to a later
milestone. Garmin's day is inserted directly too: only a sync writes ``daily_summary``, and the
sync has suites of its own.
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.analytics import BALANCE_GAPS, daily_balance, local_today
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.nutrition import diary

BASE_URL = "http://testserver"

#: The interface's language files, read from the source tree.
I18N = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "i18n"

#: The day every fixed-clock test counts back from.
FIXED_TODAY = dt.date(2026, 12, 21)


class OgiBalance:
    """Seeds a diary and Garmin's days, and reads the balance back."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None
        self._product = 0

    # -- lifecycle -----------------------------------------------------

    def open_an_empty_diary(self) -> None:
        """A migrated, empty database: no entry, no Garmin day."""
        self.close_everything()
        self._database = initialise(None, "en")

    def open_an_application(self, offline: bool = False) -> None:
        if self._database is None:
            self.open_an_empty_diary()
        assert self._database is not None
        client = TestClient(
            create_app(self._database, Settings(language="en", offline=bool(offline))),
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

    def eat_on(self, day: str, kcal: float) -> None:
        """A measured entry: 100 g of a product carrying *kcal* per 100 g, through the diary."""
        database = self._db()
        self._product += 1
        product = diary.create_food(
            database,
            name=f"Product {self._product}",
            kcal_100g=float(kcal),
            protein_100g=0.0,
            carbs_100g=0.0,
            fat_100g=0.0,
        )
        diary.log_food(
            database,
            day=dt.date.fromisoformat(day),
            meal_slot_id=self._first_slot(),
            food_item_id=int(product["food_item_id"]),
            grams=100.0,
        )

    def guess_on(self, day: str, kcal: float) -> None:
        """An estimate, not yet confirmed, as a model's guess is stored."""
        self._db().execute(
            "INSERT INTO food_log (day, meal_slot_id, name, grams, kcal, estimated, "
            "estimate_basis, confirmed) VALUES (?, ?, 'A guessed dish', 100, ?, true, "
            "'described in words', false)",
            [dt.date.fromisoformat(day), self._first_slot(), float(kcal)],
        )

    def drink_on(self, day: str, ml: int = 500) -> None:
        diary.log_water(self._db(), day=dt.date.fromisoformat(day), ml=int(ml))

    def garmin_burned_on(
        self, day: str, total_kcal: Any = None, active_kcal: Any = None, bmr_kcal: Any = None
    ) -> None:
        """Garmin's row for *day*. ``None`` leaves a column empty, as a sync does."""
        self._db().execute(
            "INSERT INTO daily_summary (day, total_kcal, active_kcal, bmr_kcal, steps, source) "
            "VALUES (?, ?, ?, ?, 5000, 'garmin')",
            [dt.date.fromisoformat(day), _whole(total_kcal), _whole(active_kcal), _whole(bmr_kcal)],
        )

    # -- reading -------------------------------------------------------

    def fixed_today(self) -> str:
        return FIXED_TODAY.isoformat()

    def days_before_today(self, days: int) -> str:
        return (FIXED_TODAY - dt.timedelta(days=int(days))).isoformat()

    def balance_ending_on(self, last: str, days: int = 7) -> dict[str, Any]:
        """The analytics answer, counted against the fixed today."""
        answer = daily_balance(
            self._db(), last=dt.date.fromisoformat(last), days=int(days), today=FIXED_TODAY
        )
        return _plain(answer)

    def balance_day(self, answer: dict[str, Any], day: str) -> dict[str, Any]:
        """The one day of *answer* dated *day*, or an empty dictionary."""
        return next((row for row in answer["days"] if row["day"] == day), {})

    def balance_texts_missing_from_the_interface(self) -> list[str]:
        """Every ``balance.gap.<code>`` and ``balance.short.<code>`` absent from a language file."""
        missing = []
        for language in ("en", "pl"):
            texts = json.loads((I18N / f"{language}.json").read_text(encoding="utf-8"))
            balance = texts.get("balance", {})
            for group in ("gap", "short"):
                for gap in BALANCE_GAPS:
                    if not str(balance.get(group, {}).get(gap, "")).strip():
                        missing.append(f"{language}: balance.{group}.{gap}")
        return missing

    def balance_over_http(self, query: str = "") -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.get(f"/api/balance{query}")
        try:
            body = response.json()
        except ValueError:
            body = {}
        return {"status": response.status_code, "body": body}

    def the_athletes_today(self) -> str:
        """The day the endpoint counts from, read the way the endpoint reads it."""
        return local_today(Settings().timezone).isoformat()

    def day_before(self, day: str, days: int = 1) -> str:
        return (dt.date.fromisoformat(day) - dt.timedelta(days=int(days))).isoformat()

    # -- internals -----------------------------------------------------

    def _db(self) -> Database:
        if self._database is None:
            self.open_an_empty_diary()
        assert self._database is not None
        return self._database

    def _first_slot(self) -> int:
        return int(diary.meal_slots(self._db())[0]["meal_slot_id"])


def _whole(value: Any) -> int | None:
    if value is None or value == "" or str(value).lower() == "none":
        return None
    return int(value)


def _plain(value: Any) -> Any:
    """Robot compares strings, and a date prints as one and compares as another."""
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value
