"""Process entry point: configuration, database, HTTP API, MCP endpoint and the web server.

``main()`` is what ``open-garmin-insights`` on the command line and the one-file executable both
run. It binds to loopback only, which is a hard constraint: there is no authentication layer, so
the server must never be reachable from the network.

Describes: this module. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import logging
import logging.handlers
import os
import re
import socket
import sys
import threading
import webbrowser
from collections.abc import AsyncIterator
from importlib import resources
from pathlib import Path
from types import FrameType
from typing import Any

import duckdb
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.staticfiles import StaticFiles

from . import APP_NAME, SCHEMA_VERSION, __version__, folders, instance
from .api import (
    activities_router,
    api_router,
    assistant_router,
    backup_router,
    balance_router,
    catalogue_router,
    charts_router,
    export_router,
    fasting_router,
    garmin_router,
    nutrition_router,
    photo_router,
    recovery_router,
    tiles_router,
    weight_router,
)
from .api.deps import look_for_a_backup_from_elsewhere
from .api.garmin import begin_sync, next_due
from .cloud import synchronised_folder
from .config import (
    HOST,
    Settings,
    data_dir,
    database_path,
    ensure_directories,
    load_settings,
    log_path,
)
from .db import Database, DatabaseError, initialise
from .garmin import auth as garmin_auth
from .garmin.schedule import FIRST_DELAY, SyncSchedule
from .guard import LoopbackOnly
from .http import HttpClient
from .jobs import JobBoard
from .mcp_server import create_mcp_server
from .nutrition import RateLimiter, off_import
from .schedule import ScheduleStatus, scheduled_backups

logger = logging.getLogger(__name__)

#: How many ports to try after the configured one before giving up.
PORT_SEARCH_ATTEMPTS = 50


# ---------------------------------------------------------------------------
# Static frontend
# ---------------------------------------------------------------------------


def static_dir() -> Path | None:
    """Locate the built frontend.

    Resolved through :mod:`importlib.resources` rather than from ``__file__`` so it is also found
    inside a PyInstaller one-file build, where the package is unpacked to a temporary directory.
    Returns ``None`` before the frontend has been built, which is normal during backend work.
    """
    try:
        root = resources.files("open_garmin_insights") / "static"
    except (ModuleNotFoundError, TypeError):  # pragma: no cover - defensive
        return None
    candidate = Path(str(root))
    return candidate if candidate.is_dir() else None


class McpPathNormaliser:
    """Let ``/mcp`` be answered directly instead of redirected to ``/mcp/``.

    A mounted sub-application is a directory to Starlette's router, so a request to ``/mcp``
    produces a 307 to ``/mcp/`` before the sub-application is ever reached. Clients are handed the
    ``/mcp`` address, and one that does not follow a redirect on POST would fail, so the path is
    rewritten here at the outer edge and routed internally.

    Pure ASGI on purpose: the MCP transport streams server-sent events, which a
    request/response middleware would buffer.
    """

    def __init__(self, app: Any, path: str = "/mcp") -> None:
        self.app = app
        self.path = path
        self.target = path + "/"

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope.get("type") == "http" and scope.get("path") == self.path:
            scope = {**scope, "path": self.target, "raw_path": self.target.encode()}
        await self.app(scope, receive, send)


class SpaStaticFiles(StaticFiles):
    """Serve the built frontend and fall back to ``index.html`` for client-side routes.

    Not under ``guide/``: those are files, and a chapter that is not there has to be a 404. With
    the fallback it was ``index.html`` with a 200, and the Help screen would have rendered the
    application's own page source as a chapter of the guide.
    """

    async def get_response(self, path: str, scope: dict) -> object:  # type: ignore[override]
        try:
            return await super().get_response(path, scope)  # type: ignore[arg-type]
        except StarletteHTTPException as exc:
            if exc.status_code != 404 or path.replace("\\", "/").startswith("guide/"):
                raise
            index = Path(str(self.directory)) / "index.html"
            if index.is_file():
                return FileResponse(index)
            raise


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------


#: An error code, as a router raises it: lower case, underscores, no spaces. Starlette's own
#: detail for a status it raised itself ("Not Found") never matches, so it still falls back.
_CODE = re.compile(r"^[a-z][a-z0-9_]{2,40}$")


def create_app(database: Database, settings: Settings) -> FastAPI:
    """Assemble the FastAPI application around an already-open database."""
    # The app is read at every tool call, not now: its settings are replaced on every change.
    mcp_server = create_mcp_server(database, lambda: app.state)
    # Build the MCP sub-application first: its session manager only exists afterwards.
    mcp_app = mcp_server.streamable_http_app(streamable_http_path="/", host=HOST)

    @contextlib.asynccontextmanager
    async def lifespan(running: FastAPI) -> AsyncIterator[None]:
        # Mounting a sub-application does not run its lifespan, so the MCP session manager is
        # started here by hand. Without this every /mcp request fails.
        jobs: JobBoard = running.state.jobs
        jobs.attach(asyncio.get_running_loop())
        async with mcp_server.session_manager.run():
            logger.info("MCP endpoint ready at /mcp")
            # The backup schedule, which is a task only when one is configured: "off" starts
            # nothing at all rather than a task that wakes up to find nothing to do.
            #
            # The settings are passed as a **getter**, not as the object: `set_settings` replaces
            # the object on every change, and a task holding the old one would keep the old folder,
            # the old interval and the old answer to "is a schedule configured at all".
            async with scheduled_backups(
                database,
                lambda: running.state.settings,
                running.state.schedule,
                after_run=lambda: _offer_again(running),
                arrived_now=lambda: running.state.arrived,
            ) as schedule:
                # So that changing a setting, or storing the backup password, reaches a task that
                # may be asleep for a week.
                running.state.schedule_runner = schedule
                # Garmin sync by itself: shortly after start-up, then every few hours. A task
                # that only sleeps in offline mode, without a login and after a refused one.
                garmin_schedule = SyncSchedule(
                    due=lambda: next_due(running),
                    start=lambda: begin_sync(running),
                    until_idle=lambda: _until_idle(jobs),
                    first_delay=running.state.garmin_first_delay,
                )
                await garmin_schedule.start()
                running.state.garmin_schedule = garmin_schedule
                try:
                    yield
                finally:
                    await garmin_schedule.stop()
                    # A job still running at shutdown is cancelled and waited for: the database
                    # is closed as soon as the server returns, and a worker writing to it then
                    # would fail halfway. Under uvicorn `stop_all` has already run, from the exit
                    # handler (see `main`); here it covers every other way of stopping.
                    jobs.stop_all()
                    await jobs.wait_for_workers()

    async def _until_idle(jobs: JobBoard) -> None:
        async for _ in jobs.events():
            pass

    def _offer_again(running: FastAPI) -> None:
        """Recompute the "a backup arrived from another computer" offer after a scheduled write.

        Measured: a foreign `…-latest.ogibackup` is **promoted to `…-last-week`** by the rotation
        and its contents survive -- but the offer went on naming `latest`, which by then held this
        computer's own backup. The notice would have been a lie, and the file it pointed at would
        have been restored in place of the one the user agreed to.
        """
        running.state.arrived = look_for_a_backup_from_elsewhere(database, running.state.settings)

    app = FastAPI(
        title="Open Garmin Insights",
        version=__version__,
        summary="Self-hosted training and nutrition insights from your own Garmin data.",
        lifespan=lifespan,
        # No interactive documentation page. FastAPI's Swagger UI loads its CSS and
        # JavaScript from cdn.jsdelivr.net and its favicon from fastapi.tiangolo.com,
        # which breaks the rule that nothing is loaded from a CDN. Worse, those are
        # the browser's own requests, so the offline guard in http.py cannot stop
        # them: an offline user opening the page would still reach the internet.
        # The schema itself is served from this process and is enough.
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )

    # Another site open in the same browser is kept out before any router runs (ADR 0029).
    app.add_middleware(LoopbackOnly)

    app.state.database = database
    app.state.settings = settings
    # How the Quit action stops the server. Set by `main` once the server exists; left empty here,
    # so an application built for a test client, which has no server to stop, refuses to quit
    # rather than pretending it did.
    app.state.quit = None
    # Once, here, rather than on every request: the question is "did something arrive while this
    # computer was off", which is a question about starting up. It also keeps `/api/meta` free of
    # a folder scan, and that endpoint is on the path to the first paint of every screen.
    app.state.arrived = look_for_a_backup_from_elsewhere(database, settings)
    app.state.schedule = ScheduleStatus(schedule=settings.backup_schedule)
    app.state.http_client = HttpClient(offline=settings.offline)
    # One limiter for the whole process, because Open Food Facts counts per IP address and this
    # application is one address. Built here rather than per request, which would never limit
    # anything.
    app.state.off_limiter = RateLimiter()
    app.state.mcp_server = mcp_server
    # Work that outlives a request: importing an Open Food Facts dump, and later Garmin sync.
    app.state.jobs = JobBoard()
    # How many rows of a dump are read per statement. A setting only so that the test suite can
    # make a 41-row file report several slices; the application never changes it.
    app.state.catalogue_chunk_rows = off_import.CHUNK_ROWS
    # A sign-in waiting for its second factor, in memory and nowhere else (ADR 0020).
    app.state.garmin_logins = garmin_auth.Logins()
    # What builds the Garmin client: the library, unless the test suite puts its fake here. The
    # schedule's first wait is here for the same reason, so a suite can hold it off.
    app.state.garmin_factory = None
    # How a folder is shown to the user. A test client replaces it, so the suite never opens a
    # file manager on the machine it runs on.
    app.state.open_folder = folders.open_in_file_manager
    app.state.garmin_first_delay = FIRST_DELAY

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> Response:
        """Return an error code for the API, and the normal response for everything else.

        Re-raising from inside a handler surfaces as a 500, so a non-API path gets the plain
        response Starlette would have produced. Starlette 1.10 exposes no standalone default
        handler to delegate to (the default lives on ExceptionMiddleware), so its two-line
        behaviour is reproduced here.
        """
        if not request.url.path.startswith("/api/"):
            if exc.status_code in {204, 304}:
                return Response(status_code=exc.status_code, headers=exc.headers)
            return PlainTextResponse(exc.detail, status_code=exc.status_code, headers=exc.headers)
        # A router that already raised a code uses it. Without this every 400 collapses into
        # "bad_request", and the frontend cannot tell "you have not acknowledged the warning"
        # from "there is no such table" — two errors that need different words on screen.
        detail = exc.detail if isinstance(exc.detail, str) else ""
        if _CODE.match(detail):
            return JSONResponse({"code": detail}, status_code=exc.status_code)
        code = {400: "bad_request", 404: "not_found", 409: "conflict", 422: "invalid"}.get(
            exc.status_code, "error"
        )
        return JSONResponse({"code": code}, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> Response:
        """A body that does not fit the schema is still an API error, so it still gets a code.

        FastAPI's own answer is a list of pydantic errors under `detail`, which the frontend
        would try to render as a sentence and show as `error.[object Object]`. So the client is
        told `invalid`, and what was wrong is logged for a developer instead.

        **Only the kind of error and where it was, never the value.** A pydantic error carries
        `input`, and for a missing field that `input` is the *whole body*: a request to
        `/api/backup/restore` without `filename` therefore put the backup password into the log
        in clear, and on Windows the log file is the only place a user can read anything, because
        that build has no console. `ctx` goes for the same reason -- a validator may put the
        value it rejected in there. `msg` is dropped too: it is a sentence generated from the
        rule, and a custom validator is free to quote the value inside it.
        """
        where = [
            {"type": error["type"], "loc": ".".join(str(part) for part in error["loc"])}
            for error in exc.errors()
        ]
        logger.info("rejected a request body for %s: %s", request.url.path, where)
        return JSONResponse({"code": "invalid"}, status_code=422)

    app.include_router(api_router)
    app.include_router(activities_router)
    app.include_router(export_router)
    app.include_router(backup_router)
    app.include_router(catalogue_router)
    app.include_router(garmin_router)
    app.include_router(recovery_router)
    app.include_router(nutrition_router)
    app.include_router(photo_router)
    app.include_router(balance_router)
    app.include_router(assistant_router)
    app.include_router(weight_router)
    app.include_router(fasting_router)
    app.include_router(charts_router)
    app.include_router(tiles_router)

    @app.api_route(
        "/api/{rest:path}",
        methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        include_in_schema=False,
    )
    async def unknown_api_path(rest: str) -> JSONResponse:
        """Answer an unmatched /api path with the API's error shape.

        Registered after every real route and before the frontend mount. Without it the
        single-page fallback below would answer /api/typo with index.html and a 200, so a client
        asking for JSON would get a web page and no indication that it had gone wrong.
        """
        return JSONResponse({"code": "not_found"}, status_code=404)

    app.mount("/mcp", mcp_app)
    # Added last, so it wraps everything and runs before routing.
    app.add_middleware(McpPathNormaliser)

    frontend = static_dir()
    if frontend is not None:
        app.mount("/", SpaStaticFiles(directory=frontend, html=True), name="frontend")
        logger.info("serving the frontend from %s", frontend)
    else:

        @app.get("/", include_in_schema=False)
        def frontend_missing() -> JSONResponse:
            return JSONResponse(
                {
                    "code": "frontend_not_built",
                    "detail": {
                        "build": "npm --prefix frontend install && npm --prefix frontend run build"
                    },
                },
                status_code=503,
            )

        logger.warning("the frontend is not built; only /api and /mcp are served")

    return app


# ---------------------------------------------------------------------------
# Runtime helpers
# ---------------------------------------------------------------------------


def find_free_port(preferred: int, host: str = HOST, attempts: int = PORT_SEARCH_ATTEMPTS) -> int:
    """Return *preferred*, or the next free port after it."""
    for port in range(preferred, preferred + attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            try:
                probe.bind((host, port))
            except OSError:
                continue
            return port
    raise RuntimeError(f"no free port between {preferred} and {preferred + attempts - 1} on {host}")


def configure_logging(verbose: bool = False) -> None:
    """Log to a rotating file in the data directory and, when there is one, to the console.

    The Windows build has no console window, so the file is the only record there.
    """
    level = logging.DEBUG if verbose else logging.INFO
    root = logging.getLogger()
    root.setLevel(level)
    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")

    target = log_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.RotatingFileHandler(
        target, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    if sys.stderr is not None:
        stream = logging.StreamHandler(sys.stderr)
        stream.setFormatter(formatter)
        root.addHandler(stream)


def open_browser_later(url: str, delay: float = 1.0) -> None:
    """Open the UI once the server has had a moment to start listening."""

    def _open() -> None:
        with contextlib.suppress(Exception):
            webbrowser.open(url)

    threading.Timer(delay, _open).start()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=APP_NAME,
        description="Self-hosted training and nutrition insights from your own Garmin data.",
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument(
        "--offline",
        action="store_true",
        help="run fully offline: no outbound connection is made or allowed",
    )
    parser.add_argument("--port", type=int, default=None, help="port to listen on (loopback only)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser on start")
    parser.add_argument("--verbose", action="store_true", help="debug logging")
    return parser.parse_args(argv)


def restore_library_path(environ: dict[str, str] | os._Environ[str] = os.environ) -> None:
    """Give the programs this one starts the system's libraries rather than the bundle's.

    The one-file executable's bootloader puts its own unpacked folder at the front of
    ``LD_LIBRARY_PATH`` and keeps the value it found in ``LD_LIBRARY_PATH_ORIG``, or keeps nothing
    when there was none (PyInstaller, "Launching External Programs from the Frozen Application").
    Everything this process starts inherits that -- the browser opened at start, ``xdg-open``
    behind **Open folder** -- and a system program that picks up the bundle's copy of a library
    instead of its own can fail to start, with nothing on the screen to say why.

    This process is not affected: the dynamic loader reads the variable once, when the process
    starts, and a library loaded later is still found. Measured, not assumed: a library reachable
    only through the variable still loaded after the variable was removed from ``os.environ``, and
    a child started afterwards saw it unset. Run from source there is no bootloader, and a path
    the user set is theirs, so nothing is changed.
    """
    if not getattr(sys, "frozen", False):
        return
    original = environ.get("LD_LIBRARY_PATH_ORIG")
    if original is not None:
        environ["LD_LIBRARY_PATH"] = original
    else:
        environ.pop("LD_LIBRARY_PATH", None)


def main(argv: list[str] | None = None) -> int:
    """Start the application. Returns a process exit code."""
    restore_library_path()
    args = parse_args(argv)
    ensure_directories()
    configure_logging(args.verbose)

    # The live database must never sit in a folder a sync client mirrors: the client can upload
    # it mid-write, or hold a lock on it, and DuckDB's single-writer file is exactly the kind of
    # file that corrupts under either. Refusing is harsher than warning, and deliberately so --
    # the alternative is a database that works until the day it does not.
    synced = synchronised_folder(data_dir())
    if synced is not None:
        logger.error(
            "the application's data folder is inside %s (%s), and a sync client can upload or "
            "lock the database while it is being written. Move the data folder, or set "
            "OGI_DATA_DIR to one outside %s, and start again. Backups may live in a "
            "synchronised folder; the live database may not.",
            synced.service,
            synced.evidence,
            synced.root,
        )
        return 2

    settings = load_settings()
    if args.offline:
        settings = settings.with_values(offline=True)
    if args.port is not None:
        settings = settings.with_values(port=args.port)
    if args.no_browser:
        settings = settings.with_values(open_browser=False)

    # Runtime overrides stay in memory. Persisting them would make --offline sticky across
    # restarts and would let a one-off busy port move the MCP address the user pasted into a
    # client. Only a change made in Settings is written to disk.
    port = find_free_port(settings.port)
    if port != settings.port:
        logger.info("port %s is busy; using %s for this run", settings.port, port)
        settings = settings.with_values(port=port)

    logger.info(
        "%s %s starting (schema %s, offline=%s)",
        APP_NAME,
        __version__,
        SCHEMA_VERSION,
        settings.offline,
    )

    try:
        database = initialise(database_path(), language=settings.language, settings=settings)
    except DatabaseError as error:
        # A schema from a newer build, or a migration whose backup could not be written. Both
        # leave the database untouched and both are the user's to fix, so this is a message and
        # an exit code rather than a traceback — on Windows there is no console to read one in.
        logger.error("%s", error)
        return 2
    except duckdb.IOException as error:
        # Most often the file is held by a copy of this application already running -- started
        # twice, which on the windowless Windows build is the natural thing to do. Open that one.
        url = instance.find_running()
        if url is None:
            logger.error("%s", instance.taken_message(error))
            return 2
        logger.info("%s", instance.already_running_message(url))
        if settings.open_browser:
            with contextlib.suppress(Exception):
                webbrowser.open(url)
        return 0
    app = create_app(database, settings)

    url = f"http://{HOST}:{port}/"
    if settings.open_browser:
        open_browser_later(url)
    logger.info("listening on %s", url)

    server = build_server(app, port)
    app.state.quit = server.request_exit
    # So a second start finds this one instead of failing on the database's lock.
    instance.announce(port)
    try:
        server.run()
    finally:
        instance.withdraw()
        database.close()
    return 0


def build_server(app: FastAPI, port: int) -> Any:
    """The uvicorn server for *app*, which ends every job's stream before it waits to stop.

    Measured on uvicorn 0.58: on Ctrl+C it waits for every open connection to close **before** it
    runs the application's shutdown. The progress stream of a running import stays open until the
    import ends, so without this the shutdown that would cancel the import was never reached and
    the process waited for the whole dump. The exit handler therefore cancels jobs and ends their
    streams itself, ahead of that wait.

    There is deliberately no ``timeout_graceful_shutdown``. A first version set 5 s as a backstop
    for connections that stay open, and measured on 2026-12-22 it never fired: with an MCP
    client's stream held open, Ctrl+C exited in 0.65 s with or without it, because the SDK's
    ``sse-starlette`` ends those streams on the same signal; with an import of 4.6 million rows
    running and its stream open, the exit took 0.22 s. What a timeout would do -- reasoned, not
    measured -- is abandon an ordinary request still working after it, a manual backup of a large
    database say, and ``main`` closes the database as soon as the server returns, under that
    request's thread. Waiting for it is the right answer.
    """
    import uvicorn

    jobs: JobBoard = app.state.jobs

    class Server(uvicorn.Server):
        def handle_exit(self, sig: int, frame: FrameType | None) -> None:
            jobs.stop_all_soon()
            super().handle_exit(sig, frame)

        def request_exit(self) -> None:
            """Stop as Ctrl+C would, for the Quit action, without pretending to be a signal.

            Not ``handle_exit``: uvicorn 0.58 records the signal it was handed and raises it again
            once the server has stopped, so a quit dressed as SIGTERM would end the process *by*
            SIGTERM -- a nonzero exit code for a stop the user asked for. Setting the flag is what
            ``handle_exit`` does for a first Ctrl+C anyway; the main loop polls it.
            """
            jobs.stop_all_soon()
            self.should_exit = True

    config = uvicorn.Config(
        app,
        host=HOST,
        port=port,
        log_config=None,
        access_log=False,
    )
    return Server(config)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
