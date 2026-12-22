"""HTTP endpoints for the chart builder: what can be drawn, one chart's points, saved layouts.

Thin, like every router here: the catalogue, the series and the layout rules live in
``analytics.charts``, and every series is computed by the function the matching screen already
calls, so a chart can never show a figure its screen does not.

Describes: this module. See ``docs/dev/api.md`` and ``docs/adr/0023-charts.md``.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from ..analytics import charts, local_today
from .deps import DatabaseDep, SettingsDep
from .schemas import (
    ChartCatalogue,
    ChartLayout,
    ChartLayoutList,
    ChartLayoutWrite,
    ChartSeries,
)

router = APIRouter(prefix="/api/charts", tags=["charts"])


def _fail(error: charts.ChartError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.code)


@router.get("/catalogue", summary="Everything a chart may show")
def read_catalogue() -> ChartCatalogue:
    """The whole of what a layout may hold. A chart outside it cannot be asked for."""
    return ChartCatalogue(
        metrics=charts.catalogue(),
        max_charts=charts.MAX_CHARTS_PER_LAYOUT,
        max_points=charts.MAX_CHART_POINTS,
    )


@router.get("/series", summary="One chart's points")
def read_series(
    database: DatabaseDep,
    settings: SettingsDep,
    metric: Annotated[str, Query(max_length=64)],
    range_: Annotated[int, Query(alias="range")],
    sport: Annotated[str | None, Query(max_length=64)] = None,
) -> ChartSeries:
    """*range* weeks or days of one metric, ending with the athlete's today.

    Today is the athlete's own, in their zone, because it decides which week and which day are
    over -- the same rule the Recovery, Body weight and Nutrition screens follow.
    """
    try:
        answer = charts.series(
            database,
            metric,
            range_=range_,
            sport=sport or None,
            today=local_today(settings.timezone),
        )
    except charts.ChartError as error:
        raise _fail(error) from None
    return ChartSeries(**answer)


@router.get("/layouts", summary="Saved layouts, by name")
def read_layouts(database: DatabaseDep) -> ChartLayoutList:
    """Every layout, each read without trusting it: one that cannot be shown says why."""
    return ChartLayoutList(layouts=[ChartLayout(**row) for row in charts.list_layouts(database)])


@router.post("/layouts", status_code=201, summary="Save a new layout")
def create_layout(database: DatabaseDep, body: ChartLayoutWrite) -> ChartLayout:
    try:
        row = charts.create_layout(
            database, name=body.name, charts=[chart.model_dump() for chart in body.charts]
        )
    except charts.ChartError as error:
        raise _fail(error) from None
    return ChartLayout(**row)


@router.put("/layouts/{layout_id}", summary="Replace a layout's name and charts")
def update_layout(database: DatabaseDep, layout_id: int, body: ChartLayoutWrite) -> ChartLayout:
    try:
        row = charts.update_layout(
            database,
            layout_id,
            name=body.name,
            charts=[chart.model_dump() for chart in body.charts],
        )
    except charts.ChartError as error:
        raise _fail(error) from None
    return ChartLayout(**row)


@router.delete("/layouts/{layout_id}", status_code=204, summary="Delete a layout")
def delete_layout(database: DatabaseDep, layout_id: int) -> Response:
    try:
        charts.delete_layout(database, layout_id)
    except charts.ChartError as error:
        raise _fail(error) from None
    return Response(status_code=204)
