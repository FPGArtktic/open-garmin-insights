"""HTTP endpoints for the nutrition diary.

Thin, like every router here: the arithmetic lives in ``nutrition.diary``, so this screen, the
assistant and an external MCP client cannot disagree about what a portion contains.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request, Response

from ..analytics import local_today
from ..config import Settings
from ..nutrition import diary, off_client
from .deps import DatabaseDep, SettingsDep
from .schemas import (
    AppliedTarget,
    ChangeEntryRequest,
    ChangeRecipeRequest,
    CopyRequest,
    CopyResult,
    CreateFoodRequest,
    CreateRecipeRequest,
    DiaryDay,
    DiaryEntry,
    FoodItem,
    LogEstimatesRequest,
    LogFoodRequest,
    LogRecipeRequest,
    LogWaterRequest,
    MealSlot,
    MealSlotName,
    MealSlotOrder,
    NutritionTarget,
    OffCandidate,
    OffLookup,
    OffLookupRequest,
    OffSearchRequest,
    Recipe,
    SetTargetRequest,
    UsedFoodItem,
    WaterEntry,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["nutrition"])

#: How many products a search or a recently-used list returns at most.
MAX_RESULTS = diary.SEARCH_LIMIT


def _fail(error: diary.DiaryError) -> HTTPException:
    """Turn a rule the diary enforces into the right status, keeping its own code.

    The code is what the interface translates; the status is what an HTTP client reasons about.
    "There is no such product" is a 404 because the thing named does not exist, while "this
    entry has no product to rescale from" is a 409: the entry exists and the request conflicts
    with what it is.
    """
    not_found = {
        "unknown_entry",
        "unknown_food_item",
        "unknown_meal_slot",
        "unknown_recipe",
        "unknown_water_entry",
    }
    status = 404 if error.code in not_found else 409
    return HTTPException(status_code=status, detail=error.code)


def _day(settings: SettingsDep, day: dt.date | None) -> dt.date:
    """The day asked for, or the athlete's own today -- never the server's."""
    return day if day is not None else local_today(settings.timezone)


# -- the day ---------------------------------------------------------------


@router.get("/nutrition", summary="One day of the diary, whole")
def read_day(
    database: DatabaseDep,
    settings: SettingsDep,
    day: dt.date | None = None,
) -> DiaryDay:
    """Every slot with its entries and totals, the day's totals, its target and its water.

    One round trip. A day has six slots by default and a handful of rows in each, so one request
    per slot would cost more in latency than the rows are worth, and the budget forbids polling.
    """
    return DiaryDay(**diary.day_diary(database, _day(settings, day)))


@router.post("/nutrition/entries", status_code=201, summary="Log a portion of a product")
def create_entry(
    body: LogFoodRequest,
    database: DatabaseDep,
) -> DiaryEntry:
    """Write one entry, with its energy and macros computed now from the product.

    There are no energy or macronutrient arguments, on purpose and not only here: the same rule
    binds the MCP tool, so nothing outside this process can put a figure into the diary that the
    database did not produce. An estimate takes a different route and is flagged as one.
    """
    try:
        return DiaryEntry(
            **diary.log_food(
                database,
                day=body.day,
                meal_slot_id=body.meal_slot_id,
                food_item_id=body.food_item_id,
                grams=body.grams,
            )
        )
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.patch("/nutrition/entries/{food_log_id}", summary="Change a portion, or accept an estimate")
def update_entry(
    food_log_id: int,
    body: ChangeEntryRequest,
    database: DatabaseDep,
) -> DiaryEntry:
    """A new portion is recomputed from the product, never scaled from the stored figures."""
    try:
        return DiaryEntry(
            **{
                key: value
                for key, value in diary.change_entry(
                    database, food_log_id, grams=body.grams, confirmed=body.confirmed
                ).items()
                if key != "day"
            }
        )
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.post("/nutrition/estimates", status_code=201, summary="Log guessed portions, all or none")
def create_estimates(body: LogEstimatesRequest, database: DatabaseDep) -> list[DiaryEntry]:
    """Store guessed portions in one meal, marked as estimates and to confirm.

    The route a photograph's proposal takes once the person has corrected it, and the same
    writer ``log_food_estimate`` uses, so a guess is stored the same way whoever made it. Every
    portion is checked before any is written: a meal is stored whole or not at all. A row the
    person matched to a stored product names the product, and its figures are read from it.
    """
    portions: list[diary.Estimate | diary.GuessedPortion] = []
    for row in body.estimates:
        if row.food_item_id is not None:
            portions.append(diary.GuessedPortion(row.food_item_id, row.grams, row.basis))
        else:
            portions.append(
                diary.Estimate(
                    name=row.name or "",
                    grams=row.grams,
                    kcal_100g=row.kcal_100g or 0.0,
                    protein_100g=row.protein_100g or 0.0,
                    carbs_100g=row.carbs_100g or 0.0,
                    fat_100g=row.fat_100g or 0.0,
                    basis=row.basis,
                )
            )
    try:
        entries = diary.log_food_estimates(
            database,
            day=body.day,
            meal_slot_id=body.meal_slot_id,
            estimates=portions,
        )
    except diary.DiaryError as error:
        raise _fail(error) from None
    return [DiaryEntry(**entry) for entry in entries]


@router.delete("/nutrition/entries/{food_log_id}", status_code=204, summary="Delete an entry")
def delete_entry(food_log_id: int, database: DatabaseDep) -> Response:
    try:
        diary.remove_entry(database, food_log_id)
    except diary.DiaryError as error:
        raise _fail(error) from error
    return Response(status_code=204)


@router.post("/nutrition/copy", summary="Copy a meal or a day onto another date")
def copy(body: CopyRequest, database: DatabaseDep) -> CopyResult:
    """Copying adds to the target day; it never clears it, and there is no undo for clearing."""
    try:
        return CopyResult(
            copied=diary.copy_entries(
                database, source=body.source, target=body.target, meal_slot_id=body.meal_slot_id
            )
        )
    except diary.DiaryError as error:
        raise _fail(error) from error


# -- water -----------------------------------------------------------------


@router.post("/nutrition/water", status_code=201, summary="Record a drink")
def create_water(body: LogWaterRequest, database: DatabaseDep) -> WaterEntry:
    return WaterEntry(**diary.log_water(database, day=body.day, ml=body.ml))


@router.delete("/nutrition/water/{water_log_id}", status_code=204, summary="Undo a drink")
def delete_water(water_log_id: int, database: DatabaseDep) -> Response:
    try:
        diary.remove_water(database, water_log_id)
    except diary.DiaryError as error:
        raise _fail(error) from error
    return Response(status_code=204)


# -- products --------------------------------------------------------------


@router.get("/food", summary="Search the products this installation knows")
def search(
    database: DatabaseDep,
    query: Annotated[str, Query(max_length=200)] = "",
    limit: Annotated[int, Query(ge=1, le=MAX_RESULTS)] = 20,
) -> list[FoodItem]:
    """Own products only. Looking a product up online is a later version's work, and in offline
    mode it never happens at all, so an empty answer here is the honest one rather than a
    failure: it means this installation has no such product yet."""
    return [FoodItem(**row) for row in diary.search_food(database, query, limit)]


@router.get("/food/recent", summary="The products this diary actually uses")
def recent(
    database: DatabaseDep,
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, le=MAX_RESULTS)] = 20,
) -> list[UsedFoodItem]:
    """Most often first, most recent breaking the tie: a diary is habit before it is history."""
    return [
        UsedFoodItem(**row)
        for row in diary.recent_food(database, today=local_today(settings.timezone), limit=limit)
    ]


@router.get("/food/ean/{ean}", summary="One product by barcode")
def by_ean(ean: str, database: DatabaseDep) -> FoodItem:
    row = diary.food_by_ean(database, ean)
    if row is None:
        raise HTTPException(status_code=404, detail="unknown_food_item")
    return FoodItem(**row)


@router.post("/food", status_code=201, summary="Add your own product")
def create_food(body: CreateFoodRequest, database: DatabaseDep) -> FoodItem:
    try:
        return FoodItem(**diary.create_food(database, **body.model_dump()))
    except diary.DiaryError as error:
        raise _fail(error) from error


# -- meals -----------------------------------------------------------------


@router.get("/meal-slots", summary="The diary's meals, in order, with their entry counts")
def list_meal_slots(database: DatabaseDep) -> list[MealSlot]:
    return [MealSlot(**slot) for slot in diary.meal_slots_in_use(database)]


@router.post("/meal-slots", status_code=201, summary="Add a meal, last in the order")
def create_meal_slot(body: MealSlotName, database: DatabaseDep) -> MealSlot:
    try:
        return MealSlot(**diary.add_meal_slot(database, body.name))
    except diary.DiaryError as error:
        raise _fail(error) from error


# Declared before ``/meal-slots/{meal_slot_id}``: the routes are tried in order, and "order"
# would otherwise be read as an id and refused as one that is not a number.
@router.put("/meal-slots/order", summary="Put every meal in a new order")
def reorder_meal_slots(body: MealSlotOrder, database: DatabaseDep) -> list[MealSlot]:
    try:
        return [MealSlot(**slot) for slot in diary.order_meal_slots(database, body.meal_slot_ids)]
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.put("/meal-slots/{meal_slot_id}", summary="Rename a meal")
def rename_meal_slot(meal_slot_id: int, body: MealSlotName, database: DatabaseDep) -> MealSlot:
    try:
        return MealSlot(**diary.rename_meal_slot(database, meal_slot_id, body.name))
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.delete("/meal-slots/{meal_slot_id}", status_code=204, summary="Remove an empty meal")
def delete_meal_slot(meal_slot_id: int, database: DatabaseDep) -> Response:
    """Refused for a meal that holds entries, and for the last one; see the diary's own rule."""
    try:
        diary.remove_meal_slot(database, meal_slot_id)
    except diary.DiaryError as error:
        raise _fail(error) from error
    return Response(status_code=204)


# -- targets ---------------------------------------------------------------


@router.get("/nutrition/targets", summary="Every target: the default and any weekday overrides")
def read_targets(database: DatabaseDep) -> list[NutritionTarget]:
    return [NutritionTarget(**row) for row in diary.all_targets(database)]


@router.get("/nutrition/targets/day", summary="The target in force on one day")
def read_target_for_day(
    database: DatabaseDep,
    settings: SettingsDep,
    day: dt.date | None = None,
) -> AppliedTarget | None:
    row = diary.target_for(database, _day(settings, day))
    return AppliedTarget(**row) if row else None


@router.put("/nutrition/targets", summary="Set the default target or one weekday's")
def write_target(body: SetTargetRequest, database: DatabaseDep) -> NutritionTarget:
    try:
        return NutritionTarget(**diary.set_target(database, **body.model_dump()))
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.delete("/nutrition/targets/{weekday}", status_code=204, summary="Drop a weekday override")
def delete_target(weekday: int, database: DatabaseDep) -> Response:
    """The default cannot be deleted from here: a diary with targets must keep one to fall back
    on, and removing the last one is a different decision from removing an override."""
    try:
        diary.clear_target(database, weekday)
    except diary.DiaryError as error:
        raise _fail(error) from error
    return Response(status_code=204)


# -- recipes ---------------------------------------------------------------


@router.get("/recipes", summary="Every recipe, with what each one holds")
def read_recipes(database: DatabaseDep) -> list[Recipe]:
    """Figures are recomputed from the ingredients on every read, never stored.

    So correcting a product corrects every recipe that uses it, which is the whole reason to
    keep a recipe rather than a copy of its numbers. A recipe with no ingredients yet comes back
    with every figure null -- not zero, which would be a measurement of an empty dish.
    """
    return [Recipe(**recipe) for recipe in diary.recipes(database)]


@router.get("/recipes/{recipe_id}", summary="One recipe and its ingredients")
def read_recipe(recipe_id: int, database: DatabaseDep) -> Recipe:
    try:
        return Recipe(**diary.recipe_detail(database, recipe_id))
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.post("/recipes", status_code=201, summary="Add a recipe")
def create_recipe(body: CreateRecipeRequest, database: DatabaseDep) -> Recipe:
    """It may start with nothing in it: a cook writes the name before the list."""
    try:
        return Recipe(
            **diary.create_recipe(
                database,
                name=body.name,
                portions=body.portions,
                total_weight_g=body.total_weight_g,
                note=body.note,
                ingredients=[row.model_dump() for row in body.ingredients],
            )
        )
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.patch("/recipes/{recipe_id}", summary="Change a recipe")
def update_recipe(recipe_id: int, body: ChangeRecipeRequest, database: DatabaseDep) -> Recipe:
    """Entries already written keep the figures they were written with.

    A diary records what was eaten, so editing the recipe changes what the dish holds from now
    on and leaves last week alone -- the same rule a corrected product is held to.
    """
    try:
        return Recipe(
            **diary.change_recipe(
                database,
                recipe_id,
                name=body.name,
                portions=body.portions,
                total_weight_g=body.total_weight_g,
                clear_total_weight=body.clear_total_weight,
                note=body.note,
                ingredients=(
                    None
                    if body.ingredients is None
                    else [row.model_dump() for row in body.ingredients]
                ),
            )
        )
    except diary.DiaryError as error:
        raise _fail(error) from error


@router.delete("/recipes/{recipe_id}", status_code=204, summary="Delete a recipe")
def delete_recipe(recipe_id: int, database: DatabaseDep) -> Response:
    """Diary entries made from it stay, readable, with the figures they were written with."""
    try:
        diary.remove_recipe(database, recipe_id)
    except diary.DiaryError as error:
        raise _fail(error) from error
    return Response(status_code=204)


@router.post("/nutrition/recipe-entries", status_code=201, summary="Log a portion of a dish")
def create_recipe_entry(body: LogRecipeRequest, database: DatabaseDep) -> DiaryEntry:
    """Grams of the finished dish. There are no energy or macronutrient arguments here either.

    A screen that offers "one portion" converts it with the recipe's own ``portion_g`` before
    calling this, so the number stored is always a weight the user can check against a scale.
    """
    try:
        return DiaryEntry(
            **diary.log_recipe(
                database,
                day=body.day,
                meal_slot_id=body.meal_slot_id,
                recipe_id=body.recipe_id,
                grams=body.grams,
            )
        )
    except diary.DiaryError as error:
        raise _fail(error) from error


# -- Open Food Facts -------------------------------------------------------
#
# The only endpoints in this application that contact anything outside it. Both are POST although
# both read: each reaches out to a service, takes seconds when that service is slow, and is
# pressed deliberately. A GET would invite a client to ask on every page load, and the service
# allows fifteen product reads and ten searches a minute.


def _off_client(request: Request, settings: Settings) -> tuple[Any, Any]:
    """The process-wide HTTP client and rate limiter, or a clear refusal.

    Offline mode is refused here rather than left to ``http.py``, and before the limiter is
    touched: a request that never leaves the machine must not consume one of the minute's
    fifteen. The interface hides these controls while offline, so reaching this is either an
    external MCP client or a stale page, and both deserve the real reason.
    """
    if settings.offline:
        raise HTTPException(status_code=409, detail="off_is_offline")
    client = getattr(request.app.state, "http_client", None)
    limiter = getattr(request.app.state, "off_limiter", None)
    if client is None or limiter is None:  # pragma: no cover - only if the lifespan did not run
        raise HTTPException(status_code=503, detail="off_unreachable")
    return client, limiter


def _off_fail(error: off_client.OffError) -> HTTPException:
    """The status that matches what went wrong, keeping the code the interface translates."""
    status = {
        "off_is_offline": 409,
        "off_product_has_no_name": 422,
        "off_product_incomplete": 422,
        "off_product_not_found": 404,
        "off_rate_limited": 429,
        "off_unreachable": 502,
    }.get(error.code, 502)
    return HTTPException(status_code=status, detail=error.code)


@router.post("/off/lookup", summary="Find a product by barcode in Open Food Facts")
def off_lookup(
    body: OffLookupRequest,
    request: Request,
    database: DatabaseDep,
    settings: SettingsDep,
) -> OffLookup:
    """A barcode this database or the imported catalogue holds costs no request.

    A product already here is never refreshed from the service. Recipes recompute from
    ``food_item`` whenever they are read, so a silent refresh would silently change the energy of
    every recipe the product appears in.
    """
    # Offline, the user's products and the imported catalogue still answer: both are on this
    # computer. Only the service is out of reach, and lookup_ean says so with off_is_offline.
    client, limiter = (None, None) if settings.offline else _off_client(request, settings)
    try:
        product, origin = off_client.lookup_ean(
            database, client, body.ean, limiter=limiter, language=settings.language
        )
    except off_client.OffError as error:
        logger.info("barcode %s: %s", body.ean, error)
        raise _off_fail(error) from None
    return OffLookup(product=FoodItem(**product), from_cache=origin != "service", origin=origin)


@router.post("/off/search", summary="Search Open Food Facts by name")
def off_search(
    body: OffSearchRequest,
    request: Request,
    settings: SettingsDep,
) -> list[OffCandidate]:
    """Candidates, never products: nothing is stored until one is confirmed by barcode.

    Pressed, never typed into. The service allows ten searches a minute and says in as many words
    not to use it as you type, so the interface gives this a button of its own.
    """
    client, limiter = _off_client(request, settings)
    try:
        found = off_client.search_products(
            client, body.query, limiter=limiter, language=settings.language
        )
    except off_client.OffError as error:
        logger.info("searching Open Food Facts for %r: %s", body.query, error)
        raise _off_fail(error) from None
    return [OffCandidate(**candidate) for candidate in found]
