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

import base64
import json
import os
import re
import struct
import threading
import time
import urllib.error
import urllib.request
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any


def _jpeg_size(data: bytes) -> tuple[int | None, int | None]:
    """Width and height from a JPEG's frame header, or nothing when *data* is not a JPEG."""
    if data[:2] != b"\xff\xd8":
        return None, None
    index = 2
    while index + 9 < len(data):
        if data[index] != 0xFF:
            return None, None
        marker = data[index + 1]
        length = struct.unpack(">H", data[index + 2 : index + 4])[0]
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = struct.unpack(">HH", data[index + 5 : index + 9])
            return width, height
        index += 2 + length
    return None, None


def _a_plain_tile() -> bytes:
    """A 256-pixel map tile: a light ground with a faint grid every 64 pixels, as a PNG."""
    size = 256
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            line = x % 64 == 0 or y % 64 == 0
            rows += bytes((214, 218, 222)) if line else bytes((236, 238, 240))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )


class OgiInterface:
    """Reaches the application a suite is serving, from anywhere in that suite."""

    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def __init__(self) -> None:
        self._servers: list[tuple[HTTPServer, threading.Thread]] = []
        self._ports_handed_out: set[int] = set()
        self._images: list[tuple[str, bytes]] = []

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

    def get_the_settings(self, base: str) -> dict[str, Any]:
        """``GET /api/settings`` at *base*: what the server holds, not what a screen shows."""
        with urllib.request.urlopen(f"{base}/api/settings", timeout=10) as response:
            return json.loads(response.read())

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

    def start_a_vision_endpoint(self, reply: str, status: int = 200) -> str:
        """Serve a scripted vision model on loopback that answers every request with *reply*.

        With a *status* other than 200 the reply is the runtime's error message instead, the
        way llama-server words a refusal. It keeps each image it was sent, so a suite can see
        what actually left the browser: its size, its type, and whether anything the original
        file carried came with it.
        """
        received = self._images
        code = int(status)

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                if self.path.rstrip("/") != "/v1/chat/completions":
                    self.send_error(404)
                    return
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                for message in body.get("messages") or []:
                    content = message.get("content")
                    if not isinstance(content, list):
                        continue
                    for part in content:
                        if part.get("type") == "image_url":
                            header, _, data = part["image_url"]["url"].partition(",")
                            received.append((header, base64.b64decode(data)))
                answer: dict[str, Any] = (
                    {"error": {"code": code, "message": reply, "type": "server_error"}}
                    if code != 200
                    else {
                        "id": "chatcmpl-vision",
                        "object": "chat.completion",
                        "created": 0,
                        "model": body.get("model", ""),
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": reply},
                                "finish_reason": "stop",
                            }
                        ],
                    }
                )
                payload = json.dumps(answer).encode("utf-8")
                self.send_response(code)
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

    def images_the_vision_endpoint_received(self, marker: str = "") -> list[dict[str, Any]]:
        """Each image the vision endpoint was sent: its data-URL header, its pixel size when it
        is a JPEG, its length, and whether *marker* occurs anywhere in its bytes."""
        found: list[dict[str, Any]] = []
        for header, data in self._images:
            width, height = _jpeg_size(data)
            found.append(
                {
                    "header": header,
                    "width": width,
                    "height": height,
                    "bytes": len(data),
                    "carries_marker": bool(marker) and marker.encode("utf-8") in data,
                }
            )
        return found

    def write_a_large_photograph(self, path: str, marker: str, width: int = 1600) -> str:
        """Write a PNG *width* pixels wide and three quarters as tall, carrying *marker* in a
        text chunk, the way a camera writes where a photograph was taken.

        PNG, because the standard library can write one and cannot write a JPEG; the screen
        accepts both, and draws either afresh as a JPEG before anything is sent.
        """
        width = int(width)
        height = width * 3 // 4
        rows = bytearray()
        for y in range(height):
            rows.append(0)
            shade = (y * 255) // max(1, height - 1)
            rows += bytes((shade, 128, 255 - shade)) * width

        def chunk(kind: bytes, data: bytes) -> bytes:
            return (
                struct.pack(">I", len(data))
                + kind
                + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
            )

        image = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"tEXt", b"Location\x00" + marker.encode("latin-1"))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6))
            + chunk(b"IEND", b"")
        )
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_bytes(image)
        return path

    def start_a_tile_server(self) -> str:
        """A map tile server on this computer, and the application pointed at it.

        Sets ``OGI_TILE_URL`` in this process, which every application process started after
        this inherits, so the route map's tiles come from here and never from OpenStreetMap: a
        test is not a person looking at a map, and the tile policy forbids anything else asking.
        Every tile is the same plain picture with a faint grid, so a screenshot is the same on
        every run. Returns the address template; what was asked is in `Tile Requests Received`.
        """
        tile = _a_plain_tile()
        received: list[dict[str, Any]] = []
        self._tile_requests = received

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                received.append(
                    {
                        "path": self.path,
                        "user_agent": self.headers.get("User-Agent", ""),
                        "referer": self.headers.get("Referer"),
                        "cache_control": self.headers.get("Cache-Control"),
                    }
                )
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(tile)))
                self.send_header("Cache-Control", "max-age=604800")
                self.end_headers()
                self.wfile.write(tile)

            def log_message(self, *args: Any) -> None:
                """Quiet: this server's access log is noise in `log.html`."""

        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self._servers.append((server, thread))
        template = f"http://127.0.0.1:{server.server_address[1]}/{{z}}/{{x}}/{{y}}.png"
        if not hasattr(self, "_tile_url_before"):
            self._tile_url_before = os.environ.get("OGI_TILE_URL")
        os.environ["OGI_TILE_URL"] = template
        return template

    def tile_requests_received(self) -> list[dict[str, Any]]:
        """Every request the tile server was sent, in order: its path and the headers that
        the tile policy cares about."""
        return list(getattr(self, "_tile_requests", []))

    def forget_the_tile_requests(self) -> None:
        """Start counting afresh, for a test about what one screen asks for."""
        getattr(self, "_tile_requests", []).clear()

    def stop_every_model_endpoint(self) -> None:
        """Shut the fake runtimes down, so a suite leaves no thread behind."""
        while self._servers:
            server, thread = self._servers.pop()
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)
        self._images.clear()
        # The tile address goes back to what it was, so a later suite's application never asks a
        # port this suite has let go of, and which the next fake server may well be given.
        if hasattr(self, "_tile_url_before"):
            before = self._tile_url_before
            del self._tile_url_before
            if before is None:
                os.environ.pop("OGI_TILE_URL", None)
            else:
                os.environ["OGI_TILE_URL"] = before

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
