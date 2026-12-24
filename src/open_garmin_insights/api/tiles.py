"""``GET /api/tiles/{z}/{x}/{y}.png``: one map tile for the route map (ADR 0007).

Thin, as every router is: :mod:`open_garmin_insights.tiles` decides whether the tile comes from
the disk or the tile server, and offline mode is refused here before ``http.py`` is touched.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from starlette.responses import Response

from .. import tiles
from .deps import SettingsDep

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["tiles"])

#: How long the browser may reuse a tile without asking again. The disk cache below it keeps
#: what the tile server allows; this only spares the round trip to this computer.
BROWSER_CACHE = "private, max-age=86400"


@router.get(
    "/tiles/{z}/{x}/{y}.png",
    summary="One map tile, from the disk or fetched once from the tile server",
    responses={200: {"content": {"image/png": {}}}},
)
async def tile(z: int, x: int, y: int, request: Request, settings: SettingsDep) -> Response:
    """Only the tile asked for, never its neighbours. Offline, only a tile already on disk.

    Codes: ``tile_out_of_range`` (404) for a tile that does not exist, ``tiles_offline`` (409)
    for one not on disk while offline, ``tiles_unreachable`` (502) when the tile server did not
    give it and no copy is on disk.
    """
    client = None if settings.offline else getattr(request.app.state, "http_client", None)
    try:
        found = await run_in_threadpool(tiles.get_tile, client, z, x, y, offline=settings.offline)
    except tiles.TileError as error:
        status = {"tile_out_of_range": 404, "tiles_offline": 409}.get(error.code, 502)
        raise HTTPException(status_code=status, detail=error.code) from None
    return Response(
        content=found.body,
        media_type="image/png",
        headers={"Cache-Control": BROWSER_CACHE, "X-Tile-Cache": "hit" if found.cached else "miss"},
    )
