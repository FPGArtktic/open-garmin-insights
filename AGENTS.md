# AGENTS.md

Entry point for coding agents and for anyone new to this repository. Read this,
then [docs/ai/STATE.md](docs/ai/STATE.md) for where the work actually stands and
[docs/ai/PITFALLS.md](docs/ai/PITFALLS.md) for the assumptions that have already
proved wrong here. This file is the facts; [CONTRIBUTING.md](CONTRIBUTING.md) is
the process: how a change is made, the bar it has to clear, and what never enters
the repository.

`open-garmin-insights` is a self-hosted, single-user training and nutrition
application for one person's own Garmin data. Python package:
`open_garmin_insights`. Licence GPL-3.0-or-later.

## Hard constraints

Breaking one of these is not a trade-off, it is a bug.

1. **Two distribution paths, nothing else.** `uv tool install` / `uvx`, and one
   self-contained executable per operating system on each release. No installer,
   container, shell script or batch file. Both paths ship the pre-built
   frontend; Node.js is a development dependency only.
2. **Windows and Linux.** No POSIX-only APIs, hardcoded paths or symlinks; use
   `pathlib` and `platformdirs`. macOS is **not supported**, because it cannot be
   tested here: do not add a macOS runner, executable or code path.
3. **Bind to `127.0.0.1` only.** No `0.0.0.0`, no tunnel, no authentication
   layer. If the port is busy, take the next free one.
4. **One process owns the database.** DuckDB allows a single read-write process.
   All access goes through `db.py`.
5. **Offline mode means zero outbound connections.** All HTTP goes through
   `http.py`, which refuses any non-loopback host while offline. Nothing is
   loaded from a CDN: fonts, icons and libraries are bundled. `db.py` also turns
   DuckDB's extension autoload off, because `read_parquet('https://...')` would
   fetch `httpfs` and then the file without passing `http.py` at all; a dump
   importer therefore takes a local path, never a URL. The Garmin library talks
   through `curl_cffi`, which cannot go through `http.py`, so `garmin/auth.py`
   is its one gate: it refuses offline before the library is even imported, and
   again before every request a session makes (ADR 0020).
6. **The model never invents nutrition values.** Energy and macronutrients come
   from `food_item`. No match means returning candidates or asking. An entry
   based on a model estimate is stored with `estimated = true` and marked in the
   interface. It also never proposes an energy target below the one stored in
   `nutrition_target` unless the person asks to change the targets: this is the
   one assistant rule with a health consequence, so it lives in the tool
   contract (`INSTRUCTIONS` in `mcp_server.py`) where an external client reads
   it, not only in the built-in prompt.
7. **Secrets never reach the database, the logs, an export or the repository.**
   The Garmin password is used once and discarded; only tokens are stored. API
   keys go to the OS keyring, and so does the backup password when a scheduled
   encrypted backup needs it while nobody is present — **only there, and only
   after the user consents**. Without that consent the scheduled cloud backup is
   switched off and only manual backup remains, with the password typed each
   time. A password a schedule can reach is never written anywhere else. The
   one exception, accepted by the owner on 2026-12-24, is the route privacy key
   of [ADR 0030](docs/adr/0030-the-hidden-circle-is-shifted-by-a-secret.md): it
   opens nothing, every file that holds it already holds every position it
   protects, and it must travel in the backup.
8. **No Garmin, Fitatu or Open Food Facts branding, assets or copied
   interface.** Fitatu is a functional reference only.
9. **A route that leaves the computer hides where it started.** The map and the
   share video are the only feature whose output is meant to be shared, and a
   route starts and ends at the athlete's home far more often than not. Every map
   and every exported frame applies a privacy radius around the first and last
   point - 300 m by default - and it is switched off only by an explicit choice
   that states the consequence. The hidden circle is never centred on the point
   it hides: its middle is moved by a keyed shift and the circle widened to
   cover the radius ([ADR 0030](docs/adr/0030-the-hidden-circle-is-shifted-by-a-secret.md)),
   because a circle centred on the door gives the door away. The application uploads nothing and integrates
   with no social network: it writes a file, and the user decides what happens to
   it. See [the roadmap](docs/roadmap.md) and
   [ADR 0007](docs/adr/0007-leaflet-for-the-route-map.md).
10. **The assistant is never on the critical path.** No screen, import,
   calculation or export may require a model to be reachable.

## Commands

```sh
uv sync                                  # backend dependencies
uv run open-garmin-insights              # run (serves the built frontend)
uv run open-garmin-insights --offline    # run in offline mode

npm --prefix frontend install
npm --prefix frontend run build          # into src/open_garmin_insights/static/
npm --prefix frontend run dev            # dev server with an API proxy

uv run ruff check . && uv run ruff format --check .
uv run rfbrowser init                    # once per machine: the browser for the UI suite
uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network --exclude llm tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network --exclude llm --exclude ui tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot-dryrun --dryrun --exitonerror --exclude network tests/robot
npm --prefix frontend run check && npm --prefix frontend run lint && npm --prefix frontend run test
uv run python scripts/check_bundle_budget.py   # after a frontend build
uv run python scripts/generate_docs.py         # regenerate the generated documents
uv run python -m sphinx -W --keep-going -b html docs build/docs   # the documentation site (Python 3.13+, ADR 0034)
```

`--pythonpath tests/libraries` is required, or Robot cannot import the keyword
libraries.

## Where things live

```
src/open_garmin_insights/
  app.py          main(): config, database, uvicorn, browser
  config.py       platformdirs paths, settings
  db.py           the only DuckDB connection; migrations
  http.py         the only outbound HTTP client; enforces offline mode
  migrations/     applied in order, never edited once committed
  api/            FastAPI routers (thin)
  mcp_server.py   MCP tools (thin)
  static/         built frontend (generated, not committed)
frontend/src/     Svelte 5; tokens.css, components/, i18n/, routes/
tests/robot/      the backend test suite
tests/libraries/  Python keyword libraries called by the suites
tests/data/       committed fixtures: the published cryptographic vectors
tests/support/    the independent reader the backup format is compared against
docs/             see docs/index.md
```

Business logic belongs in `garmin/`, `nutrition/` and `analytics/`. `api/` and
`mcp_server.py` only call it, so the interface, the assistant and an external MCP
client always return the same numbers.

## Units

Metric is the default everywhere and imperial is a display setting. **Every
value stored, returned by the API, exported or handed to an MCP tool is SI** -
metres, seconds, kilograms, degrees Celsius, with the unit in the key name - and
nothing about that changes with the setting. `frontend/src/lib/units.svelte.ts`
is the only place that converts, so the interface cannot end up half in one
system. Language and units are independent: Polish with imperial still writes a
decimal comma.

## Rules that catch people out

- **Check the installed version before writing a call** to `garminconnect`, the
  `mcp` SDK, Svelte 5 or DuckDB. All four change often, and each has already
  broken an assumption here.
- **A rule enforced only in a prompt is not enforced.** An external MCP client
  never sees the built-in system prompt, so put the rule in the tool contract.
- **The backend returns error codes, never translated sentences.** The frontend
  turns a code into a message from the i18n files.
- **No user-visible string literal in a component**, and no raw colour or pixel
  literal outside `tokens.css`. A test fails when the two i18n files disagree on
  keys.
- **The performance budget is enforced in CI.** 150 kB of gzipped JavaScript for
  the initial load, 60 kB per lazily loaded screen, 30 kB of CSS, 120 kB of
  fonts. A new frontend dependency needs an ADR with its gzipped size.
- **Tests never reach the network.** A test that needs an outbound connection is
  a bug in the test.
- **Fixtures must be synthetic**, or stripped of GPS positions and device serial
  numbers. Real FIT files, databases and backups are git-ignored; check
  `git status` before committing.
- **A FIT file's exercise `category` does not identify the exercise.** It is a
  three-entry array whose order changes between successive sets, with `unknown`
  usually inside it. Never promote an entry to "the exercise". The strength
  `weight` is `0.0` or absent on every set measured, so never store `0.0` as a
  load — though the field can hold one, so a positive value is real. And a pool
  "length" is the watch detecting a turn, not a measured distance: see
  [ADR 0010](docs/adr/0010-sets-and-lengths.md).
- **Never prefetch map tiles**, and never walk a zoom range: the OSM tile policy
  forbids bulk downloading and a single-user application has no excuse for it.
  Tiles go through `http.py` like every other request, are cached on disk and
  reused. `© OpenStreetMap contributors` stays visible on every map and ODbL
  attribution is burned into every exported image and video frame that draws
  tiles - a licence condition, not decoration. Today's exports draw none
  ([ADR 0007](docs/adr/0007-leaflet-for-the-route-map.md)). The browser asks the
  application for tiles (`/api/tiles/...`), never the tile server, and a test
  never asks OpenStreetMap: `OGI_TILE_URL` points every test at this computer. **Open Food Facts is ODbL on the same terms**: its
  attribution is shown in the interface wherever its data appears, not merely
  credited in the README, and its requests carry a descriptive `User-Agent`: the
  application, its version and the project's contact address, one constant in
  `http.py` (`CONTACT_EMAIL`, the repository URL while it is empty), never the
  address of whoever runs a copy. The map is **flat**: 3D terrain and a flyover camera
  are out of scope, so no vector renderer is needed.
- **Backup encryption is specified, not designed.** Argon2id parameters, the
  per-file salt, 1 MiB STREAM chunking, the nonce layout and the authenticated
  header are all fixed in
  [ADR 0011](docs/adr/0011-backup-encryption.md). Use it as written: do not
  design a scheme, do not implement primitives, and do not reach for a cipher
  cascade. The required tests all pass against a construction that reuses a
  nonce, so they cannot be what you check it with. What can:
  `tests/robot/crypto_vectors.robot`, which runs the published AES-GCM and
  Argon2 vectors and makes an independent reader agree with this one about a
  normal file, a wrong password, a flipped byte, an edited header and a missing
  tail. It catches a primitive computed wrongly and a format only this code
  agrees with. It does not catch a nonce reused across two files, which is still
  the salt-per-file rule's job. What is and is not checked is set out in
  [docs/dev/security.md](docs/dev/security.md).
- **Ask before adding a dependency** that is not already in use. The ones added
  without being planned are recorded in
  [ADR 0005](docs/adr/0005-dependencies-outside-the-stack-table.md).

## Documentation is part of the definition of done

A change is not finished until the affected documents change in the same commit:
[docs/](docs/index.md), `CHANGELOG.md`, and both user guides for anything a user
can see. `docs/dev/mcp-tools.md` and the schema listing in `docs/dev/database.md`
are generated; CI fails when they are stale. The documentation site is built from
`docs/` as a test in `docs.robot`, warnings as errors, so a link to a missing page
or heading fails it; never suppress a warning to make it pass
([ADR 0026](docs/adr/0026-a-documentation-site.md)). Record a significant decision as an
ADR in [docs/adr/](docs/adr/), and never edit an accepted one — supersede it.

Code, comments, commits and documentation are in English. Conventional Commits.
