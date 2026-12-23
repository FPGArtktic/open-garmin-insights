"""Robot keyword library for the nutrition diary: products, portions, targets and water.

Nothing here asserts. Every keyword returns plain data, or raises the application's own
``DiaryError``, and the ``.robot`` suite decides what that means -- so a failure names the
behaviour that broke rather than a helper that noticed it first.

Two ways in, as elsewhere in this suite:

* the ``nutrition`` package directly, which is where the arithmetic lives;
* the HTTP endpoints over an in-process application, which is what the screen actually talks to.

A product is written by the test rather than fetched: Open Food Facts is a later milestone, and
hard constraint 6 says energy and macronutrients come from ``food_item`` and nowhere else. So the
library seeds ``food_item`` and then only ever reads the figures back out of it.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from open_garmin_insights.analytics import local_today
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.nutrition import diary

BASE_URL = "http://testserver"

#: The day the fixed-clock tests write to. A diary is a calendar, so every test that compares two
#: days needs to know which days those are; the real today is used only where a default is.
FIXED_DAY = dt.date(2026, 12, 21)

#: What the seeded diary is called, per language the database can be created in.
#:
#: These are **data**, not interface strings: a product name and a meal slot name are typed by the
#: user and stored, so nothing translates them afterwards and no key in ``i18n`` covers them. A
#: picture of the Polish interface over an English diary is therefore not a translation gap, it is
#: a database no Polish installation would have -- which is why the README pictures seed one per
#: language rather than switching the browser over a single English one.
DIARY_WORDS: dict[str, dict[str, str]] = {
    "en": {
        "brand": "Own kitchen",
        "oats": "Oats",
        "chicken": "Chicken breast",
        "rice": "Rice, cooked",
        "pierogi": "Pierogi, a plateful",
        "soup": "Soup, a bowl",
        "cake": "Cake, a slice",
    },
    "pl": {
        "brand": "Własna kuchnia",
        "oats": "Płatki owsiane",
        "chicken": "Pierś z kurczaka",
        "rice": "Ryż gotowany",
        "pierogi": "Pierogi, talerz",
        "soup": "Zupa, miska",
        "cake": "Ciasto, kawałek",
    },
}


#: What Garmin burned yesterday in the seeded diary: more than was eaten, so a deficit.
BURNED_YESTERDAY_KCAL = 2650


class OgiNutrition:
    """Seeds products and portions, and reads the diary back, directly and over HTTP."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None

    # -- lifecycle -----------------------------------------------------

    def open_a_database_with_no_food(self, language: str = "en") -> None:
        """A migrated, empty database. Meal slots are seeded by the migration, not by a test."""
        self.close_everything()
        self._database = initialise(None, language)

    def open_an_application(self, offline: bool = False) -> None:
        """Build the application over the open database and enter its lifespan."""
        if self._database is None:
            self.open_a_database_with_no_food()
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

    def seed_a_diary_into(
        self, data_dir: str, language: str = "en", garmin_day: Any = False
    ) -> dict[str, Any]:
        """Write a believable day into a database file, then close it.

        For the interface suite, which starts the real application as a subprocess: that process
        owns the file, so anything a screen must show has to be there first.

        The days are the **real** today and yesterday, not the fixed ones, because the running
        application opens on the day its own clock says; a diary dated last year would render as
        an empty screen and prove nothing.

        *language* is the language the database is **created** in, which is not the same thing as
        the language the browser is later switched to. Meal slot names and product names are the
        user's own data, seeded once at first start and never translated afterwards, so a Polish
        user's diary says "Śniadanie" because their database was made in Polish -- not because
        the interface is. Passing ``en`` here and then switching the browser to Polish produces a
        screen that no real installation can show: Polish labels around English slots. The
        default stays ``en`` so that every suite that does not care is unaffected.

        *garmin_day* also writes Garmin's ``daily_summary`` for yesterday, so the energy balance
        has one day with both figures. Off by default: ``daily_summary`` is keyed on the day
        alone, and a suite that seeds its own Recovery days on the same dates would collide
        with it -- the README pictures did, the first time this row was written for everyone.

        Returns what was written, so the suite asserts against the figures it asked for rather
        than against whatever the screen happens to say.
        """
        self.close_everything()
        root = Path(data_dir)
        root.mkdir(parents=True, exist_ok=True)
        self._database = initialise(root / "open-garmin-insights.duckdb", language)
        words = DIARY_WORDS.get(language, DIARY_WORDS["en"])
        today = local_today("UTC")
        yesterday = today - dt.timedelta(days=1)
        slots = diary.meal_slots(self._database)
        breakfast, lunch = slots[0]["meal_slot_id"], slots[2]["meal_slot_id"]

        products = {
            "oats": diary.create_food(
                self._database,
                name=words["oats"],
                brand=words["brand"],
                ean="5901234567890",
                kcal_100g=370.0,
                protein_100g=13.0,
                carbs_100g=60.0,
                fat_100g=7.0,
            ),
            "chicken": diary.create_food(
                self._database,
                name=words["chicken"],
                kcal_100g=165.0,
                protein_100g=31.0,
                carbs_100g=0.0,
                fat_100g=3.6,
            ),
            "rice": diary.create_food(
                self._database,
                name=words["rice"],
                kcal_100g=130.0,
                protein_100g=2.7,
                carbs_100g=28.0,
                fat_100g=0.3,
            ),
        }
        entries = [
            diary.log_food(
                self._database,
                day=today,
                meal_slot_id=breakfast,
                food_item_id=products["oats"]["food_item_id"],
                grams=80.0,
            ),
            diary.log_food(
                self._database,
                day=today,
                meal_slot_id=lunch,
                food_item_id=products["chicken"]["food_item_id"],
                grams=180.0,
            ),
            diary.log_food(
                self._database,
                day=today,
                meal_slot_id=lunch,
                food_item_id=products["rice"]["food_item_id"],
                grams=250.0,
            ),
        ]
        # Entries the assistant would have written: guesses, waiting to be accepted. This is the
        # only state the screen can reach that the application cannot yet produce for itself.
        #
        # Three of them, not one, because one application serves a whole interface suite: the test
        # that accepts an estimate would otherwise leave every later test with nothing waiting,
        # and the two that need something waiting failed exactly that way the first time this ran.
        estimated = [
            self.seed_an_estimated_entry(
                yesterday.isoformat(),
                breakfast,
                name,
                grams,
                kcal,
                protein_g=protein,
                carbs_g=carbs,
                fat_g=fat,
            )
            for name, grams, kcal, protein, carbs, fat in (
                (words["pierogi"], 300.0, 520.0, 18.0, 72.0, 16.0),
                (words["soup"], 350.0, 180.0, 7.0, 21.0, 7.0),
                (words["cake"], 120.0, 410.0, 5.0, 52.0, 20.0),
            )
        ]
        diary.log_food(
            self._database,
            day=yesterday,
            meal_slot_id=lunch,
            food_item_id=products["oats"]["food_item_id"],
            grams=40.0,
        )
        target = diary.set_target(
            self._database,
            weekday=diary.DEFAULT_WEEKDAY,
            kcal=2400.0,
            protein_g=140.0,
            carbs_g=280.0,
            fat_g=80.0,
            water_ml=2500,
        )
        diary.log_water(self._database, day=today, ml=250)
        diary.log_water(self._database, day=today, ml=330)
        # Garmin's day for yesterday, as a sync would have stored it, so the balance has one day
        # with both figures. Today gets none: a sync never has the whole of today.
        if garmin_day:
            self._database.execute(
                "INSERT INTO daily_summary (day, total_kcal, active_kcal, bmr_kcal, steps, source) "
                "VALUES (?, ?, ?, ?, 9000, 'garmin')",
                [yesterday, BURNED_YESTERDAY_KCAL, 750, BURNED_YESTERDAY_KCAL - 750],
            )
        day = diary.day_diary(self._database, today)
        self.close_everything()
        return {
            "today": today.isoformat(),
            "yesterday": yesterday.isoformat(),
            "breakfast_slot": breakfast,
            "lunch_slot": lunch,
            "products": products,
            "entries": entries,
            "estimated_entry_ids": estimated,
            "estimated_entry_id": estimated[0],
            "target": target,
            "totals": day["totals"],
            "water_ml": day["water_ml"],
            "burned_yesterday_kcal": BURNED_YESTERDAY_KCAL,
        }

    # -- the day the suite works on ------------------------------------

    def the_fixed_day(self) -> str:
        return FIXED_DAY.isoformat()

    def a_day_offset_by(self, days: int) -> str:
        return (FIXED_DAY + dt.timedelta(days=int(days))).isoformat()

    def the_real_today(self, time_zone: str = "UTC") -> str:
        """What the application itself would call today, so an HTTP default can be checked."""
        return local_today(time_zone).isoformat()

    def the_weekday_of(self, day: str) -> int:
        return diary.weekday_of(dt.date.fromisoformat(day))

    # -- products ------------------------------------------------------

    def the_meal_slots(self) -> list[dict[str, Any]]:
        return diary.meal_slots(self._db())

    def add_a_product(self, name: str, **fields: Any) -> dict[str, Any]:
        """Write one row of ``food_item``. Figures are per 100 g, as the table stores them."""
        numbers = {
            key: float(value)
            for key, value in fields.items()
            if key.endswith("_100g") and value not in ("", None)
        }
        rest = {key: value for key, value in fields.items() if not key.endswith("_100g")}
        return diary.create_food(self._db(), name=name, **numbers, **rest)

    def update_a_product(self, food_item_id: int, **fields: Any) -> None:
        """Change a stored product's figures.

        Nothing in the application edits a product yet, so this writes the row itself. It is here
        to prove the opposite of a feature: that `food_log` keeps its own copy of what an entry
        contained, and correcting a product today cannot rewrite what last month's days said.
        """
        assignments = ", ".join(f"{key} = ?" for key in fields)
        self._db().execute(
            f"UPDATE food_item SET {assignments} WHERE food_item_id = ?",
            [float(value) for value in fields.values()] + [int(food_item_id)],
        )

    def the_request_fields_of(self, model: str) -> list[str]:
        """The fields a request model accepts, read from the model itself.

        The contract, not the handler: an external MCP client and a browser both reach the
        endpoint and neither sees the assistant's rules, so what the body may carry is the rule.
        """
        from open_garmin_insights.api import schemas

        return sorted(getattr(schemas, model).model_fields)

    def search_for(self, query: str, limit: int = 0) -> list[dict[str, Any]]:
        if limit:
            return diary.search_food(self._db(), query, limit=int(limit))
        return diary.search_food(self._db(), query)

    def search_near_for(self, query: str) -> list[dict[str, Any]]:
        return diary.search_food_near(self._db(), query)

    def the_product_with_ean(self, ean: str) -> dict[str, Any] | None:
        return diary.food_by_ean(self._db(), ean)

    def the_recent_products(self, today: str = "", limit: int = 0) -> list[dict[str, Any]]:
        day = dt.date.fromisoformat(today) if today else FIXED_DAY
        if limit:
            return diary.recent_food(self._db(), today=day, limit=int(limit))
        return diary.recent_food(self._db(), today=day)

    def the_portion_of(self, product: dict[str, Any], grams: float) -> dict[str, float]:
        """What *grams* of *product* works out to, unrounded, as the diary stores it.

        Takes the product the suite already holds rather than an id, so the arithmetic is read
        without reaching into the module's private lookup.
        """
        return diary.portion_of(product, float(grams))

    # -- the diary itself ----------------------------------------------

    def log_a_portion(
        self,
        day: str,
        meal_slot_id: int,
        food_item_id: int,
        grams: float,
    ) -> dict[str, Any]:
        return diary.log_food(
            self._db(),
            day=dt.date.fromisoformat(day),
            meal_slot_id=int(meal_slot_id),
            food_item_id=int(food_item_id),
            grams=float(grams),
        )

    def seed_an_estimated_entry(
        self,
        day: str,
        meal_slot_id: int,
        name: str,
        grams: float,
        kcal: float,
        basis: str = "a guess from a description",
        protein_g: float = 0.0,
        carbs_g: float = 0.0,
        fat_g: float = 0.0,
    ) -> int:
        """Write the one kind of entry the diary cannot yet write for itself.

        `log_food_estimate` is an MCP write tool and belongs to a later milestone, so nothing in
        the application writes `estimated = true` today. The column, the basis and the
        "to confirm" state are already in the schema and already read by the diary and the
        screen, and a state nothing can produce is a state nothing has ever been seen in. So the
        row is inserted here, exactly as that tool will insert it, and everything downstream --
        the totals split, the confirm action, the count on the screen -- is tested against it.
        """
        database = self._db()
        database.execute(
            """
            INSERT INTO food_log
                (day, meal_slot_id, name, grams, kcal, protein_g, carbs_g, fat_g,
                 estimated, estimate_basis, confirmed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, true, ?, false)
            """,
            [
                dt.date.fromisoformat(day),
                int(meal_slot_id),
                name,
                float(grams),
                float(kcal),
                float(protein_g),
                float(carbs_g),
                float(fat_g),
                basis,
            ],
        )
        row = database.query_one("SELECT max(food_log_id) FROM food_log", [])
        return int(row[0])

    def the_diary_for(self, day: str) -> dict[str, Any]:
        return diary.day_diary(self._db(), dt.date.fromisoformat(day))

    def the_entries_for(self, day: str) -> list[dict[str, Any]]:
        return diary.entries_of(self._db(), dt.date.fromisoformat(day))

    def change_a_portion(self, food_log_id: int, **fields: Any) -> dict[str, Any]:
        grams = fields.get("grams")
        confirmed = fields.get("confirmed")
        return diary.change_entry(
            self._db(),
            int(food_log_id),
            grams=None if grams in ("", None) else float(grams),
            confirmed=None if confirmed in ("", None) else bool(confirmed),
        )

    def remove_a_portion(self, food_log_id: int) -> None:
        diary.remove_entry(self._db(), int(food_log_id))

    def copy_a_day(self, source: str, target: str, meal_slot_id: int = 0) -> int:
        return diary.copy_entries(
            self._db(),
            source=dt.date.fromisoformat(source),
            target=dt.date.fromisoformat(target),
            meal_slot_id=int(meal_slot_id) or None,
        )

    # -- water ---------------------------------------------------------

    def drink(self, day: str, ml: int) -> dict[str, Any]:
        return diary.log_water(self._db(), day=dt.date.fromisoformat(day), ml=int(ml))

    def undrink(self, water_log_id: int) -> None:
        diary.remove_water(self._db(), int(water_log_id))

    def the_water_for(self, day: str) -> list[dict[str, Any]]:
        return diary.water_of(self._db(), dt.date.fromisoformat(day))

    # -- targets -------------------------------------------------------

    def the_default_weekday(self) -> int:
        return diary.DEFAULT_WEEKDAY

    def set_a_target(self, weekday: int, kcal: float, **fields: Any) -> dict[str, Any]:
        return diary.set_target(
            self._db(),
            weekday=int(weekday),
            kcal=float(kcal),
            **{
                key: (None if value in ("", None) else float(value))
                for key, value in fields.items()
            },
        )

    def clear_a_target(self, weekday: int) -> None:
        diary.clear_target(self._db(), int(weekday))

    def all_the_targets(self) -> list[dict[str, Any]]:
        return diary.all_targets(self._db())

    def the_target_for(self, day: str) -> dict[str, Any] | None:
        return diary.target_for(self._db(), dt.date.fromisoformat(day))

    # -- over HTTP -----------------------------------------------------

    # -- recipes -------------------------------------------------------

    @staticmethod
    def an_ingredient(food_item_id: int, grams: float) -> dict[str, Any]:
        """One ingredient as the module takes it.

        A keyword rather than ``Create Dictionary`` in the suite, because Robot would hand the
        module two strings and the arithmetic would then depend on Python coercing them.
        """
        return {"food_item_id": int(food_item_id), "grams": float(grams)}

    def add_a_recipe(
        self,
        name: str,
        portions: float = 1.0,
        total_weight_g: float | None = None,
        note: str = "",
        ingredients: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return diary.create_recipe(
            self._db(),
            name=name,
            portions=float(portions),
            total_weight_g=None if total_weight_g is None else float(total_weight_g),
            note=note or None,
            ingredients=list(ingredients or []),
        )

    def the_recipe(self, recipe_id: int) -> dict[str, Any]:
        return diary.recipe_detail(self._db(), int(recipe_id))

    def all_the_recipes(self) -> list[dict[str, Any]]:
        return diary.recipes(self._db())

    def the_ingredients_of(self, recipe_id: int) -> list[dict[str, Any]]:
        return diary.ingredients_of(self._db(), int(recipe_id))

    def change_a_recipe(self, recipe_id: int, **fields: Any) -> dict[str, Any]:
        """Only the fields given are changed; everything else is left as it is."""
        allowed = ("name", "portions", "total_weight_g", "note", "clear_total_weight")
        values: dict[str, Any] = {}
        for key in allowed:
            if key in fields:
                raw = fields[key]
                if key == "portions" or key == "total_weight_g":
                    values[key] = None if raw is None else float(raw)
                elif key == "clear_total_weight":
                    values[key] = bool(raw)
                else:
                    values[key] = raw
        if "ingredients" in fields:
            values["ingredients"] = fields["ingredients"]
        return diary.change_recipe(self._db(), int(recipe_id), **values)

    def remove_a_recipe(self, recipe_id: int) -> None:
        diary.remove_recipe(self._db(), int(recipe_id))

    def log_a_dish(
        self,
        day: str,
        meal_slot_id: int,
        recipe_id: int,
        grams: float,
    ) -> dict[str, Any]:
        return diary.log_recipe(
            self._db(),
            day=dt.date.fromisoformat(day),
            meal_slot_id=int(meal_slot_id),
            recipe_id=int(recipe_id),
            grams=float(grams),
        )

    @staticmethod
    def the_figures_of(recipe: dict[str, Any], ingredients: list[dict[str, Any]]) -> dict[str, Any]:
        """``recipe_figures`` on data the suite built, with no database behind it.

        The arithmetic is a pure function of a recipe and its ingredient rows, so it can be read
        without writing anything -- which is how a test states the divisor rule plainly.
        """
        return diary.recipe_figures(recipe, list(ingredients))

    # Named apart from `OgiApp`'s `get_response` and `post_json` on purpose. A suite can hold
    # both libraries -- it needs `OgiApp` for the declared-code pairs -- and the two build their
    # own application over their own database. A shared name would not only be ambiguous to
    # Robot, it would let a test reach the wrong database and still pass.

    def ask_the_api(self, path: str) -> dict[str, Any]:
        return self._read(self._http().get(path))

    def post_to_the_api(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._read(self._http().post(path, json=payload))

    def patch_the_api(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._read(self._http().patch(path, json=payload))

    def put_to_the_api(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._read(self._http().put(path, json=payload))

    def delete_from_the_api(self, path: str) -> dict[str, Any]:
        return self._read(self._http().delete(path))

    # -- internals -----------------------------------------------------

    def _db(self) -> Database:
        assert self._database is not None, "open a database first"
        return self._database

    def _http(self) -> TestClient:
        assert self._client is not None, "open an application first"
        return self._client

    @staticmethod
    def _read(response: Any) -> dict[str, Any]:
        """Status and body together: a test that expects a refusal needs both."""
        body: Any = {}
        if response.content:
            try:
                body = response.json()
            except ValueError:
                body = {"text": response.text}
        return {"status": response.status_code, "body": body}
