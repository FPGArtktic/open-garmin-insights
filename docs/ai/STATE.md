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

The published plan is [../roadmap.md](../roadmap.md); this file is the detail
behind it.

## Agreed on 2026-12-18, not yet built

Scope added after the skeleton was finished. The milestone list is now nine long.

- **Plain export to CSV and JSON** (milestone 2, with backup). Readable by
  anything, explicitly **not** a restore path, and explicitly **not encrypted**:
  the dialog must say so, name the GPS positions it contains, and require a
  confirmation that states the consequence.
- **Training analysis** (milestone 7). The session type is derived from the
  recorded data rather than its name, with the athlete's own percentiles as
  thresholds, and progress is trended per type with a metric that suits the
  type. Rule-based and explainable; no model assigns a type, and the user's
  override always wins. Running and paddling first.
- **Choosing a model in the interface** (with milestone 5). `GET /v1/models` was
  verified against two local runtimes: it works on both, but only `id` can be
  relied on, one adds `name`, `description` and a load `status`, and a listed
  model may be unloaded so the first request takes far longer than a reply.
  Discovery is allowed in offline mode because the endpoint is loopback.
- **Local-model conformance** (milestone 8). An `llm`-tagged suite, excluded by
  default, measuring tool calling rather than fluency, against BitNet b1.58,
  Gemma 4 E4B and Bielik-4.5B-v3.0-Instruct. Gemma 4 E4B's card claims native
  function calling and there are already reports of it calling nothing; tool
  calling is **not** documented for the small Bieliks at all. Both are reasons to
  measure rather than assume. Do not confuse Gemma 4 E4B with the older Gemma 3n
  E4B. Results go in a README table, failures included.
- **Reference machine.** Four cores, **16 GB**, no discrete GPU, 1366x768 — that
  resolution is now part of the screenshot review. 16 GB is what makes the local
  assistant realistic: the application idles under 250 MB, so a 4-to-8B model at
  4-bit fits beside it. The assistant must still never be on the critical path,
  so a machine below the reference, or one with no model at all, loses one screen
  and nothing else.

## Next

Milestone 2: FIT upload with deduplication, the Activities and Recovery screens,
backup export and import, and the plain CSV and JSON export. All of it works
offline from the start.

Build the synthetic fixtures first: `tests/data/` may hold only files that are
synthetic or stripped of GPS positions and device serial numbers. The corpus
copied from the watch is real and is git-ignored; it is for local work, never for
the repository.
