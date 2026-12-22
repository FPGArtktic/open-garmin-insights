"""Keywords for the catalogue's HTTP endpoints and the job stream, through the real application.

Describes ``api/catalogue.py`` and ``jobs.py``. Builds its dumps with :class:`OgiOffImport`'s
writers, so the files are the same synthetic ones the importer's own suite reads.

A 40-row file imports in milliseconds, so a test that needs an import to be *running* -- to
cancel it, to be refused while it runs, to open the stream halfway -- would race it. The board is
therefore built with a gate: after every progress report the worker waits until the test lets it
go. Nothing here sleeps to make a race unlikely.

No assertions: every keyword returns plain data, and the suite decides what it should be.
"""

from __future__ import annotations

import json
import os
import signal
import threading
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from OgiOffImport import OgiOffImport

from open_garmin_insights.app import build_server, create_app
from open_garmin_insights.config import Settings, load_settings
from open_garmin_insights.jobs import Job, JobBoard, JobBusyError

BASE_URL = "http://127.0.0.1"
#: Long enough for any machine CI runs on; a test that waits this long has failed.
PATIENCE_S = 30.0


class OgiCatalogueApi(OgiOffImport):
    """The application around one in-memory database, with a gate on every job."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        super().__init__()
        self._app: Any = None
        self._client: TestClient | None = None
        self._gate = threading.Event()
        self._held = threading.Event()
        self._holding = False
        self._readers: list[threading.Thread] = []
        #: The variable as it was before a test pointed it elsewhere: unset is not "".
        self._downloads_saved = False
        self._downloads_before: str | None = None

    # -- lifecycle -------------------------------------------------------------------------

    def open_the_application(
        self, offline: Any = False, chunk_rows: Any = None, hold: Any = False
    ) -> None:
        """The real application. With *hold*, every job stops after each slice until let go."""
        app = create_app(self._db(), Settings(language="pl", offline=bool(offline)))
        self._holding = bool(hold)
        self._gate.clear()
        self._held.clear()
        app.state.jobs = JobBoard(after_progress=self._wait_at_the_gate)
        if chunk_rows is not None:
            app.state.catalogue_chunk_rows = int(chunk_rows)
        client = TestClient(app, base_url=BASE_URL)
        client.__enter__()
        self._app = app
        self._client = client

    def _wait_at_the_gate(self, job: Job) -> None:
        if not self._holding:
            return
        self._held.set()
        deadline = time.monotonic() + PATIENCE_S
        # Waits in short steps only so that a job the application has cancelled -- at shutdown,
        # say -- is not kept waiting for the test to remember to let it go.
        while not self._gate.wait(0.02):
            if job.cancel_requested or time.monotonic() > deadline:
                return

    def close_the_application(self) -> dict[str, Any]:
        """Stop it as the server would: cancel jobs, wait for their threads, run its shutdown.

        Returns what became of the last import and whether its thread was still alive after.
        """
        client, self._client = self._client, None
        if client is not None:
            client.__exit__(None, None, None)
        board: JobBoard | None = None if self._app is None else self._app.state.jobs
        latest = None if board is None else board.latest("catalogue_import")
        alive = board is not None and any(
            job.thread is not None and job.thread.is_alive() for job in board._jobs.values()
        )
        return {
            "state": None if latest is None else latest.state,
            "code": None if latest is None else latest.code,
            "thread_alive": alive,
        }

    # -- the Downloads folder ---------------------------------------------------------------

    def a_downloads_folder_holding(self, *names: str) -> str:
        """A Downloads folder of this test's own, holding *names* oldest first.

        Each name is written one second newer than the one before, so "newest first" is decided
        by the files and not by the order a directory listing happens to return. A name ending
        in ``/`` is made a folder, which must never be offered as a file.
        """
        folder = self._folder() / "downloads"
        folder.mkdir(exist_ok=True)
        start = time.time() - 3600
        for index, name in enumerate(names):
            path = folder / name.rstrip("/")
            if name.endswith("/"):
                path.mkdir(exist_ok=True)
            else:
                path.write_bytes(b"PAR1")
            os.utime(path, (start + index, start + index))
        if not self._downloads_saved:
            self._downloads_saved = True
            self._downloads_before = os.environ.get("OGI_DOWNLOADS_DIR")
        os.environ["OGI_DOWNLOADS_DIR"] = str(folder)
        return str(folder)

    def the_file_names(self, paths: list[str]) -> list[str]:
        return [Path(path).name for path in paths]

    def the_remembered_catalogue_file(self) -> str:
        """What the settings file on disk says, which is what the next start will offer."""
        return load_settings().catalogue_file

    def close_everything(self) -> None:
        if self._downloads_saved:
            if self._downloads_before is None:
                os.environ.pop("OGI_DOWNLOADS_DIR", None)
            else:
                os.environ["OGI_DOWNLOADS_DIR"] = self._downloads_before
            self._downloads_saved = False
        # Let any held job go first, so shutting down never waits on the gate.
        self._gate.set()
        self.close_the_application()
        for reader in self._readers:
            reader.join(PATIENCE_S)
        super().close_everything()

    # -- the gate --------------------------------------------------------------------------

    def wait_until_the_import_is_held(self) -> bool:
        """True once the running job has stopped at the gate; False if it never got there."""
        return self._held.wait(PATIENCE_S)

    def let_the_import_go(self) -> None:
        self._holding = False
        self._gate.set()

    def wait_for_every_job(self) -> bool:
        """Join every worker thread. True if all of them ended within the test's patience."""
        board: JobBoard = self._app.state.jobs
        for job in list(board._jobs.values()):
            if job.thread is not None:
                job.thread.join(PATIENCE_S)
                if job.thread.is_alive():
                    return False
        return True

    # -- HTTP ------------------------------------------------------------------------------

    def _http(self) -> TestClient:
        assert self._client is not None, "open the application first"
        return self._client

    @staticmethod
    def _answer(response: Any) -> dict[str, Any]:
        body: Any = None
        if response.content:
            try:
                body = response.json()
            except ValueError:
                body = response.text
        return {"status": response.status_code, "body": body}

    def get_json(self, path: str) -> dict[str, Any]:
        return self._answer(self._http().get(path))

    def post_json(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        return self._answer(self._http().post(path, json=body))

    def delete(self, path: str) -> dict[str, Any]:
        return self._answer(self._http().delete(path))

    def start_importing(self, path: str) -> dict[str, Any]:
        return self.post_json("/api/catalogue/import", {"path": path})

    # -- the stream ------------------------------------------------------------------------

    def _read_stream(self, into: dict[str, Any]) -> None:
        try:
            with self._http().stream("GET", "/api/jobs/events") as response:
                into["status"] = response.status_code
                into["content_type"] = response.headers.get("content-type", "")
                event = "message"
                for line in response.iter_lines():
                    if line.startswith("event: "):
                        event = line[len("event: ") :]
                    elif line.startswith("data: "):
                        into["events"].append(
                            {"event": event, "data": json.loads(line[len("data: ") :])}
                        )
                        event = "message"
                        if into.get("first") is not None:
                            into["first"].set()
            into["ended"] = True
        except Exception as error:  # noqa: BLE001 - reported, never swallowed: the suite asserts on it
            into["error"] = f"{type(error).__name__}: {error}"
        finally:
            if into.get("first") is not None:
                into["first"].set()

    def read_the_job_stream(self) -> dict[str, Any]:
        """Open the stream and read it to its end. ``ended`` is false if it never ended."""
        into: dict[str, Any] = {"events": [], "ended": False, "error": ""}
        reader = threading.Thread(target=self._read_stream, args=(into,), daemon=True)
        reader.start()
        reader.join(PATIENCE_S)
        return into

    def open_the_job_stream(self) -> dict[str, Any]:
        """Open the stream in the background and return once its first event has arrived.

        The returned dictionary keeps filling while the stream stays open; `Wait For The Stream
        To End` waits for the rest.
        """
        into: dict[str, Any] = {
            "events": [],
            "ended": False,
            "error": "",
            "first": threading.Event(),
        }
        reader = threading.Thread(target=self._read_stream, args=(into,), daemon=True)
        reader.start()
        self._readers.append(reader)
        into["first"].wait(PATIENCE_S)
        into["thread"] = reader
        return into

    def wait_for_the_stream_to_end(self, stream: dict[str, Any]) -> dict[str, Any]:
        stream["thread"].join(PATIENCE_S)
        return {key: value for key, value in stream.items() if key in ("events", "ended", "error")}

    def the_events_named(self, stream: dict[str, Any], name: str) -> list[dict[str, Any]]:
        return [event["data"] for event in stream["events"] if event["event"] == name]

    # -- the board, below HTTP ---------------------------------------------------------------

    def stop_the_application_as_a_signal_would(self) -> None:
        """What Ctrl+C does: the uvicorn server's exit handler, on the server the application
        really builds.

        ``sse-starlette``, which the MCP SDK depends on, replaces ``uvicorn.Server.handle_exit``
        for the whole process and sets its own process-wide ``AppStatus.should_exit`` there, after
        which every MCP stream in the process ends at once. In a server that is the point; in a
        test process it broke every MCP test that ran after this one. So the flag is put back.
        """
        from sse_starlette.sse import AppStatus

        before = AppStatus.should_exit
        try:
            build_server(self._app, 0).handle_exit(signal.SIGINT, None)
        finally:
            AppStatus.should_exit = before

    def stop_every_job(self) -> None:
        self._app.state.jobs.stop_all()

    def start_an_import_while_the_board_is_held(self, path: str) -> dict[str, Any]:
        """An import asked for while something else -- a restore -- holds the board."""
        with self._app.state.jobs.holding("restore"):
            return self.start_importing(path)

    def hold_the_board_while_a_job_runs(self) -> str:
        """What a restore meets when an import is running: the holder it is refused for."""
        try:
            with self._app.state.jobs.holding("restore"):
                return "none"
        except JobBusyError as error:
            return error.holder

    def a_job_whose_interrupt_is_recorded(self) -> dict[str, Any]:
        """A job that registers a recording `interrupt`, then waits at the gate.

        Shows that a cancel reaches the statement running now, not only the next step.
        """
        calls: list[str] = []
        registered = threading.Event()

        def work(job: Job) -> dict[str, Any]:
            job.stop_with(lambda: calls.append("interrupt"))
            registered.set()
            job.progress(0, 1)
            return {}

        self._app.state.jobs.start("recorded", work)
        registered.wait(PATIENCE_S)
        return {"calls": calls}

    def cancel_the_job(self, kind: str) -> None:
        self._app.state.jobs.cancel(kind)

    def a_cancel_before_the_interrupt_is_registered(self) -> list[str]:
        """A cancel that lands before the job has said how to interrupt it is passed on."""
        calls: list[str] = []
        board = JobBoard()
        started = threading.Event()
        go = threading.Event()

        def work(job: Job) -> dict[str, Any]:
            started.set()
            go.wait(PATIENCE_S)
            job.stop_with(lambda: calls.append("interrupt"))
            return {}

        board.start("early", work)
        started.wait(PATIENCE_S)
        board.cancel("early")
        go.set()
        for job in board._jobs.values():
            if job.thread is not None:
                job.thread.join(PATIENCE_S)
        return calls
