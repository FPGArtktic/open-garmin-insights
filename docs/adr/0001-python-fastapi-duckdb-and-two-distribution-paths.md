# 0001. Python with FastAPI and DuckDB, shipped two ways

Status: Accepted

Date: 2026-12-18

## Context

A self-hosted, single-user training and nutrition application for a non-technical
person on Windows or Linux. It must install with one command and need no further
terminal work. It must also run fully offline, analyse several years of activity
data quickly on an old laptop, and expose the same functions to the user
interface and to an MCP client.

## Decision

Python 3.12 or newer, FastAPI on uvicorn, DuckDB in a single file, packaged with
`uv` and `hatchling`.

Two distribution paths, and no others:

1. `uvx open-garmin-insights` or `uv tool install open-garmin-insights`.
2. One self-contained PyInstaller executable per operating system, attached to
   each GitHub release.

Python because the libraries that matter are there: `garminconnect` for the
unofficial API, `garmin-fit-sdk` for FIT files, and the official `mcp` SDK.
DuckDB because the queries are analytical — group a year of activities, aggregate
a time series down to the 2 000 points a chart may receive — and it does that in
process, on one file, with no server to install and no tuning. SQLite would need
the aggregation written by hand; a client-server database breaks the one-command
promise outright.

## Consequences

- **DuckDB allows one read-write process**, which fixes the whole process model:
  a single process owns the database, there is no worker and no queue, and heavy
  work happens in the browser or not at all.
- The frontend must be pre-built and shipped inside the package. Node.js stays a
  development dependency; the user never sees it.
- A wheel needs no compiler on the user's machine, but the PyInstaller
  executables must be built on each operating system, so CI runs a job per
  platform.
- Start-up must stay under two seconds, so `garminconnect`, the FIT parser and
  the LLM SDKs are imported lazily, on first use.
- No installer, no container image, no shell script, ever. Each one is another
  path to support and another thing to explain to someone who has never opened a
  terminal.
