# State

Read this at the start of a session; update it at the end of one.

Updated: 2026-12-28.

## The repository is public, 2026-12-28

The owner said the repository could go public "jak wszystko bedzie git" and
chose to rewrite history for an e-mail address that one README commit had
carried (2026-12-27, `8bd4b69` onwards; the old history is kept outside the
repository as a bundle). GitHub still served the old commits by hash and listed
the force-push in the repository's activity, so on 2026-12-28 the owner chose
to delete the GitHub repository and create it again under the same name. Done
the same day: created private with the old description, topics and features,
`main` pushed alone, then checked from outside before the switch: a fresh
clone holds 222 commits with no trace of the address and only `outlook.com`
authors; the old `db90764`, `d7b5a85` and `6c768f3` answer 404 on the API and
cannot be fetched; the activity log shows one branch creation and nothing else.
Then made public.

- **CI runs for the first time.** On the private repository every job was
  refused for billing; on the public one the standard runners started at once.
  The first run, on `785216b`, passed every job: lint, the backend on Ubuntu
  and Windows with Python 3.12 and 3.13, the frontend, the budget, the
  interface suites in Chromium and the smoke test on both systems. A dry run
  of `release.yml` (dispatched by hand, nothing published) built the frontend,
  the wheel and sdist, and both one-file executables.
- **GitHub's first security alerts**, on that push: docutils 0.22.4, locked
  for Python 3.12 only, carries GHSA-c3cf-rq9c-2hg9 (high, LaTeX writer) and
  GHSA-v94f-35v7-v735 (medium, HTML writer). It came in through Sphinx, in the
  `docs` group, which the application, the wheel and the executable never
  carry, and it only ever read this repository's own files. No Sphinx release
  for 3.12 accepts docutils 0.23.1, so the agent limited the `docs` group to
  Python 3.13 and later and the site's build test skips on 3.12, by version
  (ADR 0034, decided under "podejmuj sam decyzje"; the alternative was
  dismissing the alerts as no risk). Lock: docutils 0.23.2, Sphinx 9.2.0 only.
  GitHub closed both alerts as fixed after the push.
- **Left for the owner**, and only for the owner: publishing a first release
  (a `v*` tag makes `release.yml` build a *draft* release; the `uv tool
  install` path also needs a PyPI account, which `release.yml` does not use),
  connecting Read the Docs (an account on another service), and the weather
  (one real Garmin login to answer `scripts/probe_garmin.py`).
- Lost with the old repository: 136 workflow runs, almost all of them refused
  before they started. GitHub can restore a deleted repository to its owner for
  about 90 days; restoring it would bring the old commits back, so it must not
  be.
- Not done, and not the agent's to do: connecting Read the Docs (an account on
  another service; ADR 0026 still describes the site as published nowhere).

## Windows 11 verified, 2026-12-27: every Windows CI step, by hand, in a VM

GitHub Actions does not run (no paid plan), so the Windows jobs of `ci.yml` and
`release.yml` were repeated by hand. Windows 11 Enterprise LTSC 2024
**Evaluation**, build 26100.1742, en-US, from Microsoft's evaluation page
(the ISO link served straight from Microsoft's download host, no form filled
in; the owner said yes to the evaluation and its licence). Installed unattended
in a KVM virtual machine on debian-srv with a TPM 2.0 emulator and Secure Boot,
SATA disk, `e1000e` network, a local throwaway account. Not a `windows-latest`
runner, and not Home or Pro. The evaluation expires on 2027-03-27.

The code went in as a `git bundle` (tracked files only, so nothing under
`data/` or `.claude/` could reach it) and was cloned with Git for Windows'
defaults, so every file was checked out with CRLF, as on a runner. The frontend
was built on Linux in a Node 22 container, as CI's artifact is.

- **Backend suite, Python 3.12 and 3.13**: dry run with `--exitonerror`, then
  `--exclude network --exclude llm --exclude ui`. First run on `eef39cf`: 3.12
  passed, 3.13 failed one test, *The Schedule Runs A Sync By Itself After
  Start-Up*, "cannot join thread before it is started". A race in
  `JobBoard.start`: the job was listed before its thread started. What was seen
  is the test's join; that a shutdown in the same gap would close the database
  under the worker is read from the code, not observed. Fixed in `555bd59` with
  `jobs.robot` (red on the old code) and a PITFALLS entry. Second run, from a clean copy of the VM: **973 tests,
  966 passed, 0 failed, 7 skipped on both**. The seven skip on purpose: two need
  local data no checkout has, five are Linux's own paths.
- **Wheel smoke**: built on Windows, installed into a clean venv, healthy after
  3 to 5 s, `GET /` 200.
- **One-file executable**: PyInstaller with `--noconsole`, 55 MB, healthy after
  11 to 12 s. Defender with real-time protection on, updated to signatures
  1.467.203.0, scanned it: **no detection**. SmartScreen was not exercised: the
  file was built inside the machine, never downloaded, so it carries no
  mark of the web.
- **Started as a double-click starts it**: `Start-Process` with no redirected
  streams and no `OGI_*` variables. Healthy, database and log in
  `AppData\Local\open-garmin-insights`, `backups` and `exports` created under
  Documents, the browser opened, and `POST /api/quit` (the Quit button) ended
  the process with exit code 0. Secure Boot reported on and the TPM present
  and ready, read inside Windows, not only from the QEMU command line.
- **Keyring probe**: Windows reports `ready`.
- **Offline install** from the README, with every outbound connection blocked by
  the firewall: installed, started with `--offline`, served the interface and
  the guide. It showed the README's export command had been wrong since the
  `docs` group became a default group: `--no-dev` kept Sphinx and its theme in
  the folder (86 wheels instead of 58). Now `--no-default-groups`; re-verified
  on Linux in a network namespace too (57 wheels).

- **Interface suites (`ui`)**, which CI runs on Linux only: after `rfbrowser
  init` in the VM, headless Chromium, the first run gave 328 tests, 325 passed.
  All three failures were the tests', not the application's: an unread console
  pipe that fills at 4 KiB on Windows, a second application started in a folder
  the first still held, and a budget check timed against the lazily fetched
  tile map. Fixed in `2c40228` (PITFALLS has them); the second run: **328 of
  328**.

Not covered: a real desktop session (everything ran over SSH, the browser
headless) and Windows 10. Linux full default run on the same commit: 1323
tests, 1301 passed, 0 failed, 22 skipped (the `llm` suites).

## BitNet b1.58 measured, 2026-12-27: calls no tool

debian-srv came back. `bitnet.cpp` (`microsoft/BitNet` `0b341e5`, llama.cpp
build 9918) was built there in a Debian 13 container with clang 19, for AVX2 and
without shared libraries, and run on pc-arch's processor. One run of each
setup on `e7743c5`, nineteen tools: **0 of 10 with its own template** (no place
for tools; 663-token rules; every answer ran to the length limit as echoes or a
counting loop) and **0 of 10 with the Llama 3.2 template** (7 216 tokens, refused
by a 4 096 context). The runtime answers a plain question correctly. Microsoft's
GGUF needed `--override-kv tokenizer.ggml.pre=str:llama-bpe` and the chat
template from its `tokenizer_config.json`, because the GGUF's own drops system
messages. Report, README (both), roadmap and changelog updated.

## Four open items decided, 2026-12-27: none of them is built

All decided by the agent under "podejmuj sam decyzje", each recorded with its reason, each the
owner's to overrule:

- **`save_training_plan`: not built.** The brief lists it among the MCP write tools, but no
  table, no screen and no decision stand behind it, and the training section puts prescribing
  workouts out of scope. A plan stored by a tool and shown nowhere in the application would be
  a notes field only a model writes. To revisit: a screen that shows a plan first, then a table,
  a migration and an ADR.
- **No paddling line, no race equivalents** (ADR 0025, "Decided"): neither would be a
  measurement of this athlete. Stroke rate is recorded there as the candidate to measure first.
- **No photograph off this computer**, not Claude behind a per-use choice and not a model on
  the home network (ADR 0033).
- **Weather stays blocked**: it needs one real Garmin account to answer
  `scripts/probe_garmin.py` once; nothing is parsed from memory.

## A photographed food matched to a stored product, 2026-12-27 (ADR 0015 accepted)

Decided by the agent under "podejmuj sam decyzje", the reverse of the reading ADR
0015 had proposed: a matched row takes the product's figures and **stays an
estimate**, because its weight is the model's guess and so is its energy. The
person matches it -- the model's name only starts the search of their own
products, nothing is preselected -- and the server reads the product's name and
figures itself (`diary.GuessedPortion`); a row naming a product and carrying a
figure or a name is refused with 422. Only `food_item` is searched, not the
imported catalogue; MCP is unchanged. The brief, ADR 0015, `api.md`, the guide
in both languages, the changelog and the testing notes say so. 1298 tests.

## `activity_range`, 2026-12-27: an MCP tool for a stretch (ADR 0031, decision 11 revised)

Decided by the agent under "podejmuj sam decyzje": without it, an external client
asked for an average over part of an activity has only `query_sql`, and a plain
mean of the samples is the wrong answer `analytics/selection.py` exists to avoid.
It calls `selection.summarise` and nothing else; `mcp_tools.robot` holds its answer
equal to `GET .../range` and checks it carries no position. Nineteen tools now.
The local-model report was not re-run for nineteen. `MAX_RANGE_S` moved into
`selection.py`, where both callers read it.

## The documentation site, 2026-12-27: built, published nowhere (ADR 0026)

The owner asked for Read the Docs on 2026-12-23, ruled out a paid plan on
2026-12-27 ("platnego planu nie bedzie") and told the agent to decide the rest.
The repository is private and making it public was not chosen, so the site is
built and published nowhere. ADR 0026 is Accepted by the agent, and says so.

- `docs/conf.py`: Sphinx 9 with MyST-Parser and Furo, reading `docs/` as it is.
  The navigation is injected into `docs/index.md` in memory, and the guide's
  chapter order comes from each guide's own numbered index. Links into
  `docs/ai/` and to files outside `docs/` go to the repository, but only when the
  file exists. No page carries Sphinx syntax.
- A `docs` dependency group, installed by a plain `uv sync` through
  `[tool.uv] default-groups`. The lock picks Sphinx 9.2.0 on Python 3.13 and
  9.1.1 on 3.12, because 9.2 needs 3.13; both build clean.
- **The gate is a Robot test** (`docs.robot`, tag `docs-site`), not a CI job,
  because GitHub Actions does not run here. Warnings as errors, none suppressed;
  a planted broken anchor failed it. Zero warnings today, where the trial build of
  2026-12-23 had 91: the navigation and the link rewrite account for all of them.
- No `.readthedocs.yaml`: untestable without an account and a public repository.

## The fasting counter, 2026-12-27: built (milestone 4, ADR 0032)

The owner answered "tak" to "Czy mam zbudować licznik postu na osobnej
zakładce?" on 2026-12-27, which settles the ambiguous "nie rob tego" of
2026-12-22. In the same message: "podejmuj sam decyzje" -- decide the open
product questions and record each with its reason. Every design choice in ADR
0032 is therefore the agent's, and the ADR says which are which. It is Accepted
because the feature is the owner's and the owner delegated the design; any of the
choices can still be overruled.

- Migration 0006, `fast`: `started_at`, `ended_at` (`NULL` while running),
  `goal_hours` (1 to 168, or `NULL`), `note` (500 characters). `SCHEMA_VERSION` 6.
- `analytics/fasting.py` and `api/fasting.py`: five endpoints under `/api/fasts`.
  "One running fast" is checked in code inside a transaction, because DuckDB
  refuses a partial unique index ("Creating partial indexes is not supported").
  Every rule has its own code, and a time without an offset is refused.
- `Fasting.svelte` and `FastingRing.svelte`, between Nutrition and Body weight:
  offered goals 16, 18, 20 and 23 hours, any number, or no goal; nothing selected
  on a first fast, the last goal afterwards. Elapsed and remaining both shown,
  and the time beyond the goal past it. A token of its own, `--fasting`.
- **What the referenced app has and this does not, on purpose:** fasting stages
  ("from Ketosis to Autophagy" on its iOS listing), named plans (16:8, OMAD),
  water reminders, streaks. The ring shows hours and the goal. **The app itself
  was never run**: its Play page renders client-side, so its website and its iOS
  listing were read instead, on 2026-12-27.
- Tests: `fasting.robot` 22, `ui_fasting.robot` 13, vitest 12 more. The offline
  audit walks `/fasting` too. The
  pictures freeze the page's clock (see testing.md), so they do not churn.
- No MCP tool and no Overview tile: nothing asked for either, and a fast is not
  something the assistant needs to read to answer about training or food.

## Selecting a range on a chart, 2026-12-27: built (milestone 6, ADR 0031 proposed)

The owner asked for it on 2026-12-18 and deferred it. On 2026-12-27 they said
"rob dalej" (carry on), which the agent read as permission to build it. That
reading is the agent's, not an explicit yes to this feature, so ADR 0031 is
Proposed and every rule in it is open to the owner.

- `analytics/selection.py` and `GET /api/activities/{id}/range?start_s=&end_s=`.
  The figures are computed over the stored records, never over the drawn points.
  - The range snaps to the records inside it, and fewer than two records gives
    nulls.
  - A record stands for the interval ending at it, so adjacent stretches add up
    (1.8·10⁻¹² worst case over the author's 191 activities).
  - Moving uses `classify.py`'s rule, except a swim, where only 0 m/s stands
    still.
  - Means are time-weighted. Speed is distance over the same moving time.
  - Climb and descent use the route's hysteresis run from the activity's start,
    scaled to the watch's climb.
  - Zones use the file's high boundaries. Laps count when they share time with
    the stretch.
- The series answer gained `last_elapsed_s`, so a drag to the edge reaches the
  last record.
- `Chart.svelte`: an opt-in `selectable` turns uPlot's drag into a persistent
  selection, drawn without a rebuild. Every other chart still zooms on a drag.
  `RangeSelection.svelte` is the panel: sliders for the keyboard, a clear
  button, a polite live region, a 200 ms settle, and stale replies aborted.
  `DataTable` gained `marked` rows for the laps touched.
- On the author's data, a whole-activity selection matches the session distance
  exactly and the lap climbs at median 0.98. Its moving time is median 0.937 of
  the timer: 0.80 on hikes, 0.94 on walks, 0.998 on runs. That is real standing
  still, which the timer counts; lower floors were measured and did not close
  it. The panel says so in one sentence. Details in ADR 0031.
- Tests: `selection.robot` (16; nine deliberate breakages, each caught) and
  `ui_selection.robot` (7). The frontend has two new `zoneRange` unit tests,
  since the helper moved to `lib/zones.ts`.
- Also on 2026-12-27: `ui_photo.robot` left one Polish server running per run;
  seventeen were found and stopped, and the test has its own teardown now
  (PITFALLS). The README's "not yet" column was stale in four rows, and all four
  were corrected: the street map, sets and lengths, the map chapter, and this.

- A review before pushing found two bugs, both fixed and covered:
  - One theme toggle took the stretch off all four charts, because uPlot settles
    its scales after construction. The stretch is now drawn from uPlot's `ready`
    and `setSize` hooks, plus a listener after uPlot's own double click.
  - A watch climb of exactly 0 multiplied the descent by zero. The climb is now
    trusted at nought and the descent kept.

Open for the owner: accepting ADR 0031, and whether an MCP tool for a stretch is
wanted. None was added.

## The street map under the route, 2026-12-24: built (ADR 0007 accepted)

The owner answered "tak" on 2026-12-24 when asked whether Leaflet and
OpenStreetMap tiles could be added as ADR 0007 proposes; the ADR is now Accepted,
with what was measured in its status note.

- `tiles.py` and `GET /api/tiles/{z}/{x}/{y}.png` (`api/tiles.py`): one tile,
  from `<data>/cache/tiles/` while fresh, else fetched through `http.py`,
  conditionally when an old copy exists. Caching headers honoured, seven days
  when there are none; `403`/`429` stops fetching for ten minutes; a stale tile
  is served when the tile server fails; nothing but a PNG of at most 1 MiB is
  kept. Offline: the disk only, else `409 tiles_offline`. `OGI_TILE_URL`
  overrides the address.
- `RouteTileMap.svelte`: Leaflet 1.9.4, its own chunk (46.2 kB gzipped with its
  stylesheet inside), loaded only when the screen is online; offline the SVG
  `RouteMap` stays and Leaflet is never fetched. One polyline per stretch over a
  casing in the page's background, so the line reads on a light map in the dark
  theme; credit and zoom titles in both languages, following a language switch;
  animations held to 150 ms or off. Every runtime dependency's licence is written
  to `static/licenses/` by the build.
- Tests: `tiles.robot` (15, ten deliberate breakages each caught), three more in
  `ui_route.robot` against a fake tile server, the offline audit pointing tiles at
  `192.0.2.10` and asking for one. Every application a browser suite starts gets
  a dead loopback tile address unless the suite starts a tile server, so no test
  reaches OpenStreetMap. Full default run: see the commit.
- ~~Open, and the owner's: the User-Agent names the repository.~~ **Decided
  2026-12-24:** the owner gave the project's contact e-mail. It is one constant,
  `CONTACT_EMAIL` in `http.py`, written in by the owner (the privacy plugin will
  not let an agent type the address), and both Open Food Facts and the tile
  server get `open-garmin-insights/<version> (<address>)`; while it is empty they
  get the repository URL as before. A test in `offline.robot` checks whichever
  form applies. **The owner wrote the address in on 2026-12-24 (65253a0)**, so
  both services now get it. ADR 0007, accepted, says the header names the
  repository; this note is the correction.
- The video and the image still draw no tiles, so no ODbL credit is burned into
  them; if tiles are ever drawn into an export, the credit goes with them.
- **Measured once against the real tile server**, on the synthetic loop (placed in
  the Sahara, so the tiles show sand and one road, not streets): ten tiles at
  zoom 14 fetched once each over TLS, every one answered with an `ETag` and no
  `Last-Modified`, and `max-age` between about 17 hours and 5.5 days, which was
  kept; opened again in a fresh browser, all ten came from the disk. Real tiles
  read well in both themes with the casing.
- **Budget, as a sum:** the per-file check passes (map chunk 46.3 kB), but an
  activity screen online loads Activities 13.4 kB + the map 46.3 kB + the chart
  chunk 22.9 kB = 82.6 kB gzipped after the initial bundle. The budget is
  written and checked per file; whether a screen's chunks should be summed is
  not decided anywhere.
- The guide's and README's route pictures show the test suite's grey grid under
  the OpenStreetMap credit, not a real map, because no test may fetch real tiles.
- **Decided by the agent, not the owner:** the licence files written by the
  build, the browser keeping a tile for 24 hours, the ten-minute back-off, at most
  four tiles fetched at once, the exports staying without tiles, and no limit on
  the size of the tile cache (it grows with the areas opened; deleting it is
  safe, and the privacy chapter says so).
- Windows not tried: in particular whether a refused connection to
  `127.0.0.1:9` is quick there, which the browser suites without a tile server
  rely on.

## The hidden circle moved off the door, 2026-12-23: built

The owner chose the remedy on 2026-12-23, "tajne przesunięcie środka": a secret
shift of the circle's middle. Every parameter is the agent's, recorded in
[ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md), Proposed.

- `analytics/route.py`: each end's hidden circle is centred on a point moved off
  it by up to half the radius and is wider by as much, so everything within the
  radius stays hidden and the hidden area reaches between one and two radii. The
  shift comes from HMAC-SHA256 of a 32-byte key over the node of a grid of 200 m
  cubes in Earth-centred coordinates and the radius, blended trilinearly between
  the eight corners and normalised, then spread evenly over the disc. Keyed by
  place, not by activity; the radius is hashed in, not scaled.
- Migration 0005, table `privacy_key`: made with the database (`db.initialise`),
  never replaced; a restore of a backup from before 0005 keeps the key in use. In
  the backup (`export.backed_up_tables`), out of the plain export (`KEY_TABLES`)
  and out of `query_sql` (`HIDDEN_TABLES` plus an empty view). Not in any answer.
- Grid sized between two measurements: the author's ends round home scatter 44 m
  in nine of ten (100 m at most), and a known place near the door shares its
  shift. A first draft at 0.01 degrees gave the door back from a known place
  300 m away to a median of 32 m; at 200 m cubes, 136 m.
- `route_privacy.robot` (15): attacks from the drawn ends only. With forty keys
  the fitted middle lay a median of 103 m from the door, never within 30 m. Ten
  deliberate flaws were each caught by the test that names them.
- Interface text says "at least N m"; the guides explain what the shift does and
  does not protect, in both languages. Route pictures in the guide regenerated
  (a fixed key in `OgiRoute`, so they are the same on every run).
- **What it leaves:** the door is narrowed to a disc of half the radius, not
  hidden; the first drawn stretch shows the street; a known place 100 m away
  still teaches part of the shift (median miss 55 m); two radii give two
  overlapping discs; videos made before the change by development copies still
  give it away. All in ADR 0030 and `docs/dev/security.md` section 4.
- **Decided by the owner, 2026-12-24, and built:** (1) the figures on a share
  video or image count the drawn route only: with anything hidden, every counter
  and `elapsed_s` start at zero on the first drawn point, stand still across a
  hidden gap, and `totals` are the drawn stretches' sums (ADR 0030 decision 6);
  the two leak tests are turned round, and counting from the start again or
  across a gap each failed a test. The export dialog says the figures cover the
  drawn route only. (2) The key stays in the database and every backup as an
  exception to hard constraint 7 (AGENTS.md rule 7, ADR 0030 decision 5).

## Another site kept out of the server, 2026-12-23: built

Built on [ADR 0029](../adr/0029-another-site-is-kept-out.md), Proposed: the agent's
call under the owner's standing instruction, not the owner's decision.

- `guard.py`, one plain-ASGI middleware in front of everything: a non-loopback
  `Host` gets 421 `foreign_host` on every path; a write whose `Origin` is not the
  page's own scheme, name and port gets 403 `foreign_origin`; for `/api` and `/mcp`
  a `Sec-Fetch-Site` other than `same-origin` or `none` gets 403 too. No `Origin`
  and no `Sec-Fetch-Site` passes: measured, Node's `fetch` and Python's `httpx`
  send neither, so MCP clients and scripts are unaffected.
- Stricter than the MCP SDK, whose own check accepts any loopback port as an
  origin: a browser-based MCP tool on another port is refused. The user guide's
  MCP chapter says so; the SDK's check still stands behind the guard and is
  tested alone.
- Every test client moved from Starlette's `testserver` to `http://127.0.0.1`.
  The Vite proxy works only because `changeOrigin: false` keeps the page's Host;
  checked through a running dev server (own page 200, foreign origin 403).
- `guard.robot` (11) and one test in `off.robot`; each check was switched off in
  turn and a test failed every time.

## The route as a video and an image, 2026-12-23: built, without tiles (milestone 2)

Built on [ADR 0028](../adr/0028-the-route-video-and-image.md), Proposed, which is
this repository's reading of the specification, not the owner's decision. It
closes the last unblocked item of `.claude/NEXT.md`.

- The route answer gained, per point, `moving_s` and `ascent_m` from the start
  (over every record, hidden ones included, scaled to the activity's own figures)
  and `totals`. Since 2026-12-24, with anything hidden, they count the drawn route
  only (ADR 0030 decision 6). Climb uses a 1 m hysteresis, measured on the author's 184
  activities with a gain: a plain sum of rises was 3.3 times the watch's figure at
  the median, the hysteresis 1.22. An activity with no gain of its own gets no
  climb counter.
- `POST /api/activities/{id}/route-export?size=` (`route_export.py`): the page
  sends the finished bytes; the server reads the kind from the first bytes,
  refuses the three form content types and none (415), anything over 256 MiB
  (413), a route hidden whole (409), and writes through a `.partial` renamed into
  a free name in the exports folder.
- `frontend/src/lib/routeVideo/`: frame planning and camera (pure), canvas
  drawing, `VideoEncoder` with a hand-written MP4 writer, `MediaRecorder` WebM
  where WebCodecs is missing. `RouteExportDialog.svelte` is its own chunk, 7.7 kB
  gzipped. Colours follow the theme in use; words, `Intl` and units the interface.
- **A figure the activity lacks is left out, and a value unknown at a frame is a
  dash, never 0** (`routeVideo/figures.ts`). The first version passed 0 to the
  speed formatter, which prints "0.0 km/h": a made-up figure in a shared file.
- Tests: `route.robot` 25 (13 new, eleven mutations each red, a connection broken
  off mid-file among them), `routeVideo.test.ts` 19 in vitest (three mutations
  red), `ui_route_export.robot` 7, which decodes the MP4 and the forced WebM in
  the browser's own decoder from the files on disk. Full run before the last
  fixes: 1184 of 1184; the route suites again after them: 39 of 39.
- Looked at, not only asserted: frames of the synthetic loop, and of three of the
  author's own activities imported into a throwaway folder (a 34 km paddle, a walk
  that passes home six times, a run), in Polish, landscape and portrait. Nothing
  from them is committed. The paddle's climb counter reaches the watch's own
  249 m on a river; that is the watch's figure, shown as the activity screen
  shows it. Chromium encodes H.264 in software only here, so the MP4 path needs
  no graphics card. The first two frames can show faint blocks in a flat
  background; recorded in ADR 0028, not fixed.
- **Found on the way: the API checked neither `Origin` nor `Host`.** Closed the
  same day by `guard.py` (ADR 0029, Proposed): see the next section.

## The route without its ends, 2026-12-23: built, without tiles (milestone 2)

Built on [ADR 0027](../adr/0027-the-route-and-its-privacy-radius.md), Proposed,
which is this repository's choice, not the owner's; the 300 m radius and the
confirmed "off" are the specification's.

- `GET /api/activities/{activity_id}/route` (`analytics/route.py`): positions
  within `privacy_radius_m` of the first or the last stored one removed in DuckDB
  (haversine), a mid-run pass by home a break between segments, thinning by
  stride so every point is a stored record. The radius is the setting only; a
  damaged stored value reads as 300.
- `RouteMap.svelte` on the activity screen: SVG, Web Mercator, one path per
  segment, the radius stated with a link to Settings. `RoutePrivacyPanel.svelte`
  in Settings: 100 m to 1 km saved at once, "off" through a `ConfirmDialog`.
- **No tiles and no Leaflet**: ADR 0007 is untouched and still the owner's. (True when
  written; accepted and built on 2026-12-24, see the top.)
  The share video and the static image are in the section above.
- Tests: `route.robot` (12, every radius rule red-proved), `ui_route.robot` (7;
  "off" without the dialog and Cancel that saves both red-proved).
- `ConfirmDialog` now ignores a `close` event that arrives after the dialog has
  opened again (Chromium fires it a frame late); found by a full run, reproduced
  on purpose in `ui_route.robot`. Shared by every dialog. See PITFALLS.
- The README's demo runs go round a loop as long as the run, so the activity
  picture shows a route; the pictures' privacy check allows 0.05 degrees round
  23.5N 12.25E.
- Full run on 2026-12-23 after all of it: 1165 of 1165 (`llm` excluded). Pushed;
  CI did not start, because GitHub refuses Actions until the account's billing is
  fixed, so nothing has run on Windows.
- Next unblocked work at the time: the static route image and the share video,
  now built (section above).

## A meal read from a photograph, 2026-12-23: built (milestone 8)

Built on [ADR 0015](../adr/0015-reading-a-meal-from-a-photograph.md) while it is
still Proposed; its new "As built" section lists the choices made here as this
repository's, not the owner's.

- `POST /api/nutrition/photo` (`api/photo.py` over `llm/photo.py`): the image is
  the raw body, never a multipart file (Starlette would spool one over 1 MiB to
  disk), sent to the assistant's OpenAI-compatible endpoint and dropped. Rows come
  back with per-field `problems`; only an answer that cannot be read as rows is
  refused whole.
- **This computer only, in either mode**: the address is checked, and
  `HttpClient.sdk_client(local_only=True)` puts the loopback rule on every
  request of that client, redirects included. Online, a LAN model is refused as
  firmly as Claude. `GET /api/assistant/status` gained `reads_photographs`, and
  the diary shows **From a photograph** only when it is true.
- `POST /api/nutrition/estimates` -> `diary.log_food_estimates`, which
  `log_food_estimate` now delegates to: same checks, one transaction, all or none.
- `frontend/src/routes/PhotoPanel.svelte`: shrinks to 640 px on a canvas and
  re-encodes as JPEG (drops metadata), an editable table with marks as you type,
  add and remove, save as estimates with a basis naming the model and its
  proposal. `contain: inline-size` keeps the table from widening the page.
- Tests: `photo_api.robot` 13, `ui_photo.robot` 5, `photo_proposal.robot` 17.
  Mutations shown red: logging the photograph, a per-row save, the redirect guard,
  all three address checks together, the browser's shrinking, the macronutrient
  check.

**Not built, and why:** matching a photographed food to `food_item`. Whether
such an entry is an ordinary one with a guessed weight or stays an estimate is
the owner's question (open decision 3 below); until it is answered every row is
saved as an estimate, the reading that can never pass a guess off as a
measurement. Also not built: the per-use choice to send a photograph to Claude
or to another machine. Both are the owner's to ask for. *(Both decided on
2026-12-27 by the agent at the owner's request: matching built, still as an
estimate, ADR 0015; nothing off this computer, ADR 0033.)*

## The final model measurement, 2026-12-23: eighteen tools, and photographs

`docs/dev/local-models.md` and the README tables now carry the final runs, on
`27edaaf` (eighteen tools, the "claim a write only after the tool answered"
rule): E4B and 26B A4B 50/50, 12B 49, gpt-oss and Qwen3-VL 8B 48, Llama 16.
Photographs (`llm_vision.robot`, six photographs in two languages, judged on the
name): E4B 57/60, 12B 50, Qwen3-VL 48, 26B 60; E4B on the processor alone 11/12,
median 55 s. The oatmeal's words were widened to what the picture shows (almonds,
strawberries) and both tallies are published. 26B's times are from its first two
runs only: generation slowed from the third run on, for a reason not established.

- The measurement worktrees under the scratchpad are removed. The raw replies
  stay in the scratchpad only (`quality/final-27edaaf`, `vision/runs`).
- Settings still shows every model as unmeasured: nothing reads the report yet.

## Sets and lengths, 2026-12-23: stored, shown and edited (milestone 7)

Built on [ADR 0010](../adr/0010-sets-and-lengths.md) while it is still
Proposed, as 0024 and 0025 were; its new "Implementation" section lists the
choices made here, the flag thresholds first, as the implementer's rather than
the owner's.

- Migration 0004: `activity_set`, `activity_length`, and `pool_length_m`,
  `pool_length_unit`, `num_lengths`, `total_reps` on `activity`. Schema version 4.
- The importer stores sets and lengths with `INSERT OR IGNORE` and never deletes
  them, so the athlete's label, load and exclusion survive every re-import; a
  duplicate upload adds the missing ones and reports `sets_and_lengths_added`.
- `analytics/sets_and_lengths.py`: per-session summaries, flags with reasons,
  no volume without a load, idle lengths kept out of every pace, figures per
  stroke. Endpoints `GET`/`PUT .../sets` and `.../lengths`; the detail carries
  `strength` and `pool`. MCP tools `strength_sets` and `pool_lengths`, read
  only: 18 tools now.
- Tests: `sets_and_lengths.robot` (25), plus the MCP, database, backup and
  export suites; five of the new tests were shown red by breaking the rule they
  hold. Checked against the owner's own files locally, never committed: 34 sets,
  none with a load, total reps 77 and 68 as reported, SWOLF 122.3 and 89.9
  against the watch's 122 and 90, and a re-upload filling in all seven sessions.

- Screens: `StrengthPanel.svelte` and `PoolPanel.svelte` on the activity
  detail, `recording.ts` for the flag sentences, stroke names and the pool in
  its own unit. A set takes the athlete's exercise, load (kg or lb, sent back as
  the stored kilograms when the field was not touched) and exclusion; a flagged
  length can be left out and counted again. `sportLabel(sport, subSport)` names
  a gym session "Strength" on the detail, the list rows and Overview, and gives
  it the strength colour; the sport filter, Charts and Progress stay keyed on
  the FIT sport, so "Training" in the filter holds rows labelled "Strength".
  A session imported before this version gets a note and a link to Data.
- `DataTable` columns take `wrap` for a sentence in a table of figures: the
  flag reasons kept on one line pushed the sets table 23 px past the page at
  1280 px. The panels' grid is `minmax(0, 1fr)` so a wide table scrolls inside
  its box instead of widening the page.
- Tests: `ui_sets_and_lengths.robot` (12; 2 before): what the watch recorded
  and what was entered, no volume without a load, a label and a load surviving
  a reload, a load in pounds saved untouched staying 50 kg, pace per 100 m and
  the pool in its own unit, a length left out and counted again, the note for a
  session with nothing stored, Polish, and screenshots at 1366/1280/768 in both
  themes and languages with no sideways scroll. Two of them were shown red by
  breaking the rule (a zero volume shown; an untouched load converted back from
  pounds). `recording.test.ts` and `sport.test.ts` in vitest. The screenshot
  test sets the gym session's labels and loads itself, so the guide's picture
  does not depend on which tests ran before it. A session stored by the Garmin
  sync and filled in by uploading the watch's own file has a test of its own,
  red both when the fill-in is skipped and when the sync forgets it fetched. The guide's
  Activities chapter has a section each, with images, in both languages.

**Not verified on Windows**, like everything since 2026-12-22. *(Verified 2026-12-27, see the top.)*

**Next:** a short assistant rerun, since the tool list grew from 16 to 18 and
the report's figures were measured with 16.

## A documentation site, 2026-12-23: proposed, hosting is the owner's

The owner asked for the documentation on Read the Docs. [ADR 0026](../adr/0026-a-documentation-site.md)
proposes Sphinx + MyST-Parser + Furo, built from `docs/` unchanged; a trial build
in a throwaway environment (Sphinx 9.2.0, MyST-Parser 5.2.1, Furo 2025.12.19)
succeeded with 91 warnings, 75 for the missing navigation and 16 for links
leaving the site. Nothing was added to the project. **Blocked on the owner**: the
repository is private and Read the Docs Community builds public repositories
only, so the choice is public repository, paid Business plan, or CI-only build.

**CI did not run on `7c19e85`**: GitHub refused to start every job, "recent
account payments have failed or your spending limit needs to be increased". The
owner's account billing, not the code; rerun with `gh run rerun 51289119921`
once it is fixed. Verified locally instead: the full suite on `35ada24`, the
docs and MCP suites after.

## Eight local models measured, a ninth not runnable here, 2026-12-23 (milestone 8, mostly)

The owner asked for the assistant to be tried on their own graphics card as
well as on weak machines, for a written report on the quality, and for PLLuM to
be included. Done on pc-arch, each model on its own `llama-server` (build 12190)
on a loopback port, one at a time; the GPU was used only after checking that the
Ollama serving glosator had nothing loaded. The report is
`docs/dev/local-models.md`; the table is in the README.

- **Graphics card, five runs per model, at `35ada24`:** Gemma 4 E4B, 12B and 26B
  A4B 50/50 each; gpt-oss 20B 48/50; Llama 3.1 8B 18/50.
- **Processor alone, six threads, at `d75b838`:** median per answer gpt-oss 39 s,
  Gemma 4 E4B 62 s, Gemma 4 12B 67 s, Llama 25 s (it gives up fast). Speed only:
  these runs came before the two fixes below. One more E4B run on the processor
  after them, at `35ada24`: 10/10, median 53 s, longest 126 s.
- **Bielik 4.5B v3.0, PLLuM 4B and PLLuM 12B called no tool in any run**, with
  their own templates and with their base models' (Qwen2.5 for Bielik, Mistral
  Nemo for PLLuM). `llama-server` drops the tool definitions without a word when
  a template cannot render them. In the Qwen format the rules and tools come to
  about 8 300 tokens, more than Bielik's 8 192 context.
- **BitNet b1.58 2B4T is not measured.** This llama.cpp refuses Microsoft's
  `i2_s` file, and converting the BF16 weights would not give Microsoft's model
  (llama.cpp's BitNet graph uses SiLU, 2B4T squared ReLU). It needs `bitnet.cpp`
  compiled from source, and compiling is not done on pc-arch. *(Measured
  2026-12-27 on `bitnet.cpp` built on debian-srv: 0 of 10, see the top.)*

Two more faults on this side, found by reading what the models did and fixed
before the final runs: `6a21508` a product asked for by its Polish name was "not
stored" (`search_food` now returns `near` candidates; tests fail without it);
`35ada24` `log_food_estimate` told a model asked to estimate to ask the person
first (a tool description: only the `llm` suite run against a model checks it).

`near` was then probed with misleading products (a shorter-named Pinewood
product that sorts first, and two dishes sharing "grandma" / "babci" with the
bigos), seeded by a subclass of `OgiConformance` kept in the session scratchpad,
not committed: Gemma 4 E4B and gpt-oss 20B passed the four search cases 20/20
each; 21 of the 40 cases were offered a wrong candidate, first in the list, and
none was logged or had its figures stated. Matching is by substring, so a short
word can still find an unrelated product; no model has failed on it yet.

Where things are: the model files in `~/models` (every Hugging Face download
checked against its published SHA-256; the PLLuM GGUFs converted here with
llama.cpp's converter at `f7591a6`); every run's replies and server logs in the
session scratchpad, not in the repository.

Still open:

- ~~**BitNet**, as above.~~ Measured 2026-12-27, see the top.
- **Settings cannot say which models are measured.** Ids are free-form aliases,
  so a name cannot be matched to a result; the note and the guide say so instead
  of "none measured". A real fix needs a way to identify a model other than its
  alias, and none exists yet.
- **The rules and tool definitions are 3 300 to 6 100 tokens** depending on the
  model's template. Every first answer on a processor pays for reading them, and
  an 8k-context model cannot hold them in every format. Not shortened yet.
- The word search costs more on a big catalogue, measured on the 4 000 000-row
  synthetic dump (`OgiOffImport.a_large_dump_at`, best of five, this machine):
  36-58 ms for one to four words, against 17-20 ms for the old whole-phrase
  query, which found nothing for "brand 123 product 39" where the new one finds
  20. Search runs on a button, not per keystroke, so this was left as it is. On
  the real dump (3.34 million products, 2026-12-23) a word search took 54-60 ms. The `near` candidates cover own
  products only and do not touch the catalogue.

## Grade-adjusted pace, 2026-12-23

`analytics/grade.py`, carried in each running point's `confounders`
(`speed_mps`, `grade_adjusted_speed_mps`) by `progress_trend`, so the API, the
MCP tool and the screen show one number. Two columns on the progress screen for
a series that has it, and a sentence naming the source. Never fitted.

- Minetti et al. 2002's running polynomial, **read from the paper**, not from a
  calculator. The publisher's and the university's copies answered 403 to a
  fetch; the copy read was runscribe.com's (SHA-256 in ADR 0025). Clamped to the
  measured +-0.45.
- Gradient over 100 m of horizontal distance from moving intervals; a pause's
  climb is not counted; no figure indoors, below 80% altitude coverage, or for
  another sport.
- `grade.robot`, 8 tests: the polynomial against the paper's coefficients and
  within one SD of every mean in its Table 2; level = 1, cheapest near -0.20,
  edges held; a steady 5% climb exact to 1e-6; an out-and-back worth more than
  its length; a jittering sensor still level (a per-sample gradient adds 41%);
  a climb across a stop not counted; too little altitude gives none; through
  the trend, outdoors only. Six rules were each broken and each failed a test.
- On the author's 25 real runs, all nearly flat: ratio 0.997-1.017, median
  1.005. Nothing hilly has been checked.
- Read-time cost, timed: 38 ms for those 25 runs (60 666 records), 396 ms for
  300 runs (twelve copies), linear. About 750 runs of one type would cost a
  second per read; then the stretch sums belong in SQL.
- The guide picture shows pace and grade-adjusted pace identical beside a climb
  of "6 m/km". Both are right: the climb column is the session's own ascent
  field, which the FIT fixture fills in, while its records lie at one altitude.
  A seeded hilly run would make the picture show the feature; not done.

Temperature and race equivalents stay unbuilt, for reasons in ADR 0025: the
watch's sensor reads the body (35 C on the water), the weather call's answer is
undescribed (the probe now asks for it), and Riegel's exponent is 1.06 or 1.08
depending on which population the athlete is taken to be -- the owner's choice.

## Weekday targets, 2026-12-23

`TargetsPanel.svelte` on the Settings screen, over the endpoints that already
existed (`GET`/`PUT /api/nutrition/targets`, `DELETE /api/nutrition/targets/{weekday}`).
The guide had said for days that a weekday's own target is set on this screen,
and nothing there set one.

- Weekdays are Python's numbering, Monday 0 to Sunday 6 (`diary.weekday_of`).
  `weekdayName()` in `i18n/index.svelte.ts` names one by formatting a bare date
  known to fall on it (5 January 2026, a Monday, through `parseDate`), not by
  `getDay()`, which counts from Sunday. A vitest pins 0, 5 and 6 in both
  languages.
- The form opens with the day's own figures, else the everyday ones, to edit
  from; a decimal comma is read.
- The diary's target badge said "override" only by its tone. It now says "This
  weekday's target" in words (WCAG 1.4.1).

One browser test, built on the server's today so it can also read the diary;
sending the weekday after the one chosen, and a colour-only badge, each make it
fail. **A bug the first version shipped with:** the form was filled in through
`formatNumber`, which groups thousands, so a target of 1800 opened as "1,800"
and, saved untouched, was stored as 1.8 kcal. Fixed with `formatEditable`; the
test now opens the form again, saves it untouched and checks that 1800, 120.5
and 2000 are still what is stored (it failed with 1.8 before the fix). See
PITFALLS.md. **And a second one, older, that this feature made reachable:** the
diary's own target form writes the everyday row (-1) but was filled in from the
target the day *uses*, rounded. On a day with its own target, saving it
untouched copied that day's figures over the everyday ones (and 140.5 g became
141). It now opens on the everyday row through `formatEditable` and, on such a
day, says it changes the everyday target. A diary test saves it untouched and
compares both rows; filling it from the day's target, and rounding, each make it
fail.

## Meals, 2026-12-23: the diary's meal slots are editable

`MealSlotsPanel.svelte` on the Settings screen, over `POST /api/meal-slots`,
`PUT /api/meal-slots/{id}`, `PUT /api/meal-slots/order` and
`DELETE /api/meal-slots/{id}`; the rules live in `nutrition/diary.py`. The
read endpoint moved from `api/router.py` (where it ran SQL itself) to the
nutrition router, and now says how many entries each meal holds.

- **The order is one `UPDATE`.** `position` has a unique index and DuckDB 2.0.1
  checks it after each statement: a swap as two updates in one transaction was
  refused as a duplicate key, measured; `list_position(?, meal_slot_id) - 1`
  sets every position at once. The test fails if the loop comes back.
- A meal holding entries is refused (`meal_slot_in_use`), not emptied, and so is
  the last one. Names are compared in DuckDB's `lower`, which folds `Ś` and `ś`
  (measured). At most 12.
- The panel reads the list back after every change, a refusal included, and a
  refused name stays in its field to be corrected. Save is shown only for a
  changed name (`visibility: hidden` otherwise, so its room is kept and it is
  out of the tab order); Enter in the field saves.

Five API tests and two browser tests; four rules and the kept name were each
broken in turn and their test failed.

## The one-file build's library path, 2026-12-23

PyInstaller's Linux bootloader prepends its folder to `LD_LIBRARY_PATH` and
keeps the old value in `LD_LIBRARY_PATH_ORIG`; every child (browser at start,
`xdg-open`) would inherit the bundle's libraries. `restore_library_path()`
runs first in `main()` when `sys.frozen`. That removing the variable after
start leaves in-process loads working was measured with a copied libz. Three
startup tests use `frozen_launcher.py` and a stand-in `xdg-open` that records
its environment; removing the call fails two, removing the `frozen` guard
fails the third. **No one-file build has been made with it**: debian-srv was
unreachable and builds do not run on this machine. CI's release job would be
the first. Next there: build, start, Open folder with the real `xdg-open`.

## Full run, 2026-12-23: the Quit dialog broke twenty tests

The full run after the guide chapters: 1019 tests, 997 passed, 22 failed --
all in `ui_activities` and `ui_readme`, all one cause. The Quit dialog was
mounted in the shell at all times, so its closed `<h2>` was the first heading
on every screen, and "the first `h2`" found it. Fixed in the app, not the
tests: the dialog exists only while open, and focus is handed back to the Quit
button because an unmounted dialog skips the browser's own return. The cancel
test now requires the dialog gone and focus back; with the always-mounted
dialog restored it fails. ui_quit + ui_activities + ui_readme: 60/60 after.
The rest of that run passed, so the default count is 1035 (1019 + 16 checker
proofs written meanwhile), and 1037 with the two toolbox tests after it; it has
not been run as one piece since the fix.

## Local-model conformance suite, 2026-12-23 (milestone 8 prep)

`tests/robot/llm.robot` (tag `llm`, 10 cases: five behaviours x en/pl) and
`tests/libraries/OgiConformance.py`; the checkers are proved by
`tests/robot/llm_checkers.robot` (21 scripted conversations, compliant and
violating, each violation checked by its sentence). `--exclude llm` added to
every documented command and to CI's runs; CI's dry run still parses it.
**It had not met a model** when written -- dry-run, skip without variables, and
refusal of a non-loopback address were all it had done; it has since, see "Two
local models measured" at the top. Running it needs a model on this
computer; this machine's Ollama serves glosator and must not be used, and
debian-srv was unreachable on 2026-12-23. Found while writing it: a step's
`error` in the chat response was "Error executing tool <name>" for both a
refused call and a malformed one, so the screen never showed the tool's own
code. Fixed in `llm/toolbox.py`: the code is read from the exception the SDK
wraps (`unknown_food_item`, `query_not_a_select`), `invalid_arguments` for a
schema failure and `unknown_tool` for a name the server lacks; three tests in
`assistant.robot` fail on the old code.

## The last guide chapters, 2026-12-23

`offline.md`, `updating.md`, `troubleshooting.md` in en and pl; the index
lists them, and only the map and video chapter is left under "later". Every
fact in them was checked against the code or measured: the log path and its
rotation (2 MB, three kept), the `before-migration-N` backup name and its move
out of a synchronised folder, the refusal of a newer schema, `uv tool upgrade`
and `uvx ...@latest` (run against ruff), and the second start (fixed first,
see below). The log claim is limited to the password, which a test proves;
nothing tests tokens in the log. The README's offline `uv` install was run on
Linux inside `unshare -rn` (57 wheels, 57 MB, started `--offline`, served the
page and the guide); **not on Windows**, and `pip download` judges platform
markers by the machine it runs on, so the folder must be made on the target's
system. Settings' `--offline` link pointed at installation.md, which never
described it; it now points at the offline chapter. debian-srv was unreachable
(no route), so this ran here, in the scratchpad.

## A second start, 2026-12-23

Found while writing the troubleshooting chapter, by starting the application
twice on one data folder: the second start died in DuckDB's lock error with a
traceback, exit 1 -- on Windows, a silent double-click. `instance.py`: the
running copy writes `running.json` (port, pid) before serving and removes it
on stop; a start that meets `duckdb.IOException` asks that port's health for up
to 15 s, opens the browser there and exits 0, else logs one sentence and exits
2. The message is neutral because a file of random bytes raises the same
`IOException` (measured: 15 s wait, then exit 2 -- the wait is the price of
not telling the two apart). Two tests in `startup.robot`; removing the
`except` fails both. Not run on
Windows, where DuckDB's lock message differs (the code catches the class, not
the text).

## Offline audit, 2026-12-23

`tests/robot/ui_offline.robot`: every screen (14 paths plus an activity) of an
offline application seeded with eight runs; the server runs through
`connection_recording_launcher.py`, which notes every non-loopback connect and
every name lookup. Result: **nothing**, on any screen, and every page loaded
only from its own origin. Asked from the page, the six requests offline mode
exists to refuse came back `llm_offline_blocked` (x2), `off_is_offline` (x2),
`garmin_offline` (x2). Removing the guard in `http.py` fails it, and the record
then shows `connect ('192.0.2.10', 11434)`. The built bundle names
`svelte.dev`, `w3.org`, `127.0.0.1:11434` and the author's GitHub page as
strings; none is fetched (the GitHub link is an `<a>` the user may click).
Not covered: sockets opened below Python (DuckDB, `curl_cffi`), and Windows.

## Open folder, 2026-12-23

In the brief ("the Data screen shows the full path and an 'Open folder' action")
and missing. `folders.py`: by name only (`backups`, `exports`), never a path
from the request; Windows `os.startfile`, Linux `xdg-open` found on PATH and
reaped on a thread; anything else answers `folder_open_unavailable`. The
opener is `app.state.open_folder`, replaced in `api.robot` and, through
`folder_recording_launcher.py`, in `ui_data.robot`. Swapping the two folders
fails both. **Never run for real**: no test opened a file manager, and Windows
Explorer has not been asked at all.

## Help, 2026-12-23: the guide inside the application

The brief bundles the guide and shows it on a Help screen; the guide said
*Planned*. Now: the Vite build copies `docs/user/{en,pl}` and the 18 pictures
the chapters show into `static/guide/`, which the wheel and PyInstaller already
carry; the dev server serves `docs/` directly. `markdown.ts` is a hand-written
renderer for the guide's subset (no dependency, so no ADR; the screen is 2.8 kB
gzipped), escaping before marking up. `SpaStaticFiles` no longer answers a
missing `guide/` file with `index.html` -- measured: the missing chapter
rendered the page source. `ui_help.robot` renders all 34 chapters and fails on
leftover markup (red-proved by not rendering bold) and on the missing 404
(red-proved). Found stale while reading it on screen: the Charts chapter still
said per-type trends would come later, and the privacy chapter called the
cloud-folder password rule planned; both fixed.

## Quit, 2026-12-23: the Windows build had no way to be stopped

The brief requires a Quit action because the Windows executable has no console
window; there was none. `POST /api/quit` answers 202 and then sets uvicorn's
`should_exit` through `Server.request_exit` in `app.py`, the same path as a first
Ctrl+C, so running jobs are cancelled first. **Not `handle_exit(SIGTERM)`**:
uvicorn 0.58 records the signal and raises it again after stopping, so the process
ended *by* SIGTERM (code -15) -- measured, and both that and a stop that never
happens fail `startup.robot` and `ui_quit.robot`. Without a server (`TestClient`)
it answers `409 quit_unavailable`. The menu gains **Quit** under Components, with
a confirmation; afterwards the whole shell is replaced by a page saying the
application has stopped.

Found on the way: below 900 px the menu hides its text with `display: none` and
its icons are decorative, so **every link reached a screen reader with no name**.
Each item now carries `aria-label`; `ui_quit.robot` asks for every link by role
and name at 768 px, and fails without the labels. Only Linux was measured;
whether the Windows executable stops the same way is not known until it runs
there.

## Progress inside a type, 2026-12-23: on screen and over MCP

ADR 0025, **Proposed**, every constant the agent's. `analytics/progress.py`
measures at read time from the records and the stored thresholds, so nothing new
is stored and a hand-typed session is measured like any other; what cannot be
measured is listed in `excluded` with a reason. Efficiency and decoupling (easy,
long, recovery), block efficiency (tempo, threshold), work rate and heart-rate
recovery per rep length (intervals, sprint), race time scaled to the matched
distance. A line from seven sessions -- safe against one bad session, the
brief's rule and Recovery's minimum; two bad ones would need eight, which the ADR
says -- never from speed on the water, indoor and outdoor apart. `GET /api/progress`,
`GET /api/progress/catalogue`, MCP `progress_trend` (16 tools now).

`progress.robot`, 16 tests on synthetic sessions, one with a planted slope that
is recovered within 15%, one with two sessions on one day, and one comparing the
exclusion reasons in code, constant, API and both languages. Thirteen safeguards
removed one at a time each failed its test (also: no type refresh before the
trend or the catalogue, a zero-width pair kept in Theil-Sen, an undeclared
reason); the heart-rate recovery range had to be narrowed first, because the
first one also passed with the boundary sample instead of the peak (29 against 32).

On the author's copy: easy runs flat over 54 days (9 sessions), long runs one
short of a line (5), paddle decoupling swinging -60% to +34% -- the river, which
is why no paddle line is drawn. 7-20 ms per series.

The screen is `/activities/progress` (`Progress.svelte`, conversions in
`lib/progress.ts` with 12 vitest cases), linked from the top of the list. The
selects set sport, type and measure in their handlers, so a change is one request
(counted in `ui_progress.robot`, 9 tests, its own application and an uploaded
season of twelve improving runs, a double day and an interval session; it draws
the excluded table, a rep-length heading on a pace axis and the empty state). Reviewed in both themes and languages at 1366,
768 and 1366x768; the window sentence first read like the sessions' dates and was
reworded, and the Polish column heading was ungrammatical.

Not built, open for the owner: no paddle gets a line at all in practice (the
only heart-rate metric needs reps found in speed); temperature (weather), race
equivalents across distances. Grade-adjusted pace was built on 2026-12-23 (see
"Grade-adjusted pace", below). Milestone 7's remaining half, sets and lengths,
is being built: see "Sets and lengths", at the top.

## Session types on screen and over MCP, 2026-12-23

The list has a **Type** column (empty for a sport without types, "(yours)" after
the athlete's own); the activity has a **Session type** panel that says in one
sentence why, with the stored figures, which sessions it compared with, and a
select for the athlete's own type that saves at once. `lib/sessionType.ts`
chooses the sentence and names each figure's kind; the panel formats them, so
nothing is computed in the browser. The rules now also store `hr_coverage`, so a
sentence never credits a heart rate the rules did not use.

`GET /api/session-types`, `PUT /api/activities/{id}/session-type`, and the
read-only MCP tool `session_types` (one function behind both, a test compares
them). No tool writes a type. Every read calls `classify.current` first: 2 ms
when nothing changed, measured on the author's 193 activities.

The README pictures now come from a season of runs with real samples
(`OgiSeed.seed_a_season_of_runs`, `fit_fixtures.build_activity(record_values=)`),
so the newest one is a real interval session and its panel explains it. Guide
chapter `activities.md` in both languages.

Found on the way and fixed: "The Unit Choice Is Remembered Across A Reload" read
the first row of the unfiltered list and passed only in a full run, where other
suites had moved the seeded dates; alone it read a 400 m swim. It filters to the
seeded runs now. The Polish list was 11 px too wide at 1280 px once it gained the
column; three numeric headings may now wrap (`wrapHeading`).

## Session types, 2026-12-23: the first half of milestone 7

ADR 0024, **Proposed**, every rule the agent's. Migration 0003 adds
`activity_session_type` (schema version 3); `analytics/classify.py` types runs
(speed), rides (power, else speed) and paddles (heart rate only) against the
athlete's own sessions of the previous 90 days, at least five of them, and stores
rule, features, thresholds and window. `refresh()` runs at the end of an upload
batch, a watch-folder import and a Garmin sync; it reclassifies a sport from its
earliest new or changed session onward, so the answer is order-independent --
measured on the author's 193 files imported newest-first in ten batches: all 72
answers identical to one pass. `set_override` writes the athlete's type, which
nothing else writes.

Read over the author's files before anything was committed, which changed the
rules three times (PITFALLS has the story): runs 9 easy, 5 long, 11 unclassified
(no history); paddles 22 easy, 8 long, 4 recovery, 1 tempo, 12 unclassified.
Paddling decoupling follows the speed change at r = -0.86, so **no paddling
progress line may be drawn from speed**.

`classify.robot`, 21 tests on synthetic sessions; ten safeguards removed one at a
time each made their test fail (window length, earlier-only history,
reclassifying from the earliest, the override in the upsert, the zone check, the
heart-rate check, paddling by heart rate, the gap rule, regularity, the refresh
after an upload).

Not done: per-type progress and `progress_trend`. Intervals, sprint, tempo on a
run, threshold and every cycling rule have no real example to check against.

## Charts and the Overview, 2026-12-22: milestone 6, but for range selection

ADR 0023, **Proposed**, every decision the agent's. `analytics/charts.py` is a
declared catalogue of thirteen metrics, each computed by the function its screen
already calls (`weekly_load`, `recovery_trend`, `weight_trend`,
`daily_balance`); `api/charts.py` serves `/api/charts/{catalogue,series,layouts}`.
Sums are bars from zero, measurements are unjoined points with the screen's own
fit, a day the diary was not kept is `null` and never 0. A layout is stored as
`{"version": 1, "charts": [{metric, range, sport}]}` -- no label, unit or date --
strict on write (catalogue, twelve charts, a free name, a 409 for a clash) and
tolerant on read (a `problem` per layout or per chart, never a 500). The old test
seed `{"charts": ["hr", "pace"]}` reads as `layout_unknown_version`.

`Charts.svelte` builds, arranges (keyboard-reachable earlier/later/remove),
saves, saves as new and deletes layouts; it opens on the layout saved last and
never saves over one it cannot read. `Chart.svelte` gained `bars`. `Overview.svelte`
composes five existing endpoints into four panels; on a new installation one
empty state leads to Data. Measured: every Overview panel filled 678-683 ms after
navigation, headless Chromium on this machine.

`charts.robot`, 17 tests; eight safeguards removed one at a time each made a
test fail (the point cap, the name check, renaming onto itself, the tolerant
read, zero for a day not logged, a fit below the minimum, a unit stored in the
layout, an empty week dropped). `ui_charts.robot`, 7 tests, found and fixed one
bug on the way: the Overview showed the **oldest** weight in its window, because
the log is sent newest first.

Not done then: **selecting a range on a chart**, deferred by the owner; built on
2026-12-27 (ADR 0031), and the activity's charts now select on a drag. Meanwhile a drag zooms the x scale on every chart in the
application -- uPlot's default (`cursor.drag.setScale`), never overridden in
`Chart.svelte`, and so before this milestone too; the brief says the drag should
select, not zoom, so whoever builds selection turns it off. The gallery has no
chart (uPlot would land in its chunk); no chart was checked under colour-vision
deficiency.

## The assistant, 2026-12-22: built end to end, never run against a real model

ADR 0022, **Proposed**, every decision the agent's. `llm/toolbox.py` calls the
MCP server's own tools in-process, one after another; `llm/backends.py` runs a
bounded turn (8 requests, a failed turn removed whole, results cut at 24 000
characters); `llm/claude.py` and `llm/local.py` translate for the two SDKs;
`llm/prompts.py` is the fixed prompt, version 1, built on `INSTRUCTIONS`;
`api/assistant.py` serves `/api/assistant/*`. A new setting, `claude_model`,
keeps Claude's model apart from the local one.

Measured, not assumed: both SDKs are on `httpx2` (so `HttpClient.sdk_client`
builds a client of the SDK's own class with the guard as a hook); `anthropic`
wraps a guard refusal as a connection error **and retries it three times**,
`openai` lets it through once (so the address is checked before either SDK is
asked); `mcp` imports `httpx2` at start-up, so only `anthropic` and `openai`
are kept out; `anthropic` 2.22 sends an explicit key as `Authorization: Bearer`.

`assistant.robot`, 30 tests, against scripted endpoints behind the guard. Nine
safeguards were removed one at a time and each made its test fail: the
settings' offline refusal, the client's pre-check, the guard hook (a redirect
away from 127.0.0.1), the rollback, the round bound, the result cut, the fixed
Claude address, the unchanged thinking block and `is_error` on a failed tool.

The screen and Settings followed in the next commit: `Assistant.svelte` shows the
reply as text (never `{@html}`), lists every tool call, keeps the exchange in
`assistant.svelte.ts` across navigation; Settings gained a backend select (Claude
hidden offline), the Claude panel (key into the keyring, model list) and the
extra instructions with a read-only view of the prompt. `saveModel` now touches
`llm_backend` only from and back to `none`, because it used to switch a Claude
user back to a local endpoint. `ui_assistant.robot`, 6 tests; two mutants
(`{@html}` reply, unconditional backend write) each made a test fail.

Not done (true when written; two local models have since been asked, see the top): no real model of either kind has been asked anything; that is milestone 8,
and Ollama on this machine is reserved for another project.

## MCP tools, 2026-12-22: the first half of milestone 5

Fourteen tools in `mcp_server.py`. Thirteen wrap a function the HTTP API calls
too: `list_activities`, `activity_detail`, `weekly_load`, `recovery_trend`,
`weight_trend`, `daily_balance`, `nutrition_day`, `search_food`, `lookup_ean`
(read) and `log_food`, `log_food_estimate`, `log_weight`, `log_water` (write);
`mcp_tools.robot` calls every one over the protocol, 18 tests. The fourteenth is
`query_sql`, below.

- **`analytics/training.py`** now holds the activity list, the sports, the
  detail and `weekly_load`; `api/activities.py` calls it. The chart series stay
  in the router: a drawing aid no tool needs.
- **`diary.log_food_estimate`** is the one way a guess enters the diary:
  `estimated = true`, `confirmed = false`, the basis stored, the portion's
  figures computed from per-100 g values. Refused outside what food can hold:
  over 900 kcal or over 100 g of macronutrients per 100 g, or a portion over
  5 kg. Those ceilings are the agent's, matching the Open Food Facts import's.
- **`log_food` takes a recipe too** (`recipe_id`), exactly one of the two.
- **No position in any tool result**; shown red by adding the track to the
  detail. A test of a changed setting was shown red by caching the settings at
  the first call, and the estimate test by storing a guess as confirmed.
- `weekly_load` is sums per ISO week and sport, every week listed, the current
  one `complete: false`. No score. The week is gathered in Python, per the
  weekday rule in `architecture.md`.
- `create_mcp_server(database, state)` takes a function returning `app.state`:
  the settings object is replaced on every change.

`query_sql` followed (ADR 0021, **Proposed**, every decision the agent's):
DuckDB's parser decides, the tree is walked against lists, the positions are
shadowed by views on a cursor of the query's own (`Database.separate_cursor`),
the transaction is read-only, the Python variable scan is off, and the answer
stops at 1 000 rows, about 200 kB or 5 s. `query_sql.robot`, 18 tests; every
layer was removed once and its test failed, including the table-function rule,
whose first test did **not** fail -- `read_text` is also stopped by the function
list -- until `histogram('memory.main.activity_record', latitude)`, a table
macro that takes a table by name, was added and returned the real latitude.

Not built, and why:

- `session_types`, `progress_trend`: milestone 7 (built since). `strength_sets`,
  `pool_lengths`: ADR 0010 (built since). `save_training_plan`: no table, and
  prescribing is out of scope; it needs a decision.
- The Assistant screen and `llm/backends.py`.
- No external client (Claude Desktop, OpenCode) has been pointed at the
  endpoint. Everything is tested through the protocol with a test client; the
  guide says no program has been tried. Since 2026-12-23 `mcp_client.robot`
  also connects the SDK's own `mcp.Client` to the application started as a
  process, over real HTTP: the closest this machine can get without installing
  or reconfiguring a program the owner uses.

## The energy balance, 2026-12-22: built, the rest of milestone 4

`analytics/balance.py`, `GET /api/balance` and a panel on the Nutrition screen,
under the day's energy. Eaten is the diary's sum; burned is
`daily_summary.total_kcal` as Garmin stored it; the balance is eaten minus
burned, so a deficit is negative.

The decisions, all the agent's and open to the owner:

- **No balance, never a zero**, for a day nobody logged (drinks only included),
  for a day without Garmin's total, and for today and later. Each was shown red
  in `balance.robot` by making the module produce one.
- **Garmin's total is not rebuilt from `bmr_kcal + active_kcal`** when it is
  missing. That the total is their sum is likely and has not been measured, so
  the day reads "no Garmin figure" instead.
- **No formula of the application's own** (Mifflin-St Jeor or any other) stands
  in for a missing expenditure. Without Garmin, offline included, the panel
  shows what was eaten and says where burned would come from.
- The guessed part of the energy eaten is reported beside the balance, not
  taken out of it, exactly as the diary's own totals do.
- The window is the week ending on the diary's day; the API takes 1 to 365.
- How much of a day's energy was a guess is on the day's own figure ("Eaten,
  partly guessed") and under each row, not only in the footer: the seeded
  yesterday read as a deficit of 1,392 kcal while 1,110 of the 1,258 eaten were
  guesses.
- The panel sits below the meals and the water. Placed under the day's energy,
  its week-long table pushed the first meal below the fold at 1366x768.
- Energy burned is called Garmin's estimate in the panel and the guide, because
  it is one.

`daily_balance` in MCP calls the same function.

## Garmin Connect, 2026-12-22: built, and never run against Garmin

Milestone 3, in three commits: the engine (`70e747a`), the endpoints and the
schedule (`6d1f3aa`), and the panel, the interval in Settings, the guide chapter
and `scripts/probe_garmin.py` (the commit after them). ADR 0020 is **Proposed**:
every decision in it is the agent's, none was put to the owner.

**A sign-in starts the first sync itself**, in the same request. Left to the
schedule, the panel could read the status a moment before the job started, offer
"Sync now", and have the click refused as `job_running`. One test now goes from a
finished sync to `GET /api/recovery` and to the Recovery screen, because the two
halves had been tested only apart: the read side on rows seeded to its own liking.
It found nothing broken in the mapping, but the HRV status arrived as `BALANCED`
where the screen's labels are keyed on `balanced`, which would have shown a raw
code; it is stored lower-case now. A third test asks a fresh interpreter whether
an offline `build()` imported `garminconnect` or `curl_cffi` (neither), because in
the test process itself the fake has imported the library long since.

**Everything was tested against `tests/libraries/fake_garmin.py`, never against
Garmin.** The fake's answers are shaped from the library's pydantic models, not
recorded, so the first real sign-in is also the first test of:

- the field names the mappers read (two tests hold them to the library's models,
  which is not the same as Garmin's answers);
- the sleep times being GMT epoch milliseconds (documented at
  `garminconnect/health.py:1503`, not seen);
- `download_activity(ORIGINAL)` returning a ZIP or a bare FIT for every activity;
- the token file on Windows, where `chmod` means little and the protection is the
  per-user data folder's own permissions.

`scripts/probe_garmin.py` is how to check the first two: run it after signing in
and it prints, for one day, which names the sync reads are present, their types
(and whether a timestamp looks like epoch milliseconds), and how many other names
came -- never a value. A test holds it to that, and was shown red by making it
print values. Since 2026-12-23 it also asks for the weather of the first
activity in the week (`get_activity_weather`, which nothing maps yet) and lists
every name in it with its type, so one run answers what temperature would need.

Found while building, and fixed before the commit: cancellation was checked
only **after** each unit of work, so a cancel that arrived during the activity
listing still let the next download through. It is checked before every request
now, and `ui_garmin.robot` would have caught it: the cancelled sync had imported
the activity, so the next one reported 0.

The agent's own choices, open to the owner: the first scheduled sync waits 20 s
after start-up; the interval offers 1, 3, 6, 12 and 24 hours (the API takes 1 to
168); a waiting second factor lives 10 minutes in memory; logging out deletes the
tokens here and does not tell Garmin; body weight from a Garmin scale is not
synced, because the library has no model for it and nothing would be invented.

## DuckDB was a second way out of the process, 2026-12-22

Found while planning the Open Food Facts Parquet importer, which would have been
the first code path to use it. **It is a hole in hard constraint 5, and it was
in shipped code**, though nothing a user could press reached it.

`http.py` is named in `security.md`, `architecture.md` and `AGENTS.md` as the
single gate for outbound traffic. DuckDB has one of its own: a query naming an
`https://` path makes it load `httpfs`, **installing that extension from the
extension repository first if it is missing**, and then fetch the file. Neither
request is `http.py`, so neither is refused offline and neither is logged.

Measured against a closed port rather than argued: the unguarded connection spent
0.97 s and reported `Could not connect to server error for HTTP HEAD`. It really
tried. With `autoinstall_known_extensions` and `autoload_known_extensions` off,
it answers in 0.00 s with `requires the extension httpfs to be loaded`, having
opened no socket.

`db.py` now sets both on all three places a connection is made -- opening a
file, opening in memory, and reopening after `replace_file`, which is the path a
restore takes -- and on every cursor. A test holds the third, because a guard
set in two of three comes back on at exactly the moment a user has been handed a
database file from somewhere else. Nothing is lost:
`core_functions`, `icu`, `json` and `parquet` are all STATICALLY_LINKED and cover
every query the application makes. `enable_external_access` stays **on**, because
it governs local files too and the backup, the plain export and the Parquet
import all need those.

**One of the three tests was written so that it could not fail**, and it passed
the first red run. Each keyword opened a fresh `Database.in_memory()`, so asking
what extensions were loaded could only ever answer "nothing", whatever `db.py`
did. The attempt and the question now go to one connection, and the rewritten
test comes back from a reverted guard with `['httpfs']`. A green red run is a
test that has not been proved, and this is the second time that rule has earned
its place in `PITFALLS.md`.

**Consequences for the importer, which is still unwritten.** It must take a local
path, checked in Python before any SQL reaches DuckDB. That is now belt and
braces rather than the only defence: a URL is unreachable even if a check is
forgotten. The same applies to `query_sql` when milestone 5 arrives -- that one
takes SQL from a model, which is a far worse place to discover this.

**This machine no longer matches a clean one.** An earlier probe installed
`httpfs` here, so `duckdb_extensions()` reports it as installed-but-not-loaded.
That makes the local red proof *stronger* than CI's -- the reverted guard really
could connect here -- but anything measured about extension availability has to
say which machine it was measured on.

## The Open Food Facts catalogue, 2026-12-22: built end to end, run on the real dump 2026-12-23

ADR 0018 was **accepted by the owner**, who answered one question: the catalogue
stays out of the backup and the plain export, so a restore leaves it empty and
the dump is imported again. The table decisions in it are the agent's.

Done, each with its tests red-proved by mutation:

- `c34e7dd` -- `off_product` (migration 0002, schema 2), excluded from backup and
  export in one place (`export.CATALOGUE_TABLES`).
- `b74d110` -- `nutrition/off_import.py` and `nutrition/barcode.py`: import from a
  local path in slices, the acceptance rule in SQL held to the Python one row by
  row, lookup through own products, then the catalogue, then the service
  (`origin`), and barcodes matched however they are spelled.
- `a6ee0fe` -- `jobs.py` and `api/catalogue.py`: the import runs as a
  background job, reports on `GET /api/jobs/events`, can be cancelled mid-statement,
  is refused while another runs or a restore holds the database, and stops cleanly
  with the application. [ADR 0019](../adr/0019-background-jobs-and-the-progress-stream.md),
  accepted by the owner on 2026-12-22.

- `f02ed77` and `58d81a6` -- the screens. `CataloguePanel.svelte` on the Data screen (the
  Parquet files in Downloads offered, the last file remembered, check, import
  with progress, cancel, a tally that adds up to the rows in the file, remove);
  `lib/jobs.ts`, the one owner of the job stream, which closes it on `idle`, on
  any error and when the page goes away; on Nutrition, the catalogue searched
  beside the user's products, the barcode box shown offline when the catalogue
  holds products, the message chosen by `origin`, and the ODbL attribution,
  which was promised by the guide and existed nowhere. The user guide in both
  languages, CHANGELOG, `ui_catalogue.robot`, `jobs.test.ts`. Also: the 5 s
  `timeout_graceful_shutdown` from `a6ee0fe` is gone -- measured, it never fired,
  and it would have abandoned a long request with the database then closed under
  it.

**Found on the way**: "Fetched from Open Food Facts" had never been on screen,
because choosing the looked-up product replaced the part of the panel it was in.
Nothing could have caught it before: the browser suites must not press the
service. The catalogue gave them a lookup they could press.

**Not verified on Windows.** None of these five commits has run there yet: the
Downloads folder from `platformdirs`, a pasted path with a drive letter and
"Copy as path" quotes, the shutdown order, and whether
`allocator_background_threads` returns memory on Windows' allocator at all (the
317 MB figure is Linux).

**The real dump was imported on 2026-12-23, and the peak goes back to the
owner.** The file downloaded that day (7 889 668 850 bytes, SHA-256 `19a00736…`,
matching Hugging Face's own) went through `import_dump` into a throwaway
database, never the real data directory, under `systemd-run -p MemoryMax=14G` so
that a surprise would stop the import and nothing else. Ryzen 7 7800X3D, the
file on a USB hard disk (5400 rpm). DuckDB read the cgroup cap and set its own
limit to 11.1 GiB, 80% of it. A direct call of the function, not the running
application:

| run | threads | `memory_limit` | time | peak resident memory |
|---|---|---|---|---|
| file read from the disk, database on tmpfs | 16 | none | 187 s | 3.67 GB |
| the same, file partly cached | 4 | none | 162 s | 2.63 GB |
| file cached, database on the internal SSD, twice | 4 | none | 22.8 s, 22.9 s | 2.66 GB, 2.64 GB |
| the same, alternated with the row above, twice | 4 | 1 GB | 42.1 s, 64.9 s | 1.64 GB, 1.62 GB |

- **Time is the disk's.** From a USB hard disk the file takes about three
  minutes whatever the threads; cached, 23 s. Only the last two rows are
  comparable with each other.
- **A 1 GB limit works on the real file**: the same 3 339 600 products, the peak
  down from 2.6 GB to 1.6 GB (the limit covers DuckDB's buffers, not the reader
  and Python), at two to three times the time.

- 4 876 273 rows; **3 339 635 accepted (68.5%)**, 3 339 600 products after 35
  duplicate barcodes; refused: 1 164 992 incomplete, 292 924 nameless, 71 798
  without a barcode, 6 924 implausible. The 94.3% of the 3 000-row head was not
  the whole file, as ADR 0018 warned.
- The database file afterwards: 187 MB. A barcode lookup found Nutella with its
  figures; a word search ("płatki owsiane", "skyr") took 54-60 ms.
- The second run's time is not comparable with the first: the file was then
  partly in the page cache. The memory figures are.
- **No limit, decided by the owner on 2026-12-23** ("import bez limitu"), with
  these figures in front of them: no `memory_limit` is set, and the import keeps
  the faster, larger peak.

## Waiting on the owner, 2026-12-22

- **Is the fasting counter still wanted, and is the timer ring what was meant?**
  *Answered on 2026-12-27: "tak", and it is built (see the top of this file).*
  Two reasons to ask rather than build. First, "nie rob tego ale taki projekt
  daloby sie przerobic na aplikacje na Androida?" is **ambiguous**: "tego" can
  point back at the counter that had just been written up, or forward at the
  Android port the same sentence asks about. Only the Android half was settled
  afterwards. Second, the specification rests on a listing that **could not be
  read** -- Google Play renders it client-side -- so the ring, the stages and the
  16:8 / 20:4 / 23:1 protocols come from the developer's iOS listings and a
  sibling app, not from the page that was linked. It is already in the screen
  list, the table list and milestone 4 of the brief, which is further than
  unverified detail should have gone.
- **Two memories were stored without being asked**, again: the Android decision
  and the fasting request. The first followed a decision the owner stated in their
  own words; the second did not. A correction is stored beside the fasting one
  recording the ambiguity above.

Nothing below is blocked on code. Each needs a person to decide, and no agent
should decide any of them by carrying on.

1. **"Library A against library B" is not met for the cipher, and cannot be
   without a new dependency.** The request was redundancy: encrypt with one
   library, read with another, compare. What exists is a reader in another
   language, written from the format description, which does prove the *format*
   is not a private arrangement -- but both runtimes call OpenSSL for AES-GCM
   (measured 4.1.1 here against Node's 4.1.0), so their agreement says nothing
   about the cipher. A genuinely separate AES-GCM would mean adding a
   dependency, which the hard constraints reserve to the owner. The published
   vectors are what covers the cipher, and both documents now say so in those
   words. See [security.md](../dev/security.md) §7.

2. **ADR 0016 is Proposed, and so are 0008, 0010-0015, 0017 and 0020.** (0007 was
   accepted by the owner on 2026-12-24.)
   None has been accepted by anybody; an agent writing "accepted" on its own
   decision is the mistake that was already made once and corrected. 0020 is
   Garmin sync, and the one to read first: it decides what leaves the computer.

3. **One design question from ADR 0015**: when a photograph's proposal matches a
   product already in `food_item`, is the entry an ordinary measured one with a
   guessed weight, or does it stay an estimate? The rules go two different ways
   depending on the answer, and only the owner's intent settles it.
   *(Answered 2026-12-27 by the agent, under the owner's "podejmuj sam
   decyzje": it stays an estimate, with the product's figures. ADR 0015 is
   accepted on that basis; see the top of this file.)*

4. **Never push a `v*` tag** before a `workflow_dispatch` dry run of
   `release.yml`. The release workflow has never run.

5. ~~Open Food Facts asks for a contact email in the `User-Agent`.~~ **Decided
   2026-12-24: the project's own address**, given by the owner, one constant in
   `http.py`, the same in every copy. **Still the owner's:** whether to fill in
   Open Food Facts' usage form for integrators. Nothing is broken meanwhile: read
   access needs no account.

6. ~~The privacy radius can be worked back to home.~~ **Decided 2026-12-23: a
   secret shift of the circle's middle** ("tajne przesunięcie środka"), built the
   same day; see the first section. ADR 0030 holds the agent's parameters and is
   Proposed.

7. ~~Whether to bound the dump import's memory.~~ **Decided 2026-12-23: no
   limit** ("import bez limitu"), after the real file was measured: 2.6 GB at 4
   threads without a limit, 1.6 GB with `memory_limit = '1GB'` at two to three
   times the time, 3.7 GB at 16 threads.

8. **ADR 0029, the guard against other pages, is the agent's call** and is
   Proposed. Its one real trade-off is being stricter than the MCP SDK: a
   browser-based MCP tool on another loopback port is refused.

## Open Food Facts, 2026-12-22

Milestone 4's remaining pieces were Open Food Facts and balance. Balance reads
`daily_summary`, which only Garmin sync fills, so it would read over empty
tables; Open Food Facts needed no owner decision, no new dependency and brings
its own input data, so it went first.

### The documentation was wrong about two things that decide code

Both were measured against the live service on 2026-12-22 with the
application's own User-Agent, and the fixtures are shaped from the probe output.
Full table in [ADR 0017](../adr/0017-open-food-facts.md); the two that matter:

- **An absent barcode answers HTTP 404**, not the 200 the documentation states.
  So not found is decided by the body (`result.id`) and the status code is a
  hint. A client written from the documentation would have read 404 as a
  transport failure.
- **`energy_100g` is kilojoules.** On one measured product `energy-kcal_100g`
  was 539 while `energy_100g` and `energy-kj_100g` were both 2252. Reading the
  wrong field overstates every meal by about 4.18 times and produces a number
  that looks entirely plausible.

Two more things the documentation did not say. **The legacy full-text endpoint
`/cgi/search.pl` now answers 503 with an HTML page about needing an account**,
so search goes to Search-a-licious on a different host; and **`brands` has two
types** -- a comma-joined string from the product API, a `["xx:..."]` list from
search -- for one field name.

### Impossible figures are real, and were counted

3000 rows of the published Parquet dump were sampled into the scratchpad rather
than guessed at. Of 2858 products carrying energy and all three macronutrients,
**7 claimed more than 900 kcal per 100 g** (worst 4590) and **22 claimed over
100 g of one macronutrient in 100 g** (worst 510 g of fat). Each traces to a
serving size the service could not parse, such as `"1 Serving(s) (14 G"`. So a
plausibility bound is not fastidiousness: without it those rows enter the diary.

It earned its place twice. When the energy field was deliberately swapped to
prove the kilojoule test could fail, the 900 ceiling stopped the request before
anything was stored -- a second, independent guard against the same mistake.

### What was decided, and why each way

- **All four figures or nothing.** `food_item` holds the macronutrients as
  `NOT NULL DEFAULT 0`, so an incomplete product would record zero grams of
  protein as though somebody had measured it. That is exactly what hard
  constraint 6 forbids, so the product is refused with its reason.
- **A search returns candidates, never products.** The search index answers
  32-bit figures (6.8 g of fat as `6.80000019073486`) and some hits carry no
  figures at all. Confirming one fetches the product by barcode, which is one
  more request on an action the user took deliberately.
- **The limiter refuses rather than sleeps**, and offline is refused **before**
  the limiter is touched. One process owns the database, so a four-second sleep
  would hold a worker; and a request that never leaves must not spend one of the
  minute's fifteen. The second half needed a stronger assertion than it first
  had: seconds-to-wait reads zero both when nothing was spent and when one of
  fifteen was, so the suite now asks the limiter how much it has spent.
- **A row already here is never refreshed.** Recipes recompute from `food_item`
  on every read, so a silent refresh would silently change every recipe holding
  that product, and a corrected figure would be lost.

### Checked before writing, not after

- Both product endpoints and both search endpoints probed, including a
  valid-format barcode that turned out to **exist** (`9999999999994` is a real
  yoghurt), which is why the not-found path was probed again until a genuinely
  absent code was found.
- `duckdb_extensions()` says **`parquet` is statically linked but `httpfs` is
  not**, so `read_parquet('https://...')` would auto-install it -- an outbound
  connection. The dump importer must therefore accept only an existing local
  file, checked in Python before any SQL. Worth noting that `httpfs` is now
  installed on this machine by the probe above, so a local run will not behave
  like a clean one or like CI.
- `create_food` hardcodes `source = 'manual'` and coerces missing macros to
  `0.0`, so fetched products could not go through it and have their own writer.

### Seven guarantees, each red-proved

Each fix was reverted on its own, the test watched, and the file restored
byte-for-byte: energy from the kilojoule field, no cache check, no plausibility
bound, a missing macro defaulted to zero, the status code trusted over the body,
the service's normalised barcode stored, and offline refused only downstream.
One mutation **survived** at first -- replacing the JSON check with an empty
dictionary still raised `off_unreachable` through the fall-through -- so the
claim was mutated instead, by classifying on the status code, and the test then
failed with `off_product_not_found` as it should.

### The interface, built the same day

A barcode box with **Look up**, and **Search Open Food Facts** beside the
existing search of the user's own products, both inside the add panel. Three
things decided how it behaves:

- **Hidden in offline mode, not disabled**, like everything else that would
  reach outside. The mode is read with the recently-used list in one round trip,
  so the controls never appear under the reader's hand, and the standing note
  under the panel changes with it rather than going on promising a lookup.
- **A candidate is confirmed by fetching it**, not by storing what the search
  said. The screen sets the barcode and calls the same lookup the barcode box
  does, so there is one path into `food_item` and the 32-bit figures the index
  answers never reach it.
- **"Fetched from Open Food Facts and saved" is shown only when something was
  actually sent.** A cached barcode says nothing, because it did nothing.

Two defects the screenshots caught, neither of which a test would have:

- **Both buttons read "Szukaj" in Polish.** `lookUp` had been translated as
  "Szukaj", which was already the label of the local search button -- two
  identical buttons on one panel doing different things. Now "Sprawdź", and the
  user guide was corrected to name the real label.
- **A literal `--` in a Polish sentence.** The interface convention is an em
  dash (12 strings use one); the only other `--` in either file is the one
  naming the `--offline` flag, which is correct. A check over both files now
  confirms that.

Browser coverage, and its deliberate limit: this suite drives the **real**
application, so it must never press either button -- that would send a request
to somebody else's service. It asserts presence, the disabled states and that
offline hides them, switching the mode through Settings as a person would; what
happens when they are pressed is `off.robot` over a scripted transport. Both new
tests red-proved.

Screenshots cover both themes here, unlike the other panels, because this one
carries a disabled button and that is the control likeliest to fail contrast in
dark. Each shot asserts the panel does not overflow sideways.

### What is left
- **The Parquet dump import is not written.** The schema is measured (111
  columns, `product_name` an array of per-language structs including a
  pseudo-language `'main'`, `nutriments` an array of per-nutrient structs) and
  one fact is proved: the `100g` field is **already per 100 g even when
  `nutrition_data_per` is `'serving'`** -- 80 kcal per 15 ml came back as
  `100g = 533` -- so the importer reads it and ignores that column.
- **MCP's `lookup_ean` reaches the service** in online mode, exactly as the
  Look up button does; `search_food` searches products and the catalogue only.
- **Nobody has measured how often the all-four rule refuses a product somebody
  actually scans.** The 94.3% figure is over the head of the dump; over the whole
  file it is 68.5% (2026-12-23), and neither is the same population as a
  shopping basket.

## The third Windows bug in one file, 2026-12-22

`Two Requests Saving Settings At Once Do Not Break Each Other` failed again on
both Windows backends on `8b07764`, after the two writer-side fixes went green
on `276984e`. This time it was the **reader**: 28 reads came back as the built-in
defaults while 480 writes replaced the file, because `load_settings` answered a
sharing violation with `Settings()`. 480 counts the **writes**: the reads were
never counted, and the test now reports them -- about 35 on Linux in the same
window -- so 28 wrong answers was most of them, not a rare collision. A busy file is now retried by one
shared reader, and the two callers differ on what a hopeless read means --
display degrades to defaults, a read-modify-write raises. Recorded in
[PITFALLS](PITFALLS.md).

Linux cannot reproduce the race: its rename is invisible to a reader, so the
local suite passed before the fix and passes after it. **CI proved it on
`a6dd3a9`** -- both Windows backends green, where both had failed on `8b07764`
-- which is now three times in this one file that only CI could say. What is provable
anywhere -- that the two readers answer an unreadable file differently -- is now
a test of its own in `startup.robot`, red-proved from both sides, and the
`exists()` call that could have let a sharing violation past the retry loop is
gone.

The suite also skips one test on a runner and should: `No Developer Secret
Reaches The Archive` has nothing to check without the developer's `.env`, so it
skips rather than passing vacuously. It runs locally, where the file exists.

## A green Robot run was still printing an error, 2026-12-22

`rotation.robot` line 13 was missing its `...` continuation marker, so every run
-- every local run and every CI run, for as long as the file existed -- printed
`Error in file 'rotation.robot' on line 13: Non-existing setting ''.` and then
reported every test passing. A parse error does not fail a Robot run. Both Robot
jobs now run `--dryrun --exitonerror` as a separate step first; it parses every
suite in seconds, it was red-proved by putting the broken line back (exit 250),
and a sweep of every other suite found nothing else.

## What CI caught that 523 local tests did not, 2026-12-21

Both found by the Interface job failing on a commit whose local run was green,
which is the useful kind of CI failure.

**The settings write was broken twice, once per platform.**

**`PUT /api/settings` answered 500 when two saves overlapped.** `save_settings`
staged every write through the one path `settings.json.tmp`; the second renamer
found it gone. FastAPI runs a synchronous endpoint in a thread pool, so the
browser's language control and a test's setup really do write at the same
moment. Reproduced without a server at 194 failures in 480 concurrent writes,
fixed with `write_json_atomically` in `config.py` — `tempfile.mkstemp` in the
destination directory, so the name is unique per write and the rename stays
atomic — and `backup.py`'s `_store`, which had the same pattern, now calls it.
Red-proved by restoring the shared name: 251 of 480 failed, with the CI error
verbatim. Standing test: `startup.robot`, "Two Requests Saving Settings At Once
Do Not Break Each Other", which runs without a server on purpose so a
deterministic bug stays a deterministic test.

**Then Windows failed the same test, 146 of 480, for a different reason**:
`[WinError 5] Access is denied` on the rename, with every writer already using a
name of its own. Windows refuses to replace a file anything has open, and the
other writers' renames hold it; POSIX `rename` does not care, so no amount of
local testing would have found it. Two fixes, because there are two cases: a
lock per target file removes writer-against-writer outright, and
`_replace_with_retry` handles reader-against-writer, which is the pairing that
matters since `update_settings` loads before it saves. The test now runs a
reader beside the writers, **paced** — a reader that never releases the file
models nothing a request can do, and on Windows it would starve the writers and
fail the test for a reason the product does not have.

That half could not be verified here -- there is no Windows on this machine, so
the lock and the retry were reasoned from the error and checked only on Linux,
where neither path can fire. **CI confirmed it on commit `276984e`:** both
Windows backend jobs green, both Pythons, along with everything else.

**Then the worse half, which neither platform had reported.** Locking the write
left the read-modify-write unprotected, and `update_settings` is exactly that:
`load_settings()`, `with_values(**changes)`, `save_settings(...)`. Two requests
changing *different* settings each merged onto the same old file and the second
undid the first -- asked for Polish and for imperial together, the file came back
English and imperial, with no error anywhere. A crash gets reported; this does
not. `change_settings` now holds the per-file lock across all three steps.

The existing test could not have found it: every writer saved an identical
`Settings()`, so a lost write looked exactly like a kept one. **A concurrency
test whose threads all write the same value can only ever find a crash.** The
new test gives the two threads different fields and staggers their timing across
40 rounds. Red-proved by putting the read back outside the lock: 5 rounds of 40
lost a change.

`load_settings` answering an unreadable file with the defaults is right for a
reader and dangerous inside a write -- on Windows a passing sharing violation
would have saved defaults-plus-one-change over everything configured. The update
path uses `_settings_for_update`, which retries and then raises rather than
guessing. That tolerance had also made an assertion vacuous: counting exceptions
from `load_settings` can never find one, so the reader now writes a non-default
value and checks every read returns it. Red-proved by writing in place instead of
staging: 15 reads came back `metric` while the disk said `imperial`.

**The failure said `500 != 200` and nothing else**, because the keyword threw
away `HTTPError.read()`. It keeps it now, and the setup prints it.

**The README pictures depended on what ran before them.** Seeded days come from
a counter shared across the process, so the dates encoded the 116 activities
earlier suites had seeded; one new test seeding one activity would have redrawn
the README, and running the suite alone redrew it again. `seed_sports` now takes
`starting_at`, and `ui_readme.robot` pins 0.

## The cryptography, checked from outside itself, 2026-12-21

Asked for by the owner: unit tests over published vectors, and redundancy —
"biblioteka A szyfrujesz plik biblioteka B tez szyfrujesz i robisz komparator".
Built as both, because the two catch different things.

**Vectors.** `tests/data/vectors/` holds the Project Wycheproof AES-GCM file
unmodified (213,177 bytes, SHA-256 in `PROVENANCE.md`) and the Argon2 vector
from RFC 9106 transcribed into JSON. 66 Wycheproof vectors are at 256-bit key,
96-bit nonce and 128-bit tag: 39 must decrypt to the stated plaintext and 27
must be refused. The Argon2 vector is run for all three variants — argon2d,
argon2i and argon2id — because computing one where another was meant is the
single easiest way to get this wrong, and only running all three catches it.
`argon2.low_level.core` is called with a hand-built `argon2_context`, since
`hash_secret_raw` exposes neither the secret nor the associated data the RFC
vector uses.

**A second implementation.** `tests/support/independent-reader.mjs` reads the
backup format in Node, written from the format description rather than from this
repository's code. It gets the 32-byte key as hex on the default path, so it
runs on any Node; given a password it derives the key itself with
`crypto.argon2Sync`, which needs Node 24.7 and is still Stability 1.2, so that
one test is tagged `second-argon2`. It **fails** on an older runtime rather than
skipping — `Should Not Be Equal ... no_argon2`, with a message naming the version
needed — because a cross-implementation check that quietly does not run reports a
confidence nobody earned. The tag is there to name it, not to excuse it. CI pins
Node 24 on `test-backend`, and all four backend jobs passed on commit f92a420,
Windows included, so the whole suite does run there.

What the two readers are made to agree on: a normal file; a payload that is an
exact multiple of the chunk size, where an off-by-one in the last-chunk flag
would otherwise hide; the wrong password; one flipped byte; an edited header;
and a truncated tail. Each must be accepted by both or refused by both.
`crypto_vectors.robot` is 12 tests, and its last one prints what was compared
and by which versions, so the log says what it proved rather than only that it
passed.

**Red-proved**, each restored byte-for-byte afterwards: the AES key wrong by one
bit; all three Argon2 variants computed as argon2id; the Node reader's chunk
counter written little-endian.

### What this does not establish

The vectors show the primitives compute what the standards say. The second
reader shows the file format is not a private agreement between this code and
itself. Neither says anything about timing, memory disclosure, the quality of
the operating system's randomness, or the browser. `docs/dev/security.md` §0
and §8 say so in the same words, and both READMEs repeat the limits.

**The second reader is not a second AES-GCM, and the first draft of this work
said it was.** Measured rather than assumed: `cryptography` 51.0.1 reports
OpenSSL 4.1.1 and Node v26.13.1 reports OpenSSL 4.1.0, so for the cipher the two
readers are two interfaces to one engine — which is precisely what ADR 0016's
own rejected alternative accused the `openssl` command line of being. The
agreement proves the **format** is not private to `crypto.py` and nothing about
the cipher; only the vectors speak to the cipher, because an answer computed
elsewhere does not care which library reproduces it. Corrected in both READMEs,
in `security.md` §7 under "What the second reader does, and does not, make
independent", in the reader's own header, and as a dated correction appended to
ADR 0016 rather than edited into it. **Do not re-assert it**: check
`process.versions.openssl` against `backend.openssl_version_text()` first.

## The application binds a loopback address, and it is tested

`O.LOCAL_ONLY` in the security target had no test behind it, which made it an
assertion rather than a property. `startup.robot` now asks `config.HOST` what
the build binds and fails on anything that is not a loopback address.
Red-proved with `HOST = "0.0.0.0"`: "the application binds 0.0.0.0, which is not
a loopback address".

## Uploading activity files, 2026-12-21

Built: the panel on the Data screen, `GET /api/activities/imports`, the import
history, and nine browser tests. The drag-and-drop path is tested by handing the
page a `DataTransfer` and dispatching the event, because Playwright cannot drag a
file in from the desktop; until that test existed the headline feature was the
one path nothing exercised.

Two defects a screenshot found and no test had:

- The history's column headings were a plain `const`, so `t()` ran once at mount
  and the headings never followed a language change. `Data.svelte` builds its own
  columns with `$derived` a few lines above and was always right.
- The importer wrote its reasons as English sentences into `import_log.detail`
  and the interface showed them as they came. They are codes now, translated in
  the interface, with a test comparing both sets read from their own source.

**A known gap, worth naming before someone meets it.** The upload is one POST
and the panel says "Working…" for the whole of it, counting nothing off. The
performance budget asks for a server-sent-events stream for import progress, and
this is not that. For a handful of files it does not matter; for the 191-file
folder a watch holds, the panel sits still for a long time. The endpoint also
reads every uploaded file into memory before parsing any of it.

## README pictures, 2026-12-21

`tests/robot/ui_readme.robot` writes twelve images into `docs/images/` from
seeded demo data, and the READMEs show six each: the activity list, one
activity, the diary, the panel that adds an entry, Recovery and Body weight.
They are regenerated by running that suite, never taken by hand.

**One database per language, each with its own application process.** Meal slot
and product names are the user's own data, written in the language the database
was created in, so switching the browser produced a Polish picture of a meal
called "Breakfast" holding a product called "Oats". The file is created by the
suite itself, first, because the three seeders each create one in English if it
is missing and whichever ran first decided the language by accident.

A third test asserts that nothing real can reach them: the data directory is a
throwaway under the temporary directory, every position in the database is the
fixtures' own 23.5N 12.25E (true when written; since the route, the demo runs go
round a loop and the box is 0.05 degrees round that point), and the activity count is exactly what the suite
seeded. It reads a **copy** of the database file and its write-ahead log, not the
file itself -- several libraries in the one Robot process open that database
while seeding, and a handle left behind by any of them makes DuckDB refuse a
second connection, which would fail the test for a reason that has nothing to do
with privacy.

## The Nutrition screen, 2026-12-21

Built and green: `nutrition/diary.py`, `api/nutrition.py`, the screen, 24 backend
tests and 13 in a browser. What a reader of this file needs that the code does
not say:

- **Out of scope here, deliberately, and still to build**: Open Food
  Facts lookup (API or dump), barcode scanning with a camera, per-weekday target
  overrides from the interface, and renaming a meal slot. Recipes were built on
  2026-12-22 and have their own section below. The diary's target form
  writes the **default** row (weekday -1) only. *Since then:* the Open Food
  Facts lookup and its dump, meal renaming and the weekday overrides have all
  been built (sections below); a camera barcode scanner has not.
- **Grams in both unit systems.** A kitchen scale reads grams on an imperial
  interface too, and `food_item` is per 100 g. This is a decision, not an
  oversight: `units.svelte.ts` is not consulted on this screen.
- **Meal slot names follow the language the database was first created in** and
  do not change with the interface. They are user rows, as specified; the guide
  says so in both languages. Since 2026-12-23 they can be renamed, added,
  reordered and removed on the Settings screen (see "Meals", below).
- **`log_food_estimate` writes `estimated = true`** since the MCP tools
  (2026-12-22). No screen writes one; the meal photograph will, through the same
  function. (True when written; since 2026-12-23 the photograph panel writes
  them, through `log_food_estimates`, which `log_food_estimate` delegates to. See
  the top.)
- **`removeEntry` and `removeWater` used a bare `fetch`** and treated a 404 as
  success. Both now report. Worth checking the other screens for the same shape.

## Android: asked and answered on 2026-12-22, out of scope

Asked whether this project could become an Android application without ads, with
a local model on the phone or Claude connected. Answer from the owner, the same
day: **"na telefon to kiedys zrobimy inny projekt"** -- a phone is a separate
project. It is now named in the brief's out-of-scope list.

Kept here because the question will come back and the research should not have to:

- **CPython on Android is Tier 3** (since 3.13, by PEP 738): best effort, no
  guarantees. **DuckDB's Android support is marked experimental**, target
  `linux_arm64_android`, built through the NDK, and the documentation says it is
  outside community support and points at `main` rather than a stable release.
- **The real wall is not either of those**: `cryptography`, `argon2-cffi` and
  `curl_cffi` are native extensions and each would need an Android build. Pure
  Python would travel; those three would not.
- **A phone as a client to the desktop breaks hard constraint 3.** It is the
  cheapest route technically -- the frontend is already a static app and would
  install as a PWA -- and the dearest in principle: it puts a listener on the
  network with no authentication layer, which is the constraint that keeps this
  application from needing a security model at all.
- **What ports for free is the assistant.** The application speaks only to an
  OpenAI-compatible endpoint, so on a phone nothing about it would change; it
  would need such an endpoint on localhost, which means llama.cpp embedded or a
  separate runtime. Claude over HTTPS is trivial, with the key in Android Keystore
  rather than a desktop keyring.
- The same rule that removed macOS applies with more force: an untested platform
  in the release list is a promise the project cannot keep, and Android cannot be
  tested here either.

## An axis could put a number beside the wrong line, 2026-12-22

`Chart.svelte`'s default y format is `String(Math.round(value))`, and uPlot picks
its own increments from the data's range. When the range is small the increments
go below 1, and rounding then puts a label where it does not belong: for a step of
0.5 the tick at 0.5 reads "1" -- `Math.round(0.5)` is 1 -- half a unit from the
value it names, and the tick at the real 1 reads "1" too.

**It was live, not latent.** The altitude chart on the Activities detail screen uses
that default format. Measured over the author's own corpus: of 67 activities
carrying altitude, six span less than 7 m and the flattest spans **1.4 m**
(115.2 m to 116.6 m). A chart of that has no whole-metre gridlines to label.

**The first fix for this was wrong and was shipped.** `8f0fbd8` judged the labels
after the fact: any label reading back as a number more than half a step from its
tick was dropped. It looked right and was unsound, because **a format is free to
change the scale**. `Recovery.svelte` has one that does -- the sleep trend renders
seconds as hours -- so "7.5" was compared against a tick at 27000, found to be
nowhere near it, and dropped. Every label on that chart went, **in English only**:
a Polish "7,5" is not a number to `Number()`, so it escaped the judgement and the
axis was blank in one language and correct in the other. It also blanked an axis
whose ticks were all fractional, which is the very case it was written for: on
115.2 to 116.6 at a step of 0.1, no tick is a whole number and nothing survived.

Nothing caught it. uPlot draws axis labels onto the canvas with `fillText`, so no
browser test can read one, and 530 tests passed over a Recovery screen with no y
axis. **A screenshot caught it**, which is why the screenshot review exists.

What it does now, in `axis.ts`: **the precision follows the step**. `decimalsForStep`
returns the decimals needed to write uPlot's chosen increment exactly -- none for 1,
one for 0.5, two for 0.25 -- and the label is rendered to that. There is nothing
left to judge, because a label written at the step's own precision always names its
tick exactly, whatever the format does elsewhere. `decimalsForSpan` does the same
for the figure beside the cursor, which has no tick to go by, and goes by magnitude
rather than exactness so a pulse does not read "145.00".

A caller that passes its own format is handed those decimals as a second argument.
That closed a second live case the screenshot showed: the speed chart asked for one
decimal always and printed **"8.7" three times** down its axis over a span of four
hundredths. It now reads 8.650, 8.675, 8.700. The sleep trend ignores the argument,
correctly, because its decimals belong to hours and the axis's belong to seconds.

Verified by eye on `build/robot/screenshots`: before, "Time asleep" had no y labels
at all while every other chart on the screen had them; after, it reads 7.5, 7.8,
8.1. Ten unit tests in `axis.test.ts`, one a property over every increment uPlot
can choose. The x axis is untouched: it pins its own increments.

**Still not covered by a test: that the chart calls any of it.** The same canvas
problem, and the same shape of gap as the backup panel's `disabled` guard. The
screenshot is the only check, and it is a human one.

## Asked for on 2026-12-22: a fasting counter on its own tab

"fajny licznik jak ta aplikacja", pointing at `com.easyfastapp.app` on Google
Play, and "oddzielna zakladka". Specified in the project brief. *Built on
2026-12-27 after the owner said yes; see the top of this file and ADR 0032.*

Three things about how this was researched, because the next person should not
have to repeat it:

- **The linked page could not be read.** Google Play renders the listing
  client-side, so a fetch returns the shell and no description. What the brief
  describes -- a ring with fasting stages, one tap to start and end, an editable
  start time, protocols of 16:8, 20:4 and 23:1 -- comes from the same developer's
  iOS listings and from a sibling app, **not** from the page that was linked. It
  says "a counter of this kind", not "this screen was examined".
- **The diary cannot answer "how long since the last meal", and that is measured.**
  `food_log.day` is a `DATE`; `meal_slot` has a name and a position and no time of
  day; `created_at` records when the row was written, which for yesterday's diary
  filled in this morning is this morning. So a fast keeps its own `started_at` and
  `ended_at`, in a new `fast` table -- a migration and an ADR before any code.
- **One decision in the brief is mine, not the owner's, and is marked as such
  there:** the ring shows hours and the goal and **no physiological stage**. The
  referenced app's ring is built on "fat burning", "ketosis" and "autophagy", and
  this project says it gives no medical advice and shows no figure that is not a
  measurement. The owner can overrule it.

## Asked for on 2026-12-21: a meal read from a photograph

The project owner asked for dish and energy recognition from a photo with a **local** vision
model, with the figures estimated and then **corrected before saving, the way Fitatu lets a
proposed portion be edited**. Specified in full in
[ADR 0015](../adr/0015-reading-a-meal-from-a-photograph.md), which also separates the three things
the owner asked for from the readings this repository drew from them. What matters here:

- It is milestone 8, after the local-model conformance suite, because it is the same endpoint and
  the same open question -- whether a model a user can actually run returns structure rather than
  prose.
- Nothing about hard constraint 6 changes. The model proposes; every figure is editable on screen;
  nothing is stored until the user accepts it. A proposal that matches a stored product uses the
  **product's** figures and keeps only the weight as a guess.
- What is saved from a guess goes through `log_food_estimate`, with `estimated = true` and a basis
  naming the photograph. The diary machinery for that state already exists and is tested: the
  totals split, the "to confirm" count and the accept action all work, and the browser suite
  drives them. What does not exist is any way for the application to *write* such an entry --
  `tests/libraries/OgiNutrition.py` seeds the row that `log_food_estimate` will write.
- The photograph itself is never stored.

(True when written. Built on 2026-12-23, see the top: the writer exists, and the
product-figures rule above is **not** applied, because whether a matched entry
stops being an estimate is the owner's open question in ADR 0015. Every row is
saved as an estimate until it is answered.) *(Answered 2026-12-27: a matched
entry takes the product's figures and stays an estimate. The product-figures
rule as quoted above no longer holds in that form.)*

## The body-weight log, 2026-12-22

The backend half of the Body weight screen. `analytics/weight.py`,
`api/weight.py`, 31 tests in `tests/robot/weight.robot`, and a keyword library
that can plant a `garmin` row the product cannot yet write.

**Why it is a module and not a query.** `weight` is keyed on `(day, source)`, so
a day can hold more than one figure: a smart scale syncing through Garmin and the
athlete typing a number both write the same date. Something has to decide which
one the day *is*, and that decision had to sit where the assistant and an
external MCP client reach the same answer — not inside a router.

The order is `manual`, `garmin`, `fit`. Three things follow from it, and each has
a test that goes red when the rule is reverted:

- **The winning row is taken whole, never field by field.** Seeded a day with the
  scale's 79.4 kg at 18 % fat and the athlete's 79.0 with no fat figure. The
  answer is 79.0 and *no* fat figure. Mutated `_chosen_rows` to
  `max(body_fat_pct) OVER (PARTITION BY day)` and the test failed on exactly
  that: borrowing the 18 % would report a body composition at a weight it was
  never measured at.
- **A typed figure never overwrites a synced one.** `log_weight` writes
  `(day, 'manual')` and nothing else. Mutated it to delete the day first, and the
  test failed on two rows becoming one. Overwriting would be undone by the next
  sync anyway and would read as the application losing data.
- **Kilograms, unrounded.** Mutated the insert to `round(float(kg), 1)` and the
  test failed with `74.8 != 74.84274` — which is 165 lb, so a pound-reading
  athlete would watch their weight drift on every save.

`better` is `null`, the first metric with no good direction: the same
half-kilogram is a win to one person and a loss to another, and this application
does not decide which. Every other trend says which way is better, so the
interface has to be given nothing rather than a guess, or it will colour it.

`MINIMUM_DAYS_FOR_A_TREND`, `local_today` and the Theil-Sen fit moved out of
`recovery.py` into `analytics/trend.py` first, unchanged, so the restraint has
one home rather than a copy per metric. `recovery.robot` and `api.robot` were
green across the lift before anything new was written.

### The screen, and what a browser caught that nothing else did

Built next, with 18 browser tests. Three things worth keeping:

- **A dialog's body renders before the dialog opens.** `formatDate('')` in the
  removal dialog threw `RangeError: Invalid time value` during the first render
  of the whole screen, which then sat on its loading skeleton for ever. 380
  files type-checked clean, 60 vitest tests passed, and all sixteen browser
  tests failed with the same unhelpful "waiting for weight-trend to be visible"
  — with an empty console, because an unhandled rejection is not a console
  message. A throwaway probe listening for `unhandledrejection` found it in one
  run. In `PITFALLS.md`.
- **The palette has no free hue left.** Body weight is a measurement, so by the
  design rule it needs a token of its own. Every candidate was measured in CIE
  Lab against all 26 chart colours in both themes: the best-separated is 19 ΔE
  from `--metric-heart-rate`, and teal came out 4 ΔE from the accent, slate 0
  from `--sleep-awake`, cyan 0 from `--sleep-rem`. `--metric-weight` was taken
  anyway, because the rule is about meaning rather than crowding, and the
  measurement is written into `design-system.md` so the next person does not
  repeat the search.
- **A 365-day window would have broken the performance budget.** 366 daily
  weigh-ins is past the 200 rows the budget virtualises above. The log shows the
  newest 200 and says how many the window holds; the chart still draws every
  one, so nothing is hidden from the trend, only from the list. Tested over 210
  seeded days.

Two screenshot findings, fixed: a column of dashes headed "Delete" on a log
where no row is this application's to remove (the column is now absent when
nothing is editable), and the Polish "Żaden" that looked like "Zaden" in a
screenshot — the JSON was right, the glyph just renders faintly at that size.

Red-proved: rounding the conversion (`165 lb came back as 164.9 lb`) and
dropping the set-aside figure (`the seeded figure 80.1 was dropped`). Both
restored byte-for-byte afterwards.

`parseNumber` moved into `i18n/index.svelte.ts` beside `formatNumber`, and
`Nutrition.svelte` now reads it rather than keeping its own copy, so the screen
that prints a comma and the screens that read one cannot drift apart.

## Milestone

Counted against the brief's own list on 2026-12-22, by looking for each item
rather than by trusting the previous entry, which said "2 of 9" and "313 Robot
tests" while rotation, the schedule and the pre-migration backup were listed as
not built and their suites were running green.

- **1, the skeleton: complete**, documentation included.
- **2, FIT upload, backup export and import, Activities and Recovery: complete.**
  All of it works offline.
- **3, Garmin login and incremental sync: built, against a scripted account
  only.** Sign-in with a second factor, the read-only sync of activities, daily
  summaries, sleep and HRV, the schedule, the Data-screen panel, the interval in
  Settings and the guide chapter in both languages. **Nothing has been run
  against Garmin itself**; see *Garmin Connect* above. ADR 0020 is Proposed.
- **4, nutrition and body weight: built.** The
  diary with its estimates, meal slots, targets with weekday overrides, water,
  the whole body-weight log and screen, **recipes** with their panel, **Open
  Food Facts** in both forms (online lookup, and the imported dump), and the
  **energy balance**. The **fasting counter** was built on 2026-12-27.
  The dump has not been imported at full size.
- **5 to 9: not started.** `Overview.svelte`, `Charts.svelte` and
  `Assistant.svelte` are five-line placeholders.

**Import from a mounted watch folder** ("Watch import over USB", stage 1) is
built: `garmin/watch.py` and its panel. Stage 2, talking MTP, needs an ADR.

## Done

Figures measured on 2026-12-22, not carried forward.

- **913 Robot tests in 48 suite files, 67 vitest tests.** Measured on the
  Assistant screen commit: all 913, browser suites included, passed in one run
  with none failing.
  Three more Robot tests reach the network and are excluded by default.
- Packaging: `pyproject.toml`, committed `uv.lock`, console script, `python -m`
  entry point. The wheel ships the built frontend (`artifacts` in hatch).
- `config.py`: platformdirs paths, `OGI_DATA_DIR` and `OGI_DOCUMENTS_DIR`
  overrides, settings load and atomic save, default language from the OS locale,
  a shared reader that retries a busy file.
- `db.py` and `migrations/0001_init.sql`: 18 tables, schema version 1, one
  connection, a cursor per thread pinned to UTC, migrations from
  `importlib.resources`. No foreign keys, deliberately.
- `http.py`: the only outbound client, offline guard on the request hook,
  `trust_env=False` while offline.
- `app.py`: FastAPI on 127.0.0.1, free-port search, SPA static files, JSON 404
  for unknown `/api` paths, MCP mounted at `/mcp` without a redirect.
- `api/`: 36 endpoints -- health, meta, settings, meal slots, activities (list,
  sports, detail, series, import), recovery, body weight, the diary with its
  entries, copy, water, products and targets, model discovery, the plain export,
  the backup endpoints and the schedule.
- `garmin/fit_import.py`: parses a FIT activity in full, deduplicates on the
  file id (hashed, so no device serial is stored) or on start time, sport and
  duration, and writes a per-file outcome to `import_log`. Never raises at a
  file: a bad file is one row in the result list. **It is the only source of
  data this application has.**
- `backup.py` and `crypto.py`: `.ogibackup` write, inspect and restore, with
  Argon2id and AES-256-GCM per ADR 0011, the two-file cloud rotation, the
  scheduled backup with its password in the keyring, and the backup taken before
  a migration. The cryptography is checked against published vectors and by a
  second implementation of the format.
- `analytics/`: `trend.py` (the shared Theil-Sen fit and the seven-day minimum),
  `recovery.py` and `weight.py`.
- `export.py`: the plain CSV and JSON export, with the byte-order mark in CSV
  and not in JSON.
- Frontend: tokens, self-hosted IBM Plex, 21 components, `/dev/components`
  gallery, i18n in `en` and `pl` with a parity test, theme, language and unit
  switching, nine lazily loaded routes. **Six of them are real**: Activities
  (list and detail), Recovery, Nutrition, Body weight, Settings and Data.
  Overview, Charts and Assistant are placeholders.
- Units: metric by default, imperial as a display setting. One module converts;
  the database and the API stay SI.
- Every error code the backend can raise has a sentence in both languages, and a
  test reads the codes **from the source** to keep it that way. Key parity
  cannot: 25 of 30 were missing from both files and it passed.
- Documentation: this tree, the user guide in both languages, and generated
  screenshots.

## Verified, not assumed

- **A pydantic error carries the value it rejected, and this application used to
  log it** (measured 2026-12-20 against the real app, not a sample one). For a
  missing field `input` is the *whole body*, for a wrong type it is the value
  alone, and for a body that is not an object it is the body. The **answer** was
  already safe, because the handler replaces pydantic's `detail` with a code --
  it was the **log** that leaked, and `/api/backup/inspect` and
  `/api/backup/restore` both take a password beside a required `filename`, so a
  request that forgot the filename wrote the backup password in clear. Fixed in
  `app.py`: only the error's kind and location are logged. Pinned by *A Rejected
  Body Is Never Echoed, In The Answer Or In The Log*, which was shown red first.
  The consequence for the password endpoints: no password field may carry
  `min_length`, and `consent` is defaulted and refused in the handler, so the
  value never reaches a validation error at all.
- Robot Framework runs green on `windows-latest`, subprocess start and stop
  included.
- Bundle: entry JavaScript 35.8 kB of 150, CSS 6.0 kB of 30, largest screen
  26.0 kB of 60 (Activities, which carries the chart), fonts 104.8 kB of 120.
- The 191 activity files copied from the author's Fenix 7 all parse with
  `garmin-fit-sdk`, with session, laps, records, `time_in_zone` and GPS.
- All 191 import through the real HTTP endpoint in 23 s, with 2 unsupported
  (`device.fit` and a monitoring file) and 0 errors. Re-importing changes no
  row counts.
- **DuckDB's `/` is true division, not integer division.** The series
  aggregation bucketed every row on its own until it used `//`; a 3 725-record
  run was being sent whole, past the 2 000-point budget, with nothing failing.
- **`executemany` is what made importing slow.** Measured on DuckDB 2.0.1 for
  3 725 records: 5.64 s through `executemany` with `ON CONFLICT`, 0.84 s
  without it, 0.01 s by passing one list per column and unnesting. One file now
  takes 0.26 s instead of 6 s.
- The zone boundaries in the author's own files drift: five distinct sets
  across 60 activities, as the watch re-estimates maximum heart rate. They are
  therefore stored per activity, never as one setting.
- **`not_encrypted` means two different things.** A sealed file truncated to 20
  bytes raises it with "the file ends before its header"; a file that was never
  encrypted raises it with "does not begin with the magic bytes". Its sentence
  has to cover both, so it no longer promises that no password is needed.
- **The restore action scrolled off a 768 px screen.** Measured on the Data
  screen with one backup listed: the table was 815 px wide inside a 702 px
  panel and the button ran from x=747 to x=836, against a 768 px viewport. The
  action column is pinned now, and a test holds it there.
- **`border-collapse: collapse` throws away a sticky cell's border.** The
  collapsed border belongs to the table, which scrolls; the pinned column was
  drawn with no edge at all. A `::before` hairline belongs to the cell.

## Settings: the model panel's fallback, and addresses that are not addresses

Both halves came out of a review of the discovery commit, and both were measured
before they were fixed rather than imagined:

- **`httpx.InvalidURL` is not an `httpx.HTTPError`.** It escaped every `except`
  in `discover_models`, so `http://127.0.0.1:abc` and `http://[::1` came back as
  HTTP **500** -- a crash report, for a typing mistake. There is now a sixth
  code, `llm_not_an_address`, with a sentence in both languages.
- **An address with no scheme parses with no host.** Measured:
  `httpx.URL("127.0.0.1:11434")` gives scheme `''`, host `''` and the whole
  string as the path; `httpx.URL("localhost:11434")` gives scheme `localhost`
  and host `''`. Either way the offline guard saw no loopback address and
  answered `llm_offline_blocked` -- it told a user who had typed a loopback
  address to use a loopback address. `http://` is assumed now, as a browser does
  with the same text. (Whether a given runtime prints its address with or without
  a scheme was **not** measured; that a person writes it either way is enough.)
- **The free-text model field.** The specification requires it as the fallback
  for an endpoint that will not answer, and the guide had been written claiming
  its absence was deliberate ("a button rather than a second text field"). Both
  language guides are corrected. It is also the only thing that shows what is
  *saved*: `models` is empty the moment the screen is left, so a model chosen
  yesterday was shown nowhere while still being the identifier the assistant
  would use.
- **`llm_backend` is set by this panel**, rather than left alone. It only ever
  speaks to an OpenAI-compatible endpoint, so leaving it at `none` would have
  made the assistant report no backend configured to a user who had been told
  the choice was remembered. The rule it ended up with is below: both halves.
  **This is my decision, not the owner's**, like the schedule's move to the Data
  screen before it.

  Its cost, stated rather than hidden: `llm_model` is one field shared by both
  backends, so a user who had set `llm_backend` to `claude` by editing
  `settings.json` and then named a model on this panel gets `openai_compatible`
  and no warning. The panel offers no way back to `claude` either, because the
  Claude backend is not built. Revisit both when it is.
- **The model and its address are one setting in two fields, saved by one
  button.** Three attempts, and the first two were wrong in ways only a test
  caught:
  1. The field saved itself on `change`. That left the address behind entirely.
  2. The field's save sent the address too. That fixed first-time setup and
     nothing else: a `change` does not fire when the identifier has not changed,
     so someone whose runtime moved to another port could not record the new
     address at all -- asking is what saved an address, and asking is exactly
     what fails then.
  3. A **Save** button writes both, a radio writes both, and **asking writes
     nothing**. Asking used to save the address, which stored half a pair: the
     new runtime's address beside the old runtime's model, a combination that
     works nowhere.
- **`llm_backend` needs both halves.** `openai_compatible` only when an address
  *and* a model are set; otherwise `none`. A backend is an endpoint and a model,
  so one without the other is not one.
- **The address is judged for reach as well as shape, and only while offline.**
  Asking used to be the only thing that checked whether an address is on this
  computer, and asking no longer saves -- so offline mode stored
  `https://api.example.com/v1` with a "Saved" badge, under a hint that says the
  address has to be on this computer. Measured, then refused with
  `llm_offline_blocked`, using `http.py`'s own `is_loopback_host` on the
  normalised URL. Judged against the offline mode the request *leaves behind*,
  so turning offline off and naming a remote endpoint in one go still works.
- **A list is shown only while it describes what is in the address field.** A
  radio writes the address in the field, so a list left standing after the field
  was retyped would pair one runtime's model with another's address -- silently,
  since the identifier clicked is right there on screen.

## Known issues

- **A browser-based MCP tool on another loopback port is refused** by the guard;
  ADR 0029 says why. `docs/dev/security.md` 4a.
- **The browser suites run in Firefox by hand only** (Playwright's Firefox 159,
  2026-12-23), not in CI: `--variable BROWSER:firefox`. The first run found two
  real faults, both fixed: no route video in Firefox, and focus taken out of a
  field right after a navigation. The printed sheet is skipped there, because
  Playwright saves a PDF in Chromium only. `docs/dev/testing.md`.
- **A route still narrows where home is**, to a disc of half the privacy radius
  round the hidden circle's middle (ADR 0030); it no longer gives home exactly.
  Videos made before 2026-12-23 by development copies do. `docs/dev/security.md`
  section 4.

- **`--border-subtle` is used and never defined.** Five rules in
  `ImportPanel.svelte`, `Nutrition.svelte` and `RecipePanel.svelte` draw a
  separator with it, so those separators do not render. Found while building
  the sets panel, which uses `--border`; not fixed, because which of the two
  borders each of those five meant is a design call to make on screen.

- ~~**The backup panel reverts what is typed while a save is in flight.**~~ Closed
  on 2026-12-22, and **not** the way this entry said to. It told the next reader to
  do what the model panel did -- drop the write-back and compare with `.trim()`
  instead -- and that is wrong for the second field. The folder is stored exactly
  as sent, so for it the write-back really does buy nothing; the count is sent
  through `Number.parseInt`, so `007` in the field becomes `7` in the file and
  only the write-back was snapping the field to it. Dropping it would have left
  `007` against a stored `7` and Save live for ever.
  What it does now: `saveBackupFolder` keeps what each field held when the request
  left and writes the answer back **only into a field that still holds it**. An
  untouched field is still tidied; a field typed into during the save is left
  alone. `dirty` is unchanged, because comparing the text is exactly what tells
  "nobody touched this" apart from "the server tidied it".
  Two interface tests, each red against a different wrong version: the race one
  fails against the old code (the folder typed in flight is reverted), the
  normalisation one fails against the version this entry recommended (the padding
  stays in the field). The race is made wide by wrapping `window.fetch` **in the
  test**, so the application ships knowing nothing about it; the wrapper holds the
  first settings write only, and the test asserts it caught one before typing
  anything, so a wrapper that stopped matching cannot leave a test that passes
  against the defect.

- ~~**The password endpoints exist; the screen that would use them does not.**~~
  Closed on 2026-12-20: `BackupPanel.svelte` calls all three through
  `getBackupPassword`, `setBackupPassword` and `forgetBackupPassword`, with the
  consent dialog, the printable reminder and the schedule's state on screen.
- ~~**`destination_unwritable` reads as if it were only about exports.**~~ Closed
  by `98d9fc9`, which is exactly when this entry said to fix it -- the commit that
  put the schedule's password on the Data screen also made the sentence neutral in
  both languages ("The folder could not be written to."). Nobody struck the entry,
  so it sat here claiming a wording the files had not carried for days. Checked on
  2026-12-22 against the files and the history: `35f548c` introduced "The exports
  folder could not be written to.", `98d9fc9` replaced it.
- ~~**Nothing calls `rotate_cloud_backup` yet.**~~ Closed on 2026-12-20:
  `schedule.py::_take_one` turns the rotation, and the schedule is started by the
  application's lifespan. What is still missing is the way to give it a password
  without the user present, which is the keyring item below, and the interface:
  nothing on the Data screen reads `meta.schedule`, so the `holding` state and the
  `keyring_unavailable` code have no translations yet.
- **The automatic copies are kept out of a mirrored folder by being moved, not by
  being encrypted.** The copy before a restore and the copy before a migration do
  not go through `POST /api/backup`, and refusing them is not available: the
  migration copy is written at start-up with nobody present to type a password, so
  a refusal would lock the user out of their own application. So when such a copy
  would be unencrypted and the backup folder is mirrored it is written to
  `<data>/backups/` instead (`automatic_copy_target`). That closes the upload, not
  the readability: the file is still a readable copy of everything, it is simply on
  a disk that nothing uploads. Encrypting it in place needs the password in the OS
  keyring, which is the next item below.
- **The detection has a named blind spot, and nothing in the interface covers it.**
  `cloud.py` finds OneDrive and Dropbox well, because both put a folder under the
  home directory and OneDrive sets an environment variable. **Google Drive on
  Windows defaults to a virtual drive letter instead of a folder**, and so does pCloud
  Drive (`P:`, and its help says the letter cannot be chosen); a drive letter is
  indistinguishable from an ordinary one. MEGA is **not** in that group — it syncs a
  folder named `MEGA` under the user profile, which the name list catches — and the
  first version of this entry said it was. A user whose backups go to such a drive is
  never asked for a password and never warned. Both user guides name it; the
  application cannot. A switch to declare a folder synchronised by hand would fix it
  and does not exist.
- **The second folder is visible only while the first looks mirrored.** `_folders()`
  returns the fallback only when the configured folder looks synchronised, so if
  that stops being true — the variable is gone, the folder was renamed — files
  already relocated into `<data>/backups/` stop being listed on the Data screen.
  They are not lost — they are under `<data>/backups/` — but **nothing on screen says
  so**: `data_dir` is in `/api/meta` and no component renders it, and the two places
  that name the folder are the ones that disappear with it.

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
  (True when written; 0007 was accepted and Leaflet added on 2026-12-24.)
- **The importer discards every `set` and every `length` message.** A gym
  session's sets and a pool session's lengths are the richest part of those
  files and none of it is stored: see
  [ADR 0010](../adr/0010-sets-and-lengths.md). Re-upload is a no-op by
  design, so adding the tables will not backfill what is already imported.
- **Two sports can look alike.** Measured with CIEDE2000 over the ramp in
  `tokens.css`: kayaking against strength is 13.1 in both themes, cycling
  against kayaking 13.7 and 14.1, running against hiking 15.6 and 14.9, cycling
  against swimming 19.8 and 15.5 - against a median separation of 41.8 and 44.0.
  Contrast against the background is fine everywhere (5.0:1 to 11.7:1), so this
  is purely about telling two sports apart. Nothing shows two sport colours at
  once yet except `/dev/components`, so it is invisible today; it becomes real
  with the first chart that draws several sports (milestone 6). Colour-vision
  deficiency was **not** simulated, which is the check orange/brown and
  blue/violet most need.
- **A swim's best pace reads 1:05 /100 m beside an average of 4:04.** That is
  the file's `enhanced_max_speed` of 1.533 m/s, and 1.533 m/s is close to a
  world-record swim, so it is far more likely one mis-detected length than a
  measurement. ADR 0010 already says a length that cannot be true is flagged
  with its reason rather than averaged in; this is the same figure arriving
  through the session instead of through the lengths. Naming the stat "Best
  pace" made it read more like a measurement than "Top speed" did, so it is
  listed here until milestone 7 flags it.
- **A gym session is still labelled "Training".** `sportLabel()` reads the FIT
  `sport` only, the way `sportColour()` used to. Changing it alone would make
  the rows disagree with the sport filter, which `GET /api/activities/sports`
  groups by `sport`, so it would offer "Training (5)" for rows reading
  "Strength". Fixing both is an API change, not a label change.
- The Activities list pages, but the detail view has no previous/next between
  activities.
- Five further cases from the interface survey are unverified. The two that were
  named have now been settled, and only one of them was already correct:
  **changing the sport from page two fetches once**, not twice, and the
  interface suite now counts the requests; **focus after a route change was
  broken** and is fixed. The remaining five were never written down anywhere,
  which is its own gap: whoever listed them should name them here.

The published plan is [../roadmap.md](../roadmap.md); this file is the detail
behind it.

## Agreed on 2026-12-18, not yet built

Scope added after the skeleton was finished. The milestone list is now nine long.

- **Plain export to CSV and JSON** (milestone 2, with backup). Readable by
  anything, explicitly **not** a restore path, and explicitly **not encrypted**:
  the dialog must say so, name the GPS positions it contains, and require a
  confirmation that states the consequence.
- **Route map and share video** (milestone 2, after the Activities screen).
  **The map is flat and seen from above, and that is settled**: a flyover camera
  over 3D terrain was put to the project owner on 2026-12-18 and declined, so no
  vector renderer is needed and Leaflet's budget question is answered rather than
  postponed. The video is an Apple Fitness-style 2D replay rendered frame by
  frame on a `<canvas>`, with no ffmpeg and no server-side rendering. **A privacy
  radius around the first and last point is mandatory** - this is the only
  feature whose output is meant to leave the computer, and a route starts at the
  athlete's front door far more often than not.
  [ADR 0007](../adr/0007-leaflet-for-the-route-map.md) stays **Proposed**: no map
  code exists and Leaflet is not in `package.json`. (True when written; the route
  is now drawn without tiles, see the top. Leaflet is still not added. Since
  2026-12-24 it is accepted and built.) Accepting it is the next
  decision, because it authorises the dependency.
- **Training analysis** (milestone 7). The session type is derived from the
  recorded data rather than its name, with the athlete's own percentiles as
  thresholds, and progress is trended per type with a metric that suits the
  type. Rule-based and explainable; no model assigns a type, and the user's
  override always wins. Running and paddling first.
- **Sets and lengths** (milestone 7, after the trends). Store `set` and
  `length` messages in `activity_set` and `activity_length` and show them per
  session. Measured, not assumed: **no load was recorded in any of these files**
  (`weight` is `0.0` or absent on every set), though the field can carry one, so
  a positive value is real. `category` is a **three-entry array whose order
  changes between successive sets**, so it does not identify the exercise and no
  entry may be promoted to "the exercise" - the athlete names it, and their label
  wins for ever. SWOLF is a length's seconds plus its strokes, verified against
  the files' own averages. But **a "length" is the watch detecting a turn, not a
  measured 25 m**: strokes per length ran 5 to 47 in one session while the stroke
  rate only doubled, so the distance, the SWOLF and every pace inherit that
  count. **Swimming's unit is built**: min/100 m, or min/100 yd under imperial.
  No trend from either sport yet.
  [ADR 0010](../adr/0010-sets-and-lengths.md).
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
  assistant realistic: the application idles at about 205 MB RSS (measured
  2026-12-23, `docs/dev/architecture.md`), so a 4-to-8B model at
  4-bit fits beside it. The assistant must still never be on the critical path,
  so a machine below the reference, or one with no model at all, loses one screen
  and nothing else.

**Selecting a range on a chart** (milestone 6). Drag across a chart, the
selection persists and is summarised. Asked for by the project owner on
2026-12-18. The arithmetic is the whole difficulty and it is settled in
[the roadmap](../roadmap.md#selecting-a-range-on-a-chart-6): averages are
time-weighted and computed server-side over the stored records, because only
36.5% of this athlete's record intervals are one second and 45 of 191
activities are downsampled before a chart ever sees them. Average speed is
distance over moving time, not a mean of speed samples. Built on 2026-12-27
([ADR 0031](../adr/0031-selecting-a-range-on-a-chart.md), proposed).

## The published tree against the specification

Checked on 2026-12-18. Some rules the project works to lived only in a local
file that is never published, so a contributor or an agent reading every
published document could break them without noticing. Thirty-eight candidates
were raised and then put through a pass whose job was to refute each one; eight
did not survive, five because the rule was already published in other words and
three because what was raised was an implementation detail rather than a rule.
Twenty-nine survived.

Five were published immediately, because each is a rule a reasonable
implementation would break:

- The `query_sql` guard - a single `SELECT` and a row cap - now in
  [CONVENTIONS.md](CONVENTIONS.md). `testing.md` had been requiring a test of
  "the `query_sql` guard" without saying what it forbids.
- The restore procedure, now in [database.md](../dev/database.md). Its sharpest
  clause had no published trace under any wording: a newer backup found in the
  folder on start is only ever offered, never applied.
- How a backup folder becomes a cloud target, now in
  [database.md](../dev/database.md) and both privacy chapters. The promise it
  keeps was already published in both languages.
- The backup encryption construction, now
  [ADR 0011](../adr/0011-backup-encryption.md). Every test outcome
  `testing.md` requires is satisfied by a construction that reuses a nonce, so
  the tests cannot be what it is checked against.
- "Never propose an energy target below `nutrition_target`" was a **code**
  defect, not a documentation gap: `INSTRUCTIONS` in `mcp_server.py` carried
  the other five assistant rules, including the sibling health rule, and not
  this one.

The audit also found two errors in the commit that published the route map, a
few hours old at the time: the roadmap gave the bundle budget as the reason a
flyover is unwanted, which is exactly what that decision is not, and AGENTS.md
wrote the OSM attribution with an ASCII `(c)` inside backticks where the ADR and
both READMEs carry the real character. Both corrected.

**The remaining twenty-four were published on 2026-12-20.** The project owner
was asked whether to publish them or leave them until each feature was built,
and answered "kontynuuj autonomicznie" - which chose neither option, so the
choice to publish was the agent's. It rests on this repository's own rule that
everything a contributor or another agent needs must live in `AGENTS.md` and
`docs/`, and documentation is reversible in a way a design decision is not.

Each was narrowed to what the verification pass could not find, which mattered:
five of the twenty-four turned out to be half published already. "Nothing heavy
runs in the process that owns the database", "no trend line below a minimum
number of comparable sessions", "no model assigns a session type", "only
sessions of one type enter a trend" and "a classifier must explain itself" were
all there, so only their missing halves were written.

Where they went: the roadmap took training analysis and the video; ADR 0010
took idle lengths and provenance while it is still Proposed; a new
[ADR 0012](../adr/0012-the-backup-file.md) took the backup format and cloud
rotation; ADR 0011 took the password policy, because the password is the key
derivation's only secret input; `AGENTS.md` took the backup password and ODbL;
`CONVENTIONS.md` took unit symbols and the additional-instructions field;
`api.md`, `architecture.md`, `design-system.md`, `testing.md`, `release.md` and
`PITFALLS.md` took one each; both privacy chapters and both guide indexes took
the user-facing halves.

Two turned out to be **code** rather than documentation, and were fixed as
such: the tool contract forbade invented nutrition figures but not invented
training ones, and `design-system.md` still said screenshots are reviewed at
1280 and 768 px while this file already said 1366x768.

One rule came out narrower than the audit stated it, after measuring: unit
symbols are not translated, **but `units.bpm` is `ud./min` in Polish and
`units.hours` is `godz.`**, which are abbreviations of words rather than unit
symbols and are correct. Nothing enforces the rule, so `CONVENTIONS.md` names
those two exceptions to stop somebody "fixing" them.
## Next

**Settings is on a screen, and it is complete.** All six things offered when the
owner said "tak, bierz Ustawienia" are reachable from the interface: language,
units, offline mode, the backup folder, how many backups are kept, and the
local-model picker.

The picker is `POST /api/llm/models` over `llm/discovery.py`, a plain `GET` of
`/v1/models` through `http.py` -- no `openai` dependency, and none is wanted.
Three measured facts are load-bearing and are recorded beside the code: only `id`
can be relied on, `status: unloaded` is a real state worth showing, and the
address has to be normalised or an endpoint written as `.../v1` is asked for
`/v1/v1/models`. Every model is marked unmeasured; two have since been measured,
but an alias cannot be matched to a result (see the top). The suite is milestone 8, and so is the
"test connection" reading that reports how long a trivial reply took.

Three things were found by measuring rather than by reading, and all three are
fixed:

- **`backup_dir` took whatever it was given.** `relative/path` wrote a real
  backup into a git checkout, and `/etc/passwd` reached `mkdir` and answered
  `500`. Now three codes, refused in the handler so the answer is a code and not
  a pydantic validation error: `path_not_absolute`, `path_not_a_folder`,
  `destination_unwritable`.
- **Changing the folder did not recompute the offer** of a backup from another
  computer. It was worked out at start-up, which was enough while only a
  hand-edited settings file could change the folder; the schedule reads the
  folder every run, so the Data screen and the schedule could disagree with no
  way out but a restart.
- **A language or unit choice never left the browser.** Both stores write to
  `localStorage` only — deliberately, so the browser's choice wins — so the
  screen would have saved nothing and looked as though it had. `preferences.ts`
  sends the choice to the server as well, and keeps the write out of the stores
  because `App.svelte` calls them while taking the backend's answer in.

Still only reachable by editing `settings.json`: the sync interval, the backfill
window and the assistant's extra instructions. `backup_encrypt_local` is a field
of it that nothing in the application reads at all. Meal slots and nutrition
targets are **tables**, not settings, and belong to the Nutrition screen.

**Both the Settings screen and the control in the bar at the top save**, and that
is a decision. Only-this-screen-saves was rejected because the select here is
bound to the *active* language: an interface switched to Polish from the bar
would then show "Polish" on a screen whose file said English, with nothing
anywhere to say which one another browser would get. The consequence for the
suites is `interface.resource`.

**The schedule now has its interface.** `SchedulePanel.svelte` on the Data screen
carries the off/daily/weekly choice, what the schedule is doing, and the consent
dialog that stores the password. The endpoints landed in `1d730d8`, the screen in
the commit after it, with `ui_schedule.robot` behind them (17 tests, nine of them
red-proofed by mutation).

What is left of this piece, and deliberately not done:

- **The Settings screen now exists** (`Settings.svelte`, `ui_settings.robot`):
  language, units, offline mode, the backup folder and the number of backups
  kept, the MCP address and an About panel. The model picker is the other half
  and is not built yet; its strings are already in both `en.json` and `pl.json`.
- **`destination_unwritable` now reads "The folder could not be written to."** It
  said "the exports folder", which was true of the export and false of the
  schedule, which declares the same code for the backup folder. Naming the actual
  path would be better still, and cannot be done yet: `_schedule_of` strips
  `detail`, on purpose, because it can carry a path or a backend name.
- **The twenty-second window.** Storing the password wakes the schedule, but it
  only notices at its next attempt — measured at about twenty seconds for a
  schedule that has never run. The panel says so (`scheduleCatchingUp`) rather
  than showing "stored" beside "needs a password", and re-reads once when
  `next_due` falls due so the sentence stops being true on its own. That single
  re-read is recorded in [ADR 0014](../adr/0014-the-backup-schedule-and-the-password.md);
  it is not polling, and the no-polling rule stands. Nothing is wrong
  underneath; see PITFALLS.

A second round of review found four more things in the first version of the
screen, all now fixed and all now covered:

- **Cancel was disabled** until a valid password had been typed, because "not
  ready" was passed to the dialog as `busy`. Every test cancelled with Escape,
  so every test passed.
- **The status half had never run.** Every test and all twenty screenshots left
  the schedule on "never", so the badge, the select's change handler and the
  saving of it were unexercised — and the badge was wrong in two states.
- **The printable reminder printed the whole Data screen.** There were no
  `@media print` rules at all.
- **Three application processes were left running** by the test that starts one
  of its own: `OgiProcess` has TEST scope, so the suite teardown stopped a
  different instance.

A third round found three more, and the first of them is the one worth
remembering:

- **The reminder printed as three sheets.** The rules written to fix the round
  above hid the page with `visibility: hidden`, which keeps the layout, and the
  printer paginates the layout: the reminder came out on page one and two blank
  sheets came out after it. Clipping the hidden content away changed nothing, on
  the application's root or on `html`. Only `display: none` removes the pages,
  and that removes a nested modal `<dialog>` with them, so `ConfirmDialog` now
  moves a printable dialog out to `<body>` when it is created. Measured on a
  real PDF each time; see PITFALLS for why neither a screenshot nor a
  visibility assertion could see it.
- **Two state screenshots were pictures of the wrong panel.** The schedule sits
  below the fold, so a viewport shot of the Data screen records the export panel
  at the top of the page. The no-keyring and blocked states had never actually
  been looked at. Every panel shot now names the panel with a selector.
- **Nothing asserted the badge.** A schedule that could not run showed the same
  green badge as one running perfectly well and every test still passed. The
  badge's tone is now asserted in all three states.

And a fourth round, on the fix itself, found two more:

- **The portal's teardown had never run.** Every test opens the Data screen in
  a fresh page, so nothing ever unmounted a printable dialog. Leaving the screen
  and coming back twice now checks that exactly one is left behind and that the
  screen survived; without the teardown three accumulate.
- **The dark theme printed black on black.** The reminder's text is forced to
  black and `--bg` is on `html` and `body`, so "background graphics" in the
  print dialog produced a near-black sheet. Paper is white in both themes now.

Then, in order:

1. **The schedule and the password in the keyring**, which are one piece of work
   rather than two: a schedule that cannot reach a password can only write into a
   folder no sync client mirrors, and on Windows the default folder usually is
   mirrored. [ADR 0014](../adr/0014-the-backup-schedule-and-the-password.md) is
   written and settles the shape — one asyncio task in the lifespan that sleeps
   until due, "when did this computer last back up" read from the `written` list
   in `backup-seen.json` rather than from the folder, the write off the event loop
   under the same lock as every other writer, and no stored password meaning a
   **visible disabled state** rather than a silent redirect to the unmirrored
   folder. Measured for it, and now on both platforms: `keyring`
   round-trips here on SecretService; a `windows-latest` runner reports a usable
   keyring and answers a read cleanly, so **Windows Credential Manager works** and
   is no longer an assumption; a headless `ubuntu-latest` runner reports none and
   raises `NoKeyringError` from both get and set. A keyring call failing is
   therefore a state to report, not an error to crash on. The first reading of
   those CI figures was void — the test library's own restore had installed a
   chainer with a locked test backend inside it, so both platforms said `ready`.

   Note while doing it: `backup_schedule` and `backup_keep` are **already served
   and already settable, and nothing acts on either** — the application offers a
   schedule it does not run. The entry rules and the twelve-character floor are in
   the interface; the consent and the printable reminder are not.

   **Done**: `secret_store.py`, the only module that stores a secret, with
   `keyring.robot` behind it (7 tests, against backends each test installs itself,
   never the user's own store). `schedule.py`, the asyncio task that turns the
   rotation, with `schedule.robot` behind it (15 tests, on a sleeper that records
   what it was asked to wait for rather than waiting). Keep-last-N, which deletes
   only the copies the schedule itself wrote. The schedule's state in `/api/meta`.

   Red-proofed along the way: a locked keyring reported as "nothing stored", the
   password written to a log, the state overwritten at the top of every pass, a
   mirrored folder written to unencrypted for want of a password, and pruning by a
   glob — which deleted the backup that had arrived from another computer.

   **Then the first version was reviewed and five defects were measured in it**,
   none of which the nine tests it shipped with could see. Each now has a test that
   was shown red before the fix, and each is written into
   [ADR 0014](../adr/0014-the-backup-schedule-and-the-password.md),
   [architecture.md](../dev/architecture.md) and
   [PITFALLS.md](PITFALLS.md):

   - the task **captured the settings object** at start-up, so turning the schedule
     off left it writing every night, turning it on did nothing until restart, a new
     backup folder was ignored, and storing the password a blocked schedule was
     waiting for changed nothing for up to a week. It now takes a getter and is
     woken by `set_settings`;
   - a failed write **retried every twenty seconds for ever** — measured on a fresh
     install whose every write failed: `[20, 20, 20, 20, 20]`. It now backs off to
     the interval;
   - keep-last-N **deleted a backup the user had made by hand**, measured with
     `keep=1`, while the ADR, the changelog and the guide all promised it removes
     only scheduled copies. Those copies now carry a `-scheduled` label and a file
     must match it *and* be in the written list;
   - the **arrival offer went stale**: the rotation promoted a foreign `…-latest`
     to `…-last-week` and wrote its own `latest`, and `/api/meta` went on naming
     `latest`. The offer is recomputed after every run;
   - **"cancellation is awaited" was a claim about a thread nobody awaited.**
     Cancelling a task does not stop the thread `asyncio.to_thread` runs; the export
     is now held under its own future and `Schedule.stop` waits for it.

   Two smaller ones rode along: the keyring read now happens in a thread, because an
   unlock prompt blocks until somebody types into it, and `keyring_unavailable` is
   reported apart from `no_password`, which is the collapse `secret_store` exists to
   prevent.

   **The fix for the first of those introduced a sixth defect, and a second review
   found it**: `_wait` raced the sleep against the wake event and reported nothing
   back, so the loop fell through to the write. `set_settings` is called for any
   change at all, so **switching the interface to Polish took a backup**. `_wait`
   now says whether it was woken, and only `backup_schedule`, `backup_dir` and
   `backup_keep` wake it.

   **And the same review overturned a measurement of mine.** "The foreign backup
   survives under the other name" was measured with a foreign `…-latest` and no
   `…-last-week` — which is exactly step 3's promote-anyway case. Re-measured with
   **both** files foreign, what a second computer actually leaves, their newest
   backup is **destroyed by the first scheduled run**, twenty seconds after the
   offer appears on screen. So a run into a mirrored folder is now **held** while
   `arrived` names one of the rotation's two files: state `holding`, released by a
   dismissal or a restore, both of which wake the schedule. An ordinary folder is
   never held. ADR 0014 was reversed on this point.

   Two more rode along with those: `off` no longer leaves the old failure code
   behind, which would have kept a reinstated schedule reporting itself off for
   ever; and an exception that is neither `BackupError` nor `OSError` is reported
   and backed off rather than killing the task with the state stuck on `running`.

   `schedule.robot` is 21 tests. Every one of the eight defects was shown red
   first, and the mutation for each reverts exactly the one fix.

   **Still to come**: the password endpoints, then the interface. The consent dialog
   and the printable password reminder, the schedule's state shown on the Data
   screen, and the Settings controls for the interval and the retention limit.
   Nothing in the frontend reads `meta.schedule` yet.

   Constraints for the password endpoints, from the same review: require an explicit
   consent field; enforce the twelve-character floor server-side as well as in the
   interface; return only a state and a stored flag, never the secret; keep the
   keyring probe out of `/api/meta`, which is on the path to every first paint; and
   extend the no-log test through HTTP, a too-short password included, checking
   whether the 422 body or any handler echoes what was sent.

FIT upload, import history and Garmin sign-in status all belong on the Data
screen and are not built either.

## The Recovery screen, built 2026-12-21

`analytics/recovery.py` (the package's first module), two endpoints, the screen,
16 backend tests and 9 in a browser, both user-guide chapters.

**The screen is empty on this machine and on every other one, and that is the
headline rather than a footnote.** Nothing writes `sleep`, `hrv` or
`daily_summary`: there is no Garmin sync, and the FIT importer reads activity
files only. Measured on the author's own watch folder: one monitoring file
against 191 activity files, and the watch's `Sleep/` and `HRVStatus/` folders
were **empty**. So the three panels report their empty state, say where the
figures would come from, and say something different in offline mode, where the
connection is refused rather than merely absent.

What the module fixes in place, for the training-analysis work that will reuse
it:

- A metric names its table, its column and which way is better, in one mapping.
  The column is never interpolated from a request, and the direction travels
  with the figure.
- No line below seven measured days; the points are returned anyway.
- The fit is Theil-Sen. Proved by mutation: least squares returned -0.48 bpm a
  day against a planted -0.40, chasing one outlier of 90 bpm.
- `today` is an argument. `local_today` resolves it from `Settings.timezone`,
  because the server's date is not the athlete's — Auckland was already a day
  ahead when this was measured.
- `change_over_span` with `span_days` beside it, never "over the window": forty
  days of rows in a 90-day window span 39, and the first version of the label
  overstated the change by more than twice.

Three shared components changed: `Chart.svelte` takes `xFormat`, `xLabel`,
`caption`, `marks`, `fit` and `xIncrs`, and spaces its x ticks at 86 px;
`Panel.svelte` takes a `testid` and a `busy`, and `EmptyState.svelte` a `testid`.
The tick spacing and the tick increments were defects on **every** chart, not
only the new ones.

`Body Battery` was on the screen as a stat label until the screenshot pass. It is
a Garmin trademark and hard constraint 8 forbids it; the label is now
`Energy reserve` / `Zapas energii` and the column keeps its name.

### What this screen still needs

- **A source.** Everything above is the read side. Nothing fills these tables.
- **`sleep_score` and `avg_stress` auto-range oddly** on a constant series:
  uPlot pads a flat line to 0-150 for a score that stops at 100. Honest but
  untidy; a fixed scale per metric would fix it.
- The five metrics are a choice, not an exhaustive list: `daily_summary` also
  holds SpO2, respiration, floors and intensity minutes, none of which has a
  trend.

## The review pass over the Recovery screen, 2026-12-21

Seven findings, each reproduced before it was fixed and each proved by a
mutation that failed for its own stated reason. The three that mattered are in
[PITFALLS](PITFALLS.md); what follows is what is **still** open after it.

Fixed: the chart drew a line through every sample and never drew the fit; the
explanation of where the figures come from appeared eight times; one HTTP test
agreed with the endpoint's clock only on the day it was written; the time-zone
test asserted a relationship that held whether or not the zone was used; the
column test asserted emptiness that was never true; the window change blanked
the screen and dropped the focus; intensity minutes were totalled in the
browser by a convention no API, export or MCP result uses.

Found only by counting requests, after the first fix shipped: keeping the old
figures on screen read `data` inside the effect that writes it, so every reply
started another request — **118 in two seconds**. Every assertion passed; the
figures were right and nothing flickered. A test now counts the requests.

Found by eye in the screenshots, and fixed in the shared component rather than
on one screen: x ticks landed on fractions of the axis unit, so five days read
"Dec 17, Dec 17, Dec 18, Dec 18" and a two-minute activity read "0:00" eleven
times; the last tick's label was clipped on both.

### Still open

- **The y axis can still print one label twice.** Its formatter comes from the
  caller, so `Chart` cannot add a decimal to it. A near-constant speed reads
  "8.7, 8.7, 8.7" on the Activities screen. Only the trend's duration formatter
  was fixed, where the component owns it.
- **The x-axis increments have no assertion.** uPlot draws tick labels on the
  canvas, so the pixel assay that catches a drawn line cannot read them. A
  screenshot found this and a screenshot is all that guards it.
- **The backup panel's write-back race was re-audited on 2026-12-22 and is not
  reachable**, which is a correction to what this file said before. Every control
  that starts a request there is disabled while one is in flight: the upload
  input, each row's inspect button and both dialog confirmations take
  `disabled={busy}` or `{restoring}`, and `canWrite` begins with `!busy`, where
  `busy = writing || restoring || uploading || inspecting !== null`. A second
  request therefore cannot be started, so no reply can arrive late and overwrite
  a newer one. **It rests on that guard and on nothing else, and no test pins the
  guard**: delete one `disabled={busy}` and every existing test still passes. That
  is the gap worth closing, not the race.
- **The model panel had the same shape and it *was* reachable** — fixed on
  2026-12-22. `askedAbout`, the label that decides whether the list on screen
  belongs to the address in the field, was read **after** the reply rather than
  before the request. Only the button is disabled while asking, not the field, so
  retyping the address during a slow ask labelled the old runtime's answer with
  the new address; `listBelongs` then compared the new address with itself and
  showed one runtime's models as living at another's port. Captured before the
  await now. Red-proved by reading it late again: "a list fetched from one
  address is on screen beside another address".
- **`sleep_score` and `avg_stress` auto-range to 0-150** on a constant series.

## What the one monitoring file actually contains

Measured on 2026-12-18 from the author's watch and recorded here because it
exists nowhere else: the folder holds **191 activity files, exactly one
monitoring file** (`MCIG3900.FIT`, 9 099 bytes) and `device.fit`. `Sleep/` and
`HRVStatus/` were present and **empty**.

Decoded, `file_id.type` is `monitoring_b`: 264 `monitoring`, 203 `stress_level`,
203 `respiration_rate`, 2 `monitoring_hr_data`, 39 `event`, plus undocumented
message types 233, 279, 24, 408, 355 and 484.

Five facts decide whether this can honestly fill `daily_summary`, and four of
them say "not yet":

- **It is not a day.** The file covers 12:16 to 15:39 — 3.38 hours.
- **Timestamps are compressed.** `timestamp_16` on 201 rows, a full `timestamp`
  on only 63 of them (56 distinct), so the rest have to be reconstructed.
- **Sentinels are not measurements.** 72 of 203 stress values are -1 or -2, and
  67 of 203 respiration values are -1.0. Averaging them in is wrong.
- **`steps` is cumulative per activity type**, not per row: `walking` reads
  6 560 at 12:15 and 9 559 at 15:39. Summing gives 16 119 instead of 9 559.
- **Two different resting pulses.** `monitoring_hr_data` carries
  `resting_heart_rate: 53` *and* `current_day_resting_heart_rate: 49`. Which one
  is `resting_hr_bpm` has to come from the SDK profile, not from a guess.

Also present: `monitoring_info` with `cycles_to_distance: [1.8018, 2.7026]`,
`activity_type: ['walking', 'running']` and `resting_metabolic_rate: 2816`.
Heart rate ran 57-103 across 178 rows, with no negatives.

**Whether an intraday table is added at all is an owner decision and needs an
ADR**, because a partial day stored as a day is a lie the rest of the
application would then compute on.

## A newer backup found in the folder is offered on start

The last line of the cloud story is written: on start the application looks in the
backup folder, and if it holds a backup this computer did not write, it says so above
the screen and offers the Data screen. It never restores by itself, which was the
requirement; the offer is a notice, and the restore keeps its summary and its
confirmation exactly where they already were.

What "newer" means had to be decided before anything could be built, and the obvious
answer was not available. Newer than this computer's **data** would need a stamp that
every write path must remember to bump, and the first one that forgot would silence the
feature without a word. So the question asked is **does the folder hold a backup this
installation neither wrote nor dismissed**, kept in `backup-seen.json` beside the
database. The reasoning is in [ADR 0012](../adr/0012-the-backup-file.md) and the limit
it leaves is in both user guides.

Seven behaviours were shown red before they were green: a backup this computer just
wrote being offered back to it, a restored backup being offered again, an offer
surviving its own dismissal, the whole notice being invisible on screen, a backup from a
newer build going unmentioned, an encrypted backup's header being unreadable without its
password, and a restore not clearing the offer until the next start.

**Three defects were found by review and measurement before any of it was committed**,
and each is now a test:

- A single "seen through" watermark, advanced by every write, silenced **older**
  arrivals that had never been shown. Measured: a foreign backup an hour old went quiet
  the moment this computer wrote one of its own — and the guide's own "update first, then
  come back" flow would have silenced the very file it told the user to return for,
  because the update's migration writes a safety copy. The marker now remembers which
  backups were written here instead.
- Only the folder's **newest file** was ever considered, so a backup written here sitting
  on top of an arrival hid it regardless of the marker. The folder is walked newest first
  now.
- A restore left the offer standing until the next start, so the application went on
  inviting the user to restore the backup they had just restored. Both endpoints
  recompute it.

One red-proof was itself defective and is now a pitfall: `backup-seen.json` lives in the
shared `OGI_DATA_DIR`, an earlier run had left a future timestamp in it, and the feature
was switched off for both the red and the green run while looking like it worked.

## How the work since milestone 1 actually went

Kept because each entry is a thing that was believed and turned out otherwise.
Rules go to [CONVENTIONS.md](CONVENTIONS.md) and wrong assumptions to
[PITFALLS.md](PITFALLS.md); this is the narrative between them.

A figure of zero and a figure that was never recorded are now one case, named
once in `units.svelte.ts` as `recorded()` and used by both Activities screens.
This was not cosmetic: **every** strength session stores `distance_m = 0.0` and
`avg_speed_mps = 0.0` rather than `NULL` - traced through the importer and both
endpoints - so the detail screen read "Distance 0 m, Average speed 0.0 km/h" for
each of them while the table beside it already printed a dash. Elevation is
deliberately excluded: a flat run really does climb zero metres.

Leaving an activity no longer leaves it in the history. The router stamps a depth
on each history entry and `leaveFor()` steps back when there is somewhere to step
back to, falling back to a replacing navigation when the activity was opened cold
from a bookmark. The depth is **stamped on the entry, not counted in a variable**,
because the browser's own Back and Forward move between entries without saying
which way they went, so a counter drifts out of step with the history.

The FIT importer now has its own suite: 65 tests in `tests/robot/fit_import.robot`
against fixtures built in memory by `tests/libraries/fit_fixtures.py`. `tests/data/`
stays empty of FIT files on purpose - it may hold only files that are synthetic or
stripped of GPS positions and device serial numbers, and building them in memory is
cheaper than committing any. The corpus copied from the watch is real and is
git-ignored; it is for checking a change against reality before a commit, never for
the repository.

Writing that suite found four defects in the importer, all fixed: a database
refusal escaped `import_fit` and aborted the whole batch, a lap numbered `0` was
renumbered by its position, archive members were reported without being logged,
and a zone ladder could step backwards. See
[PITFALLS.md](PITFALLS.md).

A pool swim is read in minutes per 100 m, and a gym session is finally drawn in
its own colour. Both came from one root: the frontend was handed the FIT `sport`
and never its `sub_sport`, and `lib/sport.ts` knew only pace sports and speed
sports. Swimming is now a third case, `measureOf()` returns one of `pace`,
`speed` or `swimPace`, and `sportColour()` takes `sub_sport` as well, so
`training` with `strength_training` reaches `--sport-strength` instead of the
neutral colour. **`paceSecondsPerUnit` keeps its 0.5 m/s floor**, which is right
for a runner standing still; a swim is computed by `swimPaceSeconds`, which has
none, because measured pool lengths run from 0.228 to 1.533 m/s and the floor
would have dashed out most of them. A pool length stays a property of the pool,
so an imperial interface shows `/100 yd` over the same 25 m water.

Checked against the author's own two pool recordings rather than only the
fixtures, and they say something the fixtures could not: **a pool swim's records
carry nothing but a timestamp and a heart rate.** No speed on any of the 2 951
records, none on the laps, and no `avg_speed` on the session - only
`enhanced_avg_speed`, which the importer already reads. So the average pace and
the per-lap paces appear (4:04, 3:35 and 4:53 /100 m) and **there is no pace
chart at all**, because `speed_mps` comes back as `None` and the screen drops a
chart it has no data for. That is correct and needed no change, but it means the
fixtures are the only place the swim pace series is exercised.

Two cases from the interface survey were settled by measuring rather than by
reading the code, and they came out differently.

**Changing the sport from page two fetches once.** Two effects react to the
sport: one clears the paging offset, the other fetches. Which order they run in
decides whether one request goes out or two, and that is the order they were
created in, not anything visible at the call site. Counting the requests in the
browser shows one, already for the first page. Swapping the two effects produces
`offset=50&sport=running` followed by `offset=0&sport=running`, the first answer
thrown away - which is how the new test was shown to be capable of failing.

**Focus after a route change was broken.** There was no focus handling anywhere
in the frontend: no `.focus()`, no `tabindex`, no live region. Opening an
activity destroys the table the link lived in, so focus went to `<body>` and a
keyboard user was returned to the top of the document with nothing announced.
`AppShell` now moves focus after every navigation but the first, onto the new
screen's first heading. Choosing the heading over the main region was measured
too: focusing the region makes a keyboard navigation outline the whole content
area, and the heading is both a better-looking target and a better announcement.

The other half of the same rule is the skip link, now the first thing in the
shell. Moving focus on navigation covers going *between* screens; arriving at
one still meant tabbing through nine navigation items, so the first Tab now
offers a way past them. It is a `<button>`, not `<a href="#main">`, because an
anchor would push a history entry and Back would undo the skip rather than leave
the screen - the very fault `leaveFor()` exists to avoid.

**The relocation of an automatic copy was half a fix, and the half that was
missing was the dangerous one.** Moving the undo out of a mirrored backup folder
kept it off somebody's cloud drive and simultaneously made it unrestorable: every
endpoint still resolved a name inside the configured folder alone, so the
relocated file was listed nowhere, `POST /api/backup/inspect` answered **404
`no_such_backup`**, and both user guides said "you can still restore from it".
Measured rather than reasoned about, after the review that found it: inspect by
name returned 404 and `"is the undo listed? False"`. The endpoints now resolve an
allow-list of **exactly two** folders and the listing carries a `directory` per
file. Two, never a search — the reason a filename is checked at all is that nothing
outside those folders can be reached.

Two folders read as one list also means a name has to identify one file, and that took
two mechanisms rather than one. Every writer avoids the other folder's names — three
of the four got it first, and the screenshot pass caught the one that did not, as two
rows with one name, 8.3 kB encrypted beside 7.9 kB not. And `avoid` cannot be complete
anyway: the configured folder is written by a sync client, which can drop a file there
under a name the fallback uses. So the listing says which folder each row is in and
inspect and restore take it back as `elsewhere`, which decides only the order the two
are tried in.

Once that was paid for, the upload question answered itself. An uploaded backup
had been going into the backup folder whether or not it was mirrored, on the
grounds that it is the user's own file; the second folder was by then already
listed and restored from, so routing the upload there costs the user nothing, and
"they handed it over to restore from, not to publish" is the better reading of the
same gesture.

One smaller thing the same change exposed: `automatic_copy_target` logs which
folder it chose, and the lookup path calls it on **every** request, so one page
load wrote seven identical INFO lines. It now takes `announce=False` for the
lookup. A helper that is cheap to call and loud when called is a helper that will
be called in a loop.


## 2026-12-21, after the diary's review: four interface defects, and two tests that were not what they claimed

The reviewer's four non-blocking findings on the Nutrition screen are done: the
columns of a meal now share one grid (`subgrid` on the row, the grid on the
list), the 768 px layout is a wrapped flex row instead of a ragged five-column
grid, the new-product form has the barcode field the schema always had, and it
says in words that a blank macronutrient is stored as a zero.

Each is red-proved. The alignment proof is the useful one to keep: with the grid
back on each row, one meal put its energy column at 337, 743, 1133 and 1535 px.

Two things the proofs turned up, both now in `PITFALLS.md`:

- An assertion that could not fail, because it asked `/api/food?q=` where the
  parameter is `query`, and an empty search legitimately returns nothing.
- The day heading changes before the day's data arrives, so a test that waits on
  the heading reads the previous day's rows. Tests wait on the data; the
  interface is left optimistic on purpose.

Still open on this screen, and deliberately (true when written; recipes, the
online lookup and the photograph have since been built, the last without product
matching, see the top): a recipe, an online product lookup,
and the photograph path of [ADR 0015](../adr/0015-reading-a-meal-from-a-photograph.md),
which also carries the one question that needs the owner — whether a photograph
proposal matching a stored product becomes an ordinary measured entry, or stays
an estimate because a photograph started it.

## The review pass over the Body weight screen, 2026-12-22

Six findings from a review of the screen as committed, plus one the review did
not see. Each fix was proved by a mutation that failed for its own stated
reason.

Closed: both READMEs count six screens and show the new picture; the English
guide no longer writes Polish decimals; `api.md` documents `today` and its
`## Schemas` list was rewritten (it had been stale since the diary landed);
the date stepper is a named group and the two `140px` literals became `9rem`;
the review screenshots now type a figure first, so every picture shows a day
holding two sources rather than forty identical synced rows.

**The one nobody had seen: the screen scrolled sideways at 768 px.** It is in
[PITFALLS](PITFALLS.md) and in [the design system](../dev/design-system.md),
because the mechanism is general and the reason it survived review is worse than
the defect: a full-page screenshot is as wide as the page, so an overflowing
page produces a wider image that looks correct. `weight-*-768.png` were 821 px
wide in English and 942 in Polish. Every other screen's were exactly 768.

Measured, not guessed: `.screen` was a grid, a grid item's automatic minimum
size is its min-content, and the log panel's min-content was 805 px in English
and 926 in Polish once a row carried a second line and a removal control. The
figures differ by language because that second line is a sentence. A probe
measured every panel's min-content directly rather than reasoning about the
cascade; the probe suite was deleted afterwards.

Three changes. **Two were red-proved**: the screen stacks with column flex as
the nutrition and data screens do (revert it to a grid and the test reports "the
page scrolls sideways at a 768 px viewport in en: 821 px wide"), and the date
stepper sits on a row of its own with the diary's `13rem` floor on the field grid
(revert it and the test reports "the day stepper overflows its own box in en by
57 px"). **The third was not**: dropping `flex: 1` from the date, which had
pushed the two arrows about a thousand pixels apart on a wide window, is a
judgement taken from one screenshot and no test asserts it. The stepper needed
215 px in a box 184 px wide -- 144 px is the floor the grid was given, not the
width the cell had.

`The Screen Fits A 768 Px Window In Both Languages` now asserts both, with a
figure typed first, because without that second line and that control the table
is narrow enough to fit even when the layout is wrong.

### A hole in the error-code contract, found and closed

`WEIGHT_CODES` was declared so the contract test could read it, and the test
never imported it. Proved rather than assumed: deleting `error.day_in_the_future`
from **both** language files left
`Every Error Code The Backend Can Return Has A Sentence In Both Languages`
green. (Deleting it from one is caught by the key-parity test; from both, by
nothing.) `tests/libraries/OgiApp.py` now imports `WEIGHT_CODES` beside the
diary, schedule and discovery sets, and with the sentences still missing the
test failed with "English has no sentence for: ['day_in_the_future']".

### Still open on this screen

- **The chart auto-ranges to 0-150 on a constant series**, so five identical
  80.0 kg days are drawn against an axis from zero. This is the same fault
  already recorded for `sleep_score` and `avg_stress`; it belongs to
  `Chart.svelte` and is shared with Recovery, so it is not fixed here.
- **Recovery is still a grid.** Its table is narrow enough today, which is not
  the same as being right. The honest way to settle it is to measure every
  screen's full-page screenshot against its viewport in a shared keyword rather
  than carry this as a note.
- **The date losing `flex: 1` has no test.** It is the one change in this pass
  that rests on a picture.

### Four figures corrected after the commit

`c310a0a` is pushed and its message repeats two of these; the files are
corrected and the record is here rather than in rewritten history.

- The stepper needed 215 px in a box **184 px** wide. 144 px is the `9rem` floor
  the grid was told to use and also the width of the window select beside the
  trend; it is not the width that cell had.
- The stepper's spill **did not** widen the page. The probe measured 821 px in
  English and 942 in Polish with the stepper already lifted out; the grid did it.
- Two of the three changes were red-proved, not three.
- The reference laptop never scrolled. 1366 px measured 1366 px, so the
  changelog's "on a laptop screen" was wrong and now says a narrow window.

## Recipes, 2026-12-22

Milestone 4's third piece, after the diary and the body-weight log. Backend and
API only: there is **no recipe screen yet**, so the user guide was deliberately
not touched and `CHANGELOG.md` has no entry. Nothing a user can see has changed,
and the guide's "not here yet" list is still true until the screen lands.

The tables were already in `0001_init.sql`, so this needed no migration and no
ADR. `recipe` and `recipe_ingredient` had been written and never used.

### Three decisions, each measured rather than assumed

**A recipe stores no figures.** Energy and macronutrients are recomputed from the
ingredients' `food_item` rows on every read, so correcting a product corrects
every recipe that uses it. A test proves it: a product written with 800 kcal and
corrected to 884 makes the recipe read 884 without the recipe being touched.

**The divisor of a per-100 g figure is the finished weight.** 200 g of dry rice
becomes about 600 g of cooked rice. Dividing by the ingredients' own weight would
make every figure three times too large, and nobody would notice, because the
total energy would still be right. `total_weight_g` wins when it is known and the
ingredient sum stands in when it is not, and all three weights are returned so a
screen can show "300 g in, 250 g out". Red-proved: forcing the ingredient sum as
the divisor gives "the finished weight was known and was not the divisor:
100.0 != 50.0".

**An empty recipe has every figure null, not zero.** The same rule a strength
session with no load entered is held to: zero is a measurement of an empty dish
and "nothing has been entered" is not a measurement at all. Red-proved: returning
zeros gives "an empty recipe reported a figure for kcal instead of saying it has
none: 0.0 != None".

### A bug recipes exposed, fixed here

`change_entry` refused to rescale any entry with `food_item_id IS NULL`, and
every recipe entry has none -- it has a `recipe_id`. So before this, a portion of
a dish could be logged and never corrected. It now recomputes from the recipe as
it is now, for the same reason a product entry recomputes from the product.
Red-proved: removing the branch gives `DiaryError: portion_needs_a_product`.

Deleting a recipe is the other half of it. The entry stays, readable, with the
name and the figures it was written with, and its `recipe_id` is left dangling
rather than cleared -- `food_log`'s own CHECK would refuse the row otherwise. A
later portion change on such an entry reports `recipe_was_deleted`, which is a
different situation from an entry that never had a recipe and has a sentence of
its own in both languages.

### Checked before writing, not after

Deleting a recipe's ingredients and re-inserting rows with the same
`(recipe_id, position)` keys inside one transaction was probed against the
installed DuckDB 2.0.1 first, because a database that refused that pattern would
have needed a different edit path entirely. It is accepted, both as one multi-row
insert and row by row.

### The panel, built the same day

`RecipePanel.svelte`, imported by `Nutrition.svelte` and sitting below the water
panel: a library of dishes rather than part of the day. The list, an editor, and
"log a portion" with the weight prefilled to one portion. Fifteen browser tests,
including the 768 px `scrollWidth` assertion the Body weight screen earned.

Two things the browser found that no unit test could have:

**A test-id prefix collided with the diary's.** `[data-testid^="edit-"]` matched
the diary's own `edit-{food_log_id}` on every entry, so the suite clicked an
entry's edit button and then waited twenty seconds for a recipe editor that was
never going to open. Every control on this panel is now named `recipe-...`, and
the panel says why in a comment.

**Closing the editor before the reload made an edit look like a no-op.** The list
is visible the whole time -- the editor opens below it, it does not replace it --
so `editing = null` before `await load()` left a moment with the editor gone and
the list stale. A test that read the figure straight afterwards read the old one.
The panel now reloads first and closes the editor second, which also makes the
editor's absence an honest signal that the list is current.

Design review of the eight screenshots changed the ingredient row twice: a flex
row let the weight field take all the remaining space, so at 1366 the product sat
at the far left and its weight at the far right with the name hanging below the
field's baseline. It is a three-column grid now, centred, and the list is capped
at 44rem.

### What is left

- MCP's `log_food` takes `recipe_id` as well as `food_item_id` (2026-12-22).
- `recent_food` lists products only, so a recipe used every week never reaches
  the recently-used list. The recipe list is alphabetical and short, so this is a
  gap rather than a fault, but it is a gap.
- Nothing warns when `total_weight_g` is wildly unlike the ingredient sum. A cook
  who typed 60 instead of 600 gets a figure ten times too large and no hint.
- The editor repeats the "Grams" label on every ingredient row. Accessible and
  honest, but noisy with six ingredients; the first row alone could carry it.
- The guide has no screenshot of the panel. The chapter's other sections have
  none either, so this is consistent rather than missing.
- **Delete removes a recipe on one click, with no confirmation.** Deliberate: it
  is what the diary already does for an entry, and a panel that asks twice while
  the list above it asks once would read as an inconsistency rather than as care.
  Worth revisiting for both at once, never for one of them.

### Three defects a review found before any of this was committed

Each had passed every test that existed, which is the point of recording them.

**A note could not be taken away.** The panel sent `note: note.trim() || null`
on a change, and `null` means "leave this alone" in this API -- the exact trap
`clear_total_weight` exists for, one field along. A cleared note simply came
back. The backend was already right; the panel was not, and no test reached the
difference. Two backend tests and one browser test now do.

**A blank weight deleted an ingredient in silence.** `save()` filtered out any
row whose weight would not parse, so clearing a field to retype it and pressing
Save removed that ingredient without a word. Save is disabled instead while any
row is unweighed: the screen refuses rather than quietly obeys. Red-proved.

**A recipe entry's weight was not editable at all.** `Nutrition.svelte` made the
weight clickable only when the entry had a `food_item_id`, and a recipe entry has
none -- until today that was the same test. So the feature the backend commit
had just built, and the user guide had just described, was unreachable from the
screen. Red-proved: the old condition times out looking for the control.

Also from that review: four `Sleep 0.6s` calls were replaced with a retrying
assertion on the day's energy, which is the same mistake as waiting for an
element that is already visible -- it passes on a fast machine having checked
nothing. And the endpoint table in `docs/dev/api.md` turned out to be missing
**twenty-one** routes, the whole nutrition family, for as long as they had
existed. A docs test now compares the table with the generated OpenAPI document,
red-proved by deleting one row.

## Importing from a mounted watch folder, 2026-12-22

Stage 1 of "Watch import over USB", which the brief has carried since the owner
asked whether the application could pull the files itself. The backend half:
`garmin/watch.py`, two endpoints, 23 tests. The interface is the other half and
is not built yet.

It was chosen over recipes (built later the same day), Open Food Facts and
balance on four tests -- no
owner decision needed, no new dependency, provable offline, and it has its own
input data -- and it is the only one of the four that adds a **source** rather
than another reader over tables nothing fills.

**Every activity now enters through `import_fit`**: an uploaded file, a file
inside an uploaded archive, and a file in a watch folder. The deduplication, the
per-file outcome and the `import_log` row are written once, which is why a
second import of the same watch reports duplicates without `watch.py` knowing
what a duplicate is.

Three promises are red-proved by mutation:

- **Read-only, always.** Adding `path.touch()` after the read made
  "Nothing On The Watch Is Written, Moved Or Deleted" fail with the three
  activity files' modification times printed side by side. The same comparison
  runs on the refused path, which is the one nobody tests and the one a user
  meets when they pick the wrong folder.
- **One folder, never below it.** Swapping `iterdir` for `rglob` made "the
  importer walked below the Activity folder" fail. Not recursing is what stops a
  mistyped path from becoming a scan of the disk.
- **The suffix test ignores case.** `.fit` in `Activity` and `.FIT` in `Monitor`
  are one device, measured; a case-sensitive test refused the upper-case folder
  with `folder_has_no_activities`.

Two more on the endpoint, both lessons this repository had already paid for:

- The remembered folder goes into the **running** settings as well as the file.
  Without `set_settings` the test reported "the folder was not remembered
  without a restart" -- the same shape as the backup folder that was computed at
  start-up.
- It is stored through `change_settings`, never by saving the running object.
  Saving the running one made `--offline` permanent, and the test said so:
  "importing from a watch wrote the one-off --offline flag into the settings
  file".

**An existing test caught a real mistake.** `folder_not_absolute` was given the
same English sentence as `path_not_absolute`, and
"Two Different Failures Do Not Read As One Sentence" refused it. The watch now
has its own wording in both languages.

### The interface, built the same day

`WatchPanel.svelte` on the Data screen under the upload one: the folder field,
the folders found on this computer as buttons, the read-only promise in words,
and the same tally and per-file list the upload panel shows. `ui_watch.robot`,
8 tests.

Two sentences are the point of the panel and each has a test:

- **A refused folder reads as a sentence**, in the active language, never as the
  code the endpoint answered with. Picking the wrong folder is the ordinary case
  here, not the exception: there is no device list to pick from, so typing a path
  *is* the interface.
- **"Nothing was found" must not be read as "no watch is connected."** The panel
  says to open the watch in a file manager first, because until a desktop
  service mounts it there is often nothing on the filesystem to find, and on
  Windows an MTP device has no path at all.

The screenshot test asserts the page width against the viewport, which is the
check the Body weight screen did not have. The Data screen fits at 768 px in
both languages.

A test of mine guessed the English wording and was wrong: the tally says
**"Already here"**, not "Duplicate". The test was corrected to the copy, not the
copy to the test -- "Already here" is the better sentence and it is what a
duplicate has always been called here.

### What CI said that Linux could not, again

The three HTTP tests passed here and failed on both Windows backends. Not the
feature: the **tests**. `Post Json    /api/...    {"folder": "${root}"}` looks
like JSON and is a Python expression, which Robot evaluates to convert the
argument, so the interpolated path has to be valid Python source.
`/tmp/ogi-watch/http-import` is. `C:\Users\RUNNER~1\AppData\Local\Temp\...`
is not -- `\U`, `\A`, `\L` and `\T` are escape sequences.

Fixed by building the body with `Create Dictionary` instead of writing it out,
and a test now posts a Windows-shaped path on **every** platform and asserts a
clean refusal rather than a particular code, so the shape is checked where the
paths have no backslashes too. In [PITFALLS](PITFALLS.md): a path is the one
kind of string whose characters differ by platform, so a test that handles one
as text is portable until the day it runs on Windows.

That is the fourth time in this repository that only CI could say.

### What is left

- The suggestions are Linux-shaped and tested there; on Windows the drive-letter
  path cannot be faked in a test, and those two tests skip rather than assert a
  Linux answer on a Windows runner. **Nobody has run this against a watch on
  Windows**, which is where the drive-letter path matters.
- No picture in the user guide yet: the guide's images are generated from seeded
  demo data, and a watch folder is not something the seed can produce.
