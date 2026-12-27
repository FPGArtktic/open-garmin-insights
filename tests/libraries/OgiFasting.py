"""Robot keyword library for the fasting counter's log.

Nothing here asserts. Every keyword returns plain data, and a refused change comes back as its
code rather than raising, so the ``.robot`` suite states which rule it expected to fire.

Two ways in, as in :mod:`OgiWeight`:

* the analytics functions directly, with *now* planted, which is the only way to test "in the
  future" and a clock change without waiting for one;
* the HTTP endpoints over an in-process application, where now is the real one, so the times a
  test sends there are counted back from the real clock.

Times go in and come out as ISO 8601 strings with an offset, the form the API speaks.
"""

from __future__ import annotations

import datetime as dt
import json
import urllib.error
import urllib.request
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from open_garmin_insights.analytics.fasting import (
    FASTING_CODES,
    FastingError,
    change_fast,
    delete_fast,
    end_fast,
    fasting_log,
    start_fast,
)
from open_garmin_insights.app import create_app
from open_garmin_insights.config import Settings
from open_garmin_insights.db import Database, initialise

BASE_URL = "http://127.0.0.1"

#: The instant every planted-clock test treats as now.
FIXED_NOW = "2026-12-27T12:00:00+00:00"

_UNCHANGED = object()


def _time(value: str | None) -> dt.datetime | None:
    return None if value in (None, "", "None") else dt.datetime.fromisoformat(str(value))


def _plain(fast: dict[str, Any] | None) -> dict[str, Any] | None:
    """A fast with its times as ISO strings in UTC, which Robot can compare."""
    if fast is None:
        return None
    return {
        **fast,
        "started_at": fast["started_at"].isoformat(),
        "ended_at": None if fast["ended_at"] is None else fast["ended_at"].isoformat(),
    }


class OgiFasting:
    """Starts, ends and corrects fasts, through the analytics and over HTTP."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._client: TestClient | None = None

    # -- lifecycle -----------------------------------------------------

    def open_a_database_with_no_fasts(self) -> None:
        self.close_everything()
        self._database = initialise(None, "en")

    def open_an_application(self, offline: bool = False) -> None:
        if self._database is None:
            self.open_a_database_with_no_fasts()
        assert self._database is not None
        client = TestClient(
            create_app(self._database, Settings(language="en", offline=offline)),
            base_url=BASE_URL,
        )
        client.__enter__()
        self._client = client

    def close_everything(self) -> None:
        if self._client is not None:
            self._client.__exit__(None, None, None)
            self._client = None
        if self._database is not None:
            self._database.close()
            self._database = None

    # -- with now planted ------------------------------------------------

    def fixed_now(self) -> str:
        return FIXED_NOW

    def hours_before(self, moment: str, hours: float) -> str:
        """*moment* moved back by *hours*, offset kept, so a test can say "16 hours ago"."""
        when = dt.datetime.fromisoformat(moment)
        return (when - dt.timedelta(hours=float(hours))).isoformat()

    def start_a_fast(
        self,
        started_at: str | None = None,
        goal_hours: float | None = None,
        note: str | None = None,
        now: str = FIXED_NOW,
    ) -> dict[str, Any]:
        return self._attempt(
            lambda database: start_fast(
                database,
                now=_time(now),  # type: ignore[arg-type]
                started_at=_time(started_at),
                goal_hours=None if goal_hours in (None, "None") else float(goal_hours),  # type: ignore[arg-type]
                note=note,
            )
        )

    def end_the_fast(
        self, fast_id: int, ended_at: str | None = None, now: str = FIXED_NOW
    ) -> dict[str, Any]:
        return self._attempt(
            lambda database: end_fast(
                database,
                fast_id=int(fast_id),
                now=_time(now),  # type: ignore[arg-type]
                ended_at=_time(ended_at),
            )
        )

    def change_the_fast(self, fast_id: int, now: str = FIXED_NOW, **changes: Any) -> dict[str, Any]:
        """Change what is named. ``goal_hours=None`` and ``note=None`` clear those two."""
        named: dict[str, Any] = {}
        for key in ("goal_hours", "note"):
            if key in changes:
                value = changes[key]
                if value in ("None", None):
                    named[key] = None
                elif key == "goal_hours":
                    named[key] = float(value)
                else:
                    named[key] = value
        return self._attempt(
            lambda database: change_fast(
                database,
                fast_id=int(fast_id),
                now=_time(now),  # type: ignore[arg-type]
                started_at=_time(changes.get("started_at")),
                ended_at=_time(changes.get("ended_at")),
                **named,
            )
        )

    def delete_the_fast(self, fast_id: int) -> dict[str, Any]:
        def run(database: Database) -> None:
            delete_fast(database, fast_id=int(fast_id))

        return self._attempt(run)

    def the_fasting_log(self, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        assert self._database is not None, "open a database first"
        log = fasting_log(self._database, limit=int(limit), offset=int(offset))
        return {
            **log,
            "running": _plain(log["running"]),
            "ended": [_plain(fast) for fast in log["ended"]],
        }

    def a_start_given_without_a_zone(self) -> dict[str, Any]:
        """A naive time, which no request can send but a caller could: refused, not guessed."""
        return self._attempt(
            lambda database: start_fast(
                database,
                now=dt.datetime.fromisoformat(FIXED_NOW),
                started_at=dt.datetime(2026, 12, 27, 6, 0),  # noqa: DTZ001 - the point of the test
            )
        )

    def declared_fasting_codes(self) -> list[str]:
        return sorted(FASTING_CODES)

    def rows_in_the_fast_table(self) -> int:
        assert self._database is not None, "open a database first"
        found = self._database.query_one("SELECT count(*) FROM fast")
        return int(found[0]) if found else 0

    # -- over HTTP, where now is the real one ----------------------------

    def hours_ago(self, hours: float, offset_hours: float = 0) -> str:
        """The real now minus *hours*, written with the given UTC offset, as a browser would."""
        zone = dt.timezone(dt.timedelta(hours=float(offset_hours)))
        return (dt.datetime.now(zone) - dt.timedelta(hours=float(hours))).isoformat()

    def get_fasts(self, query: str = "") -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.get(f"/api/fasts{query}")
        return {"status": response.status_code, "body": self._body(response)}

    def post_fast(self, body: dict[str, Any]) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.post("/api/fasts", json=body)
        return {"status": response.status_code, "body": self._body(response)}

    def post_end(self, fast_id: int, body: dict[str, Any] | None = None) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.post(f"/api/fasts/{int(fast_id)}/end", json=body or {})
        return {"status": response.status_code, "body": self._body(response)}

    def patch_fast(self, fast_id: int, body: dict[str, Any]) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.patch(f"/api/fasts/{int(fast_id)}", json=body)
        return {"status": response.status_code, "body": self._body(response)}

    def delete_fast_over_http(self, fast_id: int) -> dict[str, Any]:
        assert self._client is not None, "open an application first"
        response = self._client.delete(f"/api/fasts/{int(fast_id)}")
        return {"status": response.status_code, "body": self._body(response)}

    # -- against a running application, for the interface suite ------------

    def plant_a_fast_at(
        self,
        base: str,
        started_at: str,
        ended_at: str | None = None,
        goal_hours: float | None = None,
        note: str | None = None,
    ) -> int:
        """Start, and end if *ended_at* is given, one fast in an application already running.

        The interface suite's application is a process of its own that owns the database, so a
        fast it must show is planted through the API, exactly as the screen would make one.
        """
        body: dict[str, Any] = {"started_at": started_at, "goal_hours": goal_hours}
        if note is not None:
            body["note"] = note
        created = self._send(base, "POST", "/api/fasts", body)
        fast_id = int(created["body"]["fast_id"])
        if ended_at not in (None, "", "None"):
            self._send(base, "POST", f"/api/fasts/{fast_id}/end", {"ended_at": ended_at})
        return fast_id

    def forget_fasts_except(self, base: str, *keep: int) -> list[int]:
        """Delete every fast but the ones named, running or ended, and say which went.

        One application serves the whole suite, so a fast one test starts would otherwise be
        there for the next, and "a fast is already running" would become a test-order fault.
        """
        kept = {int(fast_id) for fast_id in keep}
        log = self._send(base, "GET", "/api/fasts?limit=100", None)["body"]
        found = [*([log["running"]] if log.get("running") else []), *log.get("ended", [])]
        gone = []
        for fast in found:
            if int(fast["fast_id"]) not in kept:
                self._send(base, "DELETE", f"/api/fasts/{int(fast['fast_id'])}", None)
                gone.append(int(fast["fast_id"]))
        return gone

    def local_input_hours_ago(self, hours: float, zone: str = "Europe/Warsaw") -> str:
        """The value a person would type into the start field: wall time in *zone*, to the
        minute, *hours* before the real now."""
        # Subtracted in UTC and only then shown in *zone*: on the day the clocks change, the
        # same subtraction on wall time would be an hour out.
        moment = dt.datetime.now(dt.UTC) - dt.timedelta(hours=float(hours))
        return moment.astimezone(ZoneInfo(zone)).strftime("%Y-%m-%dT%H:%M")

    @staticmethod
    def _send(base: str, method: str, path: str, body: dict[str, Any] | None) -> dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            f"{base}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                raw = response.read()
                status = int(response.status)
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            status = int(exc.code)
        parsed = json.loads(raw) if raw else {}
        if status >= 400:
            raise AssertionError(f"{method} {path} answered {status}: {parsed}")
        return {"status": status, "body": parsed}

    # -- internals -----------------------------------------------------

    def _attempt(self, action: Any) -> dict[str, Any]:
        assert self._database is not None, "open a database first"
        try:
            written = action(self._database)
        except FastingError as error:
            return {"code": error.code, "fast": None}
        return {"code": None, "fast": _plain(written) if isinstance(written, dict) else None}

    @staticmethod
    def _body(response: Any) -> Any:
        try:
            return response.json()
        except ValueError:
            return {}
