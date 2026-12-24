"""Map tiles for the route map: fetched one at a time, through ``http.py``, and kept on disk.

The route map on an activity's screen draws its track over raster OpenStreetMap tiles
(ADR 0007). The browser never asks the tile server itself: it asks this application for
``/api/tiles/{z}/{x}/{y}.png``, and this module answers from the disk cache or fetches that one
tile through :mod:`open_garmin_insights.http`, so offline mode, the User-Agent and every outbound
rule hold in one place.

What the tile server's usage policy asks, and how it is met (read on 2026-12-24 from
https://operations.osmfoundation.org/policies/tiles/):

* **Only tiles somebody is looking at.** Nothing here fetches a tile it was not asked for: no
  prefetching, no neighbouring tiles, no other zoom levels, no "save for offline".
* **A distinct, stable User-Agent and no Referer.** The client's ``USER_AGENT`` names the
  application; ``httpx`` sends no Referer and this module adds none, nor any ``no-cache``.
* **Honour the caching headers.** A tile is kept for as long as ``Cache-Control: max-age`` or
  ``Expires`` allows, and for :data:`DEFAULT_FRESH_S` (seven days, the policy's minimum) when the
  answer carries neither. An expired tile is asked for again **conditionally**, with its
  ``ETag`` and ``Last-Modified``, so an unchanged tile costs a ``304`` and no body.
* **Back off when refused.** A ``403`` or ``429`` stops every fetch for :data:`BACKOFF_S`; the
  map shows the tiles it already has and the track regardless.

Offline, nothing is fetched at all, and the interface does not ask: it draws the track on a
plain background instead (ADR 0027). A tile already on disk is still served if something asks.

Describes: this module and ``GET /api/tiles/{z}/{x}/{y}.png`` in ``api/tiles.py``.
See ``docs/dev/api.md`` and ADR 0007.
"""

from __future__ import annotations

import contextlib
import email.utils
import json
import logging
import os
import re
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import httpx

from .config import data_dir
from .http import OfflineModeError

if TYPE_CHECKING:
    from .http import HttpClient

logger = logging.getLogger(__name__)

#: Where tiles come from. The policy asks that this not be hard-coded, so it can be changed
#: without a new release; ``OGI_TILE_URL`` overrides it, which is also how the test suite points
#: the map at a tile server on this computer instead of OpenStreetMap's.
DEFAULT_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

#: The deepest zoom the standard tiles are drawn at.
MAX_ZOOM = 19

#: How long a tile is kept when its answer says nothing about caching: the policy's minimum.
DEFAULT_FRESH_S = 7 * 24 * 3600

#: How long every fetch stops after the tile server refuses one with ``403`` or ``429``.
BACKOFF_S = 600

#: One tile, never more. A standard tile is a few tens of kilobytes; anything far larger is not
#: one, and is neither stored nor shown.
MAX_TILE_BYTES = 1024 * 1024

#: Short, so a tile server that has stopped answering ties up a worker for seconds, not minutes.
TIMEOUT = httpx.Timeout(10.0, connect=5.0)

#: At most this many tiles are fetched at once. The policy names no number; a map asks for a
#: screenful at a time, and this keeps a fast pan from becoming a burst.
MAX_PARALLEL = 4

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

#: The error codes, declared so the error-code test can see them.
TILE_CODES = ("tile_out_of_range", "tiles_offline", "tiles_unreachable")

_parallel = threading.BoundedSemaphore(MAX_PARALLEL)
_backoff_until = 0.0
_backoff_lock = threading.Lock()


class TileError(Exception):
    """A tile that cannot be given, with the code the interface translates."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class Tile:
    """A tile's bytes and whether they came from the disk rather than the tile server."""

    body: bytes
    cached: bool


def tile_url() -> str:
    """The tile address template, ``{z}``, ``{x}`` and ``{y}`` to be filled in."""
    return os.environ.get("OGI_TILE_URL") or DEFAULT_TILE_URL


def cache_root() -> Path:
    """Where tiles are kept: the application's own data folder, never Documents."""
    return data_dir() / "cache" / "tiles"


def check_tile(z: int, x: int, y: int) -> None:
    """Refuse a tile that does not exist, before anything is read or asked for."""
    if not 0 <= z <= MAX_ZOOM:
        raise TileError("tile_out_of_range")
    side = 1 << z
    if not (0 <= x < side and 0 <= y < side):
        raise TileError("tile_out_of_range")


def get_tile(
    http: HttpClient | None,
    z: int,
    x: int,
    y: int,
    *,
    offline: bool,
    root: Path | None = None,
    now: float | None = None,
) -> Tile:
    """The tile at *z*/*x*/*y*, from the disk when it is fresh, else from the tile server.

    Offline, only the disk is read: a tile that is not there is :data:`tiles_offline`, and the
    tile server is never asked. Online, a stale tile is asked for again conditionally; if that
    fails, the stale tile is served rather than nothing, because an old map under the track is
    better than a hole in it.
    """
    check_tile(z, x, y)
    folder = (root or cache_root()) / str(z) / str(x)
    image = folder / f"{y}.png"
    meta_path = folder / f"{y}.json"
    moment = time.time() if now is None else now
    stored = _read(image)
    meta = _read_meta(meta_path) if stored is not None else {}

    if stored is not None and (offline or float(meta.get("fresh_until", 0)) > moment):
        return Tile(stored, cached=True)
    if offline or http is None:
        if stored is not None:
            return Tile(stored, cached=True)
        raise TileError("tiles_offline")
    if _backing_off(moment):
        if stored is not None:
            return Tile(stored, cached=True)
        raise TileError("tiles_unreachable")

    headers: dict[str, str] = {}
    if stored is not None and meta.get("etag"):
        headers["If-None-Match"] = str(meta["etag"])
    if stored is not None and meta.get("last_modified"):
        headers["If-Modified-Since"] = str(meta["last_modified"])
    url = tile_url().format(z=z, x=x, y=y)
    try:
        with _parallel:
            response = http.get(url, headers=headers, timeout=TIMEOUT)
    except (httpx.HTTPError, OfflineModeError) as error:
        logger.info("tile %s/%s/%s: %s", z, x, y, error)
        if stored is not None:
            return Tile(stored, cached=True)
        raise TileError("tiles_unreachable") from None

    if response.status_code == 304 and stored is not None:
        _write_meta(meta_path, {**meta, "fresh_until": moment + _fresh_for(response, moment)})
        return Tile(stored, cached=True)
    if response.status_code in (403, 429):
        _back_off(moment)
    body = response.content
    if response.status_code != 200 or not body.startswith(PNG_MAGIC) or len(body) > MAX_TILE_BYTES:
        logger.info("tile %s/%s/%s: answered %s", z, x, y, response.status_code)
        if stored is not None:
            return Tile(stored, cached=True)
        raise TileError("tiles_unreachable")

    try:
        folder.mkdir(parents=True, exist_ok=True)
        _write_atomically(image, body)
    except OSError as error:  # a full or read-only disk: the map still gets its tile
        logger.info("could not keep tile %s/%s/%s: %s", z, x, y, error)
        return Tile(body, cached=False)
    _write_meta(
        meta_path,
        {
            "etag": response.headers.get("etag"),
            "last_modified": response.headers.get("last-modified"),
            "fresh_until": moment + _fresh_for(response, moment),
        },
    )
    return Tile(body, cached=False)


def _fresh_for(response: httpx.Response, now: float) -> float:
    """How many seconds the answer may be kept, from its own headers, else seven days.

    ``no-store`` and ``no-cache`` are honoured by keeping the tile but asking again next time,
    conditionally. ``max-age`` wins over ``Expires``, as HTTP says it does.
    """
    control = response.headers.get("cache-control", "").lower()
    if "no-store" in control or "no-cache" in control:
        return 0.0
    match = re.search(r"(?:^|[,\s])max-age\s*=\s*(\d+)", control)
    if match:
        return float(match.group(1))
    expires = response.headers.get("expires")
    if expires:
        with contextlib.suppress(TypeError, ValueError, IndexError, OverflowError):
            when = email.utils.parsedate_to_datetime(expires)
            if when is not None:
                return max(0.0, when.timestamp() - now)
    return float(DEFAULT_FRESH_S)


def _backing_off(now: float) -> bool:
    with _backoff_lock:
        return now < _backoff_until


def _back_off(now: float) -> None:
    global _backoff_until
    with _backoff_lock:
        _backoff_until = now + BACKOFF_S
    logger.warning("the tile server refused a tile; no tile is fetched for %s s", BACKOFF_S)


def reset_backoff() -> None:
    """Forget a refusal: for the test suite, which runs many refusals in one process."""
    global _backoff_until
    with _backoff_lock:
        _backoff_until = 0.0


def _read(path: Path) -> bytes | None:
    """The whole file, read now: on Windows an open file cannot be replaced under a reader."""
    try:
        return path.read_bytes()
    except OSError:
        return None


def _read_meta(path: Path) -> dict[str, object]:
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def _write_meta(path: Path, meta: dict[str, object]) -> None:
    try:
        _write_atomically(path, json.dumps(meta).encode("utf-8"))
    except OSError as error:  # a tile without its note is merely asked for again
        logger.info("could not note a tile's freshness: %s", error)


def _write_atomically(path: Path, content: bytes) -> None:
    """A unique temporary name in the same folder, then a rename: never a half-written tile.

    Unique per write because two requests for one tile can overlap, and a fixed temporary name
    would let the second rename find nothing.
    """
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(content)
        Path(temporary).replace(path)
    except OSError:
        with contextlib.suppress(OSError):
            Path(temporary).unlink()
        raise
