"""One temporary root for a whole test run, so the suites leave nothing behind.

Describes nothing in ``src/``: this is test plumbing, used by every keyword library in
``tests/libraries/`` that needs a directory on disk.

Each library used to call ``tempfile.mkdtemp`` directly, which leaves a directory per test
in the system temporary directory for ever. On 2026-12-20 that had reached 3592 directories
and 12.8 GB on a ``tmpfs`` mounted with ``usrquota``, and the quota it exhausted killed a
full suite run mid-write: the run's own ``output.xml`` ended in a mismatched tag.

Per-library teardown cannot fix it, which is why this is one root instead of eight
teardowns: ``backup.robot`` overrides ``[Teardown]`` on 37 tests -- one of them with
``No Operation`` -- so a suite teardown does not always run, ``crypto.robot`` has no
teardown at all, and several directories are local variables that no later keyword can
reach. A single root sidesteps all three, because removing the root removes whatever is
under it no matter which teardown ran.
"""

from __future__ import annotations

import atexit
import shutil
import sys
import tempfile
from pathlib import Path

_ROOT: Path | None = None


def run_root() -> Path:
    """The one directory this process puts every temporary file under."""
    global _ROOT
    if _ROOT is None:
        _ROOT = Path(tempfile.mkdtemp(prefix="ogi-run-"))
        atexit.register(_remove)
    return _ROOT


def temp_root(prefix: str) -> Path:
    """A fresh directory for one test, inside the run's root.

    A drop-in replacement for ``tempfile.mkdtemp(prefix=prefix)``: same signature in
    practice, same guarantee of a new empty directory, but under a root that goes away.
    """
    return Path(tempfile.mkdtemp(prefix=prefix, dir=run_root()))


def _remove() -> None:
    """Remove the root at process exit, after every teardown has run.

    Deliberately not ``ignore_errors``. On Windows an open DuckDB file keeps its directory,
    and silence would turn this module into the very thing it replaces, so what stayed is
    named on stderr instead. Robot has already written its report by now, so a warning here
    cannot fail a test that passed.
    """
    global _ROOT
    root, _ROOT = _ROOT, None
    if root is None or not root.exists():
        return
    left: list[str] = []
    shutil.rmtree(root, onexc=lambda _f, path, _e: left.append(path))
    if left:
        print(
            f"ogi_temp: {len(left)} path(s) under {root} could not be removed, first: {left[0]}",
            file=sys.stderr,
        )
