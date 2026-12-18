# State

Read this at the start of a session; update it at the end of one.

Updated: 2026-12-18.

## Milestone

**1 of 9 — Skeleton.** Complete, documentation included.

## Done

- Packaging: `pyproject.toml`, committed `uv.lock`, console script, `python -m`
  entry point. The wheel ships the built frontend (`artifacts` in hatch).
- `config.py`: platformdirs paths, `OGI_DATA_DIR` and `OGI_DOCUMENTS_DIR`
  overrides, settings load and atomic save, default language from the OS locale.
- `db.py` and `migrations/0001_init.sql`: 19 tables, schema version 1, one
  connection, a cursor per thread pinned to UTC, migrations from
  `importlib.resources`. No foreign keys, deliberately.
- `http.py`: the only outbound client, offline guard on the request hook,
  `trust_env=False` while offline.
- `app.py`: FastAPI on 127.0.0.1, free-port search, SPA static files, JSON 404
  for unknown `/api` paths, MCP mounted at `/mcp` without a redirect.
- `api/`: health, meta, settings read and write, meal slots.
- Frontend: tokens, self-hosted IBM Plex, 16 components, `/dev/components`
  gallery, i18n in `en` and `pl`, theme and language switching, nine lazily
  loaded screens, all placeholders but Components.
- Tests: 65 Robot tests (52 without the interface suite) and 11 vitest tests.
- CI: six jobs, all green, on Ubuntu **and Windows**, Python 3.12 and 3.13.
- Documentation: this tree.

## Verified, not assumed

- Robot Framework runs green on `windows-latest`, subprocess start and stop
  included.
- Bundle: entry JavaScript 28.5 kB of 150, CSS 4.3 kB of 30, largest screen
  5.1 kB of 60, fonts 104.8 kB of 120.
- The 191 activity files copied from the author's Fenix 7 all parse with
  `garmin-fit-sdk`, with session, laps, records, `time_in_zone` and GPS.

## Known issues

- **`release.yml` has never run.** Do not push a `v*` tag before a
  `workflow_dispatch` dry run: the PyInstaller bundling of `static/` and the
  migrations is unverified.
- The package is not on PyPI, so `uvx open-garmin-insights` does not work yet.
  The README must not claim it does.
- The offline install path (wheel plus dependency wheels,
  `uv tool install --no-index --find-links`) is written nowhere because it has
  not been run.
- The user guide is a skeleton: structure and headings only, no screenshots.
  Screenshots come from a Playwright script against seeded demo data, in both
  languages; that script does not exist yet.
- ADRs 0007 (Leaflet) and 0008 (MTP) are Proposed. Neither dependency is added.

## Next

Milestone 2: FIT upload with deduplication, the Activities and Recovery screens,
backup export and import, and the plain CSV and JSON export. All of it works
offline from the start.

Build the synthetic fixtures first: `tests/data/` may hold only files that are
synthetic or stripped of GPS positions and device serial numbers. The corpus
copied from the watch is real and is git-ignored; it is for local work, never for
the repository.
