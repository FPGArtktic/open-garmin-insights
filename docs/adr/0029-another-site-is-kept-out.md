# 0029 — Another site open in the same browser is kept out of the server

Status: Proposed
Date: 2026-12-23

Binding to `127.0.0.1` and having no authentication layer are the owner's, written in the
project's specification as hard constraint 3. Everything else here is the agent's, taken
under the owner's standing instruction to carry on with work that destroys nothing, and has
not been put to the owner.

## Context

While building the route export it was found that nothing but that one endpoint checked
where a request came from ([ADR 0028](0028-the-route-video-and-image.md),
`docs/dev/security.md` T.OTHER_PAGE). A loopback address keeps other computers out; it does
not keep out another site open in the same browser, which can do two things without any
help from the user:

- **Send a request.** A form or a script on any site may post to
  `http://127.0.0.1:<port>`. A form needs no permission for the three content types it can
  send, and the browser carries no credential here because there is none, so the request
  reaches the API as the user would.
- **Read the answer, through DNS rebinding.** A name the attacker controls first resolves to
  their server, which serves a page, and then to `127.0.0.1`. The page and the server are now
  "the same origin" to the browser, so it may read whatever the API answers: activities, GPS
  positions, the diary. The one thing it cannot change is the `Host` header, which carries
  the attacker's name.

The MCP endpoint was already protected against the second by its SDK, which refuses a
`Host` that is not a loopback one. Nothing else was.

Measured on 2026-12-23, because what a legitimate client sends decides what can be refused:

- Chromium sends `Origin` on every cross-origin write and `Sec-Fetch-Site` on every request.
- **Node's `fetch` and Python's `httpx` send neither** `Origin` nor `Sec-Fetch-Site`. Node
  sends `Sec-Fetch-Mode: cors` and nothing else of the kind.
- The installed MCP SDK's own check accepts an `Origin` of `http://127.0.0.1`, `localhost`
  or `[::1]` **on any port**.
- The Vite development server proxies with `changeOrigin: false`, so a page served by it
  reaches the backend with its own `Host`, which matches its own `Origin`.

## Decision

One ASGI middleware, `guard.py`, in front of the whole application, checking three things
before any router runs:

1. **`Host` names a loopback address** -- `127.0.0.1`, `localhost` or `::1`, on any port --
   parsed rather than matched by prefix, so `127.0.0.1.evil.example` is refused. Otherwise
   421 `foreign_host`, for the interface as well as the API, so a rebinding page gets neither
   the data nor a copy of the interface to drive.
2. **A write from a page comes from this application's own page.** For any method but GET,
   HEAD and OPTIONS, an `Origin`, when there is one, must have the scheme, name and port of
   the `Host`. `null` (a sandboxed or local file page) is refused. Otherwise 403
   `foreign_origin`. A request with no `Origin` passes, which is how every program that is
   not a browser works.
3. **The API and MCP are closed to other sites.** For `/api` and `/mcp`, a `Sec-Fetch-Site`
   other than `same-origin` or `none` (the user typing the address) is refused, reads
   included: 403 `foreign_origin`. The interface itself is not covered, so a bookmark or a
   link elsewhere still opens the application.

Plain ASGI rather than Starlette's `BaseHTTPMiddleware`, which would buffer the progress
stream and the route export's upload. The SDK's own check stays on behind it.

**This is not the authentication layer hard constraint 3 rules out.** There is no secret,
no token and no identity: a request is judged only by what the browser says about the page
that sent it, and a program on this computer that is not a browser is let through exactly
as before.

## Consequences

- The route export's content-type rule stays as a second line for that one endpoint, now
  behind the guard rather than instead of it.
- **Stricter than the SDK on `/mcp`.** A browser-based MCP tool on another loopback port --
  an inspector served at `localhost:6274`, say -- is another origin and is refused. What was
  measured to pass is Node's `fetch`, `httpx` and the SDK's own client against the running
  process (`mcp_client.robot`). No desktop client has been tried: one built on a browser
  engine that sends its requests from a page would be refused like any other page. The
  user guide's MCP chapter says so.
- **What it does not cover.** A program running on this computer as the user needs no page
  and is not stopped, which is assumption A.OS. A browser that sends neither `Origin` nor
  `Sec-Fetch-Site` is held only by the `Host` check; every current browser sends both.
  Measured from a real page on 2026-12-23, in Chromium and in Playwright's Firefox 159 on
  Linux: a page on `127.0.0.1` at another port (`Sec-Fetch-Site: same-site`) and one on
  `localhost` (`cross-site`) each tried a CORS GET, a no-CORS GET, a JSON `PUT` (whose
  preflight `OPTIONS` was refused before the `PUT` could be sent), a text `POST` and a `POST`
  to `/mcp`; both browsers sent `Origin` and `Sec-Fetch-Site`, and all twenty requests got
  403. Every browser suite also passes with the guard in place in both browsers, so neither
  browser's own page is refused. Safari and Edge have not been tried.
- Every test client in the suite now uses `http://127.0.0.1`, because Starlette's default
  `testserver` is not a loopback name and is refused like any other.
- A user who reaches the application under a name of their own, through a hosts file, is
  refused, and sees only the bare `{"code": "foreign_host"}`: the interface that holds the
  sentence for it is refused along with everything else. Nothing in the documentation
  suggests reaching it that way.
