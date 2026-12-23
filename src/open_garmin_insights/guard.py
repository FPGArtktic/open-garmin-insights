"""Only this application's own page, and programs on this computer, may use the server.

Binding to ``127.0.0.1`` keeps other computers out. It does not keep out **another site open
in the same browser**: a page from anywhere may send requests to ``http://127.0.0.1:<port>``,
and a page whose name was made to resolve to ``127.0.0.1`` (DNS rebinding) may even read the
answers. Neither needs a password, because there is none (hard constraint 3). So every request
passes three checks here, before any router sees it (ADR 0029):

1. **The ``Host`` header names a loopback address** -- ``127.0.0.1``, ``localhost`` or ``::1``,
   on any port. A rebinding page's requests carry its own name, so they stop here: 421.
2. **A write from a page comes from this application's own page.** For a method other than
   GET, HEAD and OPTIONS, an ``Origin`` header, if present, must be the same scheme, name and
   port as the ``Host``: 403. A program that is not a browser sends no ``Origin`` and is let
   through, which is how an MCP client or a script on this computer works.
3. **The API and MCP are not reachable from another site at all.** A browser says where a
   request came from in ``Sec-Fetch-Site``; for ``/api`` and ``/mcp`` anything but
   ``same-origin`` or ``none`` (typed by the user) is refused, reads included: 403. Another
   site cannot read an answer without rebinding, which check 1 stops, so this is a second line:
   it keeps a link, a picture or a script tag elsewhere from reaching the API at all, including
   any read that is ever given a side effect. A browser too old to send the header is covered
   by checks 1 and 2 alone.

The interface holds a sentence for both codes, but its own page is never refused, so a page
that gets one is almost always somebody else's.

Written as plain ASGI rather than ``BaseHTTPMiddleware``, which would buffer the progress stream
and the route export's upload.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

LOOPBACK_NAMES = frozenset({"127.0.0.1", "localhost", "::1"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
SAME_SITE_FETCHES = frozenset({"same-origin", "none"})
GUARDED_PREFIXES = ("/api", "/mcp")
# What the checks answer with. Declared so the error-code test can see them.
GUARD_CODES = ("foreign_host", "foreign_origin")


def split_host(value: str) -> tuple[str, int | None] | None:
    """``"127.0.0.1:8777"`` as ``("127.0.0.1", 8777)``; ``None`` for anything malformed."""
    value = value.strip().lower()
    if not value:
        return None
    try:
        parsed = urlsplit(f"//{value}")
        name = parsed.hostname
        port = parsed.port
    except ValueError:
        return None
    if not name or parsed.path or parsed.username is not None:
        return None
    return name, port


def is_loopback_host(value: str | None) -> bool:
    """Whether a ``Host`` header names this computer."""
    split = split_host(value or "")
    return split is not None and split[0] in LOOPBACK_NAMES


def is_same_origin(origin: str, host: str) -> bool:
    """Whether a page at *origin* is this application's own page, served as *host*.

    Same scheme (``http``: the server speaks nothing else), same name and same port. A page from
    another program on this computer, on another port, is another origin and is refused.
    """
    target = split_host(host)
    if target is None:
        return False
    try:
        parsed = urlsplit(origin.strip().lower())
        port = parsed.port
    except ValueError:
        return False
    if parsed.scheme != "http" or parsed.hostname is None:
        return False
    return (parsed.hostname, port or 80) == (target[0], target[1] or 80)


class LoopbackOnly:
    """The three checks above, in front of the whole application."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        host = headers.get("host")
        if not is_loopback_host(host):
            await JSONResponse({"code": "foreign_host"}, status_code=421)(scope, receive, send)
            return
        path: str = scope.get("path", "")
        fetched_from = headers.get("sec-fetch-site")
        if (
            path.startswith(GUARDED_PREFIXES)
            and fetched_from is not None
            and fetched_from.strip().lower() not in SAME_SITE_FETCHES
        ):
            await JSONResponse({"code": "foreign_origin"}, status_code=403)(scope, receive, send)
            return
        origin = headers.get("origin")
        method = scope.get("method", "GET")
        if (
            method not in SAFE_METHODS
            and origin is not None
            and not is_same_origin(origin, host or "")
        ):
            await JSONResponse({"code": "foreign_origin"}, status_code=403)(scope, receive, send)
            return
        await self.app(scope, receive, send)
