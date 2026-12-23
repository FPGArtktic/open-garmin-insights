"""One application per data folder, and what a second start does instead of failing.

DuckDB lets one process write a database file, so only one copy of the application can own the
data folder. Measured on 2026-12-23: a second start on the same folder ended in DuckDB's
``IOException`` and a traceback, exit code 1. On the Windows build there is no console to show
that in, so to the user a second double-click simply did nothing -- and a second double-click is
exactly what someone does who cannot see that the application is already running, because it has
no window.

So the running copy writes ``running.json`` beside the database, naming its port and its process,
and a second start that finds the database taken reads it, asks that port whether it is this
application, and opens the browser there instead. Only if nothing answers does it give up, with a
sentence in the log rather than a traceback.

The question goes through ``http.py`` like every other request; the address is loopback, which
offline mode allows.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import time
from pathlib import Path

from . import APP_NAME
from .config import HOST, data_dir
from .http import HttpClient

logger = logging.getLogger(__name__)

#: How long a second start waits for the first to answer. The first may itself be starting --
#: double-clicked twice in quick succession -- and holds the database a moment before it listens.
WAIT_FOR_THE_FIRST_S = 15.0


def running_file() -> Path:
    return data_dir() / "running.json"


def announce(port: int) -> None:
    """Note that this process serves the data folder at *port*. Written whole or not at all."""
    target = running_file()
    temporary = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps({"port": port, "pid": os.getpid()}), encoding="utf-8")
    temporary.replace(target)


def withdraw() -> None:
    """Remove the note, if it is still this process's own."""
    target = running_file()
    with contextlib.suppress(OSError, ValueError):
        if json.loads(target.read_text(encoding="utf-8")).get("pid") == os.getpid():
            target.unlink()


def _announced_port() -> int | None:
    try:
        port = json.loads(running_file().read_text(encoding="utf-8")).get("port")
    except (OSError, ValueError, AttributeError):
        return None
    return port if isinstance(port, int) and 0 < port < 65536 else None


def _answers(client: HttpClient, port: int) -> bool:
    """Whether *port* is this application, rather than whatever else may have taken it since."""
    try:
        response = client.get(f"http://{HOST}:{port}/api/health", timeout=2.0)
        return response.status_code == 200 and response.json().get("status") == "ok"
    except Exception:  # noqa: BLE001 - refused, timed out, not JSON: all mean "not it"
        return False


def find_running(wait_s: float = WAIT_FOR_THE_FIRST_S) -> str | None:
    """The address of the copy that owns the data folder, or ``None`` if none answers in time."""
    deadline = time.monotonic() + wait_s
    client = HttpClient(offline=True)
    try:
        while True:
            port = _announced_port()
            if port is not None and _answers(client, port):
                return f"http://{HOST}:{port}/"
            if time.monotonic() >= deadline:
                return None
            time.sleep(0.25)
    finally:
        client.close()


def already_running_message(url: str) -> str:
    return f"{APP_NAME} is already running at {url} -- opening that instead of a second copy"


def taken_message(error: Exception) -> str:
    """Neutral on purpose: the same exception class also means a damaged or unreadable file.

    Measured on 2026-12-23 with a database file of random bytes: DuckDB raised the same
    ``IOException`` a held lock does. So this says what is known -- the file could not be opened
    and no copy answered -- and leaves DuckDB's own words to say which it was.
    """
    return (
        f"the database could not be opened, and no running copy of {APP_NAME} answered for it: "
        f"{error}. If another program has the file open, close it or let it finish, and start "
        f"again. If not, the file itself may be damaged."
    )
