# Testing

Robot Framework is the backend test framework. There is no pytest suite and one
must not be added. The frontend keeps vitest for components and Playwright for
screenshots.

Describes: `tests/robot/`, `tests/libraries/`, `.github/workflows/ci.yml`.

## Shape

```
tests/
  robot/        .robot suites: the tests, and the assertions
  libraries/    thin Python keyword libraries that call the real application
  data/         synthetic fixtures
```

**A keyword library contains no assertions.** It calls real application functions
and returns plain data; the `.robot` suite asserts on it. A failing test then
names the behaviour that broke in its own output, instead of pointing at a line
inside a helper.

## Running

```
uv run rfbrowser init                    # once per machine: the browser for the UI suite
uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot --include smoke --exclude network tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network --exclude ui tests/robot
```

`--pythonpath tests/libraries` is required: without it Robot cannot import the
keyword libraries. Reports land in `build/robot/`, which git ignores and CI
uploads on success and on failure.

## Tags

| Tag | Meaning |
|---|---|
| `smoke` | fast enough for every push |
| `ui` | needs a browser; excluded from the plain backend run |
| `network` | would reach the network; **excluded everywhere**, including CI |
| `slow` | may be skipped locally |

A test that needs an outbound connection is a bug in the test. The `network`
suite exists to prove the offline guard refuses, not to make a request.

## Isolation

- **A suite never touches the real user data directory.** `OGI_DATA_DIR` and
  `OGI_DOCUMENTS_DIR` are redirected into a Robot temporary directory, and the
  keyword libraries that open a database or build an application do the
  redirection at import time as well, so a single-suite run is safe too.
- FastAPI endpoints are exercised through `fastapi.testclient.TestClient` inside
  a keyword library, not against a separately started server, so a suite needs no
  free port and has no teardown race. The exception is the start-up suite, which
  starts the real command as a subprocess on purpose.
- Garmin and Open Food Facts are mocked.
- **A keyword never returns a secret.** Robot writes return values into
  `log.html`, and CI uploads it as an artifact, so `OgiSecrets` reports whether
  a value is present and never what it is.

## Fixtures

Sample FIT files in `tests/data/` must be synthetic, or stripped of GPS
positions and device serial numbers. Real files, databases and backups are
ignored by git; check `git status` before a commit.

## What must be covered

Migrations, sync idempotency, FIT import and deduplication, nutrition totals, the
`query_sql` guard, balance calculation, the offline guard in `http.py` (a
non-loopback request must raise), i18n key parity, the bundle-size budget, the
session classifier on synthetic sessions, and the whole backup story: round trip,
restore from an older schema version, rejection of a corrupted or newer backup,
absence of secrets in the file, encrypted round trip, wrong password, a
truncated or modified file, atomic write, and cloud rotation on a simulated
clock.

## CI

`.github/workflows/ci.yml`: `lint`, `test-backend` (ubuntu and windows, Python
3.12 and 3.13), `test-frontend`, `budget`, `test-ui`, `smoke`. The required
checks for a merge are `lint`, `test-backend`, `test-frontend` and `budget`.

The workflows check out with `actions/checkout`. They did not for a few hours:
the repository was SHA-256, which that action cannot read, and the history was
replayed into a SHA-1 repository to fix it properly. See
[ADR 0009](../adr/0009-sha-1-repository.md).
