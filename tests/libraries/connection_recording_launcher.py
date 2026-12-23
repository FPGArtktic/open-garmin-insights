"""Runs the real application with every outbound socket noted down. Test plumbing only.

Describes nothing in ``src/``. The offline audit has to know whether the server *tried* to reach
anything beyond this computer, and a refused request leaves no trace a test can see. So this script
is the process: it wraps ``socket.socket.connect``, ``connect_ex`` and ``socket.getaddrinfo`` so
that any destination which is not a loopback address -- or any name that has to be looked up, since
a DNS query is itself a connection out -- is appended to the file named by
``OGI_RECORD_CONNECTIONS``, one a line, and then runs ``main()`` exactly as the console script
does. The call still goes ahead: the audit records what happened, it does not change it.

What it cannot see is a native library that opens its own sockets below Python -- DuckDB's
extension loader, ``curl_cffi``. Those are covered where they are closed: ``offline.robot`` for
DuckDB, and the Garmin client is refused before it is imported.
"""

from __future__ import annotations

import ipaddress
import os
import socket
import sys
import threading
from pathlib import Path
from typing import Any

from open_garmin_insights import app

LOCAL_NAMES = {"localhost", "localhost.localdomain", "ip6-localhost", ""}


def _is_local(host: object) -> bool:
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    if not isinstance(host, str):
        return False
    host = host.strip("[]").split("%", 1)[0]
    if host.lower() in LOCAL_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def run() -> int:
    record = Path(os.environ["OGI_RECORD_CONNECTIONS"])
    lock = threading.Lock()

    def note(kind: str, what: object) -> None:
        with lock, record.open("a", encoding="utf-8") as handle:
            handle.write(f"{kind} {what}\n")

    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex
    real_getaddrinfo = socket.getaddrinfo

    def connect(self: socket.socket, address: Any) -> None:
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_local(address[0]):
            note("connect", address)
        return real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        if self.family in (socket.AF_INET, socket.AF_INET6) and not _is_local(address[0]):
            note("connect", address)
        return real_connect_ex(self, address)

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host is not None and not _is_local(host):
            note("lookup", host)
        return real_getaddrinfo(host, *args, **kwargs)

    socket.socket.connect = connect  # type: ignore[method-assign]
    socket.socket.connect_ex = connect_ex  # type: ignore[method-assign]
    socket.getaddrinfo = getaddrinfo  # type: ignore[assignment]
    return app.main(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(run())
