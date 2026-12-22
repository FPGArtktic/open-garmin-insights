"""Keywords for the Garmin endpoints and the sync schedule, through the real application.

Describes ``api/garmin.py`` and ``garmin/schedule.py``. The account is the scripted one of
:class:`OgiGarmin`, which this library extends; the application is built around the same
database and given ``FakeGarmin`` through ``app.state.garmin_factory``, the one seam it has for
that. Each test has a data directory of its own, so a token file written here can never be found
by another suite's application, whose schedule would then reach for the real library.

A job that must be seen *running* is held at a gate after each step, as the catalogue suite does.
Nothing sleeps to make a race unlikely. No assertions here.
"""

from __future__ import annotations

import datetime as dt
import io
import logging
import threading
import time
import zipfile
from pathlib import Path
from typing import Any

from fake_garmin import FakeGarmin
from fastapi.testclient import TestClient
from OgiGarmin import OgiGarmin

from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.garmin import sync
from open_garmin_insights.jobs import Job, JobBoard

BASE_URL = "http://127.0.0.1"
PATIENCE_S = 30.0


class _Records(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.lines.append(record.getMessage())
        except Exception:  # noqa: BLE001 - a record that cannot format is not a finding
            self.lines.append(str(record.msg))


class OgiGarminApi(OgiGarmin):
    """The application around a scripted Garmin account."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        super().__init__()
        self._app: Any = None
        self._client: TestClient | None = None
        self._gate = threading.Event()
        self._holding = False
        self._held = threading.Event()
        self._records = _Records()

    # -- lifecycle ---------------------------------------------------------------------------

    def open_the_garmin_application(
        self,
        offline: Any = False,
        first_delay_s: Any = 3600,
        hold: Any = False,
        signed_in: Any = False,
        days: Any = 0,
    ) -> None:
        """The real application. *first_delay_s* holds the schedule off.

        *signed_in* stores tokens before the application starts, as a previous session would
        have left them, and *days* scripts the account first: both have to be in place before
        the schedule's first look, which a keyword called after this one could lose the race to.
        """
        self.start_a_garmin_test()
        if int(days):
            self.the_account_has_data_for_the_last(int(days))
        if signed_in:
            self.sign_in("athlete@example.org", self._acc.password)
        app = create_app(self._db, Settings(offline=bool(offline)))
        app.state.garmin_factory = FakeGarmin
        app.state.garmin_first_delay = dt.timedelta(seconds=float(first_delay_s))
        self._holding = bool(hold)
        self._gate.clear()
        self._held.clear()
        app.state.jobs = JobBoard(after_progress=self._wait_at_the_gate)
        logging.getLogger().addHandler(self._records)
        logging.getLogger().setLevel(logging.DEBUG)
        client = TestClient(app, base_url=BASE_URL)
        client.__enter__()
        self._app = app
        self._client = client

    def close_the_garmin_application(self) -> None:
        self._gate.set()
        client, self._client = self._client, None
        if client is not None:
            client.__exit__(None, None, None)
        logging.getLogger().removeHandler(self._records)
        self.end_the_garmin_test()

    def _wait_at_the_gate(self, job: Job) -> None:
        if not self._holding or job.snapshot.done == 0:
            return
        self._held.set()
        deadline = time.monotonic() + PATIENCE_S
        while not self._gate.wait(0.02):
            if job.cancel_requested or time.monotonic() > deadline:
                return

    # -- requests ----------------------------------------------------------------------------

    @property
    def _http(self) -> TestClient:
        if self._client is None:
            raise RuntimeError("call 'Open The Garmin Application' first")
        return self._client

    def _answer(self, response: Any) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError:
            body = response.text
        return {"status": response.status_code, "body": body, "text": response.text}

    def get_path(self, path: str) -> dict[str, Any]:
        return self._answer(self._http.get(path))

    def get_garmin(self, path: str = "") -> dict[str, Any]:
        return self._answer(self._http.get(f"/api/garmin{path}"))

    def post_garmin(self, path: str, body: Any = None) -> dict[str, Any]:
        return self._answer(self._http.post(f"/api/garmin{path}", json=body))

    def sign_in_through_the_api(self, email: str, password: str) -> dict[str, Any]:
        return self.post_garmin("/login", {"email": email, "password": password})

    def send_the_code_through_the_api(self, login: str, code: str) -> dict[str, Any]:
        return self.post_garmin("/login/code", {"login": login, "code": code})

    def switch_offline_mode(self, value: Any) -> dict[str, Any]:
        """Through the settings endpoint, which is what tells a running sync and the schedule."""
        return self._answer(self._http.put("/api/settings", json={"offline": bool(value)}))

    def the_account_has_data_for_the_last(self, days: int) -> int:
        """Data up to today as the application counts it: in UTC, the default time zone."""
        today = dt.datetime.now(dt.UTC).date()
        first = today - dt.timedelta(days=int(days) - 1)
        return self.the_account_has_data_from(first.isoformat(), today.isoformat())

    # -- the job -----------------------------------------------------------------------------

    def wait_until_the_sync_is_held(self) -> bool:
        return self._held.wait(PATIENCE_S)

    def let_the_sync_go(self) -> None:
        self._holding = False
        self._gate.set()

    def wait_for_the_sync_to_end(self) -> dict[str, Any] | None:
        """The last sync's state once its worker has returned; ``None`` if none ever started."""
        board: JobBoard = self._app.state.jobs
        deadline = time.monotonic() + PATIENCE_S
        while time.monotonic() < deadline:
            job = board._jobs.get(sync.JOB_KIND)
            if job is not None and job.thread is not None:
                job.thread.join(timeout=PATIENCE_S)
                return job.snapshot.as_dict()
            time.sleep(0.02)
        return None

    # -- what was left behind ----------------------------------------------------------------

    def log_lines_holding(self, text: str) -> list[str]:
        return [line for line in self._records.lines if text in line]

    def archive_members_holding(self, path: str, *texts: str) -> list[str]:
        """Members of a ZIP archive whose name or uncompressed bytes contain any of *texts*."""
        found = []
        with zipfile.ZipFile(io.BytesIO(Path(path).read_bytes())) as archive:
            for info in archive.infolist():
                data = archive.read(info)
                if any(t in info.filename or t.encode() in data for t in texts):
                    found.append(info.filename)
        return found

    def write_a_backup_and_an_export(self) -> list[str]:
        """One plain backup and one JSON export, as the Data screen would; their paths."""
        backup = self._http.post("/api/backup", json={"acknowledged": True}).json()
        export = self._http.post("/api/export", json={"format": "json", "acknowledged": True})
        export_body = export.json()
        return [
            str(Path(backup["directory"]) / backup["filename"]),
            str(Path(export_body["directory"]) / export_body["filename"]),
        ]
