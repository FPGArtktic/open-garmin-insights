"""The nutrition diary: a day split into meal slots, against the day's targets.

Everything here returns plain data with units in the key names, so ``api/`` and
``mcp_server.py`` can both call it and never disagree about a number.

Describes: this module. See ``docs/dev/api.md`` and ``docs/dev/database.md``.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from ..db import Database
from .barcode import canonical_barcode, canonical_barcode_sql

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
        "estimate_needs_a_basis",
        "estimate_needs_a_name",
        "estimate_out_of_range",
        "last_meal_slot",
        "meal_slot_in_use",
        "meal_slot_name_taken",
        "meal_slot_needs_a_name",
        "meal_slot_order_incomplete",
        "nothing_to_copy",
        "portion_needs_a_product",
        "recipe_has_no_ingredients",
        "recipe_needs_a_name",
        "recipe_was_deleted",
        "too_many_meal_slots",
        "unknown_entry",
        "unknown_food_item",
        "unknown_meal_slot",
        "unknown_recipe",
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


#: How many meals a diary can have. Enough for any diary anyone keeps, and a bound, so a script
#: cannot fill the Nutrition screen with a thousand empty panels.
MEAL_SLOTS_MAX = 12


def meal_slots_in_use(database: Database) -> list[dict[str, Any]]:
    """The meal slots with how many diary entries each holds, for the screen that edits them."""
    return _rows(
        database,
        "SELECT s.meal_slot_id, s.name, s.position, count(f.food_log_id) AS entries "
        "FROM meal_slot s LEFT JOIN food_log f ON f.meal_slot_id = s.meal_slot_id "
        "GROUP BY s.meal_slot_id, s.name, s.position ORDER BY s.position, s.meal_slot_id",
        [],
    )


def _slot_name(cursor: Any, name: str, *, other_than: int | None = None) -> str:
    """*name* with its spaces tidied, refused when empty or when another meal has it already.

    Compared without regard to case, in DuckDB's own ``lower``, which folds Polish letters too
    (``ŚNIADANIE`` and ``śniadanie`` are one name, measured): two meals called "Obiad" and
    "obiad" would read as one on the Nutrition screen and in every answer about a day.
    """
    cleaned = " ".join(name.split())
    if not cleaned:
        raise DiaryError("meal_slot_needs_a_name")
    clash = cursor.execute(
        "SELECT 1 FROM meal_slot WHERE lower(name) = lower(?) AND meal_slot_id IS DISTINCT FROM ?",
        [cleaned, other_than],
    ).fetchone()
    if clash is not None:
        raise DiaryError("meal_slot_name_taken")
    return cleaned


def add_meal_slot(database: Database, name: str) -> dict[str, Any]:
    """A new meal, last in the order."""
    with database.transaction() as cursor:
        cleaned = _slot_name(cursor, name)
        count, last = cursor.execute(
            "SELECT count(*), coalesce(max(position), -1) FROM meal_slot"
        ).fetchone()
        if count >= MEAL_SLOTS_MAX:
            raise DiaryError("too_many_meal_slots")
        row = _last(
            cursor,
            "INSERT INTO meal_slot (name, position) VALUES (?, ?) "
            "RETURNING meal_slot_id, name, position",
            [cleaned, last + 1],
        )
    return {**row, "entries": 0}


def rename_meal_slot(database: Database, meal_slot_id: int, name: str) -> dict[str, Any]:
    """Give one meal a new name. Its entries stay where they are: they point at the meal, not
    at the word."""
    _require_slot(database, meal_slot_id)
    with database.transaction() as cursor:
        cleaned = _slot_name(cursor, name, other_than=meal_slot_id)
        cursor.execute(
            "UPDATE meal_slot SET name = ? WHERE meal_slot_id = ?", [cleaned, meal_slot_id]
        )
    return next(
        slot for slot in meal_slots_in_use(database) if slot["meal_slot_id"] == meal_slot_id
    )


def order_meal_slots(database: Database, meal_slot_ids: list[int]) -> list[dict[str, Any]]:
    """Put every meal in the order given, which must name each of them exactly once.

    One statement sets every position at once, and that is not a style choice. ``position`` has
    a unique index, and DuckDB 2.0.1 checks it after each statement rather than at commit:
    swapping two meals with two ``UPDATE`` statements inside one transaction was refused as a
    duplicate key, while the same swap as one ``UPDATE`` went through. Measured, both ways.
    """
    with database.transaction() as cursor:
        existing = sorted(
            row[0] for row in cursor.execute("SELECT meal_slot_id FROM meal_slot").fetchall()
        )
        if sorted(meal_slot_ids) != existing:
            raise DiaryError("meal_slot_order_incomplete")
        cursor.execute(
            "UPDATE meal_slot SET position = list_position(?::BIGINT[], meal_slot_id) - 1",
            [meal_slot_ids],
        )
    return meal_slots_in_use(database)


def remove_meal_slot(database: Database, meal_slot_id: int) -> None:
    """Remove a meal that holds no entries, and is not the only one left.

    A meal with entries is refused rather than emptied: its entries would vanish from every day
    they were logged on, and the totals of those days with them. It can be renamed instead.
    """
    with database.transaction() as cursor:
        found = cursor.execute(
            "SELECT count(*) FROM meal_slot WHERE meal_slot_id = ?", [meal_slot_id]
        ).fetchone()[0]
        if not found:
            raise DiaryError("unknown_meal_slot")
        used = cursor.execute(
            "SELECT count(*) FROM food_log WHERE meal_slot_id = ?", [meal_slot_id]
        ).fetchone()[0]
        if used:
            raise DiaryError("meal_slot_in_use")
        if cursor.execute("SELECT count(*) FROM meal_slot").fetchone()[0] <= 1:
            raise DiaryError("last_meal_slot")
        cursor.execute("DELETE FROM meal_slot WHERE meal_slot_id = ?", [meal_slot_id])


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

    An entry made from a recipe is rescaled from the **recipe**, for the same reason and with
    one more: a recipe that has been edited since is still the best current account of what the
    dish holds, and the entry is being changed now.

    An entry with neither behind it -- an estimate the assistant wrote -- cannot be rescaled at
    all, so its portion is fixed and only its acceptance can change. Nor can one whose recipe has
    since been deleted: the figures it would need are gone, and that gets its own answer rather
    than being reported as though no recipe had ever been named.
    """
    entry = _entry(database, food_log_id)
    if grams is not None and float(grams) != float(entry["grams"]):
        if entry["food_item_id"] is not None:
            values = portion_of(_food_item(database, int(entry["food_item_id"])), grams)
        elif entry["recipe_id"] is not None:
            try:
                values = _recipe_portion(database, int(entry["recipe_id"]), grams)
            except DiaryError as error:
                if error.code != "unknown_recipe":
                    raise
                raise DiaryError("recipe_was_deleted") from error
        else:
            raise DiaryError("portion_needs_a_product")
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


#: At most this many words of a query are matched; the rest are ignored rather than refused.
SEARCH_WORDS = 8

#: A word is a run of letters and digits. Punctuation separates words and is never matched, so
#: "Pinewood (Oat Flakes)" asks for "oat", not "(oat"; ``_`` is excluded too, because in ``LIKE``
#: it would match any character, and ``%`` already is.
_WORD = re.compile(r"[^\W_]+")


def every_word_matches(query: str) -> tuple[str, list[str]] | None:
    """A ``WHERE`` condition requiring every word of *query* in a row's name or brand.

    Words, not the whole query: a product is stored as name "Oat Flakes" and brand "Pinewood", and
    people -- and models -- search for "Pinewood Oat Flakes", which is a substring of neither. A
    search for the whole text found nothing there, and the first two local models measured, both
    asked to log that product, searched exactly so; one invented a product id and the other
    stored a guess. Each word may sit in either field, in any order, case ignored, and the
    punctuation around it is dropped. ``None`` for a query with no words. Shared with the
    catalogue search, so both read a query one way.
    """
    words = _WORD.findall(query.lower())[:SEARCH_WORDS]
    if not words:
        return None
    condition = " AND ".join(["lower(name || ' ' || coalesce(brand, '')) LIKE ?"] * len(words))
    return condition, [f"%{word}%" for word in words]


def search_food(database: Database, query: str, limit: int = SEARCH_LIMIT) -> list[dict[str, Any]]:
    """Products whose name or brand contains every word of *query*, case ignored.

    An empty query returns nothing rather than everything: a pick list opened by accident should
    not pull the whole table across, and "show me everything" is what the recently-used list is.
    """
    match = every_word_matches(query)
    if match is None:
        return []
    condition, patterns = match
    return _rows(
        database,
        f"SELECT {FOOD_COLUMNS} FROM food_item WHERE {condition} "  # noqa: S608
        "ORDER BY length(name), name LIMIT ?",
        [*patterns, int(limit)],
    )


#: A word shorter than this never makes a near match. ``_WORD`` splits "Hela's" into "hela" and
#: "s", and "s" is in "Oat Flakes"; Polish "z", "w" and "i" are in nearly every name there is.
NEAR_WORD_LETTERS = 3


def search_food_near(
    database: Database, query: str, limit: int = SEARCH_LIMIT
) -> list[dict[str, Any]]:
    """Own products carrying some of the words of *query*, when none carries all of them.

    The every-word search finds "Pinewood Oat Flakes" and not "płatki owsiane Pinewood": a product
    named in another language than the one it is stored in shares nothing with the question but
    its brand. Measured on 2026-12-23: asked in Polish about the stored "Oat Flakes" by
    "Pinewood", two local models searched for the Polish name in 9 of 10 runs, were told that
    nothing was stored, and said so -- which was what the tool had told them, and was wrong.

    Candidates, never matches. Each carries ``matched_words``, the words it was found by, and the
    most words matched come first, so the person can be asked which product they meant. Empty
    whenever the every-word search finds anything, so a near candidate never sits beside a real
    match. Own products only: the catalogue holds millions of rows, where one common word would
    bring back thousands that have nothing to do with the question.
    """
    if search_food(database, query, 1):
        return []
    words = [
        word
        for word in dict.fromkeys(_WORD.findall(query.lower())[:SEARCH_WORDS])
        if len(word) >= NEAR_WORD_LETTERS
    ]
    if not words:
        return []
    haystack = "lower(name || ' ' || coalesce(brand, ''))"
    hits = ", ".join([f"{haystack} LIKE ?"] * len(words))
    count = " + ".join([f"CAST({haystack} LIKE ? AS INTEGER)"] * len(words))
    patterns = [f"%{word}%" for word in words]
    rows = _rows(
        database,
        f"SELECT * FROM (SELECT {FOOD_COLUMNS}, [{hits}] AS hits, {count} AS matched "  # noqa: S608
        "FROM food_item) WHERE matched > 0 ORDER BY matched DESC, length(name), name LIMIT ?",
        [*patterns, *patterns, int(limit)],
    )
    for row in rows:
        row.pop("matched")
        row["matched_words"] = [
            word for word, hit in zip(words, row.pop("hits"), strict=True) if hit
        ]
    return rows


def food_by_ean(database: Database, ean: str) -> dict[str, Any] | None:
    """One product by barcode, or nothing, however the barcode was spelled.

    The exact spelling first, which the unique index answers. Then the canonical form, because
    the same packet arrives as ``0737628064502`` from the Open Food Facts catalogue and as
    ``737628064502`` from a person typing a UPC-A code, and without this the second would store
    a second row for one product -- one the unique index cannot see, since the strings differ.
    ``food_item`` is the user's own products, small enough that the comparison scans it.
    """
    text = ean.strip()
    exact = _one(
        database,
        f"SELECT {FOOD_COLUMNS} FROM food_item WHERE ean = ?",  # noqa: S608
        [text],
    )
    if exact is not None:
        return exact
    barcode = canonical_barcode(text)
    if barcode is None:
        return None
    return _one(
        database,
        f"SELECT {FOOD_COLUMNS} FROM food_item "  # noqa: S608
        f"WHERE {canonical_barcode_sql('ean')} = ? ORDER BY food_item_id LIMIT 1",
        [barcode],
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


# -- recipes ---------------------------------------------------------------


def _recipe_row(database: Database, recipe_id: int) -> dict[str, Any]:
    row = _one(
        database,
        "SELECT recipe_id, name, total_weight_g, portions, note FROM recipe WHERE recipe_id = ?",
        [recipe_id],
    )
    if row is None:
        raise DiaryError("unknown_recipe")
    return row


def ingredients_of(database: Database, recipe_id: int) -> list[dict[str, Any]]:
    """One row per ingredient, in the order the cook entered them, with the product beside it.

    The product's per-100 g figures travel with the ingredient so the screen can show what each
    one contributes without a second request, and so the arithmetic below has everything it
    needs from one query.
    """
    return _rows(
        database,
        "SELECT i.position, i.food_item_id, i.grams, f.name, f.brand, f.kcal_100g, "
        "f.protein_100g, f.carbs_100g, f.fat_100g "
        "FROM recipe_ingredient i JOIN food_item f ON f.food_item_id = i.food_item_id "
        "WHERE i.recipe_id = ? ORDER BY i.position",
        [recipe_id],
    )


def recipe_figures(recipe: dict[str, Any], ingredients: list[dict[str, Any]]) -> dict[str, Any]:
    """What the dish holds, and what 100 g of it holds, from the ingredients alone.

    Never stored. A recipe is a rule for assembling products, so its figures are recomputed
    whenever they are asked for: correcting an ingredient's product corrects every recipe that
    uses it, which is the whole reason for keeping a recipe rather than copying its numbers.

    **A recipe with no ingredients has no figures, not figures of zero.** Every value comes back
    as ``None`` and the interface says the recipe is empty. Zero would be a measurement, and
    "nothing has been entered yet" is not one -- the same rule a strength session with no load
    entered is held to.

    **The divisor is the finished weight, not the ingredients' weight.** Five hundred grams of
    ingredients become about four hundred and twenty of bake, because water leaves, and about
    twelve hundred of rice, because water is taken up. So ``total_weight_g``, which is what the
    cook weighed when it came out, is what a per-100 g figure is divided by whenever it is known;
    the sum of the ingredients stands in only when it is not. Both weights are returned, so a
    screen can say "500 g in, 420 g out" rather than quietly presenting one as the other.
    """
    if not ingredients:
        return {
            "ingredient_weight_g": None,
            "total_weight_g": recipe["total_weight_g"],
            "weight_g": None,
            "portion_g": None,
            "kcal": None,
            **dict.fromkeys(MACROS),
            **{f"{key}_100g": None for key in ("kcal", "protein", "carbs", "fat")},
        }
    ingredient_weight = sum(float(row["grams"]) for row in ingredients)
    totals = dict.fromkeys(PER_100G, 0.0)
    for row in ingredients:
        for key, value in portion_of(row, float(row["grams"])).items():
            totals[key] += value
    stated = recipe["total_weight_g"]
    weight = float(stated) if stated is not None else ingredient_weight
    per_100g = {
        "kcal_100g": totals["kcal"] * 100.0 / weight,
        "protein_100g": totals["protein_g"] * 100.0 / weight,
        "carbs_100g": totals["carbs_g"] * 100.0 / weight,
        "fat_100g": totals["fat_g"] * 100.0 / weight,
    }
    return {
        "ingredient_weight_g": ingredient_weight,
        "total_weight_g": float(stated) if stated is not None else None,
        "weight_g": weight,
        "portion_g": weight / float(recipe["portions"]),
        **totals,
        **per_100g,
    }


def recipe_detail(database: Database, recipe_id: int) -> dict[str, Any]:
    """One recipe, its ingredients and its figures."""
    recipe = _recipe_row(database, recipe_id)
    ingredients = ingredients_of(database, recipe_id)
    return {
        **recipe,
        "portions": float(recipe["portions"]),
        "ingredients": ingredients,
        **recipe_figures(recipe, ingredients),
    }


def recipes(database: Database) -> list[dict[str, Any]]:
    """Every recipe with its figures, for the pick list.

    Alphabetical, because a cook looks a recipe up by its name.
    """
    rows = _rows(
        database,
        "SELECT recipe_id, name, total_weight_g, portions, note FROM recipe ORDER BY name",
        [],
    )
    return [recipe_detail(database, int(row["recipe_id"])) for row in rows]


def _write_ingredients(cursor: Any, recipe_id: int, ingredients: list[dict[str, Any]]) -> None:
    """Replace a recipe's ingredient list with the one given, in the order given.

    The whole list is rewritten rather than diffed, because ``position`` is the order the cook
    chose and a diff would have to renumber the rows anyway. Deleting and re-inserting the same
    ``(recipe_id, position)`` keys inside one transaction was checked against the installed
    DuckDB (2.0.1) before this was written: it is accepted, both as one multi-row insert and row
    by row.
    """
    cursor.execute("DELETE FROM recipe_ingredient WHERE recipe_id = ?", [recipe_id])
    for position, ingredient in enumerate(ingredients):
        cursor.execute(
            "INSERT INTO recipe_ingredient (recipe_id, position, food_item_id, grams) "
            "VALUES (?, ?, ?, ?)",
            [recipe_id, position, int(ingredient["food_item_id"]), float(ingredient["grams"])],
        )


def _check_ingredients(database: Database, ingredients: list[dict[str, Any]]) -> None:
    """Every ingredient must name a product that exists, before anything is written."""
    for ingredient in ingredients:
        _food_item(database, int(ingredient["food_item_id"]))


def _clean_name(name: str) -> str:
    text = (name or "").strip()
    if not text:
        raise DiaryError("recipe_needs_a_name")
    return text


def create_recipe(
    database: Database,
    *,
    name: str,
    portions: float = 1.0,
    total_weight_g: float | None = None,
    note: str | None = None,
    ingredients: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Add a recipe. It may start empty: a cook writes the name before the list."""
    text = _clean_name(name)
    rows = ingredients or []
    _check_ingredients(database, rows)
    with database.transaction() as cursor:
        cursor.execute(
            "INSERT INTO recipe (name, total_weight_g, portions, note) VALUES (?, ?, ?, ?)",
            [
                text,
                float(total_weight_g) if total_weight_g is not None else None,
                float(portions),
                (note or "").strip() or None,
            ],
        )
        created = _last(cursor, "SELECT recipe_id FROM recipe ORDER BY recipe_id DESC LIMIT 1", [])
        _write_ingredients(cursor, int(created["recipe_id"]), rows)
    return recipe_detail(database, int(created["recipe_id"]))


def change_recipe(
    database: Database,
    recipe_id: int,
    *,
    name: str | None = None,
    portions: float | None = None,
    total_weight_g: float | None = None,
    note: str | None = None,
    clear_total_weight: bool = False,
    ingredients: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Change a recipe, and with it every figure derived from it.

    Entries already written are untouched, exactly as correcting a product leaves yesterday's
    diary alone: the figures were stored when the food was eaten and they stay that way.

    ``clear_total_weight`` exists because ``None`` already means "leave it alone" here, and a
    cook who entered a finished weight by mistake needs a way to say it is unknown again.
    """
    _recipe_row(database, recipe_id)
    if ingredients is not None:
        _check_ingredients(database, ingredients)
    with database.transaction() as cursor:
        if name is not None:
            cursor.execute(
                "UPDATE recipe SET name = ? WHERE recipe_id = ?", [_clean_name(name), recipe_id]
            )
        if portions is not None:
            cursor.execute(
                "UPDATE recipe SET portions = ? WHERE recipe_id = ?",
                [float(portions), recipe_id],
            )
        if clear_total_weight:
            cursor.execute(
                "UPDATE recipe SET total_weight_g = NULL WHERE recipe_id = ?", [recipe_id]
            )
        elif total_weight_g is not None:
            cursor.execute(
                "UPDATE recipe SET total_weight_g = ? WHERE recipe_id = ?",
                [float(total_weight_g), recipe_id],
            )
        if note is not None:
            cursor.execute(
                "UPDATE recipe SET note = ? WHERE recipe_id = ?",
                [note.strip() or None, recipe_id],
            )
        if ingredients is not None:
            _write_ingredients(cursor, recipe_id, ingredients)
        cursor.execute("UPDATE recipe SET updated_at = now() WHERE recipe_id = ?", [recipe_id])
    return recipe_detail(database, recipe_id)


def remove_recipe(database: Database, recipe_id: int) -> None:
    """Delete a recipe and its ingredients. Diary entries made from it stay.

    The entry copied the recipe's name and its figures when the food was eaten, so it is still
    readable and still correct about that day. Its ``recipe_id`` is left pointing at a recipe
    that is gone rather than cleared, because ``food_log`` requires every entry that is not an
    estimate to name a product or a recipe, and clearing it would turn a measured entry into a
    row the schema refuses. A later attempt to change that entry's portion is what reports the
    recipe is missing, and it has its own code for it.
    """
    _recipe_row(database, recipe_id)
    with database.transaction() as cursor:
        cursor.execute("DELETE FROM recipe_ingredient WHERE recipe_id = ?", [recipe_id])
        cursor.execute("DELETE FROM recipe WHERE recipe_id = ?", [recipe_id])


def _recipe_portion(database: Database, recipe_id: int, grams: float) -> dict[str, float]:
    """What *grams* of a finished dish carries. Raises when the recipe cannot say."""
    recipe = _recipe_row(database, recipe_id)
    figures = recipe_figures(recipe, ingredients_of(database, recipe_id))
    if figures["weight_g"] is None:
        raise DiaryError("recipe_has_no_ingredients")
    share = float(grams) / float(figures["weight_g"])
    return {key: float(figures[key]) * share for key in PER_100G}


def log_recipe(
    database: Database,
    *,
    day: dt.date,
    meal_slot_id: int,
    recipe_id: int,
    grams: float,
) -> dict[str, Any]:
    """Write one entry for a portion of a dish, in grams of the finished dish.

    Grams rather than portions, because a portion is itself a weight the cook chose and the
    diary already speaks in grams; a screen that offers "one portion" converts it with
    ``portion_g`` before calling this. The figures are computed now and stored, as a product's
    are, so a recipe edited next month does not rewrite what was eaten today.

    The entry is **not** an estimate: every figure in it came from a stored product through a
    weight the user entered, which is exactly what makes an entry measured.
    """
    _require_slot(database, meal_slot_id)
    recipe = _recipe_row(database, recipe_id)
    values = _recipe_portion(database, recipe_id, grams)
    with database.transaction() as cursor:
        cursor.execute(
            "INSERT INTO food_log (day, meal_slot_id, recipe_id, name, grams, kcal, "
            "protein_g, carbs_g, fat_g, estimated, confirmed) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, false, true)",
            [
                day,
                meal_slot_id,
                recipe_id,
                recipe["name"],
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


# -- estimates -------------------------------------------------------------

#: The most energy 100 g of anything can carry: pure fat is about 900 kcal, so a guess above it
#: is not a guess about food. The same ceiling the Open Food Facts import applies.
ESTIMATE_MAX_KCAL_100G = 900.0

#: The most grams of one macronutrient 100 g can hold, and of all three together.
ESTIMATE_MAX_GRAMS_100G = 100.0

#: The largest portion an estimate may describe. A guess of several kilograms is a typing slip or
#: a misread unit far more often than a meal.
ESTIMATE_MAX_GRAMS = 5000.0


@dataclass(frozen=True)
class Estimate:
    """One guessed portion, as :func:`log_food_estimates` takes it: figures per 100 g."""

    name: str
    grams: float
    kcal_100g: float
    protein_100g: float
    carbs_100g: float
    fat_100g: float
    basis: str


@dataclass(frozen=True)
class GuessedPortion:
    """One of the person's stored products at a weight somebody guessed (ADR 0015).

    A food read off a photograph that the person matched to one of their own products. The name
    and the per-100 g figures are the product's, read here from ``food_item`` and never taken
    from the caller; only the weight is the guess. **Still an estimate**: the portion's energy is
    the weight times the figures, and a guessed weight makes a guessed energy however well the
    figures were measured.
    """

    food_item_id: int
    grams: float
    basis: str


def _checked_portion(portion: GuessedPortion) -> GuessedPortion:
    """*portion* with its basis trimmed, or :class:`DiaryError` if it cannot be stored."""
    reason = (portion.basis or "").strip()
    if not reason:
        raise DiaryError("estimate_needs_a_basis")
    if not 0 < float(portion.grams) <= ESTIMATE_MAX_GRAMS:
        raise DiaryError("estimate_out_of_range")
    return GuessedPortion(int(portion.food_item_id), float(portion.grams), reason)


def _checked(estimate: Estimate) -> Estimate:
    """*estimate* with its text trimmed, or :class:`DiaryError` if it cannot be stored.

    The figures are checked against what food can physically hold; a guess outside that is
    refused rather than stored, because a wrong figure written confidently is worse than none.
    """
    label = (estimate.name or "").strip()
    if not label:
        raise DiaryError("estimate_needs_a_name")
    reason = (estimate.basis or "").strip()
    if not reason:
        raise DiaryError("estimate_needs_a_basis")
    macros = [float(estimate.protein_100g), float(estimate.carbs_100g), float(estimate.fat_100g)]
    if (
        not 0 < float(estimate.grams) <= ESTIMATE_MAX_GRAMS
        or not 0 <= float(estimate.kcal_100g) <= ESTIMATE_MAX_KCAL_100G
        or any(not 0 <= value <= ESTIMATE_MAX_GRAMS_100G for value in macros)
        or sum(macros) > ESTIMATE_MAX_GRAMS_100G
    ):
        raise DiaryError("estimate_out_of_range")
    return Estimate(
        name=label,
        grams=float(estimate.grams),
        kcal_100g=float(estimate.kcal_100g),
        protein_100g=macros[0],
        carbs_100g=macros[1],
        fat_100g=macros[2],
        basis=reason,
    )


def _insert_estimate(
    cursor: Any,
    day: dt.date,
    meal_slot_id: int,
    estimate: Estimate,
    food_item_id: int | None = None,
) -> dict[str, Any]:
    """Write one checked estimate inside the caller's transaction, and read it back.

    *food_item_id* is the product the figures came from, for a :class:`GuessedPortion`; the
    figures in *estimate* are then the product's own, read by :func:`log_food_estimates`.
    """
    factor = estimate.grams / 100.0
    cursor.execute(
        "INSERT INTO food_log (day, meal_slot_id, food_item_id, name, grams, kcal, protein_g, "
        "carbs_g, fat_g, estimated, estimate_basis, confirmed) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, true, ?, false)",
        [
            day,
            meal_slot_id,
            food_item_id,
            estimate.name,
            estimate.grams,
            estimate.kcal_100g * factor,
            estimate.protein_100g * factor,
            estimate.carbs_100g * factor,
            estimate.fat_100g * factor,
            estimate.basis,
        ],
    )
    return _last(
        cursor,
        "SELECT food_log_id, meal_slot_id, food_item_id, recipe_id, name, grams, kcal, "
        "protein_g, carbs_g, fat_g, estimated, estimate_basis, confirmed FROM food_log "
        "WHERE day = ? AND meal_slot_id = ? ORDER BY food_log_id DESC LIMIT 1",
        [day, meal_slot_id],
    )


def log_food_estimate(
    database: Database,
    *,
    day: dt.date,
    meal_slot_id: int,
    name: str,
    grams: float,
    kcal_100g: float,
    protein_100g: float,
    carbs_100g: float,
    fat_100g: float,
    basis: str,
) -> dict[str, Any]:
    """Store a portion whose figures somebody guessed. **The only way a guess enters the diary.**

    For a dish that is in no product and no recipe: described in words, or read off a photograph.
    It is written with ``estimated = true``, the *basis* -- what the guess rests on -- beside it,
    and ``confirmed = false``, so it stays "to confirm" on the screen until the person accepts or
    corrects it, and the day's totals keep its energy apart from measured energy.

    The figures are per 100 g, as a product's are, and the stored values are worked out from them
    and *grams* here, so a caller never supplies an energy figure for the portion itself.
    """
    return log_food_estimates(
        database,
        day=day,
        meal_slot_id=meal_slot_id,
        estimates=[Estimate(name, grams, kcal_100g, protein_100g, carbs_100g, fat_100g, basis)],
    )[0]


def log_food_estimates(
    database: Database,
    *,
    day: dt.date,
    meal_slot_id: int,
    estimates: Sequence[Estimate | GuessedPortion],
) -> list[dict[str, Any]]:
    """Store several guessed portions in one meal, all of them or none.

    A photograph proposes several foods at once, and the person accepts them together: storing
    three of five and failing on the fourth would leave a meal that is neither what the model
    proposed nor what the person corrected it to. Every estimate is checked, and every product a
    :class:`GuessedPortion` names is read, before anything is written, and the writing is one
    transaction. Each is stored exactly as :func:`log_food_estimate` stores one; a guessed
    portion of a product carries the product's id, name and figures besides.
    """
    prepared: list[tuple[Estimate, int | None]] = []
    for estimate in estimates:
        if isinstance(estimate, GuessedPortion):
            portion = _checked_portion(estimate)
            item = _food_item(database, portion.food_item_id)
            prepared.append(
                (
                    Estimate(
                        name=str(item["name"]),
                        grams=portion.grams,
                        kcal_100g=float(item["kcal_100g"]),
                        protein_100g=float(item["protein_100g"]),
                        carbs_100g=float(item["carbs_100g"]),
                        fat_100g=float(item["fat_100g"]),
                        basis=portion.basis,
                    ),
                    portion.food_item_id,
                )
            )
        else:
            prepared.append((_checked(estimate), None))
    _require_slot(database, meal_slot_id)
    with database.transaction() as cursor:
        return [
            _insert_estimate(cursor, day, meal_slot_id, estimate, food_item_id)
            for estimate, food_item_id in prepared
        ]
