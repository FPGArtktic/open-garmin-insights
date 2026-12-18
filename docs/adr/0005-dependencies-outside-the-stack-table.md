# 0005. Dependencies that are not in the stack table

Status: Accepted

Date: 2026-12-18

## Context

The project's stack table names the libraries that were chosen up front, and the
rule is to ask before adding one that is not on it. Four arrived during the
skeleton milestone that the table does not name. They are recorded here rather
than left to be discovered in `pyproject.toml`.

## Decision

Keep all four. Each is below, with what it is for and what was considered
instead.

### `httpx` — runtime

The stack table says all outbound HTTP goes through one module; it does not say
which client. `httpx` is chosen because `http.py` enforces offline mode on a
**request event hook**, which catches a redirect to a non-loopback host as well
as the original request. `urllib` and `requests` offer no equivalent single
choke point, and `garminconnect` brings `curl_cffi` for its own requests
regardless, so this is not an extra transport so much as the one we control.

`trust_env=False` while offline, because a proxy is contacted at its own address
and would carry a loopback request off the machine.

### `tzdata` — runtime, Windows only

`zoneinfo` needs an IANA time zone database and Windows ships none, so the
user's time zone silently fails to resolve there. Declared as
`tzdata; sys_platform == 'win32'`, so Linux uses the system database.

### `hatchling` — build

The build backend. Chosen because `uv` uses it by default and it needs no
configuration beyond one line.

That line is not optional: **hatchling honours `.gitignore`**, the built frontend
is git-ignored, and so a wheel built without

```toml
[tool.hatch.build]
artifacts = ["src/open_garmin_insights/static/**"]
```

contains no user interface at all while looking perfectly healthy.

### `robotframework-browser` — development

The browser library for the interface suite, wrapping Playwright. It keeps the
click-through tests inside the Robot suite instead of a second runner. See
[ADR 0004](0004-robot-framework-for-backend-tests.md).

## Consequences

- `httpx` and `tzdata` ship to users; the other two do not.
- `robotframework-browser` needs `rfbrowser init` once per machine. On Arch its
  host check aborts on a Debian-only package name, so
  `PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=1` is needed locally; CI is on
  Ubuntu and does not need it.
- The stack table in the project instructions stays the list to ask about. This
  ADR is the record of what was added without being on it, and the next such
  addition should be asked about first.
