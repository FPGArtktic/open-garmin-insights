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
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any


class OgiInterface:
    """Reaches the application a suite is serving, from anywhere in that suite."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def __init__(self) -> None:
        self._servers: list[tuple[HTTPServer, threading.Thread]] = []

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

    def start_a_model_endpoint(self, shape: str = "llama_swap") -> str:
        """Serve ``/v1/models`` on a loopback port, and return its address.

        A real server on a real socket, because the interface suite drives the application as a
        separate process and cannot reach inside it to install a transport. It is loopback, which
        is the one kind of address this application is allowed to reach in offline mode, and it is
        what a user running Ollama or a llama.cpp server actually has.

        *shape* is one of the two answers measured against running runtimes: ``ollama`` returns
        ``{id, object, created, owned_by}`` and nothing else, ``llama_swap`` adds ``name``,
        ``description`` and a ``status``, one of its two models ``unloaded``.
        """
        bodies = {
            "ollama": {
                "object": "list",
                "data": [
                    {"id": "gemma3:4b", "object": "model", "owned_by": "library"},
                    {"id": "qwen2.5:7b", "object": "model", "owned_by": "library"},
                ],
            },
            "llama_swap": {
                "object": "list",
                "data": [
                    {
                        "id": "bielik-4.5b-v3",
                        "name": "Bielik 4.5B v3 Instruct",
                        "description": "Polish, adapted from Qwen2.5",
                        "status": "ready",
                    },
                    {
                        "id": "gemma-4-e4b",
                        "name": "Gemma 4 E4B",
                        "description": "",
                        "status": "unloaded",
                    },
                ],
            },
        }
        payload = json.dumps(bodies[shape]).encode("utf-8")

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path.rstrip("/") != "/v1/models":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args: Any) -> None:
                """Quiet: this server's access log is noise in `log.html`."""

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self._servers.append((server, thread))
        return f"http://127.0.0.1:{server.server_address[1]}"

    def stop_every_model_endpoint(self) -> None:
        """Shut the fake runtimes down, so a suite leaves no thread behind."""
        while self._servers:
            server, thread = self._servers.pop()
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def an_address_nothing_is_listening_on(self) -> str:
        """A loopback port that was free a moment ago, for the "nothing answered" case."""
        import socket

        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return f"http://127.0.0.1:{probe.getsockname()[1]}"
