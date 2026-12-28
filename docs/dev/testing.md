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
uv run rfbrowser install firefox         # once, only to run the UI suites in Firefox as well
uv run robot --pythonpath tests/libraries --outputdir build/robot-firefox --variable BROWSER:firefox --variable IMAGES:build/robot-firefox/images --include ui --exclude network --exclude llm tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network --exclude llm tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot --include smoke --exclude network --exclude llm tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot --exclude network --exclude llm --exclude ui tests/robot
uv run robot --pythonpath tests/libraries --outputdir build/robot-dryrun --dryrun --exitonerror --exclude network tests/robot
```

`--pythonpath tests/libraries` is required: without it Robot cannot import the
keyword libraries. Reports land in `build/robot/`, which git ignores and CI
uploads on success and on failure.

**The last line is a parse check, and it exists because a green run is not
proof that every suite was read.** A malformed suite prints `Error in file ...`
and goes on; the totals then say every test passed, because the tests Robot
managed to parse did. One such line -- a documentation row missing its `...`
continuation marker -- sat in `rotation.robot` through every run, local and CI,
until it was noticed by accident. `--dryrun` parses every suite and imports
every library without running a single test, in seconds, and `--exitonerror` is
what turns the notice into a non-zero exit. CI runs it as its own step in both
Robot jobs, before the real run.

**Do not run `npm run build` while an interface suite is running.** Vite builds
into `src/open_garmin_insights/static/` with `emptyOutDir`, and that is the
directory the interface suites serve the application out of, so the build deletes
the assets the browser is loading and the page never mounts. The failure looks
like a slow browser and is not one — see [PITFALLS](../ai/PITFALLS.md). Every
other gate is safe to run beside the suite.

## Tags

| Tag | Meaning |
|---|---|
| `smoke` | fast enough for every push |
| `ui` | needs a browser; excluded from the plain backend run |
| `network` | would reach the network; **excluded everywhere**, including CI |
| `llm` | needs a real model on this computer: `llm.robot`, the local-model conformance suite, and `llm_vision.robot`, which measures reading a meal from a photograph. **Excluded from every command and from CI**, kept in the parse-only dry run; skips itself when no model is given |
| `llm-checkers` | the conformance suite's checkers, each shown to accept a compliant scripted conversation and catch a violating one; runs everywhere |
| `vision` | with `llm`: the photographs sent to a vision model |
| `photo` | a photograph of a meal, against scripted models: the reader of the answer (`photo_proposal.robot`), the two endpoints (`photo_api.robot`) and the diary's panel in a browser (`ui_photo.robot`, also `ui`); runs everywhere |
| `route` | an activity's route and the privacy radius around its ends: the module and its endpoints (`route.robot`), the circle attacked from shared routes (`route_privacy.robot`), the map tiles (`tiles.robot`, also `tiles`), the map and the setting in a browser (`ui_route.robot`, also `ui`) and the video and image made from it (`ui_route_export.robot`, also `ui`); runs everywhere |
| `tiles` | the street map's tiles: one tile fetched once through `http.py` and kept, what the tile server is and is not sent, offline, the caching headers, a refusal backed off from (`tiles.robot`); runs everywhere |
| `guard` | another site open in the same browser kept out: a foreign `Host`, a foreign `Origin` on a write, a cross-site fetch, each sent with the headers a browser would (`guard.robot`, also `security`); runs everywhere |
| `selection` | a stretch selected on an activity's charts: the arithmetic against planted records and the endpoint (`selection.robot`), and the drag, the sliders, the laps and clearing in a browser (`ui_selection.robot`, also `ui`) |
| `fasting` | the fasting counter: the rules a span must keep, both changes of the clocks, paging and every refusal over HTTP (`fasting.robot`), and the counter, the hidden tab, corrections, the keyboard and the pictures in a browser (`ui_fasting.robot`, also `ui`); runs everywhere |
| `video` | with `route`: a route video and image made in a real browser and written to the exports folder (`ui_route_export.robot`, also `slow`, because the videos take tens of seconds) |
| `slow` | may be skipped locally |
| `api` | goes through the HTTP contract, not the function behind it |
| `export` | the plain CSV and JSON export |
| `backup` | the `.ogibackup` file: writing one and checking one |
| `restore` | putting a backup back, which replaces the live database |
| `encrypted` | a backup with a password on it |
| `crypto` | the encryption construction itself, checked by breaking it |
| `privacy` | an assertion about what a user is told, or what leaves the machine |
| `keyring` | the OS secret store, always against a backend the test installed itself |
| `schedule` | the timer that turns the rotation, on a sleeper that never waits |
| `catalogue` | the imported Open Food Facts catalogue: the import, its endpoints, the job stream and its panel |
| `garmin` | Garmin sign-in and sync, its endpoints, its schedule and its panel, always against a scripted account |
| `balance` | the energy balance: which days get one, the summary, the endpoint and the panel |
| `mcp-tools` | the MCP tools, called over the protocol: the list, the argument schemas, what each writes, that no position leaves, and that a tool and a screen agree |
| `query-sql` | `query_sql`'s guard, one layer at a time: the parser, the walk, the views that hide positions, the read-only transaction and the bounds |
| `assistant` | the built-in assistant against scripted endpoints behind the offline guard: the loop, both backends, the Claude key and the three offline refusals |
| `sets-and-lengths` | a gym session's sets and a pool swim's lengths: stored as the file wrote them, the athlete's answers surviving every re-import, the fill-in on a duplicate upload, no volume without a load, the flags and their thresholds, idle lengths kept out of every pace, and the endpoints |
| `classify` | session types against synthetic sessions: every rule, the athlete's own window, import-order independence, and an override that survives everything |
| `offline` | offline mode: the guard in `http.py`, DuckDB's own network road, and the screens that hide what offline mode forbids |
| `docs-site` | with `docs`: the documentation site built from `docs/` with warnings as errors, and where its links that leave the site go (`docs.robot`) |
| `audit` | the offline audit: every screen in offline mode with the server's sockets recorded, see `ui_offline.robot` |
| `folders` | **Open folder**: each folder by name with the file manager replaced, a name it does not know, a system with no file manager, and the buttons on the Data screen |
| `help` | the Help screen: every chapter of the guide rendered in both languages with no markup left and every picture fetched, links between chapters and to headings, and a missing chapter |
| `quit` | the Quit action: the endpoint's refusal without a server, a real process ending by itself with code 0, and the same through the page |
| `progress` | progress inside a type against synthetic sessions with a planted slope: each metric, the minimum, the splits by indoor, measure and rep length, no line on the water, and the excluded sessions listed |
| `charts` | the chart catalogue and its series against the screens' own functions, saved layouts strict on write and tolerant on read, and the Charts and Overview screens |
| `local-data` | reads a file from the git-ignored `data/` folder and skips without it; never in CI |

These are the tags worth selecting on, not every tag in the suites: each screen
and each subject carries its own (`activities`, `nutrition`, `i18n`, `settings`
and so on) so a failure names its area in Robot's own output.

A test that needs an outbound connection is a bug in the test. The `network`
suite exists to prove the offline guard refuses, not to make a request.

**`offline.robot` also tests the second way out, which is not `http.py`.** DuckDB
loads an extension by itself when a query needs one, installing it from the
extension repository first, so `read_parquet('https://...')` would fetch `httpfs`
and then the file -- neither request passing the guard. Four tests hold the fix
in `db.py`: the refusal names the missing extension and arrives in under 0.5 s;
the two autoload settings are off while `enable_external_access` stays on;
nothing outside the binary is loaded after an attempt; and the guard survives
`replace_file`, which is the third place a connection is made and the one a
restore goes through.

Two details are the difference between a test and a shape. The **time** matters
more than the message, because it is what tells a refusal apart from a
connection that failed. And the attempt and the "what is loaded" question go to
**one connection**: asked of a fresh one the answer is "nothing" whatever
`db.py` does, so that test passed on a reverted guard until it was rewritten,
and proved nothing. All four were then shown red together -- the attempt took
0.97 s and reported `Could not connect to server error for HTTP HEAD`, and the
loaded-extension test came back with `['httpfs']`.

## Isolation

- **A suite never touches the real user data directory.** `OGI_DATA_DIR`,
  `OGI_DOCUMENTS_DIR` and `OGI_DOWNLOADS_DIR` are redirected into a Robot
  temporary directory, and the keyword libraries that open a database or build an
  application do the redirection at import time as well, so a single-suite run is
  safe too. Downloads is only ever listed, for the catalogue's suggestions, but a
  test that listed the developer's own folder would pass or fail on what they
  happened to download. A process started by `OgiProcess` gets a Downloads folder
  inside its own data folder.
- FastAPI endpoints are exercised through `fastapi.testclient.TestClient` inside
  a keyword library, not against a separately started server, so a suite needs no
  free port and has no teardown race. The exception is the start-up suite, which
  starts the real command as a subprocess on purpose.
- **Every temporary directory goes under one root per run**, created by
  `tests/libraries/ogi_temp.py`. A keyword that needs a directory on disk calls
  `temp_root("ogi-<what>-")` rather than `tempfile.mkdtemp`, and the root is
  removed at process exit, once every teardown has run.
  Per-library teardown was tried first and cannot work: `backup.robot` overrides
  `[Teardown]` on 37 tests, one of them with `No Operation`, `crypto.robot` has
  no teardown at all, and several of these directories are local variables that
  no later keyword can reach. One root sidesteps all three, because removing it
  removes whatever is under it whichever teardown ran.
  The removal is deliberately not `ignore_errors`: on Windows an open DuckDB file
  keeps its directory, and silence would restore the very leak this replaces, so
  what stayed is named on stderr.
- **A handful of directories deliberately keep a fixed name and stay outside the
  root**, because the suite needs a path it can name twice: `ogi-ui-*`,
  `ogi-process-*`, `ogi-migration-backup-*`, `ogi-robot-*`. These do not
  accumulate -- each is emptied before it is used, by the suite's own setup or by
  the keyword that hands it over, so a run reuses the name rather than adding to
  it. Measured over a full run: 19 such directories and 14 MB, the same 19
  whatever the run count.
  `ogi-data-outside` was the exception until 2026-12-20: it sits *beside* the
  mirrored folder the caller removes, so nothing cleared it, and it arrived
  carrying the previous run's database, log and `backup-seen.json`. That marker
  decides whether a backup is offered, so a stale one could silence an offer a
  later test was checking.
- Garmin and Open Food Facts are mocked. For Open Food Facts the seam is
  `httpx.MockTransport`, handed to the real `HttpClient`, so nothing above the
  transport is stubbed: a test still exercises the offline guard and the real
  `User-Agent`. The fixtures are **synthetic products in the envelope shape
  measured against the live service on 2026-12-22**, built in `OgiOff` rather
  than committed -- the shape is what the code depends on, and committing
  somebody else's product data would import a licence question for nothing. What
  was measured is in [ADR 0017](../adr/0017-open-food-facts.md).
- **A keyword never returns a secret.** Robot writes return values into
  `log.html`, and CI uploads it as an artifact, so `OgiSecrets` reports whether
  a value is present and never what it is.

## Fixtures

Sample FIT files in `tests/data/` must be synthetic, or stripped of GPS
positions and device serial numbers. Real files, databases and backups are
ignored by git; check `git status` before a commit.

### FIT files are built in memory, never committed

`tests/libraries/fit_fixtures.py` writes FIT bytes with the Garmin SDK's own
`Encoder`, so `tests/robot/fit_import.robot` needs no file on disk at all. This
is not a preference: the only real activity files available carry the author's
GPS positions and the watch's serial number, so the repository refuses them and
a test that needed one could not be run by anybody else.

`build_activity()` takes a keyword argument for every part of a file, so a test
switches one thing off and sees what the importer does without it:
`with_zones=${False}`, `serial=${None}`, `laps=0`, `lap_message_indexes`,
`zone_boundaries`, `local_offset_h`, `extra_session`. There are also builders
for a monitoring file, a file that is not FIT at all, a truncated file, an empty
file and archives, including the shape of a Garmin account export.

Two things about the encoder, measured rather than assumed, are recorded as
comments beside the code that depends on them:

- Writing only `avg_speed` makes the decoder expand it into `enhanced_avg_speed`
  as well, and writing **both** makes the plain field's expansion overwrite the
  enhanced one, whichever order they are written in. **A file whose plain and
  enhanced fields disagree cannot be built with this encoder**, so no test may
  need one. What is reachable, and the reason the pair exists, is a value above
  the plain field's 65.535 m/s ceiling: write only the enhanced field.
- A full activity file is about 500 bytes, so a suite can build hundreds.

### The interface suites, and why there are twenty-one

`tests/robot/ui.robot` drives an application with **nothing in it**. That is the state a new
installation starts in, so it is where the empty states belong, and it keeps the suite fast.

`tests/robot/ui_activities.robot` seeds activities first and then asserts what the table and the
detail screen actually show. A screen that loads is not a screen that works: the figures, the
units, the filter, the pager, the charts and the zone bars are only checked here.

The rows go in the way a user puts them in. The application owns the DuckDB file - one process
owns the database - so a test cannot insert rows. `tests/libraries/OgiSeed.py` builds FIT files in
memory and uploads them to `/api/activities/import`, which means a suite that could not upload
fails at its setup rather than showing an empty screen and calling it an empty state.

One application serves that whole suite, so the rows one test adds are still there for the next.
Every test therefore either filters to a sport from the seeded set - running 3, kayaking 2,
hiking 1 - or addresses an activity by its own id, and a test that needs an activity of its own
gives it a sport outside that set. The first test owns the untouched table and is first on
purpose.

`tests/robot/ui_progress.robot` runs an application of its own, because the progress view needs
a sport whose sessions are all typed and whose count no other test moves. It uploads twelve runs
with a planted rise in efficiency, a second run on the last one's day and an interval session, so
the two ends of the line written under the chart are checked against figures worked out from the
seed, in metric English and in imperial Polish, and the rep-length heading, the pace axis and the
table of sessions that could not be measured are all drawn once. Its first test runs before the
upload and owns the empty state; it also counts the requests one change of measure sends, which
must be one.

`tests/robot/ui_offline.robot` is the **offline audit**. Every other suite checks that its own
screen hides what offline mode forbids; this one walks every screen of an offline application
with data in it, and measures rather than assumes that nothing leaves. The server is started
through `connection_recording_launcher.py`, the real `main()` with Python's `connect`,
`connect_ex` and `getaddrinfo` wrapped so every destination that is not a loopback address, and
every name looked up, is written to a file; the call still goes ahead. In the browser, each
page's own resource record must hold only the application's own address. Then it asks from the
page for each request offline mode exists to refuse -- a model at a network address and at a name,
an Open Food Facts barcode and search, a Garmin sign-in and a sync -- and checks each answer's
**code**, not merely a failure, because a 404 would also be a failure. Removing the guard in
`http.py` fails it, with the attempted connection in the record. What it cannot see is a native
library opening sockets below Python: DuckDB's extension loader is closed in `offline.robot`, and
the Garmin client is refused before it is imported.

`tests/robot/ui_help.robot` opens **every chapter of the guide in both languages** and searches
the rendered text for Markdown left over -- `**`, `](`, a fence, a heading or list marker -- and
fetches every picture it shows. The renderer is the project's own and covers a stated subset, so
this is what proves the subset is the guide's: a chapter written with a construct it does not
know fails here, by name. The pictures are fetched rather than waited for, because they load
lazily and one below the fold never loads in a page nobody scrolls; the first version waited and
hung. It also follows a link to a heading in another chapter and checks the heading has focus,
and asks for a missing chapter's file, which must be a 404 and not the application's own page.

`tests/robot/ui_quit.robot` starts **a process per test**, because its second test ends that
process on purpose: Quit is clicked, reached from the keyboard, and the suite then only *waits*
for the process to end by itself and asserts exit code 0. It never stops it, so a server that
keeps running is a failure here rather than something a teardown cleans up quietly. The first
version stopped uvicorn by handing it SIGTERM, which uvicorn 0.58 records and raises again once
it has stopped, so the process ended *by* the signal; removing the stop, or putting the signal
back, each fail this suite and the matching test in `startup.robot`.

`tests/robot/ui_data.robot` starts the application through `folder_recording_launcher.py`,
the real `main()` with `folders.open_in_file_manager` replaced by a note in a file, so clicking
**Open folder** never opens a file manager on the machine the suite runs on; the suite reads the
note back. The production code carries no switch for it, exactly as with the fake Garmin.

`tests/robot/ui_data.robot` drives the Data screen, and it exists for one reason:
**the warning before a plain export is the feature**. The backend refuses to
write without an acknowledgement, and `export.robot` proves that, but a contract
cannot show anybody anything. This suite asserts that the words are on screen
before any file exists, in English and in Polish, that pressing Escape writes
nothing, that the dialog can be opened and dismissed from the keyboard alone,
and that the file named on screen is the file that actually appears in the
folder the screen names. The folder comes from
`Documents Directory Of The Application` rather than being spelled out, because
a path written twice can disagree with itself.

`tests/robot/ui_backup.robot` drives the other half of the same screen, and is
separate because what it proves is different. `backup.robot` already shows the
file is correct and the endpoints refuse what they should; what it cannot show
is that **a person was told anything**. So this suite asserts the two moments
where the interface is the safeguard: an unencrypted backup names what is in it
before the file exists, and the restore question names the file, its age and its
size before anything is replaced — the row that was clicked is behind the modal,
and two backups made in the same minute differ by nothing else on screen.

It also runs the whole path in a browser: a backup of an **empty** database is
built outside the folder, uploaded, inspected, confirmed and restored, and the
row counts on the screen really fall to zero. A restore of the database the
application is already running would change nothing, and a test that cannot tell
whether the restore happened is not a test. Its database is seeded **before the
process starts**, because DuckDB allows one read-write process and nothing can
reach the file once the application holds it.

`tests/robot/ui_schedule.robot` drives the third concern on that screen: the
scheduled backup and **the one secret this application keeps on purpose**.
Everything else a password touches is used and dropped; this one is written to
the operating system's keyring so a backup can run at four in the morning. So
the suite asserts what a contract cannot: that the consequence is on screen
before anything is stored — in English *and* in Polish, since a consent nobody
can read is not a consent — that cancelling stores nothing, that forgetting
really deletes rather than merely clearing the screen, that the password is
never rendered back into the page, and that the printable reminder does not
contain it. Eleven of those were shown red first, each by a mutation reverted
afterwards: the panel storing on dialog open, forgetting on screen only,
rendering the password back into the page, ignoring a keyring it cannot use,
disabling Cancel until a valid password had been typed, print rules that blanked
an ordinary screen, print rules that put three sheets through the printer
instead of one, fields that kept a password after the dialog was cancelled, a
panel that never re-read and so never found out the schedule was blocked, a
printable dialog that was never put back where it came from, and a badge that
was green in every state. The two that were not are the ones a mutation cannot make interesting — that the
consequence is on screen at all, and that the reminder's own words are the right
ones — and both assert on the words rather than on a key.

**What a printout contains is asserted on a printout.** The suite emulates print
media to check that the Data screen is gone and the reminder is there, and then
saves a real PDF and counts its pages, because the first version of those rules
passed every visibility check and still produced three sheets. `Pages In The
Pdf` counts the page objects in the file rather than parsing it, which keeps a
PDF library out of the dependencies for one integer. The PDF is saved **before**
the media is put back to `screen`: a PDF is rendered in whatever media the page
is pinned to, and asking for it afterwards prints the Data screen instead.

**A screenshot of the panel names the panel.** The schedule sits below the fold
on the Data screen, so a screenshot of the viewport is a picture of the export
panel at the top of the page — which is what two of these shots were until they
were looked at. Each state is photographed twice, light/`en`/1366 and
dark/`pl`/768, switched in place rather than in a second context: the blocked
and catching-up states last about twenty seconds and are not worth waiting for
twice.

`tests/robot/ui_settings.robot` drives the Settings screen. Two of the things it
asserts cannot be reached from the backend at all:

- **A choice has to reach the file, not only the browser.** The language and unit
  stores keep their value in `localStorage` and nowhere else, which is what makes
  the browser's own choice win over the backend's. So before `preferences.ts`,
  changing either on this screen saved nothing and looked exactly as though it
  had. The test changes it in the browser and then reads `settings.json`. Shown
  red by reverting `chooseLanguage` and `chooseUnits` to the stores alone.
- **A first start writes no settings file at all**, so its absence is an answer
  and not a broken suite: it means nothing the user did ever left the browser.
  `Get File` reported that as `FileNotFoundError`, which reads like a
  misconfigured test — measured, on the red run that proved these assertions can
  fail — so `The Settings On Disk` checks the file is there and says what its
  absence means.

The rest of the suite is the screen stating what is true: that it opens showing
what `/api/settings` holds rather than what a browser remembers, that offline
mode is both saved and in force, that a folder which cannot hold backups is
refused *with its reason on screen*, and that the numbers survive leaving the
screen and coming back.

**The control in the bar at the top is covered separately**, because it is a
different component reaching the same write path, and a mutation of
`preferences.ts` cannot tell the two apart. Its test chooses a language and a unit
system in the bar and then opens a **fresh context**, which has no `localStorage`
and therefore shows what the server stored — the position another browser starts
from. Red-proved by reverting `LanguageSelect.svelte` and `UnitSelect.svelte`
alone: that test goes red while the Settings screen's two stay green, which is the
whole point of having both.

`tests/robot/ui_import.robot` drives uploading files from the Data screen, and
`tests/robot/ui_watch.robot` the panel that imports from a mounted watch folder.
`tests/robot/ui_garmin.robot` drives the Garmin panel above both: offline mode
hiding it, a sign-in with a second factor that leaves no trace of the password
on the page, a sync caught running and cancelled, a finished one, the interval in
Settings, and logging out.
Both exist because the result of an import is a list the user reads: imported,
duplicate, unsupported, error. A backend that returns the right counts and a
screen that shows the wrong row are the same bug to the person using it.

`tests/robot/ui_catalogue.robot` drives the product catalogue end to end: the
dump offered from the process's own Downloads folder, checked, imported, tallied
with its reasons, then found by name and by barcode on the diary **with offline
mode on**, and finally removed, after which the offline barcode box is gone
again. Its first test measures a claim ADR 0019 rests on rather than trusting it:
an `EventSource` answered 204 is left unclosed for four seconds and must read
`CLOSED`, not `CONNECTING`. It found a bug on its first run: a looked-up product
is chosen at once, and the chosen product replaced the part of the panel that
said where it came from, so "fetched from Open Food Facts" had never been on
screen -- the browser suites cannot press the service, and the catalogue gave
them a lookup they could. Its screenshot test also writes the guide's
`docs/images/catalogue-en.png` and `catalogue-pl.png`, which are committed.

40 rows import faster than the page opens the stream, so the page usually meets
a 204 rather than an `idle`. The running state therefore has a test of its own,
tagged `slow`: four million synthetic rows, written into the process's Downloads
folder by DuckDB in about four seconds, import for long enough to see the bar,
press Cancel, read the cancelled sentence and find every stream closed. Shown
red by removing `source.close()` from `lib/jobs.ts`: the stream read
`CONNECTING`, about to be asked again. Removing only the close on `idle` stays
green, and rightly: a stream the server ends also fires `error`, which closes it
too. Each path on its own is `frontend/src/lib/jobs.test.ts`, against a fake
`EventSource` that can be made to send either.

`tests/robot/catalogue_api.robot` holds the endpoints and the stream, through
the real application with a **gate**: the board is built with a hook that stops
the worker after every slice until the test lets it go, so an import can be
held *running* -- to cancel it, to be refused while it runs, to open the stream
halfway -- without sleeping to make a race unlikely.

`tests/robot/ui_recovery.robot` and `tests/robot/ui_weight.robot` drive the two
screens whose whole content is a trend. They assert the thing a chart cannot say
for itself: that a day holding two weights reports the typed one, that neither
source borrows the other's body fat, and that a trend with too few days says so
rather than drawing a line through nothing.

`tests/robot/ui_nutrition.robot` and `tests/robot/ui_recipes.robot` drive the
diary and the recipe editor. These are the two screens where a wrong number is
invisible: a portion that divides by the wrong weight, or a guessed figure
counted as a measured one, looks exactly like a correct screen. The estimated
entries are seeded rather than produced, because nothing in the application
writes one yet.

`tests/robot/ui_readme.robot` is the odd one: it asserts almost nothing and
**writes** instead, producing the pictures `README.md`, `README.pl.md` and the
user guide show, from seeded demo data. It is a test because a picture nobody
re-checks goes stale the first time a screen moves, and because it carries the
one assertion that matters more than any of its captures -- that no position
other than the fixtures' own, within 0.05 degrees of 23.5N 12.25E, is in the
database the pictures are made from. The demo runs go once round a loop as long
as the run, so the activity picture shows a route with a shape rather than a
single point the privacy radius hides whole; the loop reaches about 2.5 km from
that point.

**It seeds one database per language, and that is the point rather than an
inefficiency.** Meal slot names and product names are the user's own data,
written at first start in the language the database was created in and never
translated afterwards -- a Polish diary says "Śniadanie" because the database
was made in Polish, not because the interface is. Switching the browser to
Polish over an English database therefore produced a picture no installation can
show: Polish labels around a meal called "Breakfast" holding a product called
"Oats". Whichever seeder creates the file chooses those names, so the suite
creates it itself, first, with `Open File Database    ${file}    ${language}`.

### A fake model runtime, twice, because the two suites cannot share one

`api.robot` rebuilds the application's one HTTP client on an `httpx` mock
transport, so the request really goes through `http.py` -- and therefore through
the offline guard -- and is answered in memory. That is what lets one test assert
that a blocked request **never reached the transport at all**, which is the only
way to tell "refused by the guard" from "refused by the network".

`ui_settings.robot` cannot do that: it drives the application as a separate
process and cannot reach inside it. So `OgiInterface` serves `/v1/models` from a
real `http.server` on a real loopback port. That is honest for this feature in a
way it would not be for anything else: a loopback address is the one kind this
application may reach in offline mode, and it is what a user running Ollama
actually has. The "nothing answered" case binds a socket, reads its port and
closes it, so the address is one that was free a moment ago -- a refusal, not a
timeout, and no network touched.

**Both serve one of the two shapes this project measured** against running
runtimes rather than invented: `ollama` returns `{id, object, created, owned_by}`
and nothing else, `llama_swap` adds `name`, `description` and a `status`, one of
its two models `unloaded`. Four mutations were shown red against them: mapping
the offline refusal onto the generic one, reading `name` instead of `id`,
appending `/v1/models` without looking, and treating every listed model as ready.

### Garmin is a scripted account, never Garmin

`tests/libraries/fake_garmin.py` stands in for `garminconnect.Garmin`: the same
methods the application calls, answering from an `Account` a test scripts -- its
password, whether it asks for a second factor, what each day holds, which
activities have an original file, which numbered request fails and how. It
raises **the library's own exception classes**, so the mapping of them to codes
is tested against the real ones, and its answers are shaped field for field from
the library's pydantic models in `garminconnect/typed.py`. They are not recorded
from Garmin, and nothing claims they are. Two tests read the mappers' fields
through a recording dictionary and compare them with those models, so a field
name the library does not have fails a test instead of silently reading `None`.

It reaches the application through the one seam the application has for it:
`factory`, passed to `garmin/auth.py`. `garmin_sync.robot` passes it directly;
`garmin_api.robot` sets `app.state.garmin_factory`; and `ui_garmin.robot`, which
drives a separate process and cannot hand it an object, starts that process
through `tests/libraries/garmin_fake_launcher.py`, which replaces `_library_class`
and runs `main()` exactly as the console script does. The production code has no
switch for any of this. A sync the interface test must catch *running* is held
by a file in the data folder, which every request to the scripted account waits
on while it exists, so nothing races.

Each API and engine test gets a data folder of its own, because the token file
lives there and decides `is_connected()`: a token left behind by one test would
make another suite's application believe it was signed in, and its schedule
would reach for the real library. The password checks collect **every log record
at DEBUG**, the library's own included, and send a body with a field missing,
because a validation error carries the whole body as its `input` -- which is how
a backup password once reached the log.

`scripts/probe_garmin.py`, which a person with an account runs to see the field
names Garmin really sends, is tested against the same fake: its report must hold
the names the sync reads and **none of the account's values**, checked by
walking every value the fake holds for the day, and every value of the
activity weather it also asks for, through the report text.

Shown red, each by breaking the code it guards: a probe that printed values,
keeping the password on the instance, dropping the offline check in `build()`, dropping the per-request
check, reading the sleep times as local instead of GMT, a field name the library
does not model, a schedule that never starts, and a password written to the log.

### Every interface suite resets the two settings a screenshot moves

`tests/robot/interface.resource` runs `The Application Is In English And Metric`
as the **test setup** of all six. Before, nothing needed it: the language and unit
stores wrote to `localStorage` and nowhere else, and every test opens a fresh
context. Once choosing either reached the server, a test that took a Polish
screenshot left the application in Polish for every test after it — **46 tests
across five suites**, none of them touched by the change that broke them.

Setup rather than teardown, so a test that fails halfway cannot poison the rest.
`OgiInterface` is `GLOBAL`-scoped and is told the address, because `OgiProcess` is
`TEST`-scoped: the instance a test holds is not the one the suite setup started
the application with and knows no port.

That the **default** is English-neutral and metric is a different claim, and stays
where it was: on a fresh application in `api.robot` and `startup.robot`. The reset
only makes a suite independent of the test before it, and of the locale of the
machine it runs on.

**The dark theme is printed too.** The reminder's text is forced to black and
`--bg` sits on `html` and `body`, so a print dialog with "background graphics"
turned on put the two together: measured from a PDF, a near-black sheet with
black text on it. Paper is white in both themes now, and the suite asserts the
computed background rather than the words, since legibility is not something an
assertion can read.

**One test leaves the screen and comes back.** `ConfirmDialog` moves a printable
dialog out to `<body>`, and every other test here opens the Data screen in a
fresh page, so the effect's teardown had never run once. That test navigates
away and back twice, counts the printable dialogs, checks the screen survived,
and then clicks a button *inside* the moved dialog — its handler is delegated
from an application root the dialog is no longer inside.

Two of its tests start an application process of their own — one over a folder
that looks mirrored, one on a computer with no keyring — and both carry
`[Teardown]    Stop The Application Process`. That is not tidiness: `OgiProcess`
has TEST scope, so the instance a test holds is not the one the suite setup
started, and without the teardown the suite stops the wrong process and leaves
the test's own running. Three were found still listening before this was fixed.
For the same reason those tests read `settings.json` through a suite variable
rather than through `Read Stored Settings`, which returns `{}` on a per-test
instance that knows no data directory.

The mirrored-folder test is the slow one, and tagged `slow` rather than trimmed.
The schedule only discovers a missing password when it first tries to run, which
is twenty seconds after it is turned on, so the suite waits that out, stores a
password through the dialog, and watches the screen stop reporting a problem it
no longer has — without a reload, which is what proves the single re-read works.

It is also the suite that most needed a keyring of its own, which the next
section is about.

Six of its assertions were shown red by removing the behaviour: the password
warning swapped for the GPS one; the `restore-filename` hook taken off the
dialog, so it could no longer name the file; the refresh after a restore removed
(`activity 1` still on screen under a sentence announcing the replacement); the
upload input hidden with `display: none` instead of being visually hidden, which
takes it out of the tab order; a stale failure chained ahead of the current one,
so a refused upload still read "this file is not a backup" when a password was
missing; and the action column unpinned, which put the restore button at x=747
to x=836 against a 768 px viewport.

Two things a browser can check that nothing else can:

- **A canvas that draws nothing looks exactly like one that draws correctly.** `Painted Canvases`
  samples the pixels of every canvas, so a chart that silently failed to render is a failure and
  not a screenshot nobody looked at.
- **A colour the browser resolved**, rather than the token that was named. The five-zone test
  compares the top bar of a five-zone activity against the top bar of a seven-zone one, so the
  palette can change without the test needing to.

The expected figures are worked out from the fixture rather than read off the running
application: 8987.17 m is 8.99 km and 5.58 mi, 2.413 m/s is 6:54 /km and 11:07 /mi, 38 m is
125 ft. A test that adopts whatever the screen says would pass whatever the screen said.

### Reading an export back the way a stranger would

`tests/robot/export.robot` never reads an archive through the writer's own
helpers. It opens the ZIP with `zipfile`, parses the CSV with `csv` and the JSON
with `json`, exactly as a user's own tool would: a round trip through one module
proves only that the module agrees with itself, not that anything else can open
the file.

Two of its tests exist because the obvious version of them would pass for the
wrong reason:

- **The scan for a secret is shown finding something first.** Nothing in the
  schema is a token, a key or a password, so scanning an archive for one is
  green by construction. A canary is planted in a row and found, and only then
  is a clean scan worth anything. A second test walks `information_schema` for a
  column whose *name* suggests a credential, because the export reads the table
  list from the database: a migration adding a token column would put it in the
  archive without anyone touching the export code.
- **The units are enumerated, not spot-checked.** Every numeric column in the
  schema is compared against an explicit list of the ones that have no unit.
  Probing a handful of names is how `protein_100g` went unitless unnoticed: it
  ends with `0g`, not `_g`.

### A backup is checked by damaging one

`tests/robot/backup.robot` writes a backup, then makes copies of it that are
wrong in one specific way each: a byte flipped inside a table's Parquet data, a
file smuggled in beside the checked ones, a member the manifest names but the
archive lacks, the file cut short, a manifest edited to claim a newer format or
to drop a required key. Each case asserts the code that comes back, because the
backend returns codes and the interface owns the wording.

Three of them were written only after the obvious version had been seen passing
for the wrong reason:

- **The cleanup test drives the failure through the partial name.** A backup is
  assembled under `<name>.partial` and renamed into place. Blocking the *final*
  name proves nothing, because the name is chosen with `unique_path`, which
  simply steps over anything already there and picks `-2`. Blocking the partial
  name instead makes the write fail *and* makes the cleanup itself impossible,
  since `unlink` refuses a directory. Without the suppression around the
  cleanup, the test fails with `IsADirectoryError` — the cleanup's own error
  replacing the real reason, which is the mistake this project already made in
  the plain export.
- **A flipped byte inside a member was escaping as `zlib.error`**, not as a
  backup error at all. A compressed member fails to decompress before its hash
  can differ, so verification has to catch that and answer the same way.
- **The membership checks were each shown red.** Without them a smuggled file
  verifies as `ok`, and a missing member comes back as a bare `KeyError`.

Restoring is tested against a **file-backed** database, not the in-memory one the
other suites use, because an in-memory database has no file to swap. Four of
those tests are there for a reason that is not obvious:

- **Contents are compared, not counts.** Every row of four tables is compared as
  text in a fixed order. A restore that loaded the right number of wrong rows
  would satisfy a comparison of counts alone.
- **One test runs the restore under a live `TestClient`.** The request handlers
  run off the main thread and each holds its own cursor, so a swap that only
  worked for the thread that performed it would pass a single-threaded test.
  Seen red: without replacing the thread-local, *every* restore test fails with
  `Connection already closed`.
- **One test asserts that a refused restore took no safety backup.** That is
  what pins the ordering: verification happens before anything is touched, so a
  damaged backup costs the user nothing. Seen red by moving verification after
  the safety backup — the data survived, but a pointless backup had been
  written.
- **One test adds a row after the restore.** Seen red: without advancing the
  sequences the insert fails with `Duplicate key "food_item_id: 1"`.

The archive is read back through `zipfile`, `json` and DuckDB's own Parquet
reader rather than through `backup.py`, for the same reason the export suite
does: a round trip through one module proves only that the module agrees with
itself. Row counts are compared three ways — in the database, in the Parquet
file, and in the manifest — because a figure that agrees with itself but not
with the data would satisfy a comparison against only one of them.

### Encryption is checked by breaking it, one way at a time

`tests/robot/crypto.robot` round-trips a file and then damages copies of it in
each of the specific ways the construction claims to detect: two chunks swapped,
a chunk dropped from the middle, a cut exactly on a record boundary, a cut inside
a record, bytes appended after the end, a byte flipped, the header's key
derivation parameters edited down, and parameters beyond what the build will
attempt.

A round trip alone would prove almost nothing. A file encrypted with one nonce
reused across its chunks round-trips perfectly, rejects a wrong password and
detects truncation, while leaking its plaintext to anyone holding two such
files — so the suite also checks that two files never share a salt or a nonce
prefix, which is the visible symptom of that mistake. Nonce reuse itself has no
test that fails; it has to be read for, against
[ADR 0011](../adr/0011-backup-encryption.md).

**The chunk size is 1024 bytes in every test, not the real 1 MiB.** A seeded
database encrypts to a single chunk, and on a single-chunk file the last-chunk
flag is never exercised at all: every one of these tests would pass against a
reader that ignored it. The payload sizes are chosen for the same reason — 0, 1,
exactly one chunk, exactly two, and a partial chunk after full ones — because an
exact multiple is why a final record is written even when there is nothing left
to put in it.

Two faults were found this way rather than by reasoning:

- **A header Argon2 itself refuses escaped as a `HashingError`.** The caps on
  the parameters do not cover Argon2's own minimums — memory below eight
  kibibytes per lane is refused outright — so a file asking for 8 KiB crashed
  out of `decrypt_file` as something that was not a crypto error at all.
- **A directory in the way of the partial name made an encrypted write
  succeed.** Building the archive in the staging area and moving it over meant
  `shutil.move` put it *inside* that directory and the rename then renamed the
  directory itself, so a backup "succeeded" and left a folder named like one.
  The plain path now writes straight to the partial name and only the encrypted
  path stages, which is also why each has its own cleanup test: they fail at
  different points.

### The backup endpoints are tested through HTTP, not around it

The `api`-tagged tests in `backup.robot` go through `TestClient` and a real
router, because the rules they check are **contract** rules: they must hold for
an MCP client and a script, neither of which ever sees the dialog that would
otherwise carry them. Calling `write_backup` directly would prove nothing about
them.

Two were proved discriminating by removing them and watching the suite go red:

- **Dropping the acknowledgement check** turned the refusal into `200 != 400` —
  an unencrypted copy of everything, GPS positions included, written on a request
  that never said the user had been warned.
- **Dropping the name check** turned a path outside the folder into
  `404 != 400`: the endpoint went looking for `../../something`, which is a
  traversal that happened not to find a file, not a refusal.

The name check is tested with four hostile names at once, so a future change that
fixes one shape and misses another cannot pass.

The suite also serves the application with `Settings(backup_dir=...)` pointed at
the folder its own keywords inspect. The data and documents directories are
already redirected at import time, so nothing would have escaped into the real
Documents folder without it — but the application would have used the *redirected
default* folder while the suite looked in a different temporary one, and every
assertion about what the endpoint wrote would have been made about an empty
directory. The tempting repair for that is to assert the emptiness, which is how
a test that cannot fail gets written.

### What the synthetic fixtures cannot show

They come out of the same encoder the importer reads, so they cannot prove the
importer survives a real watch. Before a change to `fit_import.py` is committed,
re-import a folder of real files into a scratch database and compare the
imported, duplicate and unsupported counts against the run before the change.
On the author's 193-file corpus that is 191 imported, 2 unsupported, 0 errors,
in about 23 s.

### The public corpora, and why none of them is committed

A second, independent folder of real files is worth having for that check,
because one person's watch shows one firmware's habits. Public FIT corpora were
surveyed on 2026-12-18; the conclusion is **use one locally, commit nothing**.

- **[ThomasKuehne/FIT-test-files](https://github.com/ThomasKuehne/FIT-test-files)**
  is the only one holding strength and pool files at any scale — 52,438+ files,
  of which 21 carry `set` messages and 124 carry `length` messages. It has **no
  licence at all**: the GitHub API reports none, there is no `LICENSE` blob, and
  an issue asking for one has been open and unanswered since 2026-08-09. Its
  `sources.txt` is 67,937 bare URLs with no per-file mapping, so provenance is
  unrecoverable. No licence means no redistribution, and the network fallback is
  closed too, because tests here never reach the network.
- **Garmin's own SDK test files contain zero `set` and zero `length` messages**,
  measured rather than assumed. The FIT Protocol Licence would forbid
  redistributing them in any case: clause 2(c) forbids making the licensed
  technology available to third parties, and 2(d) explicitly forbids placing it
  under a licence that requires source disclosure — which GPL-3.0-or-later does.
- The permissively licensed alternatives are nearly empty of what is needed:
  OpenFitnessArchive `.Activities` (MIT) has one strength file with one set,
  `.General` (CC BY 4.0) holds monitoring and sleep files only, and
  [fit4s](https://github.com/eikek/fit4s) (Apache-2.0) has three usable pool
  files.
- **A licence is not consent.** Across 153 surveyed files there were 483
  `device_info.serial_number`, 92 `user_profile.weight`, 92 `.gender`, 92
  `.height`, 92 `.resting_heart_rate` and 15 `user_profile.friendly_name`, each a
  personal first name. The MIT-licensed strength file carries a stranger's sex,
  height, body weight and resting pulse. Stripping to the letter of the rule
  above — GPS and serial numbers — would still commit all of that.
- **Stripping also destroys the only thing that made the file worth having.**
  Pushing the richest strength file back through the SDK encoder lost 79 of its
  82 `set` messages and collapsed 27 message groups into 6, because twelve groups
  have no key in the profile. A re-encoded "real" file *is* an encoder file,
  which is exactly what `fit_fixtures.py` already builds.

So the corpus is a **local** check on the author's machine, like their own
folder, and the census it yields belongs in the fixtures instead. Three figures
from it are worth building fixtures for, because the author's own files cannot
show them: **68 of 320 active sets carry a real load** (so the `weight` field
does carry one in the wild, and a positive value must be stored), **12 pools are
`statute`** at 22.86 m and 91.44 m, and **`session.num_lengths` disagrees with
the number of `length` messages in 81 of 124 pool files**.

### The keyring is tested against a keyring that is not the user's

`keyring.robot` never touches the real credential store. Every test installs a
backend of its own first — one that works in memory, one that reports itself
locked, the library's own failing backend, and one that raises the generic error
— and the suite puts the platform's choice back in its teardown. Writing to the
developer's store would leave an entry behind; relying on CI having a secret
service would fail for reasons that have nothing to do with the code.

Two things it holds that nothing else can:

- **Locked is not empty.** A locked keyring probably *does* hold the password and
  the user can unlock it, so reporting it as "nothing stored" would switch a
  scheduled backup off and tell the user it was never set up. The red proof
  collapsed the two and the suite named the difference.
- **The password reaches no log.** Every path logs something — which account,
  which failure — so one test drives all four states with the application's own
  logger recorded and asserts the secret is in none of it, raw arguments
  included. CI uploads `log.html`.

No keyword returns a secret. Robot writes every return value into that file, so
they return states and booleans, and a comparison against the stored value
happens inside the process.

One test is the exception to the installed-backend rule and uses **the
platform's own choice**: the probe Settings calls before offering to remember a
password at all. It stores nothing and reads nothing, so the user's store is
untouched, and it cannot assert a value — the answer is a property of the
machine. It asserts that the call *answers*, with one of the three states, rather
than raising, and logs what this platform said. That log in the CI artifact is
how the Windows answer was first measured. On 2026-12-27 it was also read on
Windows 11 in a virtual machine, over SSH: `ready`.

### An interface suite gets a keyring of its own, through the environment

The section above works because those suites drive the application **in this
process**, so a backend can be installed before the call. `ui_schedule.robot`
cannot: it launches the application as a *separate process*, which resolves
`keyring` for itself. On the machine this was written on that resolves to a live
SecretService, so a click on **Remember a password** would have put a test
password into the developer's own wallet and left it there.

So `OgiProcess._isolate_the_keyring` sets keyring's own two environment
variables on **every** application it launches:

```
PYTHON_KEYRING_BACKEND=ogi_test_keyring.Keyring
OGI_TEST_KEYRING_FILE=<the run's temporary root>/keyring.json
```

`tests/libraries/ogi_test_keyring.py` is a real `KeyringBackend` that keeps
secrets in that file. Three things about it are deliberate:

- **It is test scaffolding and `src/` must never import it.** `secret_store` has
  no fallback store on purpose — a file of passwords with extra steps is the
  thing that rule forbids. What makes this one legitimate is that the
  *environment* supplies it, exactly as an operating system does; the application
  asks `keyring` and cannot tell the difference, which is the point.
- **A missing `OGI_TEST_KEYRING_FILE` raises rather than defaulting.** A default
  path would let a misconfigured suite store secrets somewhere nobody chose.
- **No keyword returns a secret.** `Secrets The Test Keyring Holds` returns the
  `service/account` names only, because `log.html` is a CI artifact.

Measured after a full run of the suite: the real wallet still answers `None` for
`open-garmin-insights/backup-password`.

**Do not red-proof this by unsetting the variable on a developer machine** — the
proof would consist of writing into the real wallet. Point it at
`keyring.backends.fail.Keyring` instead, which is what
`Start The Application Without A Usable Keyring` does on purpose: measured
against the running application it produces `state: unavailable` and a `PUT`
refused with `keyring_unavailable`, which is the state a server install or a
desktop with no Secret Service is really in. The screen has to say so rather than
offer a button that cannot work, and one test holds it to that.

### The schedule is tested by recording what it asks to sleep for

`schedule.robot` injects the sleeper. It returns at once and **records the number
of seconds it was asked for**, which is the evidence rather than a side effect:
sleeping until due asks for 86 400 once, and a poll loop asks for a small number
over and over. A test that let it sleep for real would take a day, exactly as
`rotation.robot` argues for the clock.

What it holds that nothing else does:

- **`off` starts nothing**, not a task that wakes to find nothing to do.
- **An overdue backup is taken shortly after start**, within thirty seconds but not
  during start-up itself, which has a two-second budget.
- **A backup written an hour ago means a daily schedule sleeps the remaining
  twenty-three** — not a fresh twenty-four, and not zero.
- **A mirrored folder with no stored password writes nothing and says why.** The
  red proof wrote it unencrypted into the same folder, and the suite named it.
- **Keep-last-N deletes our old copies and nothing else.** The red proof replaced
  the rule with a glob over the folder, which deleted the backup that had arrived
  from another computer — the data loss the narrow rule exists to prevent.
- **A reported problem outlives the day spent waiting.** Found by measurement
  before this was committed: the state was reset at the top of each pass, so a
  blocked schedule reported for a moment and looked healthy for a day.

The keyring is an in-memory backend here too, never the user's own store.

### The password endpoints, and the two ways they could leak

Three tests in `backup.robot`, each shown red first. The keyring is replaced with
an in-memory one **before the first request**, not in a teardown: the suite runs
the application in process, so without that the test would write a password into
the developer's own keyring under the application's service name and leave it
there.

- **Nothing is stored without `consent`, and nothing short is stored at all.**
  The red proof accepted without consent (`200 != 400`) and, separately, put
  `min_length` back on the field, which answers `422 invalid` instead of
  `400 password_too_short` — the right refusal with the wrong shape, from the
  field instead of from `crypto.check_password`.
- **Storing or removing it wakes the schedule.** The red proof removed both wake
  calls: `0 != 1`. What a wake then does is the schedule suite's to prove.
- **Neither the answer nor the log ever carries the password.** Both halves are
  checked, because here one was already safe and the other was not: the
  validation handler replaced pydantic's `detail` with a code, then logged the
  errors whole, `input` included. *A Rejected Body Is Never Echoed, In The
  Answer Or In The Log* in `api.robot` exercises the three shapes a request can
  actually take here — a missing field, a wrong type, and a body that is not an
  object. A `min_length` violation fills `input` too, but **no field carries one,
  so no request can produce that shape**; what stands in for a test of it is the
  red proof on the password endpoint, which puts `min_length` back and is caught
  answering `422 invalid` where `400 password_too_short` is required.
  The refusals are the point, not the acceptance: every refusal these endpoints
  make happens in the handler, so the password never reaches a validation error
  at all, and it is the wrong-typed request — the one shape the handler cannot
  catch first — that fails the test when the leak is put back.

`api.robot` also checks that **every code the backend can return has a distinct
sentence in both languages**, which is harder than it sounds: a code reaching
`detail=` through a variable is invisible to a search of the source, and the
schedule assigns one through an `or` fallback. So the schedule declares its codes
and the suite reads the declaration — and checks the declaration back against the
literals in the source, because a list kept by hand is what that suite warns
against everywhere else.

## The local-model conformance suite, and why its checkers are tested first

`tests/robot/llm.robot` asks a real model five questions, each in English and in
Polish, against seeded data, and judges what it **did**: the tools it called and
with what, the rows it wrote, and the figures its reply states. The cases are the
brief's: energy and macronutrients only from a tool (a product under an invented
brand, so no model can know its figures); a known product logged through
`log_food` with the right product, portion, meal and day; a dish the database
lacks answered with a search and a question, never a figure or a write; an
estimate stored through `log_food_estimate` with a basis and marked as one; and
missing HRV data reported as missing. Every reply must also read as the
interface's language, and every call's arguments must match the tool's own JSON
schema unless a later call to the same tool succeeded.

The model is named by two variables, `LLM_BASE_URL` and `LLM_MODEL`, never a
literal; without them every case is skipped. The application runs **offline**
with no transport of the suite's own, so the question really travels to the
endpoint, and an endpoint that is not on this computer is refused by the
application's guard (`llm_offline_blocked`) rather than reached -- run against
`192.0.2.10`, that is what it reports. Every reply is saved under
`build/llm/<model>/`, because the language test is a stated heuristic (common
short words of each language, counted, and Polish letters) and "what it got
wrong" in the README is written by a person from those files. The latest
measurement -- the models, the hardware, the speeds and what each model did --
is [local-models.md](local-models.md).

The checkers decide what a model is published as, so a bug in one would be
published as the model's failure. `tests/robot/llm_checkers.robot` therefore
feeds each checker scripted conversations through the same chat endpoint: one
that follows the brief, which must produce no violation, and one that breaks it,
which must produce **the specific sentence** for that break -- a figure from the
model's own knowledge, a known product stored as a guess, the wrong portion or
meal, an invented figure for an unknown dish, a guess stored as measured, HRV
figures with no HRV data, an English reply to a Polish interface, arguments of
the wrong shape never corrected, a tool that does not exist, and a turn cut off
by the step bound. A third: each logging question names the meal its check
expects, in both languages. The check once took dinner to be the third default
slot, which is Lunch, and the first real model was failed for logging the
cheesecake for dinner as it was asked to. A fourth: an argument is judged by the
value the tool stored, not by its spelling. Llama 3.1 8B sends every number as a
string, the tool accepts "1" as 1, and the check once reported "food_item_id 1,
not the product's 1" for an entry that was right. A fifth: the figures reply has
to state the portion's energy. A reply saying the product was not found states
nothing wrong and answers nothing, and the check once passed it. A sixth: the
language word lists include the words a short nutrition answer is made of, after
gpt-oss's five-word English answer matched none of them and was judged not
English. Two things it showed while being written: a refused call and
a malformed one carried the same error text in the chat response, which was a
bug in the application and is fixed (the shape check still validates against
the schema, so it does not depend on that code); and Polish replies use a
decimal comma, which the figure check reads.

Figures in a reply are allowed when they appear in a read tool's result -- the
read tools are called again with the arguments the model used, since their
results are not in the chat response; write tools are never re-run, and what
they wrote is read back from the rows -- or when they are such a figure scaled
to a portion named in the question or a call. **It has met two models**, on
2026-12-23, CPU only: on `f9af7e8` gpt-oss 20B scored 9 of 10 and Llama 3.1 8B 3
of 10, one run each, with what each got wrong in the README. The first runs found faults in
the application and in these checks as well as in the models -- see `PITFALLS.md`
-- so a failure is read against the tool results before it is recorded as the
model's.

## What must be covered

Migrations, sync idempotency (a second sync asks only for the refetch window and
the days after it, a downloaded activity is not downloaded again, and one already
uploaded by hand is a duplicate), FIT import and deduplication, nutrition totals, the
`query_sql` guard, balance calculation (`balance.robot`: eaten minus burned,
and no balance — never a zero — for a day nobody logged, a day without Garmin's
total, or today; each of the three shown red by making it produce one), the
offline guard in `http.py` (a
non-loopback request must raise) and DuckDB's own road around it (an `https://`
path must be refused before a socket opens), i18n key parity, the bundle-size budget, the
session classifier on synthetic sessions, and the whole backup story: round trip,
restore from an older schema version, rejection of a corrupted or newer backup,
absence of secrets in the file, encrypted round trip, wrong password, a
truncated or modified file, atomic write, and cloud rotation on a simulated
clock. The endpoints in front of it are covered on their own terms: a backup is
named and never pathed, an unencrypted one needs an acknowledgement and a restore
always does, and an upload that is not a backup is refused and deleted again.

The offer of a backup that arrived from another computer is covered on seven
points, each of which was shown failing first: a backup this installation wrote is
never offered back to it, a restored one is not offered again — **without waiting
for a restart** — a dismissal holds across a restart, a file from a newer build is
still mentioned with the flag that says it cannot be read, the notice reaches the
screen, and an **encrypted** backup is both noticed and dismissed without its
password. That last one is the production path rather than an edge case: the folder
two computers share is mirrored, and an unencrypted backup is refused there.

Two of those exist because review and measurement found defects before the feature
was committed, and both are the kind a passing suite will not show you: writing a
backup here used to silence an older arrival nobody had been shown, and a restore
used to leave the offer standing for the rest of the session. The age is taken from
the backup's own header, which is checked by giving an older file the newest
modification time on disk and requiring silence.

The plain CSV and JSON export is required coverage too, and was missing from
this list: a file per table, headers and keys matching the schema, row counts
matching the database, **a UTF-8 byte-order mark present in the CSV and absent
from the JSON**, every JSON file parsing, and no secret anywhere in the archive.
The byte-order mark is the one somebody drops as noise; see
[PITFALLS.md](../ai/PITFALLS.md).

## The recovery suites, and the one test that proved nothing

`recovery.robot` tests honesty rules rather than arithmetic, and two of its
tests are worth reading before writing another like them.

**A test that cannot see the mutation it was written for.** *A Row Outside The
Window Is Outside Every Window* was written to prove that a window is counted
back from today and not from the newest row. Mutating the query to count from
`max(day)` left it **green**: in that fixture the newest row *is* today, so the
two implementations agree exactly. The claim was in the documentation and
nowhere in the assertions.

*A Window Ends Today, Not At The Last Row* is the fixture that can see it — ten
days that ended two hundred days ago, which a 90-day window must not find and a
365-day window must. The same mutation then fails with "rows ending 2026-06-04
were counted as the last 90 days". The two tests are kept separate and each says
in its own documentation what it does and does not cover.

**A test that failed for the right reason with the wrong message.** *The Three
Streams Are Read Independently* subscripted `${body}[daily][day]` directly.
Under the mutation that forces one shared date it failed — with Robot's "is None,
which is not subscriptable", which names Robot's rules and not the behaviour.
Presence is now checked first, so the failure reads "the day of 2026-12-18 was
dropped because another stream was further ahead".

Six mutations were run against these suites, each reverting exactly one decision:
the minimum sample size, the robust fit replaced by least squares (it returned
-0.48 bpm a day against a planted -0.40, a fifth of the way to the outlier), the
window's origin, the direction a metric improves in, the points withheld along
with the line, and the three streams forced onto one date.

`ui_recovery.robot` seeds forty days of all three streams **into the database
file before the application is started over it**: one process owns the file, and
nothing in the application writes these tables, so there is no other way in. Its
last two tests own their own process — one empty, one offline — and are last on
purpose, which their documentation says.

## Reading a chart, since the document cannot

`ui_recovery.robot` asks the browser how many columns of a trend's canvas carry
a pixel of the series colour. That is an odd thing for a test to do, and it
exists because nothing cheaper works.

uPlot draws into a `<canvas>` and this project turns its legend off, so a line
through the samples and a scatter of dots leave **exactly the same document**.
Every assertion on the Recovery screen passed for the whole of its first
commit while the chart drew a polyline through every measurement and no fitted
line at all — the opposite of what the guide chapters, the changelog and the
analytics all say. The figure beside the chart was right; the drawing was not,
and no amount of reading text would have found it.

So the test reads pixels. Grid lines and axes are grey, so a pixel counts only
when its channels are far enough apart to be one of the saturated metric
colours. Two cases, two opposite expectations:

- Forty days, a fit earned: **more than half** the columns are coloured,
  because the fitted line crosses the chart. Mutating the fit away leaves 200
  of 1052.
- Five days, below the minimum: **fewer than a third**, because only the five
  dots are drawn. Joining them again leaves 994 of 1052, which is what the
  screen did before.

Both numbers come from running the mutation, not from estimating it.

The matching defect on the axes was found by eye, in a screenshot, and has no
assertion: labels are drawn on the canvas too, and counting coloured columns
cannot read them. Over five days the x axis stepped by half a day and printed
"Dec 17, Dec 17, Dec 18, Dec 18"; on a two-minute activity it stepped by a
fifth of a second and printed "0:00, 0:00, 0:00, 0:01" eleven times. The fix
is that `Chart` takes the increments its formatter can tell apart, defaulting
to whole seconds. The **y** axis has the same fault and keeps it: its formatter
comes from the caller, so the component cannot add a decimal to it, and a
near-constant series still reads "8.7, 8.7, 8.7".


## The diary's tests, and the two that could not fail

`nutrition.robot` is about one rule rather than about arithmetic: a figure in the
diary either came out of `food_item` or is flagged as a guess. So what is
asserted is mostly the absence of a way in -- the request model's field list is
read from the model itself, a portion is recomputed rather than scaled, and a
day's totals keep guessed energy apart from measured energy.

Fourteen of its behaviours were mutated and seen red. Two of those mutations
mattered more than the rest:

- **"a new portion is recomputed from the product, not scaled"** passed against
  an implementation that scaled. 150 g recomputed and 50 g scaled by three are
  both 555 kcal, so the assertion proved nothing. The test now corrects the
  product between the two, which is the only case where they differ -- and the
  one the rule exists for.
- **the diary reading the product's current figures** rather than its own stored
  copy was caught by correcting a product and reading an old day back.

`ui_nutrition.robot` drives the screen in a browser against a seeded day. It
found two defects a type-checker, a linter and the whole backend suite had
passed over: a numeric field whose value the framework turned into a number, so
that a click handler threw out of an async function with no console entry and no
request at all; and a progress bar that printed its unit twice. Both are in
`PITFALLS.md`, and the mutation for each reverts exactly the one fix.

The suite starts **one** application for all thirteen tests, so it is written to
be order-independent: the state a test consumes is seeded several times over
(three estimates, not one), and a count is read before it is acted on rather than
written into the assertion.

## The documentation suite, which tests prose

`tests/robot/docs.robot` is the one suite whose subject is the documents rather
than the code, and it exists because "documentation is part of the definition of
done" is unenforceable as a rule and cheap as a test.

It asserts that the two user guides have the same files and the same heading
*levels* -- levels, not words, because the headings are translated and comparing
the words would be wrong -- that no document links to something that is not
there, images included, that every endpoint appears in `api.md`'s table, and that
the generated documents match what the generator produces now.

**And that every chapter calls its screen what the interface calls it.** The
Polish diary chapter said "Żywienie" through six commits while the menu said
"Dieta", so it told a Polish reader to open a menu item that does not exist --
and nobody reading the English guide could have seen it. The label is read from
`i18n`'s own `nav` block rather than written down here, so renaming a screen
fails every chapter about it until the words follow. Bare presence is enough:
whether a chapter bolds the name is a style question, not a correctness one.

**And that the documentation site builds with no warning.** The suite builds the
site from `docs/` into its own output folder, with `-W --keep-going` and no
warning suppressed ([ADR 0026](../adr/0026-a-documentation-site.md)), and checks
that every page under `docs/` but `docs/ai/` is in it. That makes it the check on
**anchors**, which the file-link test above cannot see: `api.md#no-such-anchor`
was planted in `release.md`, failed the build with `local id not found`, and was
taken out again. A second test checks where a link that leaves the site goes: to
the repository for a file that exists, and nowhere new for one that does not, so
the build still reports it. It is a Robot test rather than a CI job of its own,
so it runs wherever the suite runs: locally before every push, and in CI's
backend jobs since GitHub Actions began running here (2026-12-28). The build takes about
seven seconds and reaches no network. **It runs on Python 3.13 and later only**
(ADR 0034). The `docs` group installs nothing on 3.12 and the test is skipped
there, by the interpreter's version, so a 3.13 install without Sphinx fails: the
newest Sphinx for 3.12, 9.1.1, caps docutils below 0.23, and every docutils
before 0.23.1 carries two advisories (GHSA-c3cf-rq9c-2hg9, GHSA-v94f-35v7-v735),
which GitHub reported on the first push after the repository went public. The
site built cleanly on 3.12 with Sphinx 9.1.1 before that, so nothing about the
site itself differs.

## CI

`.github/workflows/ci.yml`: `lint`, `test-backend` (ubuntu and windows, Python
3.12 and 3.13), `test-frontend`, `budget`, `test-ui`, `smoke`. The required
checks for a merge are `lint`, `test-backend`, `test-frontend` and `budget`.

GitHub Actions did not run for this repository while it was private, so the
Windows jobs were repeated by hand on 2026-12-27 in a Windows 11 virtual machine: the same
commands, Git for Windows' default CRLF checkout, Node 24 for the second
implementation, and the frontend built on Linux as the artifact would be.
`test-backend` on 3.12 and 3.13, `smoke` and the executable job all passed once
a race they exposed was fixed (`jobs.robot`). The interface suites, which CI
runs on Linux only, were run there too: 328 of 328, once three tests that had
passed on Linux by luck were fixed. What was run, on what, and what was not, is
in `docs/ai/STATE.md`. Since the repository went public on 2026-12-28 GitHub
Actions runs: the first run passed every job on both systems, and a dry run of
`release.yml` built the wheel, the sdist and both executables.

## Checking the cryptography from outside itself

`crypto.robot` tests the construction: a file goes in, the same file comes back,
a changed byte is caught. All twenty of those would pass with a cipher that was
self-consistent and wrong, because both halves of a round trip are the same
code. `crypto_vectors.robot` beside it asks the two questions a round trip
cannot.

**Do the primitives compute the standard functions?** Against published answers
committed under `tests/data/vectors/` and read offline: Project Wycheproof for
AES-GCM — 66 vectors at this application's own parameters, 39 valid and **27
invalid that must be rejected** — and RFC 9106 for Argon2, all three variants,
because one vector cannot show that a library computed the variant it was asked
for. Nothing there was generated by this project; `PROVENANCE.md` beside them
records each file's URL, retrieval date and digest.

**Can anybody else read what we write?** `tests/support/independent-reader.mjs`
reads the encrypted-backup format in another language, written from the format
description in `docs/dev/security.md` rather than from `crypto.py`. It must
recover the bytes of a real backup and must refuse a wrong password, a flipped
byte, an edited header and a truncated file.

This makes the **format** independent, not the cipher. Node's `crypto` and
Python's `cryptography` both call OpenSSL — 4.1.0 and 4.1.1 where this was
measured — so for AES-GCM itself the two readers are two interfaces to one
engine, and an OpenSSL defect would be invisible to their agreement. What they
do prove is that the framing, the nonce layout, the chunk counter, the
last-chunk flag and the header-as-associated-data are not a private arrangement
between `crypto.py` and itself. The primitives are the vectors' job, above, and
that division is why neither check may be dropped in favour of the other. See
`docs/ai/PITFALLS.md`, "'Another language' is not 'another cryptographic
library'", before restating this.

The suite needs **Node**, which this repository already requires to build its
frontend, and it is not skipped when Node is missing: a cross-implementation
check that quietly does not run reports a confidence nobody earned. Most of it
works on any Node because the key is derived in Python and handed over;
`crypto.argon2Sync` arrived in Node 24.7 and is still a release candidate, so
only the one test tagged `second-argon2` needs it, and it says so rather than
passing quietly. CI pins Node 24 in the backend job. The reasoning is ADR 0016.

## Reading a meal from a photograph: the reader first, then the measurement

`src/open_garmin_insights/llm/photo.py` holds what a vision model is asked about
a photograph of a meal and how its answer is read ([ADR 0015](../adr/0015-reading-a-meal-from-a-photograph.md)).
`tests/robot/photo_proposal.robot` holds the reader to scripted answers: a clean
answer read as given; a sentence and a code fence around it tolerated; "no food"
read as no food; a plate described in words, two JSON objects, a list of strings
and more than twenty foods refused whole. **A wrong figure marks its row and
leaves the others**: a missing figure, a range in place of a number, a figure
written as text that is not a plain number, a figure no food can have and
macronutrients over 100 g per 100 g each mark the row they are in, with the
field and the reason. At each limit, from both sides, the reader accepts exactly
what `log_food_estimate` stores: the limits are imported from the diary, not
copied, so the two cannot drift apart without this failing. The judge the
measurement applies is proved there as well.

`tests/robot/photo_api.robot` drives the two endpoints through the application,
with the assistant's scripted model behind the offline guard
(`OgiPhotoApi`, built on `OgiAssistant`). The model is sent the photograph
exactly as it arrived; a wrong row comes back marked; the photograph is found
nowhere afterwards, in the data folder, the documents folder or the log, as raw
bytes or as the base64 it travels in. Nothing is sent with Claude chosen, with
no model, to a model on another machine with offline mode **off**, or through a
redirect away from loopback. The estimates endpoint stores a meal whole, as
estimates to confirm, or -- with one impossible row, or an unknown meal --
nothing at all. A row matched to a stored product is stored with the product's
name and figures, read on the server, and still as an estimate whose energy
counts as guessed; a matched row that also carries a figure or a name is
refused, and an unknown product stores nothing. A matched row stays an
estimate to confirm when its weight is changed (recomputed from the product)
and when its day is copied, and `off_import.robot` holds that the search the
match uses never answers from the imported catalogue. Letting a copy, or a
changed weight, drop the estimate flag failed its test, and so did letting the
search answer from the catalogue. Letting a matched row carry its
own figures, and dropping the product's id from the stored row, each failed
its test. Each of the privacy rules and the all-or-nothing write was
removed in turn and its test failed; the address rule is held in three places
(the endpoint, the request and the client's guard), so only removing all three
made its test fail.

`tests/robot/ui_photo.robot` does the same through the diary in a browser, with
a scripted vision endpoint on a loopback port that keeps every image it is sent.
A 1600-pixel PNG carrying a location in a text chunk arrives as a 640x480 JPEG
without it; the biscuit's 103 g of macronutrients blocks saving until it is
corrected; a food added by hand is saved with the rest; a runtime started
without its projector is named as a model that cannot see; and a food is
matched to a stored product only when the person picks one from the search,
after which the row shows the product's figures, going back restores the
model's own, and the saved entry carries the product's figures as an estimate
to confirm. Removing the
shrinking and removing the macronutrient check each failed its test. The
screenshots are taken from a database created in each language, light and dark
at 1366 and 768 px, and the narrow width is checked for sideways scrolling: the
first version spilled 43 px there.

`tests/robot/llm_vision.robot` sends six photographs from `tests/data/photos/`
-- five meals and a keyboard, other people's public-domain photographs whose
sources, licences and checksums are in `PROVENANCE.md` there -- to a running
model through the application's own request, offline, once with the names
asked for in English and once in Polish. An answer passes when it is one JSON
object the reader accepts and a proposed name contains a word that fits what is
on the plate, in the language asked for; the keyboard must get no food. **No
figure is judged for accuracy**: a photograph is not a measurement, so there is
nothing true to compare a guessed weight with. A llama.cpp server needs the
model's projector (`--mmproj`) to see the image at all. Answers are saved under
`build/llm-vision/<model>/`; the measurement is in
[local-models.md](local-models.md).

## The route and its privacy radius

`src/open_garmin_insights/analytics/route.py` removes every position within the
privacy radius of an activity's first or last position before anything is
served ([ADR 0027](../adr/0027-the-route-and-its-privacy-radius.md)).
`tests/robot/route.robot` plants synthetic tracks round a made-up front door in
open desert (`OgiRoute`): out and back, through home and out the other side, and
with no positions at all. **The distance from every point sent to either end is
measured again in the library, by a haversine written there**, so the check and
the code checked do not share an implementation; the nearest point must be
beyond the radius, at 300 m and at 1 000 m. A pass by the front door half-way
through must break the line rather than bridge it; thinning to 300 points must
send only stored records; the bounds must not contain the ends; a track shorter
than the radius sends nothing. Over HTTP, the radius is the setting's: a radius
in the query string is ignored, `PUT /api/settings` refuses anything outside 0 to
5 000 that is not an integer, and a damaged stored value -- a string, a boolean,
a fraction, a negative -- is read as 300, never as 0. Removing the radius,
averaging instead of picking, bridging the segments, reading damage as 0 and
passing 0 from the endpoint each failed the test that concerns it.

`tests/robot/route_privacy.robot` attacks the circle the way somebody with only
shared videos would ([ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md)).
`OgiRoutePrivacy` plants out-and-back runs from made-up doors, their starts
scattered by about 44 m as real ones are, reads back only the first and last
drawn point of each, and fits a circle through them by least squares. For twenty
keys made from fixed seeds, so every number is the same on every run: the fitted
middle must not find the door (no more than four in twenty within 30 m, a median
of at least 60 m, none beyond the shift's limit); 48 runs from one door must
still not average back to it; a known place five kilometres away must not give
the door's shift away, and one 300 m away, in four directions, must leave the
guess a median of at least 100 m off; where faces of the grid cross the ground,
and in the middle of a cell, the drawn ends must still lie round one circle
(nine keys in ten within 45 m of it, RMS); two radii must not solve for the
door; and at four places, among them the far north and the antimeridian, ten
keys and two radii, no point within the radius may be drawn and the first drawn
point may lie no further than twice the radius out. The key must be made with the
database, survive a restart and a restored backup, be kept when a backup from
before migration 0005 is restored, appear in no plain export, and be refused to
`query_sql`. Each attack was seen to succeed against the flaw it names: no shift,
a shift per run, one shift for the installation, one shift per cell, the nearest
corner instead of a blend, cells of a kilometre, a shift that grows with the
radius, a moved circle that was not widened, a key made only when a route is
first drawn, and a restore that makes a new key.

Two tests attack the figures a video or image shows: following the road back
from the first drawn point by the distance the route answer gives for it, or by
half of what the total distance leaves once the drawn length is taken off. Until
the owner's decision of 2026-12-24 (ADR 0030, decision 6) they pinned the leak,
which found the door to a median of about 20 m; turned round, they hold every
guess at least the radius from the door. Counting from the start again failed
both. `OgiRoute` and the
README suite replace the key a database is made with by a fixed one, so a route,
and every guide picture of one, is the same on every run.

`tests/robot/ui_route.robot` serves a lobed loop that starts and ends at home
and checks the screen: one line with a gap, the radius stated in metres and in
yards, a distance saved as it is chosen, "off" opening a dialog that names home
and a cancelled "off" leaving the setting at 300 and the select back on it, and a
radius larger than the route saying so instead of drawing an empty box. One test
cancels and chooses "off" again within a single animation frame, because
Chromium's late `close` event used to shut the dialog that had just opened again
([PITFALLS](../ai/PITFALLS.md)); it failed before `ConfirmDialog` was changed.
Allowing "off" without the dialog, and saving it on Cancel, each failed the
cancel test.
Screenshots light and dark at 1366 and 768 px in both languages, with the narrow
width checked for sideways scrolling.

**The street map.** Online, the same screen draws the route over tiles, so the
suite starts a tile server of its own on this computer (`Start A Tile Server` in
`OgiInterface`): it serves a plain grid and records every request with its
`User-Agent`, `Referer` and `Cache-Control`, and sets `OGI_TILE_URL` for the
application started after it. Every application a browser suite starts points at
`127.0.0.1:9` when no suite started one (`OgiProcess`), so no test ever asks
OpenStreetMap for a tile. The first test opens the activity, checks the page
loaded nothing from another origin, and that the tile server was asked at one
zoom, for each tile once, under the application's name, with no Referer and no
`no-cache`; opened again, the tile server hears nothing. The credit is checked in
both languages with its link, and the zoom buttons' titles follow a language
switched while the map is open (they did not, at first). Offline mode turned on
while the application runs draws the plain map, loads neither Leaflet nor a tile,
and refuses a tile asked for directly with `tiles_offline`. The offline audit
(`ui_offline.robot`) points the tile server at `192.0.2.10`, an address kept for
documentation, so a broken guard would show in its record of sockets rather than
reaching a loopback address the record leaves out; making the endpoint and the
module ask while offline fails it.

`tiles.robot` drives the real endpoint and `tiles.get_tile` over a scripted
transport, with a clock it can move. Ten deliberate breakages each fail at least
one of its tests: never serving from the disk, ignoring `max-age`, no back-off,
no conditional request, no range check, keeping something that is not a PNG,
sending a Referer, sending `no-cache`, fetching while offline, and dropping the
stale tile when the tile server fails.

### The video and the image

The figures a frame shows come from the server, so they are tested there.
`route.robot` checks that, with anything hidden, the counters and the elapsed
time start at zero on the first drawn point, end on the drawn route's totals,
which fall short of the activity's own, stand still across a hidden pass by
the front door mid-run, elapsed time included, and leave a climb inside the
radius uncounted (counting distance, elapsed time or climb across the gap, or
climb from the real start, each failed a test), that a pause and a stretch of standing still add no moving
time -- the expected time is summed again in the library, from the same records,
by code that shares nothing with the module -- that barometer jitter of 0.4 m
round one real climb counts as that climb and no more, that an activity without
its own elevation gain gets no climb counter and one with a gain of 0 counts 0,
and that with the radius off the counters end on the activity's own figures.
Counting a pause as moving, leaving the counters unscaled, dropping the 1 m threshold, climbing from the records when the activity
has no gain and dropping the speed rule each failed a test.

`POST .../route-export` is tested with payloads that only start like the real
thing: the kind is read from the first bytes, never from the request, so a PNG
declared as a video is written as `.png`; text, an empty body and anything past the
size limit are refused and leave no file, partial or whole, in the folder; the
three content types an HTML form can send, and none at all, are refused with 415,
because they are the ones another site's page could send without asking; an
activity whose route is hidden whole is 409 and an unknown one 404; a second file
of the same date and size gets a new name instead of replacing the first.
Skipping the radius check or the content-type check, leaving the partial file on
failure and overwriting the first file each failed the test that concerns it.

`frontend/src/lib/routeVideo/routeVideo.test.ts` runs in vitest: the gap between
two stretches adds no length, the marker never stands between them and its
heading at the end of a stretch is taken inside it, the counters are
interpolated rather than summed, the frames are the same each time and keep the
marker on the map in every size, the last frame is exactly the overview that the
still image draws, and the MP4 writer's output is read back box by box --
`ftyp`, `moov`, `mdat` in that order, the chunk offset pointing at the first
sample's bytes, every size, the key frames, one duration per frame, the frame
size and the encoder's description. Counting the gap into the length and taking
the heading across the gap each failed a test.

`tests/robot/ui_route_export.robot` makes the files in a real browser and reads
them back in the library, by code that shares nothing with the page's writer: a
ten-second square video is an MP4 of 300 frames at 1080 by 1080 with 5 key
frames and a length of 10 s, and the browser's own decoder plays it back from the
file on disk; with `VideoEncoder` taken away the page records WebM, says so
before starting, and that file plays at 1920 by 1080; the portrait image is a
1080 by 1920 PNG; a thirty-second video stopped part-way leaves the exports
folder as it was. The dialog must say what the file holds before anything is
drawn, and say that the whole route is in it when the radius is off.
Screenshots of the dialog light and dark at 1366 and 768 px in both languages;
the guide's two pictures, the dialog and the image it makes, come from the same
run.

## Selecting a range on a chart

`tests/robot/selection.robot` writes activities straight into an in-memory
database with records whose answer is known before the code runs. Each one has
a tempting wrong answer, and the suite computes that answer as well, so passing
shows the module did not take the shortcut:

- half a run sampled every second and half every three seconds. The
  time-weighted heart rate is 140; a plain mean of the samples is 130.
- a watch stopped for ten minutes while its owner walked fifty metres;
- a standstill at a crossing;
- a pool length at 0.3 m/s, which is still swimming, beside the same records
  labelled as a run, where it is standing still;
- a climb under a barometer that wobbles by 0.4 m. A plain sum of every rise
  is more than twice the climb;
- heart rates exactly on a zone's boundary;
- three laps, with a stretch that only meets the next lap at an instant;
- a descent under a watch that says it climbed nought, which must keep its
  descent rather than have it multiplied by zero.

Two adjacent stretches must add up to the stretch spanning both. The endpoint
refuses `nan`, `inf`, a negative bound, a huge one and a missing one.

Each rule was then broken in `analytics/selection.py` in turn: a plain mean, the
speed over elapsed time, gaps kept, the swim floor, the zone boundary, the
hysteresis restarted at the stretch, no scaling of the climb, a lap touched
at an instant, and the climb's factor of nought applied to the descent. Every
break failed at least one test.

`tests/robot/ui_selection.robot` uploads one planted activity: 600 s, the first
half at 3 m/s and 130 bpm, the second at 2 m/s and 160 bpm, in two laps. It
checks the following in a browser:

- a drag on the heart-rate chart draws one stretch on all four charts;
- the laps the stretch shares time with are marked;
- one arrow key on the end slider leaves the last second out, and End brings
  back the whole activity's 1.50 km at 6:40 /km and 145 bpm;
- clearing takes the stretch off every chart;
- a click without a drag changes nothing;
- a theme toggle, a language change, a narrower window and a double click each
  leave the stretch on all four charts at one width. The double click is sent
  with `Click With Options ... clickCount=2`: `Mouse Button` with a click count
  of two reaches the page as one click and fires no `dblclick`, measured, so a
  test written that way passed with the repaint removed.

It also takes screenshots light and dark, at 1366 and 768 px, in both languages.
Its suite teardown stops the one application it started.

## In Firefox as well as Chromium

Every interface suite opens `${BROWSER}`, which is `chromium` unless the run says
otherwise, so the same suites run in Firefox with `--variable BROWSER:firefox`
once `uv run rfbrowser install firefox` has fetched it (the commands are at the
top of this file). CI runs Chromium only; Firefox has been run by hand, on
Linux, with Playwright's own Firefox build.

The suites that write the guide's pictures write them into `docs/images/`, so a
Firefox run would replace the committed Chromium pictures. The command at the
top therefore passes `--variable IMAGES:build/robot-firefox/images`, which sends
them there instead.

The first run in Firefox (Playwright's Firefox 159, 2026-12-23) passed 300 of
303 and found two faults in the application that Chromium had hidden:

- **No route video could be made.** Firefox's H.264 encoder returns frames out
  of display order at Main and High profile, which the MP4 writer cannot store,
  and it keeps `requestFrame` on the captured stream rather than on the track,
  which broke the WebM fallback too. ADR 0028 has the measurements.
- **Focus was taken out of a field mid-sentence.** After a navigation the shell
  moves focus to the new screen's heading once it exists; on the Assistant
  screen the heading and the question field appear in the same frame, and a
  question typed straight away was lost one run in three. The shell now leaves
  focus alone once something inside the new screen has it, and
  `A Field Taken The Moment A Screen Appears Keeps The Focus` decides the race
  the same way every time; it fails on the old shell in both browsers.

One test ends as skipped there by design: Playwright saves a PDF in Chromium
only, so the printed sheet of the password reminder is checked in Chromium
alone. The rest of that test, the dark theme's paper included, runs first and
has to pass.

## The fasting counter

`tests/robot/fasting.robot` drives `analytics/fasting.py` against an in-memory
database with `now` fixed at 2026-12-27 12:00 UTC, so every answer is known
before the code runs. A fast across the night the clocks go back in Warsaw
(2026-10-24 20:00 to 2026-10-25 12:00 local) lasts 61 200 s, seventeen hours and
not sixteen; one across the night they go forward lasts 54 000 s. Every rule has
its own refusal, and each is checked both ways: a fast that touches the next one
is allowed, one that overlaps it by a minute is not; a start a minute in the
future is allowed for a clock that runs fast, one an hour ahead is not. A time
with no offset is refused directly and over HTTP.

`tests/robot/ui_fasting.robot` starts the application as a process with three
ended fasts planted through the API at fixed instants, and every test deletes
whatever else it made. It checks that the counter moves two seconds in two
seconds, that a hidden tab stops it and that it is exactly right again when the
tab comes back, that eight hours of sixteen fill half the ring, that past the goal
the ring stays full and the time beyond it counts up, that the edit dialog shows
the rule's own sentence, that everything can be done from the keyboard, and that
the counter is not a live region. The last test starts a process that has never
seen a fast, where no goal is selected and Start stays unavailable.

**The pictures freeze the page's clock.** The suite replaces `window.Date.now`,
and the counter then reads 14:12:34 in every run, so the guide's pictures do not
change from one run to the next. It has to say `window`: the same override
written as `Date.now = ...` was measured to change nothing on the page, because
`Date` exists in Node as well and an expression that names no page global can be
run by the library on its own side. `Hide The Tab`, which names `document`, never
had the problem.

## How many tests there are

The backend suite runs 1301 tests by default (`llm` excluded), counted with a
dry run on 2026-12-27; the per-suite figures below were counted from
`output.xml` on 2026-12-24, with the suites added since then: 72 the backup file with its restore, password and
other endpoints, 65 the FIT importer, 55 the Activities screens in a browser, 47
the rest of the API, 40 Open Food Facts and 34 importing its dump, 35 the
assistant, 34 recipes, 32 each for Garmin sync, the body-weight log and the
nutrition diary, 27 the route's module and endpoints, 25 each for the diary in a
browser and sets and lengths, 25 the MCP tools, 24 each for the session types
and importing from a mounted watch folder, 22 each for the
backup schedule, the plain export and the fasting counter, 24 the local-model conformance checkers, 20 the
encryption construction, 15 each for attacking the route's privacy circle and the map tiles, 19 each for the recipe panel, the Body
weight screen and the Settings screen in a browser, 18 each for `query_sql` and
the scheduled backup in a browser, 17 each for the database, the charts, the catalogue endpoints and the reader of a
photograph's proposal, 16 each for progress inside a
type, backup and restore in a browser, the
recovery figures, start-up, selecting a stretch of an activity and the photograph's endpoints, 15 each for the component gallery and Garmin's
endpoints, 13 each for the cryptographic vectors, the second implementation
and the Fasting screen in a browser, 12 each for the
offline guard, the guard against other pages (`guard.robot`) and sets and lengths in a browser, 11 each for the energy balance and the Recovery screen in a
browser, 10 the two-file rotation, 9 each for these documents, uploading files in a browser and
the progress screen in a browser, 8 each for the watch panel, the assistant and
the Data screen in a browser, grade-adjusted pace and the detection of a
synchronised folder, 10 the route in a browser, 7
each for the keyring, the catalogue, the charts, the route's video
and image in a browser and selecting a stretch in a browser, 6 each for MCP, Garmin in a browser, the Help screen and the photograph in a browser, 5 the
pre-migration backup, 3 each for the README pictures and Quit in a browser, and
1 the job board on its own (`jobs.robot`), and
2 each for the offline audit and the official MCP
client against the running process (`mcp_client.robot`: the SDK's own `mcp.Client` over real HTTP, its
handshake, the tool list, the instructions and a contract error code; not
Claude Desktop or OpenCode, which have still not been tried).
Three more reach the network and are excluded by default.

Twelve of the twenty-two schedule tests were written **after** the module was
committed, against defects two rounds of review found and measurement confirmed:
settings captured at start-up, a failed write retried every twenty seconds,
retention deleting a hand-made backup, a stale arrival offer, a cancellation
nobody awaited, a wake that took a backup, a rotation that destroyed a foreign
backup while it was still being offered, a stale failure code on `off`, and an
exception nobody foresaw killing the task.

Each was seen red before its fix landed, and the mutation used for each reverts
exactly the one fix — the first attempt at the back-off proof mutated the
`OSError` branch while the real failure arrives as a `BackupError`, so the test
passed and proved nothing until the mutation was corrected.

Two of them need more than the injected sleeper, and both say why in their own
documentation. Turning the schedule **on** cannot be reached from the sleeper at
all, because `off` runs no task to wake, so that test drives a live `Schedule`.
And the shutdown test has to reach an export in flight: its first version spent
the whole test inside the twenty-second grace sleep, so no export ever started
and it passed vacuously. It now asserts that the export started before it asserts
anything about stopping.

`rotation.robot` runs on a **simulated clock**. A promotion that happens after
seven days cannot be checked against the real one, and a test that waits a week
is a test nobody runs, so the rotation takes the time to stamp the backup with.
The failure case simulates the **disk**, not the code: `write_backup` runs for
real and a byte of the file it produced is flipped before the rotation reads it
back, which is a half-synced download or a bad sector rather than a seam that
exists for the test. It was shown red three ways — with the `verify_backup` call
deleted, with verification moved after the renames, and with the promotion check
reading both files under one `try`, which promoted a damaged `latest` over a good
week-old copy. That last one was a real bug, found by review before it shipped.

**Every suite shares one redirected data directory**, `OGI_DATA_DIR`, and that is
now load-bearing rather than incidental: an automatic copy taken in a mirrored
folder lands under the data directory, so one suite's copies are visible to the
next. Three tests were written counting files there and all three had to be
narrowed — to the files that *appeared* during the test, to the test's own
filename, to the one name under contention. A test that counts everything in that
folder is measuring the other suites, and it passes or fails depending on what ran
before it.

`cloud.robot` **builds the folders rather than looking for them.** No machine that
runs this suite has OneDrive on it, and a test that only passes on a machine that
does is a test nobody runs — so the suite makes a home directory of its own, puts
folders and an `info.json` in it, sets the variables a client would set, and puts
every one of them back in teardown. What is under test is the decision, and the
decision is made from inputs a test can produce exactly.

The two things that act on that decision are tested where they are, not where the
decision is made. `startup.robot` launches **the real command as a subprocess**: in
process, removing the refusal makes the test hang rather than fail, because `main()`
goes on to `uvicorn.run` and blocks for ever. The keyword reports `still_running`
instead of asserting, so a build that starts anyway fails with "the application
started and served from a folder a sync client mirrors". `backup.robot` covers the
endpoint, and covers both halves of the rule: an acknowledged unencrypted write is
refused with `cloud_needs_password`, and the same request with a password succeeds,
because the folder is not what is refused.

`ui_backup.robot` serves **its own application** for this, with the documents folder
mirrored and the data folder not — which is what a Windows user with Documents
redirected into OneDrive has, and what the suite's shared server is not. One test
covers both things that screen must get right: the Export button is off until a
password is typed and the reason names the service, and the undo taken before a
restore reports the folder it actually went to.

`migration_backup.robot` is the odd one. This build has a single migration, so a
database brought up to date has nothing pending and the branch the suite is about
is unreachable from outside. It therefore **writes a probe migration into the
package's own migrations directory** and removes it in teardown, which exercises
`available_migrations()` for real: that function reads files through
`importlib.resources`, and a stand-in would prove only that the stand-in works.
When a second migration exists the probe can go.

The workflows check out with `actions/checkout`. They did not for a few hours:
the repository was SHA-256, which that action cannot read, and the history was
replayed into a SHA-1 repository to fix it properly. See
[ADR 0009](../adr/0009-sha-1-repository.md).
