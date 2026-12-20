# State

Read this at the start of a session; update it at the end of one.

Updated: 2026-12-20.

## Milestone

**2 of 9 — FIT upload and the Activities screen.** In progress. Milestone 1
is complete, documentation included.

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
- `api/`: health, meta, settings read and write, meal slots, and the four
  activity endpoints (list, sports, detail, import).
- `garmin/fit_import.py`: parses a FIT activity in full, deduplicates on the
  file id (hashed, so no device serial is stored) or on start time, sport and
  duration, and writes a per-file outcome to `import_log`. Never raises at a
  file: a bad file is one row in the result list.
- Frontend: tokens, self-hosted IBM Plex, 19 components, `/dev/components`
  gallery, i18n in `en` and `pl`, theme, language and unit switching, nine
  lazily loaded screens. **Activities is real**: a paged, filtered table and a
  detail view with laps, heart-rate zones and uPlot charts.
- Units: metric by default, imperial as a display setting. One module converts;
  the database and the API stay SI.
- `backup.py`: writes a `.ogibackup` (one Parquet per table, the settings, a
  manifest with a SHA-256 per file) and checks one. Restoring, encryption and
  the cloud rotation are **not** built.
- Tests: 238 Robot tests and 44 vitest tests.
- CI: ten jobs, all green, on Ubuntu **and Windows**, Python 3.12 and 3.13.
- Documentation: this tree.

## Verified, not assumed

- Robot Framework runs green on `windows-latest`, subprocess start and stop
  included.
- Bundle: entry JavaScript 28.5 kB of 150, CSS 4.3 kB of 30, largest screen
  5.1 kB of 60, fonts 104.8 kB of 120.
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
  code exists and Leaflet is not in `package.json`. Accepting it is the next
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
  assistant realistic: the application idles under 250 MB, so a 4-to-8B model at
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
distance over moving time, not a mean of speed samples. Nothing is built.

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

**Restoring a backup is the next piece**, and the design is already settled
against measurements rather than guesses:

1. `Database.migrate(up_to=...)`, so a fresh file can be brought to the
   *backup's* schema version and no further.
2. Load each table from its Parquet by **explicit column list**, so a backup
   written before a column existed loads with NULLs rather than failing on a
   `SELECT *` that no longer lines up.
3. Migrate forward from there.
4. **Advance every sequence.** Seven tables take their primary key from a
   DuckDB sequence, and a fresh file starts every one of them at 1, so the first
   insert after a restore would collide with restored row 1.
   `CREATE OR REPLACE SEQUENCE` is refused while a table depends on it;
   `SELECT setval('<seq>', <max id>)` works, and the next value is max + 1. The
   sequence behind each column is discoverable from `duckdb_columns()`, so the
   list is read rather than written down.
5. Swap the file inside `Database` itself, keeping the object identity, because
   `create_mcp_server(database, ...)` captured the object. A cursor dies with its
   parent connection (measured), so closing is enough to invalidate every
   thread's cursor; `query()` takes no lock, so a read in flight during a swap
   fails rather than reading the old file silently.

Then the API and the Data screen half, then encryption
([ADR 0011](../adr/0011-backup-encryption.md)), then the schedule and the cloud
rotation. **Argon2id's `memory_cost` is in KiB**: the 64 MiB the ADR requires is
`65536`, and `argon2.profiles.RFC_9106_LOW_MEMORY` is exactly the parameter set
it names. Passing `64` would satisfy every test the ADR lists while being four
orders of magnitude too weak.

Then the Recovery screen. The Data screen exists now but holds only the export: FIT
upload, import history and Garmin sign-in status all belong on it and are not
built. The Activities screens are done enough that further polish on
them is a choice rather than the plan.

**The plain CSV and JSON export is finished**, end to end, with its ADR
([0013](../adr/0013-the-plain-export.md), still Proposed): `export.py`,
`api/export.py`, the Data screen, `ConfirmDialog`, `tests/robot/export.robot`
(21 tests), `tests/robot/ui_data.robot` (7) and four tests in `api.robot`.

The warning is the feature, so it is enforced twice over: `POST /api/export`
refuses with `not_acknowledged` unless the caller says the user was shown what
the file holds, and the Data screen shows it — not encrypted, every GPS position
including the ones at the front door, not a backup — before any file exists. A
contract cannot show anybody anything, and a dialog can be bypassed by anything
that is not the dialog, which is why both are there. Both were seen failing
before they were seen passing.

Eight things were found by writing it, each of which would have been a quiet
fault rather than a visible one:

- **Two exports in one minute overwrote each other**, and a one-table export
  overwrote a whole archive, because the name is stamped to the minute. Names
  now carry the table when one is chosen, and never reuse a name already there.
- **The error path could become the error.** Removing the partial file raised
  `IsADirectoryError` and replaced the real reason the export failed. On Windows
  the same happens whenever a sync client or an antivirus scanner holds the file,
  which is exactly where this writes.
- **Every nutrition column was reported as having no unit.** `protein_100g` ends
  with `0g`, not `_g`, so the suffix rule matched nothing while `README.txt`
  promised a unit for each. Units are now enumerated from `information_schema`
  and compared against an explicit list of the columns that have none, so a later
  migration cannot quietly add a unitful column.
- **The byte-order mark was put in front of a 30 MB CSV by reading it whole.**
  It is now written as the file is streamed into the archive.
- **Every 400 collapsed into `bad_request`**, so the screen could not tell "you
  have not acknowledged the warning" from "there is no such table". A router's
  own code now reaches the frontend, and a body that fails validation answers
  `invalid` instead of pydantic's own shape, which the frontend would have
  rendered as `error.[object Object]`.
- **Staging was on a RAM disk.** `/tmp` usually is on Linux, and 300 000 records
  are 76 MB as JSON lines, so the export would have been held in memory on
  exactly the machines with the least of it. It stages under the data directory
  now, which is always on disk.
- **A plural count was never formatted.** `t()` substituted the raw number, so
  300 003 rows read as `300003` while every other figure in the interface goes
  through `Intl`. Fixed in `t()` itself, so every plural key gains it.
- **A file name was shown as a figure.** `StatRow` sets its values in large mono
  display type, right for `148 bpm` and wrong for a 46-character name: it
  wrapped across three lines and swallowed the panel. Seen in a screenshot, not
  in a test.

ADR 0012 covers the backup file and is a different thing: `.ogibackup` is the
restore path, and the plain export is deliberately not one.

The sets-and-lengths work needs a decision as well as an ADR: 0010 is still
Proposed and it adds two tables and a migration.

Open questions that are the owner's, not this file's: accepting ADR 0007 (which
authorises the Leaflet dependency), ADR 0010, ADR 0011 and ADR 0012; and the
first `v*` tag, which must wait for a `workflow_dispatch` dry run of
`release.yml`, since that workflow has never run.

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
