"""Runs the real application with the file manager replaced by a note. Test plumbing only.

Describes nothing in ``src/``. Clicking **Open folder** in a browser suite must not open a file
manager on the machine the suite runs on, and a process cannot be handed a Python object, so this
script is that process: it replaces ``folders.open_in_file_manager`` with a function that appends
the folder to the file named by ``OGI_RECORD_FOLDERS``, one path a line, and then runs ``main()``
exactly as the console script does. The production code carries no switch for this.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from open_garmin_insights import app, folders


def run() -> int:
    record = Path(os.environ["OGI_RECORD_FOLDERS"])

    def note(folder: Path) -> None:
        with record.open("a", encoding="utf-8") as handle:
            handle.write(f"{folder}\n")

    folders.open_in_file_manager = note  # type: ignore[assignment]
    return app.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(run())
