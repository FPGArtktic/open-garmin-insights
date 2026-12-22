"""Runs the real application, with ``FakeGarmin`` where the library would be. Test plumbing only.

Describes nothing in ``src/``. The interface suites drive the application as a separate process,
and a process cannot be handed a Python object, so this script is that process: it scripts the
account from ``OGI_FAKE_GARMIN`` (JSON), replaces the one function in ``garmin/auth.py`` that
imports the library, and then runs ``main()`` exactly as the console script does. Nothing reaches
the network, by rule, and the production code carries no switch for this.

``OGI_FAKE_GARMIN`` holds ``mfa_code`` (or null), ``days`` (how many days up to today hold a
summary, a night and an HRV reading), ``activities`` (how many recent activities have a FIT file)
and ``hold`` (a path: while that file exists, every request to the account waits, so a test can
look at a sync that is running).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import fit_fixtures
from fake_garmin import Account, FakeGarmin, hrv_for, sleep_for, summary_for

from open_garmin_insights import app
from open_garmin_insights.garmin import auth

#: A hold nobody lifts must not hang the suite: the request goes ahead after this.
HOLD_LIMIT_S = 60.0


def _account(spec: dict[str, object]) -> Account:
    account = Account(mfa_code=spec.get("mfa_code") or None)  # type: ignore[arg-type]
    today = dt.datetime.now(dt.UTC).date()
    days = int(spec.get("days") or 0)  # type: ignore[call-overload]
    for n in range(days):
        day = today - dt.timedelta(days=days - 1 - n)
        account.days[day] = {
            "summary": summary_for(day, n),
            "sleep": sleep_for(day, n),
            "hrv": hrv_for(day, n),
        }
    for n in range(int(spec.get("activities") or 0)):  # type: ignore[call-overload]
        day = today - dt.timedelta(days=n + 1)
        start = dt.datetime.combine(day, dt.time(6, 0), tzinfo=dt.UTC)
        fit = fit_fixtures.build_activity(start=start, serial=None, file_number=1000 + n)
        archive = fit_fixtures.build_zip([(f"{1000 + n}_ACTIVITY.fit", fit)])
        account.activities.append((1000 + n, day, archive))
    hold = spec.get("hold")
    if hold:
        hold_file = Path(str(hold))

        def wait_while_held(_: int) -> None:
            deadline = time.monotonic() + HOLD_LIMIT_S
            while hold_file.exists() and time.monotonic() < deadline:
                time.sleep(0.05)

        account.before_request = wait_while_held
    return account


def run() -> int:
    FakeGarmin.account = _account(json.loads(os.environ.get("OGI_FAKE_GARMIN", "{}")))
    auth._library_class = lambda: FakeGarmin  # type: ignore[assignment]
    # The schedule's first run would start a sync of its own 20 s after start-up, in the middle
    # of whatever the test is looking at. "Sync now" is what the interface tests click.
    app.FIRST_DELAY = dt.timedelta(hours=1)  # type: ignore[misc]
    return app.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(run())
