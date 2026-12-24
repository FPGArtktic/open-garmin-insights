"""Keywords for the map tile suite: the real endpoint and the real module, a scripted tile server.

The application under test is the real one, built in this process; only its outbound client is
swapped for one whose transport is a script, so the User-Agent, the offline guard and the headers
are the ones a user's computer sends. Every request the script receives is recorded, because most
of what the tile policy asks is about what is *not* sent.

No assertions here: each keyword returns plain data and the suite decides.
"""

from __future__ import annotations

import os
import shutil
import struct
import tempfile
import time
import zlib
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

from open_garmin_insights import tiles
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.http import HttpClient

BASE_URL = "http://127.0.0.1"
TILE_URL = "https://tiles.example.test/{z}/{x}/{y}.png"


def a_tile(shade: int = 200) -> bytes:
    """A real, tiny PNG: one pixel of grey *shade*, so two tiles can be told apart by bytes."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    return (
        tiles.PNG_MAGIC
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes((0, int(shade)))))
        + chunk(b"IEND", b"")
    )


class OgiTiles:
    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._folder = Path(tempfile.mkdtemp(prefix="ogi-tiles-"))
        self._requests: list[dict[str, Any]] = []
        self._answer: dict[str, Any] = {"status": 200, "body": a_tile(), "headers": {}}
        self._client: TestClient | None = None
        self._database: Database | None = None
        self._environment_before: dict[str, str | None] | None = None
        self._now: float | None = None

    def _take_over_the_environment(self) -> None:
        """Point tiles at the scripted server and the cache into this test's own folder.

        Its own data folder even under the suite-wide one, so a suite run on its own, without
        `__init__.robot`, never reads or clears the tiles of the developer's own map.
        """
        if self._environment_before is not None:
            return
        self._environment_before = {
            name: os.environ.get(name) for name in ("OGI_TILE_URL", "OGI_DATA_DIR")
        }
        os.environ["OGI_TILE_URL"] = TILE_URL
        os.environ["OGI_DATA_DIR"] = str(self._folder / "data")
        tiles.reset_backoff()

    # -- the scripted tile server -------------------------------------------------------------

    def _handler(self, request: httpx.Request) -> httpx.Response:
        self._requests.append(
            {
                "url": str(request.url),
                "user_agent": request.headers.get("user-agent", ""),
                "referer": request.headers.get("referer"),
                "cache_control": request.headers.get("cache-control"),
                "pragma": request.headers.get("pragma"),
                "if_none_match": request.headers.get("if-none-match"),
                "if_modified_since": request.headers.get("if-modified-since"),
            }
        )
        answer = self._answer
        if answer.get("fail"):
            raise httpx.ConnectError("the tile server did not answer", request=request)
        return httpx.Response(
            int(answer["status"]), content=answer["body"], headers=answer["headers"]
        )

    def the_tile_server_answers(
        self,
        status: Any = 200,
        shade: Any = 200,
        body: str | None = None,
        **headers: str,
    ) -> None:
        """What the tile server answers from now on: a tile of *shade*, or *body* as text.

        Headers are given as keyword arguments with underscores, ``cache_control=max-age=60``.
        """
        content = body.encode("utf-8") if body is not None else a_tile(int(shade))
        self._answer = {
            "status": int(status),
            "body": content if int(status) == 200 else (body or "").encode("utf-8"),
            "headers": {name.replace("_", "-"): value for name, value in headers.items()},
        }

    def the_tile_server_does_not_answer(self) -> None:
        self._answer = {"fail": True}

    def requests_received(self) -> list[dict[str, Any]]:
        """Every request the tile server received, oldest first."""
        return list(self._requests)

    def forget_the_requests(self) -> None:
        self._requests.clear()

    def the_tile_of_shade(self, shade: Any) -> bytes:
        return a_tile(int(shade))

    # -- the application ----------------------------------------------------------------------

    def open_the_application(self, offline: bool = False) -> None:
        """The real application, its outbound client running over the scripted tile server."""
        self._take_over_the_environment()
        self._database = initialise(None)
        app = create_app(self._database, Settings(offline=bool(offline)))
        app.state.http_client = HttpClient(
            offline=bool(offline), transport=httpx.MockTransport(self._handler)
        )
        self._client = TestClient(app, base_url=BASE_URL)
        self._client.__enter__()

    def ask_for_a_tile(self, z: Any, x: Any, y: Any) -> dict[str, Any]:
        """``GET /api/tiles/z/x/y.png`` as the map asks for it."""
        assert self._client is not None, "open the application first"
        response = self._client.get(f"/api/tiles/{z}/{x}/{y}.png")
        try:
            detail = response.json().get("code") if response.status_code != 200 else None
        except ValueError:
            detail = None
        return {
            "status": response.status_code,
            "content_type": response.headers.get("content-type", ""),
            "body": response.content,
            "cache": response.headers.get("x-tile-cache"),
            "detail": detail,
        }

    def tiles_kept_on_disk(self) -> list[str]:
        """The tiles in the cache folder, as ``z/x/y.png``, and nothing else."""
        root = tiles.cache_root()
        if not root.exists():
            return []
        return sorted(
            path.relative_to(root).as_posix()
            for path in root.rglob("*.png")
            if not path.name.startswith(".")
        )

    def temporary_files_left_in_the_cache(self) -> list[str]:
        root = tiles.cache_root()
        if not root.exists():
            return []
        return sorted(path.name for path in root.rglob("*.tmp"))

    # -- the module, with a clock -------------------------------------------------------------

    def get_a_tile_at(
        self, z: Any, x: Any, y: Any, seconds_from_now: Any = 0, offline: bool = False
    ) -> dict[str, Any]:
        """``tiles.get_tile`` called directly, with the clock moved *seconds_from_now*.

        For freshness and back-off, which the endpoint cannot be asked to wait for.
        """
        self._take_over_the_environment()
        if self._now is None:
            self._now = time.time()
        client = HttpClient(offline=bool(offline), transport=httpx.MockTransport(self._handler))
        try:
            found = tiles.get_tile(
                None if offline else client,
                int(z),
                int(x),
                int(y),
                offline=bool(offline),
                root=self._folder / "direct",
                now=self._now + float(seconds_from_now),
            )
        except tiles.TileError as error:
            return {"code": error.code, "body": None, "cached": None}
        finally:
            client.close()
        return {"code": None, "body": found.body, "cached": found.cached}

    def default_freshness_seconds(self) -> int:
        return tiles.DEFAULT_FRESH_S

    def back_off_seconds(self) -> int:
        return tiles.BACKOFF_S

    # -- cleaning up --------------------------------------------------------------------------

    def close_everything(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None
        for name, value in (self._environment_before or {}).items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        self._environment_before = None
        self._now = None
        tiles.reset_backoff()
        # Only this test's own folder, never wherever the cache root points now.
        shutil.rmtree(self._folder, ignore_errors=True)
