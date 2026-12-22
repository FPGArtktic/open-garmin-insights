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
import re
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any


class OgiInterface:
    """Reaches the application a suite is serving, from anywhere in that suite."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def __init__(self) -> None:
        self._servers: list[tuple[HTTPServer, threading.Thread]] = []
        self._ports_handed_out: set[int] = set()

    def the_icon_set_declares(self) -> list[str]:
        """The icon names the frontend declares, read from the one file that declares them.

        The gallery must show every icon, and a hand-written second list in the gallery went
        three names stale the first time the set grew. A suite cannot import TypeScript, so the
        names are read out of ``icon-names.ts``; what the suite then compares them against is the
        gallery a browser actually rendered.
        """
        source = (
            Path(__file__).resolve().parents[2]
            / "frontend"
            / "src"
            / "lib"
            / "components"
            / "icon-names.ts"
        ).read_text(encoding="utf-8")
        body = source.split("ICON_NAMES = [", 1)[1].split("]", 1)[0]
        return re.findall(r"'([a-z-]+)'", body)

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
                return {"status": response.status, "body": json.loads(response.read()), "said": ""}
        except urllib.error.HTTPError as exc:
            # Keep what the server said. An earlier version dropped it and returned an empty body,
            # so a 500 from this endpoint in CI reported only "500 != 200" -- true, and useless.
            # The race behind that 500 took a reproduction to find rather than a log to read.
            # An unhandled exception answers in plain text, not JSON, so both are kept.
            raw = exc.read()
            try:
                body = json.loads(raw)
            except ValueError:
                body = {}
            return {
                "status": exc.code,
                "body": body,
                "said": raw.decode(errors="replace").strip()[:400],
            }

    def delete_every_recipe(self, base: str) -> int:
        """Remove every recipe at *base* and report how many went.

        One application serves a whole interface suite, so a recipe one test saved is still
        there for the next. Cleaning up through the API rather than the screen on purpose:
        clicking Delete is itself a behaviour under test, and a teardown that exercises it would
        hide a broken button behind a passing suite.
        """
        with urllib.request.urlopen(f"{base}/api/recipes", timeout=10) as response:
            recipes = json.loads(response.read())
        for recipe in recipes:
            request = urllib.request.Request(
                f"{base}/api/recipes/{recipe['recipe_id']}", method="DELETE"
            )
            with urllib.request.urlopen(request, timeout=10):
                pass
        return len(recipes)

    def start_a_model_endpoint(self, shape: str = "llama_swap", answer_after: float = 0.0) -> str:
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

        waits = float(answer_after)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path.rstrip("/") != "/v1/models":
                    self.send_error(404)
                    return
                if waits:
                    # A slow runtime, which is the ordinary case rather than a contrived one: a
                    # model that is listed but not loaded makes the first request fetch several
                    # gigabytes. The screen stays usable while it waits, so whatever the user
                    # does in that window has to be safe.
                    time.sleep(waits)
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

    def start_a_chat_endpoint(self, reply: str = "Your weight is steady.") -> str:
        """Serve a scripted model at ``/v1/chat/completions`` on loopback; return its address.

        Stateless on purpose: a request whose last message is not a tool result is answered with
        one call to ``weight_trend``, and a request whose last message is one is answered with
        *reply*. So every question makes exactly one tool call and gets one answer, whatever
        came before it, and the screen has a tool step to list under every answer. A request that
        offers no tools at all -- the connection test -- gets ``OK``.
        """

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                if self.path.rstrip("/") != "/v1/chat/completions":
                    self.send_error(404)
                    return
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                last = (body.get("messages") or [{}])[-1]
                if not body.get("tools"):
                    message: dict[str, Any] = {"role": "assistant", "content": "OK"}
                    finish = "stop"
                elif last.get("role") == "tool":
                    message = {"role": "assistant", "content": reply}
                    finish = "stop"
                else:
                    message = {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "call_ui_0",
                                "type": "function",
                                "function": {"name": "weight_trend", "arguments": "{}"},
                            }
                        ],
                    }
                    finish = "tool_calls"
                payload = json.dumps(
                    {
                        "id": "chatcmpl-ui",
                        "object": "chat.completion",
                        "created": 0,
                        "model": body.get("model", ""),
                        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                    }
                ).encode("utf-8")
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
        """A loopback port that was free a moment ago, for the "nothing answered" case.

        Never the same port twice in one suite. The kernel hands back the port just released,
        so two calls in a row returned one address -- measured, on a test that needed two
        different silent addresses and found a Save button correctly disabled because nothing
        had changed. Every port handed out is remembered and skipped.
        """
        import socket

        for _ in range(50):
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
            if port not in self._ports_handed_out:
                self._ports_handed_out.add(port)
                return f"http://127.0.0.1:{port}"
        raise RuntimeError("could not find a free port this suite has not already used")
