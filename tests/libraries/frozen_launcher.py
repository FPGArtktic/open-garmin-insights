"""Runs the real application as a one-file build leaves it, for the library path. Test plumbing.

Describes nothing in ``src/``. A one-file build cannot be made in a test, so this script stands in
for what its bootloader leaves behind: ``sys.frozen`` set, when ``OGI_PRETEND_FROZEN`` says so, and
whatever ``LD_LIBRARY_PATH`` and ``LD_LIBRARY_PATH_ORIG`` the suite put in its environment. Then it
runs ``main()`` exactly as the console script does. Nothing else is replaced: **Open folder** finds
``xdg-open`` on ``PATH`` and starts it, and the suite puts a stand-in there that writes down the
environment it was given.
"""

from __future__ import annotations

import os
import sys

from open_garmin_insights import app


def run() -> int:
    if os.environ.get("OGI_PRETEND_FROZEN") == "1":
        sys.frozen = True  # type: ignore[attr-defined]
    return app.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(run())
