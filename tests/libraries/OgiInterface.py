"""What an interface suite needs from the running application between its tests.

One application serves a whole interface suite, so anything a test *stores* is still stored for
the test after it. That was harmless while the language and the unit system lived in
``localStorage`` alone -- every test opens a fresh browser context, and a fresh context has none.
It stopped being harmless when choosing either began to reach the server as well: a test that took
a Polish screenshot left the application in Polish, and the next test, opening a fresh context,
read Polish back from ``/api/meta`` and failed against its English locators. Measured: 46 tests
across five suites, every one of them green before and after the reset below.

Separate from ``OgiProcess`` because of scope. That library is ``TEST``-scoped, so the instance a
test holds is not the one the suite setup started the application with and knows no port. This one
is ``GLOBAL`` and is told the address, which is what lets a *test setup* reach the application a
*suite setup* started.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class OgiInterface:
    """Reaches the application a suite is serving, from anywhere in that suite."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def put_the_settings(self, base: str, **fields: Any) -> dict[str, Any]:
        """PUT *fields* to ``/api/settings`` at *base*, and report status and body.

        Returns rather than asserts, as every keyword library here does, so the suite says what
        went wrong in its own words.
        """
        request = urllib.request.Request(
            f"{base}/api/settings",
            data=json.dumps(fields).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="PUT",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return {"status": response.status, "body": json.loads(response.read())}
        except urllib.error.HTTPError as exc:
            return {"status": exc.code, "body": {}}
