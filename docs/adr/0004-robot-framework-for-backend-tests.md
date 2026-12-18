# 0004. Robot Framework is the backend test framework

Status: Accepted

Date: 2026-12-18

## Context

The project owner asked for the backend tests to be written in Robot Framework
and for CI to run on GitHub Actions. The repository declared pytest as a
development dependency at the time, but no test had been written against it, so
nothing had to be migrated.

## Decision

Robot Framework, and no pytest suite. `.robot` suites under `tests/robot/`;
every keyword they call lives in a thin Python keyword library under
`tests/libraries/` that invokes the real application functions.

**A keyword library contains no assertions.** It returns plain data and the
`.robot` suite asserts on it.

The frontend keeps `vitest` for components and Playwright for screenshots. The
browser-driven interface suite is driven from Robot through
`robotframework-browser`, which wraps Playwright, so the click-through tests live
with the rest of the suite rather than in a second runner.

## Consequences

- A failing test names the behaviour that broke in its own output, because the
  assertion sits in the suite next to the sentence describing it.
- The split is extra indirection for a unit-level check, which pytest would
  express in three lines. That is the cost of the readable report, and it is
  accepted.
- `--pythonpath tests/libraries` is required on every invocation, so it is in
  every documented command and in CI.
- Robot writes return values into `log.html`, which CI uploads as an artifact, so
  **a keyword must never return a secret**. The library that reads developer
  credentials reports only whether a value is present.
- `robotframework-browser` needs `rfbrowser init` once per machine to download
  its browser; CI does it in the interface job.
