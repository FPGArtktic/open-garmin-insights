"""The nutrition diary: a day split into meal slots, against the day's targets.

Everything here returns plain data with units in the key names, so ``api/`` and
``mcp_server.py`` can both call it and never disagree about a number.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/database.md``.
"""

from __future__ import annotations

import datetime as dt
from typing import Any, Literal

from ..db import Database

#: The macronutrients a diary tracks, in the order every total and every target lists them.
MACROS = ("protein_g", "carbs_g", "fat_g")

#: Columns of ``food_item`` that a per-100 g figure is read from, and the entry column each
#: becomes once multiplied by the portion.
PER_100G = {
    "kcal": "kcal_100g",
    "protein_g": "protein_100g",
    "carbs_g": "carbs_100g",
    "fat_g": "fat_100g",
}

#: The row of ``nutrition_target`` that applies when the day's own weekday has none.
DEFAULT_WEEKDAY = -1

#: How many products a search returns at most. A diary search is a pick list, not a report.
SEARCH_LIMIT = 50

#: How far back "recently used" looks. Long enough to cover a week of habits, short enough that
#: a product eaten once last spring does not sit at the top of the list for ever.
RECENT_DAYS = 90


#: Every code :class:`DiaryError` can carry.
#:
#: Declared, because the contract test that checks each code has a sentence in both languages
#: reads the backend's source for ``detail="..."`` and this router hands ``detail`` a variable.
#: A second test reads the literals back out of this module and compares them with this set, so
#: a code added and forgotten here shows up as a difference rather than as a missing sentence.
DIARY_CODES: frozenset[str] = frozenset(
    {
        "cannot_clear_the_default",
        "copy_to_the_same_day",
        "duplicate_ean",
        "nothing_to_copy",
        "portion_needs_a_product",
        "unknown_entry",
        "unknown_food_item",
        "unknown_meal_slot",
        "unknown_water_entry",
        "unknown_weekday",
    }
)


class DiaryError(ValueError):
    """Something the caller asked for does not exist, or would break a rule.

    Carries the code the API returns and the interface translates, never a sentence: the backend
    returns codes and data, and the words live in ``i18n``.
    """

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def weekday_of(day: dt.date) -> int:
    """Monday 0 through Sunday 6, computed in Python and never in SQL.

    Three conventions disagree and all three are reachable from here: Python's ``date.weekday()``
    is Monday 0, DuckDB's ``dayofweek()`` is **Sunday** 0, and its ``isodow()`` is Monday 1.
    Measured rather than assumed: 2026-12-27 is a Sunday and comes back as 6, 0 and 7. So the
    number that reaches ``nutrition_target.weekday`` is computed on this side, once, here.
    """
    return day.weekday()


def _rows(database: Database, sql: str, parameters: list[Any]) -> list[dict[str, Any]]:
    return database.query_dicts(sql, parameters)


def _one(database: Database, sql: str, parameters: list[Any]) -> dict[str, Any] | None:
    """The first row as a dictionary, or nothing.

    `Database.query_one` hands back a tuple, which reads as `row[4]` at every call site and
    silently means something else the moment a column is added to the statement.
    """
    rows = database.query_dicts(sql, parameters)
    return rows[0] if rows else None


def _last(cursor: Any, sql: str, parameters: list[Any]) -> dict[str, Any]:
    """The row a statement just wrote, read back inside the same transaction.

    Inside the transaction because that is the only place the answer is certainly the row this
    call inserted: `Database.transaction` holds the write lock for the block.
    """
    result = cursor.execute(sql, parameters)
    columns = [description[0] for description in result.description]
    return dict(zip(columns, result.fetchone(), strict=True))


# -- reading a day ---------------------------------------------------------


def meal_slots(database: Database) -> list[dict[str, Any]]:
    """The user's own meal slots, in their own order."""
    return _rows(
        database,
        "SELECT meal_slot_id, name, position FROM meal_slot ORDER BY position, meal_slot_id",
        [],
    )


def entries_of(database: Database, day: dt.date) -> list[dict[str, Any]]:
    """Every diary entry of one day, oldest first within each slot."""
    return _rows(
        database,
        "SELECT food_log_id, meal_slot_id, food_item_id, recipe_id, name, grams, kcal, "
        "protein_g, carbs_g, fat_g, estimated, estimate_basis, confirmed "
        "FROM food_log WHERE day = ? ORDER BY meal_slot_id, food_log_id",
        [day],
    )


def _totals(entries: list[dict[str, Any]]) -> dict[str, float]:
    """Sum a set of entries, keeping estimated energy apart from measured energy.

    Separate because the rule that matters most in this application is that a figure either came
    from the database or is a guess, and a day total that mixes the two silently loses the
    difference. `kcal` is everything; `estimated_kcal` is how much of it was guessed.
    """
    total: dict[str, float] = {"kcal": 0.0, "estimated_kcal": 0.0, "unconfirmed": 0.0}
    for macro in MACROS:
        total[macro] = 0.0
    for entry in entries:
        total["kcal"] += float(entry["kcal"])
        if entry["estimated"]:
            total["estimated_kcal"] += float(entry["kcal"])
        if not entry["confirmed"]:
            total["unconfirmed"] += 1
        for macro in MACROS:
            total[macro] += float(entry[macro])
    total["unconfirmed"] = int(total["unconfirmed"])
    return total


def target_for(database: Database, day: dt.date) -> dict[str, Any] | None:
    """The target that applies on *day*: its own weekday's if there is one, else the default.

    Returns ``None`` when no target has been set at all, which is what a new installation has.
    The answer says which row it came from, because "Tuesday has its own target" and "every day
    shares one target" look identical in the figures and are different facts.
    """
    weekday = weekday_of(day)
    rows = _rows(
        database,
        "SELECT weekday, kcal, protein_g, carbs_g, fat_g, water_ml FROM nutrition_target "
        "WHERE weekday IN (?, ?) ORDER BY weekday DESC",
        [weekday, DEFAULT_WEEKDAY],
    )
    if not rows:
        return None
    # `ORDER BY weekday DESC` puts the specific row first, because -1 sorts last.
    chosen = rows[0]
    return {**chosen, "is_override": chosen["weekday"] != DEFAULT_WEEKDAY}


def water_of(database: Database, day: dt.date) -> list[dict[str, Any]]:
    """Every drink logged on *day*, newest last."""
    return _rows(
        database,
        "SELECT water_log_id, ml, logged_at FROM water_log WHERE day = ? "
        "ORDER BY logged_at, water_log_id",
        [day],
    )


def day_diary(database: Database, day: dt.date) -> dict[str, Any]:
    """One day, whole: every slot with its entries and its own totals, plus the day's.

    One request rather than one per slot. A day has six slots by default and each holds a handful
    of rows, so splitting it would cost more in round trips than the rows are worth.
    """
    entries = entries_of(database, day)
    by_slot: dict[int, list[dict[str, Any]]] = {}
    for entry in entries:
        by_slot.setdefault(int(entry["meal_slot_id"]), []).append(entry)
    slots = [
        {
            **slot,
            "entries": by_slot.get(int(slot["meal_slot_id"]), []),
            "totals": _totals(by_slot.get(int(slot["meal_slot_id"]), [])),
        }
        for slot in meal_slots(database)
    ]
    water = water_of(database, day)
    return {
        "day": day,
        "slots": slots,
        "totals": _totals(entries),
        "target": target_for(database, day),
        "water": water,
        "water_ml": sum(int(drink["ml"]) for drink in water),
    }


# -- writing to a day ------------------------------------------------------


def _food_item(database: Database, food_item_id: int) -> dict[str, Any]:
    row = _one(
        database,
        "SELECT food_item_id, name, brand, kcal_100g, protein_100g, carbs_100g, fat_100g, "
        "serving_g FROM food_item WHERE food_item_id = ?",
        [food_item_id],
    )
    if row is None:
        raise DiaryError("unknown_food_item")
    return row


def _require_slot(database: Database, meal_slot_id: int) -> None:
    if (
        database.query_one(
            "SELECT meal_slot_id FROM meal_slot WHERE meal_slot_id = ?", [meal_slot_id]
        )
        is None
    ):
        raise DiaryError("unknown_meal_slot")


def portion_of(item: dict[str, Any], grams: float) -> dict[str, float]:
    """What *grams* of a product carries, from the product's own per-100 g figures.

    **Not rounded.** The stored figure is the arithmetic; rounding belongs to the screen that
    shows it. Rounding here would make the sum of a day's entries differ from the day's total by
    however many entries there are, and the difference would be invisible and unexplainable.
    """
    share = float(grams) / 100.0
    return {key: float(item[column]) * share for key, column in PER_100G.items()}


def log_food(
    database: Database,
    *,
    day: dt.date,
    meal_slot_id: int,
    food_item_id: int,
    grams: float,
) -> dict[str, Any]:
    """Write one entry, with its energy and macros computed **now** from the product.

    Stored rather than looked up later, because a product corrected next month must not rewrite
    what was eaten today: a diary is a record of what happened, and a product is a current best
    guess at what it contains. The product's name is copied for the same reason -- deleting the
    product leaves the entry readable.
    """
    _require_slot(database, meal_slot_id)
    item = _food_item(database, food_item_id)
    values = portion_of(item, grams)
    with database.transaction() as cursor:
        cursor.execute(
            "INSERT INTO food_log (day, meal_slot_id, food_item_id, name, grams, kcal, "
            "protein_g, carbs_g, fat_g, estimated, confirmed) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, false, true)",
            [
                day,
                meal_slot_id,
                food_item_id,
                item["name"],
                float(grams),
                values["kcal"],
                values["protein_g"],
                values["carbs_g"],
                values["fat_g"],
            ],
        )
        return _last(
            cursor,
            "SELECT food_log_id, meal_slot_id, food_item_id, recipe_id, name, grams, kcal, "
            "protein_g, carbs_g, fat_g, estimated, estimate_basis, confirmed FROM food_log "
            "WHERE day = ? AND meal_slot_id = ? ORDER BY food_log_id DESC LIMIT 1",
            [day, meal_slot_id],
        )


def _entry(database: Database, food_log_id: int) -> dict[str, Any]:
    row = _one(
        database,
        "SELECT food_log_id, day, meal_slot_id, food_item_id, recipe_id, name, grams, kcal, "
        "protein_g, carbs_g, fat_g, estimated, estimate_basis, confirmed "
        "FROM food_log WHERE food_log_id = ?",
        [food_log_id],
    )
    if row is None:
        raise DiaryError("unknown_entry")
    return row


def change_entry(
    database: Database,
    food_log_id: int,
    *,
    grams: float | None = None,
    confirmed: bool | None = None,
) -> dict[str, Any]:
    """Change a portion, or accept an estimate, and nothing else.

    A changed portion is recomputed from the **product**, not scaled from the stored figures:
    scaling would compound whatever the figures were when they were written, and for an entry
    whose product has since been corrected it would carry the old values forward for ever.

    An entry with no product behind it -- an estimate the assistant wrote -- cannot be rescaled
    for exactly that reason, so its portion is fixed and only its acceptance can change.
    """
    entry = _entry(database, food_log_id)
    if grams is not None and float(grams) != float(entry["grams"]):
        if entry["food_item_id"] is None:
            raise DiaryError("portion_needs_a_product")
        values = portion_of(_food_item(database, int(entry["food_item_id"])), grams)
        database.execute(
            "UPDATE food_log SET grams = ?, kcal = ?, protein_g = ?, carbs_g = ?, fat_g = ? "
            "WHERE food_log_id = ?",
            [
                float(grams),
                values["kcal"],
                values["protein_g"],
                values["carbs_g"],
                values["fat_g"],
                food_log_id,
            ],
        )
    if confirmed is not None:
        database.execute(
            "UPDATE food_log SET confirmed = ? WHERE food_log_id = ?",
            [bool(confirmed), food_log_id],
        )
    return _entry(database, food_log_id)


def remove_entry(database: Database, food_log_id: int) -> None:
    """Delete one entry. A missing one is an error, not a silent success."""
    _entry(database, food_log_id)
    database.execute("DELETE FROM food_log WHERE food_log_id = ?", [food_log_id])


def copy_entries(
    database: Database,
    *,
    source: dt.date,
    target: dt.date,
    meal_slot_id: int | None = None,
) -> int:
    """Copy a meal, or a whole day, onto another date. Returns how many rows were written.

    The copy carries the figures that were stored, not a fresh computation: copying Monday's
    breakfast onto Tuesday should put Monday's breakfast on Tuesday, and if the product has been
    corrected in between, a recomputation would quietly put something else there.

    Copying **adds**; it never clears the target day. Replacing would destroy rows the user has
    already typed, and an undo for it does not exist.
    """
    if source == target and meal_slot_id is None:
        raise DiaryError("copy_to_the_same_day")
    # Two whole statements rather than one assembled from pieces: nothing here is interpolated,
    # and a reader can see that at a glance instead of reconstructing it from a conditional.
    if meal_slot_id is None:
        rows = _rows(
            database,
            "SELECT meal_slot_id, food_item_id, recipe_id, name, grams, kcal, protein_g, "
            "carbs_g, fat_g, estimated, estimate_basis, confirmed FROM food_log "
            "WHERE day = ? ORDER BY meal_slot_id, food_log_id",
            [source],
        )
    else:
        rows = _rows(
            database,
            "SELECT meal_slot_id, food_item_id, recipe_id, name, grams, kcal, protein_g, "
            "carbs_g, fat_g, estimated, estimate_basis, confirmed FROM food_log "
            "WHERE day = ? AND meal_slot_id = ? ORDER BY meal_slot_id, food_log_id",
            [source, meal_slot_id],
        )
    if not rows:
        raise DiaryError("nothing_to_copy")
    with database.transaction() as cursor:
        for row in rows:
            cursor.execute(
                "INSERT INTO food_log (day, meal_slot_id, food_item_id, recipe_id, name, grams, "
                "kcal, protein_g, carbs_g, fat_g, estimated, estimate_basis, confirmed) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    target,
                    row["meal_slot_id"],
                    row["food_item_id"],
                    row["recipe_id"],
                    row["name"],
                    row["grams"],
                    row["kcal"],
                    row["protein_g"],
                    row["carbs_g"],
                    row["fat_g"],
                    row["estimated"],
                    row["estimate_basis"],
                    row["confirmed"],
                ],
            )
    return len(rows)


# -- water -----------------------------------------------------------------


def log_water(database: Database, *, day: dt.date, ml: int) -> dict[str, Any]:
    """Record a drink. Several small ones rather than one running total, so one can be undone."""
    with database.transaction() as cursor:
        cursor.execute("INSERT INTO water_log (day, ml) VALUES (?, ?)", [day, int(ml)])
        return _last(
            cursor,
            "SELECT water_log_id, ml, logged_at FROM water_log WHERE day = ? "
            "ORDER BY water_log_id DESC LIMIT 1",
            [day],
        )


def remove_water(database: Database, water_log_id: int) -> None:
    if (
        database.query_one(
            "SELECT water_log_id FROM water_log WHERE water_log_id = ?", [water_log_id]
        )
        is None
    ):
        raise DiaryError("unknown_water_entry")
    database.execute("DELETE FROM water_log WHERE water_log_id = ?", [water_log_id])


# -- products --------------------------------------------------------------

FOOD_COLUMNS = (
    "food_item_id, ean, name, brand, kcal_100g, protein_100g, carbs_100g, fat_100g, "
    "sugars_100g, saturated_fat_100g, fiber_100g, salt_100g, serving_g, source"
)


def search_food(database: Database, query: str, limit: int = SEARCH_LIMIT) -> list[dict[str, Any]]:
    """Products whose name or brand contains *query*, case ignored.

    An empty query returns nothing rather than everything: a pick list opened by accident should
    not pull the whole table across, and "show me everything" is what the recently-used list is.
    """
    text = query.strip()
    if not text:
        return []
    pattern = f"%{text.lower()}%"
    return _rows(
        database,
        f"SELECT {FOOD_COLUMNS} FROM food_item "  # noqa: S608
        "WHERE lower(name) LIKE ? OR lower(coalesce(brand, '')) LIKE ? "
        "ORDER BY length(name), name LIMIT ?",
        [pattern, pattern, int(limit)],
    )


def food_by_ean(database: Database, ean: str) -> dict[str, Any] | None:
    """One product by barcode, or nothing. Offline this is the whole of barcode lookup."""
    return _one(
        database,
        f"SELECT {FOOD_COLUMNS} FROM food_item WHERE ean = ?",  # noqa: S608
        [ean.strip()],
    )


def recent_food(database: Database, *, today: dt.date, limit: int = 20) -> list[dict[str, Any]]:
    """What this diary actually uses: most often first, most recent breaking the tie.

    Ordered by how often a product was logged and not only by when, because a diary is habit
    before it is history -- the oats eaten every morning belong above the thing tried once
    yesterday. Both numbers are returned so the interface can say which it is showing.
    """
    since = today - dt.timedelta(days=RECENT_DAYS)
    return _rows(
        database,
        f"SELECT {FOOD_COLUMNS}, uses, last_day FROM food_item JOIN ("  # noqa: S608
        "  SELECT food_item_id AS used_id, count(*) AS uses, max(day) AS last_day "
        "  FROM food_log WHERE food_item_id IS NOT NULL AND day >= ? AND day <= ? "
        "  GROUP BY food_item_id"
        ") ON food_item_id = used_id ORDER BY uses DESC, last_day DESC, name LIMIT ?",
        [since, today, int(limit)],
    )


def create_food(database: Database, **fields: Any) -> dict[str, Any]:
    """Add the user's own product. ``source`` is always ``manual``: this one came from a person.

    A barcode must be unique, because the point of a barcode is that it identifies one product;
    two rows sharing one would make a scan ambiguous for ever after.
    """
    ean = (fields.get("ean") or "").strip() or None
    if ean is not None and food_by_ean(database, ean) is not None:
        raise DiaryError("duplicate_ean")
    columns = [
        "ean",
        "name",
        "brand",
        "kcal_100g",
        "protein_100g",
        "carbs_100g",
        "fat_100g",
        "sugars_100g",
        "saturated_fat_100g",
        "fiber_100g",
        "salt_100g",
        "serving_g",
    ]
    # The three macronutrients are `NOT NULL DEFAULT 0` in the schema, so an omitted one is
    # stored as zero rather than refused: the table already decided that a product carries a
    # number for each of them. Everything else may genuinely be unknown and stays null.
    values = [
        ean
        if column == "ean"
        else (fields.get(column) or 0.0)
        if column in ("protein_100g", "carbs_100g", "fat_100g")
        else fields.get(column)
        for column in columns
    ]
    with database.transaction() as cursor:
        cursor.execute(
            f"INSERT INTO food_item ({', '.join(columns)}, source) "  # noqa: S608
            f"VALUES ({', '.join('?' for _ in columns)}, 'manual')",
            values,
        )
        return _last(
            cursor,
            f"SELECT {FOOD_COLUMNS} FROM food_item ORDER BY food_item_id DESC LIMIT 1",  # noqa: S608
            [],
        )


# -- targets ---------------------------------------------------------------


def all_targets(database: Database) -> list[dict[str, Any]]:
    """Every target row: the default first, then the weekdays that override it."""
    return _rows(
        database,
        "SELECT weekday, kcal, protein_g, carbs_g, fat_g, water_ml FROM nutrition_target "
        "ORDER BY weekday",
        [],
    )


def set_target(
    database: Database,
    *,
    weekday: int,
    kcal: float,
    protein_g: float | None = None,
    carbs_g: float | None = None,
    fat_g: float | None = None,
    water_ml: int | None = None,
) -> dict[str, Any]:
    """Write one target row, the default (-1) or one weekday's."""
    if not (DEFAULT_WEEKDAY <= weekday <= 6):
        raise DiaryError("unknown_weekday")
    database.execute(
        "INSERT INTO nutrition_target (weekday, kcal, protein_g, carbs_g, fat_g, water_ml) "
        "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT (weekday) DO UPDATE SET "
        "kcal = excluded.kcal, protein_g = excluded.protein_g, carbs_g = excluded.carbs_g, "
        "fat_g = excluded.fat_g, water_ml = excluded.water_ml, updated_at = now()",
        [weekday, float(kcal), protein_g, carbs_g, fat_g, water_ml],
    )
    row = _one(
        database,
        "SELECT weekday, kcal, protein_g, carbs_g, fat_g, water_ml FROM nutrition_target "
        "WHERE weekday = ?",
        [weekday],
    )
    assert row is not None
    return row


def clear_target(database: Database, weekday: int) -> None:
    """Remove one weekday's override, so that day falls back to the default again."""
    if weekday == DEFAULT_WEEKDAY:
        raise DiaryError("cannot_clear_the_default")
    database.execute("DELETE FROM nutrition_target WHERE weekday = ?", [weekday])


Scope = Literal["day", "meal"]
