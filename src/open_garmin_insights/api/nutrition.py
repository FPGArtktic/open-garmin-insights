"""HTTP endpoints for the nutrition diary.

Thin, like every router here: the arithmetic lives in ``nutrition.diary``, so this screen, the
assistant and an external MCP client cannot disagree about what a portion contains.

Describes: this module. See ``docs/dev/api.md``.
"""

from __future__ import annotations

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from ..analytics import local_today
from ..nutrition import diary
from .deps import DatabaseDep, SettingsDep
from .schemas import (
    AppliedTarget,
    ChangeEntryRequest,
    CopyRequest,
    CopyResult,
    CreateFoodRequest,
    DiaryDay,
    DiaryEntry,
    FoodItem,
    LogFoodRequest,
    LogWaterRequest,
    NutritionTarget,
    SetTargetRequest,
    UsedFoodItem,
    WaterEntry,
)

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
    not_found = {"unknown_food_item", "unknown_meal_slot", "unknown_entry", "unknown_water_entry"}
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
