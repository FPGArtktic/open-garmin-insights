# Pitfalls

Mistakes already made in this repository, and what they cost. Every entry is
something that was believed, written, and then disproved by running it. An entry
is added whenever a bug turns out to have been caused by a wrong assumption.

The common thread: **check the installed version instead of writing the call from
memory.** Most of these were API changes, not logic errors.

## Three things Leaflet did that its first draft here assumed it would not

The route's street map (2026-12-24) went wrong three ways before a browser test
saw it, each from writing what the library "obviously" does:

- **A layer added to a map with no view yet has no element.** Leaflet holds every
  layer back until the map has a centre and a zoom, so lines added before
  `fitBounds` existed only on paper when their test id was set, and the browser
  test counted zero lines on a map that showed one. Set the view first.
- **What Leaflet draws itself does not follow the language.** The zoom buttons'
  titles and the credit are fixed when the control is made, so switching to
  Polish with the map open left them in English. They are now made in an
  `$effect` that reads the strings and is torn down and made again on a change.
- **`import 'leaflet/dist/leaflet.css'` would have cost every screen.** With
  `cssCodeSplit: false` the build puts every imported stylesheet into the one
  file the first screen loads, so a lazily loaded chunk's CSS is not lazily
  loaded. The stylesheet is imported `?raw` into the map's own chunk and added to
  the page when the map is drawn.

**How to avoid it:** a lazily loaded library is not lazy until the built files say
so (`check_bundle_budget.py` per file, and where its CSS went), and a component
built on one has to be opened in a browser in both languages before it is
believed.

## A threshold from the athlete's own history can still be wrong about the athlete

Session types compare a session with the athlete's earlier sessions, which the
brief asks for and which is right. Three drafts that did exactly that still
labelled the author's own files wrongly, each time with confidence: a 180-day
window put a run-walk block from before a four-month break into the history of
every run after it, and all of them came out `threshold`; pooled pace
percentiles made every run of an athlete who was getting fitter "faster than
usual"; and heart-rate percentiles alone called 110 bpm in a kayak a threshold
session, at 57% of that paddler's maximum.

**How to avoid it:** run a rule over real files and read the whole label table
before believing it, and corroborate a relative threshold with something that
does not move with fitness -- heart rate for effort, the athlete's own zone
boundaries for how hard that heart rate is. A green synthetic suite proved
nothing here: the synthetic athlete never took a break and never got fitter.
[ADR 0024](../adr/0024-session-types.md) records what each finding changed.

## A green Robot run can still be reporting errors

`rotation.robot` had a documentation line whose `...` continuation marker was
missing, so Robot read its first cell as empty and printed
`Error in file 'rotation.robot' on line 13: Non-existing setting ''.` on every
single run. **The run was green anyway** -- a parse error of that kind does not
fail a suite -- and every check I was making looked at `| FAIL |` and the
`N tests, N passed` line, so 526 of 526 passing concealed it for as long as the
file existed. CI printed it too, in the same place, and I read past it there as
well.

The lesson is about what counts as reading output: a suite's result is the
totals **and** its error lines, and only the totals were ever being checked. The
cheap guard is `--dryrun`, which parses every suite without running anything --
it found this one in seconds across the whole directory and found nothing else.

## A tolerant reader is dangerous on the read side too, not only inside a write

Already recorded once, for `_settings_for_update`: a read that answers failure
with the defaults must not feed a read-modify-write. The same reader was still
wrong in its own right, and only Windows could show it.

`load_settings` swallowed `OSError` and returned the defaults. On Windows a
settings write is a rename over the path, and a reader that opens the file in
that instant gets a sharing violation rather than either the old contents or the
new -- so the caller was handed English, metric and online mode **because a
rename happened at that moment**. CI measured it: **28 reads came back as
defaults** while 480 writes replaced the file, in the same test that had already
caught two writer-side bugs.

**480 is the number of writes, and reading it as the denominator made the bug
look rarer than it is.** The reader loops until the writers finish and nobody
had counted its turns; the test now reports them, and on Linux it manages about
**35 reads** in that window. If Windows is anything like it, 28 wrong answers was
not a rare collision -- it was close to every read taken while a write was in
flight. The test also names the error behind a wrong read now, instead of leaving
the next person to guess at it as I did three times.

**Linux cannot reproduce the race**: its rename is invisible to a reader, so the
local suite passed before the fix and passes after it. The proof that the retry
helps is CI's, on `windows-latest`, and this is the third bug in this one file
that no amount of local running would have found.

The fix is not more tolerance but less guessing: one reader retries a file that
is there and momentarily will not open, and the two callers then differ on what
a hopeless read means -- `load_settings` degrades to the defaults, because a
request asking what language to render in must not fail, and
`_settings_for_update` raises, because its answer is about to be written back.

**The split, at least, is now provable anywhere.** A directory at the settings
path is present and unreadable on every supported platform, and is not a
`FileNotFoundError`, so one test asks both readers what they make of it and
requires the two different answers. It was red-proved twice -- once by making
the write-side reader degrade, once by making the display-side reader raise --
and each half failed on its own assertion. Without it the whole distinction
rested on a Windows-only race, and deleting either reader would have passed
every suite here.

**The `exists()` check went with it.** `load_settings` asked whether the file
was there before reading it, which left two holes at once: `Path.exists()`
re-raises `PermissionError` rather than ignoring it, so the very failure the
retry exists to absorb could escape ahead of the loop; and a write landing
between the two calls made the answer depend on which syscall won. Absence is
now the `FileNotFoundError` the read itself raises -- one syscall, no window.

## The application ran on an in-memory database

`db.initialise()` was called with a language but no path. Everything worked,
`/api/health` reported healthy, and every byte was lost when the process exited.

`path` is now a **required** argument, so the mistake cannot be repeated, and a
Robot suite starts the real command as a subprocess and checks that a database
file appears on disk.

## A DuckDB cursor does not inherit the connection's time zone

`SET TimeZone = 'UTC'` on the connection does not reach a cursor created from it.
Without pinning each cursor, `now()` and every `TIMESTAMPTZ` comparison render in
whatever zone the session started in, and two threads disagree with each other.
`db.py` pins every cursor it hands out.

## DuckDB refuses to update a row a foreign key references

It rewrites the update as a delete plus an insert and then refuses it. Every
write here is an idempotent upsert, so this broke the normal path, not an edge
case. See [ADR 0003](../adr/0003-no-foreign-keys-in-duckdb.md).

Also, DuckDB has no partial indexes: a plain `UNIQUE` on `food_item.ean` already
permits many NULLs, which is what was wanted.

## `mcp.server.fastmcp` does not exist in mcp 2.x

FastMCP was renamed. It is `from mcp.server.mcpserver import MCPServer`.

## `MCPServer` already owns `.settings`

Assigning our own settings object to `server.settings` clobbered the server's
own, and the next request failed with `'Settings' object has no attribute
'auth'`. Ours are stored as `ogi_settings` and `ogi_database`.

## `starlette.exception_handlers` does not exist in Starlette 1.10

The default HTTP exception handler lives on `ExceptionMiddleware.http_exception`.
A subprocess test caught the `ImportError`; a `TestClient` test would not have,
because it imports the same module either way.

## Mounting at `/mcp` gets a 307 redirect

FastAPI's **outer** router redirects `/mcp` to `/mcp/` before the sub-application
is reached, which breaks a client that does not follow redirects on a streaming
request. Wrapping the mounted application does not help: the redirect happens
earlier. A pure-ASGI middleware added with `app.add_middleware` rewrites the path
at the outer edge, where nothing buffers the stream.

## The SPA fallback swallowed unknown API paths

With the frontend built, `/api/nonsense` returned the HTML index and status 200,
because the catch-all that serves the single-page application matched it first.
Only visible after a frontend build, so it passed locally for a while. There is
now an `/api/{rest:path}` route returning `{"code": "not_found"}` with status
404.

## FastAPI's interactive documentation loads from a CDN

`/api/docs` was served for a while. Its HTML pulls `swagger-ui.css` and
`swagger-ui-bundle.js` from `cdn.jsdelivr.net` and a favicon from
`fastapi.tiangolo.com`, which breaks the rule that nothing comes from a CDN.

Worse, those are the **browser's** requests, so the offline guard in `http.py`
cannot stop them: an offline user who opened the page would still reach the
internet, and the application would look as though it had not. `docs_url` and
`redoc_url` are now `None`, `/api/openapi.json` stays, and a test asserts that
nothing the application serves as HTML links outside the machine.

Found by curling the page and counting CDN hosts, not by reading the code.

## The MCP `Tool` object uses `input_schema`, not `inputSchema`

The documentation generator rendered tool arguments from `tool.inputSchema`, the
wire-protocol spelling. The Python object uses `input_schema`, so the branch
raised `AttributeError`. It passed CI for a while because there are no tools yet
and the branch never ran: a generator whose interesting path is skipped is not
tested by being run.

Exercised by registering a throwaway tool on a server and rendering once. The
same check showed an optional argument rendering as a raw Python repr
(`[{'type': 'string'}, {'type': 'null'}]`) instead of `string or null`.

## `main()` persisted command-line overrides

It wrote the parsed flags back through `save_settings`, which made `--offline`
sticky and could drift the configured port. Flags apply to the run; they are not
saved.

## A probe wrote to the real user data directory

An ad-hoc script was run without redirecting the data directory and left a
settings file in the real one. Both keyword libraries that open a database or
build an application now redirect `OGI_DATA_DIR` and `OGI_DOCUMENTS_DIR` **at
import time**, so even a single-suite run is isolated, and any throwaway script
must do the same.

## actions/checkout cannot read a SHA-256 repository

It does not clone. It runs `git init`, which creates a SHA-1 repository, and then
cannot resolve a 64-character commit id, so it looks for a branch of that name:
`fatal: couldn't find remote ref <id>`. Every job of the first CI run failed this
way, before a test ran.

This repository was SHA-256 for a few hours and is now SHA-1, so the problem is
gone rather than worked around. The lesson that remains: an unusual repository
format is invisible locally and breaks the whole third-party action ecosystem.
See [ADR 0009](../adr/0009-sha-1-repository.md).

## Robot continuation lines are separate arguments

Each `...` continues the *argument list*, not the text. A SQL statement split
over several lines became several arguments, and the second became a bogus query
parameter. Keep a statement on one line, or build it in the keyword library.

Two more from the browser library: `Get Console Log` has no `message_type`
argument, and a bare selector such as `table` or `text="Table"` matches more
elements than expected once a page has a visually-hidden caption. Use
`table >> nth=0` and `h2 >> text=`.

## `typescript-eslint` 8.76 rejects TypeScript 7

TypeScript is pinned to `~6.0.3` until the plugin supports the next major.

## Reading the watch over MTP

`kioclient copy` with a **relative** destination parses it as a URL and writes to
`http://data/...`; a recursive directory copy silently transfers nothing. Copy
file by file with an absolute destination. And two MTP clients cannot share a
device: while KDE's `kiod` holds the interface, `libmtp` and gvfs both fail to
open it.

## DuckDB's `/` is true division

`(row_number() OVER (...) - 1) / ?` gives every row its own bucket, because
DuckDB returns `1.5` for `3 / 2`. Integer division is `//`. The symptom was
silent: the series aggregation ran, returned a row per record, and a
3 725-record activity went to the browser whole, past the 2 000-point budget,
with no error anywhere. Verified on DuckDB 2.0.1 before and after.

## `executemany` is the slow way to insert into DuckDB

Importing one activity took six seconds, of which parsing was a quarter of a
second. Measured on DuckDB 2.0.1 for 3 725 rows: `executemany` with an
`ON CONFLICT` clause 5.64 s, plain `executemany` 0.84 s, one statement passing a
list per column through `unnest(?)` 0.01 s. The conflict clause was also
pointless: `store()` deletes an activity's children first, so there is nothing
to conflict with. Use `_bulk_insert` for any table that takes many rows at once.

## A canvas cannot resolve a CSS custom property

Setting a uPlot stroke to `var(--sport-running)` does not fail; it paints black.
Every colour handed to a canvas must be resolved with `getComputedStyle` first,
and the chart must be rebuilt when the theme changes, because a stroke already
painted cannot be restyled.

## A semantic colour is not a measurement colour

The heart-rate trace was drawn in `--danger` and the altitude trace in
`--sport-hiking`. Both looked fine until a paddling chart put the kayak colour
next to the heart-rate one and the two were indistinguishable. `--danger` means
something is wrong, and a pulse is not an error. Charted metrics have their own
tokens.

## Zone colours must follow the zone count, not a fixed seven

Binding a colour to the zone index assumes every watch reports seven zones. A
watch set to five would never reach the warmest colour, so the hardest zone
would look like a moderate one. The ramp is spread over however many zones the
file reports. The boundaries themselves are always the athlete's own, read per
activity: across 60 of the author's files there are five distinct sets, because
the watch re-estimates maximum heart rate over time.

## `or` is not a default when zero is a legitimate value

`lap_index` was read as `_as_int(lap.get("message_index")) or index`, meaning
"the lap's own number, or its position if it has none". A lap whose
`message_index` is genuinely `0` is falsy, so it got its position instead. For a
file whose laps are written in index order that is the same number and nothing
showed; for one written out of order, two laps got the same `lap_index`, which
is half the primary key of `activity_lap`, and the insert was refused.

The fix is an explicit `is None` check. Every other `or` in `fit_import.py` was
audited: the rest default a container (`or []`) or a value whose zero case is
already the default (`or 0.0`), so they are harmless.

## `store()` sat outside the `try`, so a refused file raised out of the importer

`import_fit`'s own docstring says "Never raises: the result is the report", and
it did not. `parse_activity` was inside the `try` and `store` was in its `else`,
which no `except` covers, so any database refusal escaped the function, escaped
`import_uploads`, aborted the whole batch, left every later file unimported and
wrote nothing to `import_log` - so the import history could not even show that
something had gone wrong. One malformed lap in one file of 191 was enough.

A parser that accepts a file is not a promise the database will. Anything that
writes belongs inside the guard that turns a failure into a per-file report.

## An outcome the user is shown but the history never hears about

`import_zip` returned an `unsupported` outcome for a member that is not a FIT
file, and an `error` for a member it could not read, without logging either.
Only the members it handed to `import_fit` were logged, because `import_fit`
logs itself. An export of mixed formats therefore produced a result list the
Data screen's history could not account for. The rule is now one log row per
returned outcome, and a test counts them against each other.

## A ladder indexed from its own array can step backwards

A zone's lower bound was `boundaries[index - 1]`, guarded by
`0 < index <= len(boundaries)` and falling back to `0`. With more zone durations
than boundaries - a malformed file, but the guard exists because the file is not
trusted - the fallback fired partway up and a zone's lower bound dropped back to
nought below the zone beneath it. The colour ramp and "the highest zone held for
a sustained block" both assume the ladder only climbs. The bound is now carried
forward from the zone below, which is what the code claimed to do.

## Fixtures from the same library the code reads cannot prove it survives reality

`fit_fixtures.py` builds files with the Garmin SDK's own `Encoder`, which is the
only way to have FIT fixtures at all in a repository that refuses real files.
But a round trip through one library proves only that the library agrees with
itself. A change to `fit_import.py` is not finished until a folder of real files
has been re-imported and the imported, duplicate and unsupported counts compared
against the run before it.

## A label built once stays in the language the screen opened in

`ActivityList` built its column headings as a plain `const`, not a `$derived`. Everything else on
the screen re-translated when the language was switched - the panel title, the sport names, the
filter options - and the eight column headings stayed in English, because `t()` had been called
once at mount. Nothing in the type system or the linter objects, and a screenshot taken in one
language looks right.

The interface test caught it on its first run. Anything that calls `t()` outside the markup
belongs in `$derived`.

## Playwright locators are strict, and `text="..."` is exact

`Wait For Elements State    table tbody tr    visible` fails once there is more than one row:
"strict mode violation". A set of elements needs `>> nth=0`. And `text="Back to the list"` does
not match a button that reads `← Back to the list`; the unquoted `text=Back to the list` is a
substring match and does.

`Get Element States    ...    contains    visible` takes states, not a message: a trailing
`msg=...` is read as another expected state, and the assertion then fails complaining about its
own error text. Put the explanation in a comment.

## A helper that returns nothing for a missing column makes an assertion vacuous

The keyword that reads a table column by its heading first returned an empty list when there was
no such heading. Every assertion against it then passed, because an empty list contains nothing
wrong. It now fails and names the headings it did find. A test helper that cannot find what it
was asked for must say so, not return emptiness.

## Two tests, one database

The interface suite runs one application, so a test that seeds a row changes what every later
test sees. Three tests asserted a row count and broke as soon as another test seeded an activity
of its own. Either each test owns its state or the suite states the contract; this one filters to
a sport whose count no other test touches.

## A FIT field can be an array of guesses, not a value

The strength `set` message's `category` reads like the exercise and is not. It is a three-entry
array whose order changes between successive sets, with `unknown` usually in it:
`['unknown', 'curl', 'bench_press']` on one set and `['curl', 'unknown', 'bench_press']` on the
next, with `category_subtype` index-aligned beside it. What the array means is undocumented and was
not established; that it does not identify the exercise is. Taking `category[0]` as the exercise
would have grouped and trended sessions on a label that changes set to set — and it would have looked like it worked,
because the strings are real exercise names.

## `0.0` is not a measurement

`weight` on a strength set is `0.0` where the field is present and absent on the rest, across every
file measured. Storing the `0.0` would produce a session volume of zero kilograms, which reads as
"lifted nothing" rather than "not recorded", so both forms store as `NULL`. Note what this does
**not** say: the field can carry a load — a fixture writes `40.0` and it round-trips — so a
positive value is a real measurement and must be kept. "No load in these files" is not "no load in
the format".

## A session field may be a subfield under another name

`total_reps` and `total_strokes` are not session fields of their own: both are `total_cycles`,
which the decoder renames according to `sport`. Writing `total_reps` to the SDK's encoder is
accepted silently and then decodes as absent. A fixture writes `total_cycles` and sets the sport.
The same encoder rejects `None` inside an array, so a field the real files decode as
`[2, None, None]` is written as `[2, 65535, 65535]` — the FIT invalid sentinel.

## A unit floor can erase a whole sport

`paceSecondsPerUnit` returns null below 0.5 m/s, which is reasonable for a run standing still.
Measured pool lengths run from 0.228 to 1.533 m/s, so most of this athlete's swimming would render
as "–" the moment a swim pace was shown. A guard against meaningless values has to be set per
sport, not once for every sport.

## A date without a time is not an instant

`local_date` is the calendar day the importer already resolved from the file's own UTC offset, and
the API sends it as a bare `2026-05-10`. ECMAScript parses a date-only string as **UTC midnight**,
so `Intl` printed it in the browser's zone and every activity was dated a day early for every user
west of Greenwich — verified in a real browser: `May 9, 2026` under `America/Denver`. `formatWeekday`
had the same fault and was worse, since it named the wrong day of the week. A bare date is now built
as local midnight; a full timestamp still keeps its instant.

The test for it only works because the browser context names a time zone. CI runners are UTC, so a
case that does not pass `timezoneId` cannot fail and proves nothing.

## Comparing two translation files cannot find what is missing from both

The parity test compares `en.json` against `pl.json`, which says nothing when a key is absent from
each. Two were: `api.ts` raises `unreachable` when `fetch` itself rejects and `request_failed` when
an error body carries no code, and `t()` returns the key unchanged when it has no entry. So the
screens rendered the literal text `error.unreachable` at exactly the moment a user most needs a
sentence, and every existing error test passed, because a 404 carries `not_found`, which does
exist. A test now reads `api.ts` and demands a translation for every code it can raise.

## A pool length is a detection, not a distance

`total_distance` on a swim is the active length count times `pool_length`, which invites reading a
length as a measured 25 m. It is not: it is the watch deciding a turn happened. In one measured
session the strokes taken in a single length ran from **5 to 47** while the seconds per stroke only
doubled, 1.52 to 3.26 — and a near-constant stroke rate cannot cross one fixed distance in 5
strokes and then in 47. So some boundaries are missed or phantom turns, or swimming that stopped
mid-length. Every figure built on the count inherits it: the distance, the SWOLF and every pace.

The lesson generalises past swimming: a field computed from a count is only as good as the count,
and a watch's counts are detections. `category` got this scepticism immediately because its values
looked wrong; the lengths nearly did not, because 25 m is a number that looks like a fact.

## DuckDB writes no byte-order mark, and Excel needs one

Measured on the installed DuckDB 2.0.1, against the real export path rather than
assumed.

`COPY ... TO ... (FORMAT CSV, HEADER)` writes **no UTF-8 byte-order mark**.
Without one, Excel on Windows reads the file in the system code page and turns
`Śniadanie` into `Åšniadanie` — on the machines this application is written for,
on the user's own meal names. So the CSV writer prepends the byte-order mark
itself; DuckDB will not do it.

**JSON gets no byte-order mark**, and this is not an oversight to be tidied up
later. A leading mark breaks strict JSON parsers, `json.load` among them, so the
file that looks more correct is the one nobody can open.

The two rules therefore point in opposite directions and both are deliberate.
The test asserts the mark is **present in the CSV and absent from the JSON**, so
a well-meaning change that makes them consistent fails.

**The mark is not free either, and the bill goes to the script reader.**
Measured: a CSV carrying one, read with Python's `csv.DictReader`, gives the
first column the name `'\ufeffid'` unless the file is opened with
`encoding='utf-8-sig'`. So the choice is not "a mark costs nothing and helps
Excel" — it helps the spreadsheet and charges the script one keyword argument.
That is still the right way round, because a script reader can fix it in one
word and a spreadsheet user cannot fix mangled text at all, but the `README.txt`
inside the archive has to say so, since that is who finds out the hard way.

Also measured, and the reason the timestamp format is fixed by
[ADR 0013](../adr/0013-the-plain-export.md) rather than left to drift: DuckDB
writes `2026-12-20 06:25:00+00`, which is **not** ISO 8601 — a space rather than
`T`, `+00` rather than `+00:00` — and Python's `datetime.fromisoformat` reads it
anyway, fractional seconds included. Tidying it into ISO 8601 would be a change
nobody asked for that could break a reader that already works.

## A pool swim's records carry nothing but a timestamp and a heart rate

Giving swimming its own unit, the assumption was that the pace chart would come
out in min/100 m like the stat beside it. It does not, because there is nothing
to draw.

Measured on the author's own two pool recordings, 2 951 records between them:
every record carries `timestamp`, `heart_rate` and two raw fields in no
published profile. **Not one carries `speed`.** The laps carry no `avg_speed`
either, and the session carries no `avg_speed` — only `enhanced_avg_speed`,
which is where the 0.301 and 0.409 m/s on the screen come from.

So on a real pool swim the average pace and the per-lap paces appear and the
pace **chart does not**, because the API returns `speed_mps` as `None` and the
screen drops a chart it has no data for. That is the right behaviour and needed
no change. What it costs is test coverage: the swim pace **series** is exercised
only by fixtures, which do write a speed per record, so a fixture is not
evidence about this sport.

The wider rule: a sport is not a smaller version of another sport. Running
writes a speed on every record, swimming writes none, and a strength session
writes no `lap` messages at all. Measure the files before assuming a field is
there.

## Two effects on one piece of state: their order decides how many requests go out

The activities list has two `$effect`s that both react to the chosen sport. One
clears the paging offset, because page 3 of running is not page 3 of everything.
The other fetches the page. Reading the code does not tell you whether changing
the sport from page two sends one request or two — that depends on the order
Svelte runs the effects in, which is the order they were **created** in.

Measured by counting the requests in the browser:

- offset-reset first (as it is): one request, already `offset=0`.
- fetch first: **two**, `offset=50&sport=running` and then
  `offset=0&sport=running`, the first answer thrown away.

So the two effects are not interchangeable and the file says so above the first
one. The interface suite counts the requests and fails on two, because a comment
alone does not survive a tidy-up.

The wider rule: when two effects read the same state and one writes state the
other reads, their creation order is load-bearing. Either test the count or
collapse them into one effect.

## A test that cannot fail is not a test, and three of mine could not

All three were written while building the plain export. Each looked like a
check and asserted nothing.

**Scanning an archive for a secret.** No column in this schema is a token, a key
or a password, so a scan of an exported archive is green whatever the export
does — it would pass on an empty file, and on an archive full of secrets if the
scanner were broken. The fix is two tests: one plants a canary in a row and
requires the scan to **find** it, and only then is a clean scan worth anything;
the other walks `information_schema` for a column whose name suggests a
credential, because the export reads its table list from the database and a
later migration could add one without anyone touching the export code.

**Comparing JSON keys against the schema.** A table with no rows exports as `[]`,
which has no keys, so the comparison silently compares nothing. Thirteen of the
eighteen tables were empty in the first version of the fixture. The fix is to
seed every table *and* to assert how many tables the loop actually compared, so
the test fails rather than passing vacuously if a table goes empty again.

**Asserting a folder is empty.** `Should Be Empty ${files}` on the exports
folder passed alone and failed in the full run: the folder is a fixed path under
Robot's temporary directory and another suite had already written an archive
there. Compare a folder against **itself**, before and after, never against
emptiness.

The general shape: ask what would have to be broken for this assertion to fail.
If the answer is "nothing I am testing", the test is decoration.

## Two measurements that moved code, both about where bytes sit

**`/tmp` is usually a RAM disk on Linux.** The export staged there, and a
300 000-record time series is 76 MB as JSON lines — so the export would have
been held in memory on exactly the machines that have the least of it. Staging
moved under the data directory, which holds the database and is therefore always
on disk. Measured: the export itself adds 86 MB of peak RSS as CSV and 225 MB as
JSON at that scale, and takes about half a second either way.

**Streaming a zip member loses zip64.** `ZipFile.write()` works the size out from
the file and turns zip64 on when it needs to. `ZipFile.open(name, "w")` cannot,
because nothing has been written yet, so a member over 2 GiB raises unless
`force_zip64=True` is passed. The streaming was itself a fix — the byte-order
mark used to be put in front of a 30 MB CSV by reading the whole file back — so
one fix quietly introduced the next.

## A suffix rule is a guess, and it was wrong about every nutrition column

`README.txt` in an export promises a unit for every numeric column, and the unit
came from a suffix table: `_mps`, `_bpm`, `_kg`, `_g`. Spot-checking a handful
of names showed it working.

It was wrong about `protein_100g`, `carbs_100g`, `kcal_100g` and the rest of the
per-100 g family, which end with `0g`, not `_g`, and so matched nothing at all.
It was wrong about `weight.kg` and `activity.kcal`, whose whole name is the unit
with no underscore to match. And `_ms` had to be placed before `_s`, or
`avg_hrv_ms` would have been reported in seconds.

Spot-checking cannot find any of these. The test now enumerates every numeric
column in `information_schema` and compares the unitless ones against an
explicit list, so a migration that adds a column with a unit fails until the
column is named with it or listed as having none.

## A name that `unique_path` steps over blocks nothing

To see a failed backup's cleanup working, the write has to fail *after* the
archive exists. The obvious driver — make a directory under the name the next
backup will take — proves nothing: the name is chosen with `unique_path`, which
checks `exists()` and simply picks `-2`. The backup succeeded and the test read
`none != write_failed`.

Blocking the **partial** name is the driver that works, and it is better than
the one I was reaching for: `zipfile` cannot open it, so the write fails, and
the path the cleanup must then remove is a directory, so `unlink` refuses. With
the suppression around the cleanup removed, the test fails with
`IsADirectoryError` — the cleanup's own error standing in for the real reason.
That is the same mistake as in the plain export, found a second time because the
test was built to be able to find it.

## A flipped bit does not arrive as a different hash

Verifying a backup compares a SHA-256 per member, and the test that flips a byte
inside a compressed Parquet file never reached the comparison: `zipfile` raised
`zlib.error` first, and it escaped `verify_backup` as something that was not a
backup error at all. A checksum over compressed data is checked *after*
decompression, so the decompressor is the first thing that notices damage, and
the failure has to be caught there and answered the same way.

The first version of that test flipped a byte 40 from the end of the file, which
lands in the ZIP's central directory rather than in any member's data, and
verification passed. Both the test and the code were wrong, in a way that only
showed because the test was expected to go red and did not.

## `EXPORT DATABASE` writes a local path into the archive

DuckDB's own export writes `schema.sql` and `load.sql` beside the Parquet files,
and `load.sql` holds the **absolute path of every Parquet file on the machine
that wrote it**:

```
COPY activity FROM '/home/<user>/.local/share/open-garmin-insights/tmp/ogi-backup-abc/export/activity.parquet' (FORMAT 'parquet');
```

A backup is a file the user may hand to someone else, so neither file is
shipped. Nothing is lost: the archive is not restored by running SQL out of it,
and SQL that arrived inside an uploaded file is never executed here.

`EXPORT DATABASE` also writes `schema_migration.parquet`, which cannot be
restored — the migration runner writes those rows itself, so they would collide
on the primary key. It is the one table a backup does not carry.

## A restored row is not the row the next insert will get

Seven tables take their primary key from a DuckDB sequence. A restore into a
fresh database file starts every sequence at 1 again, so the first insert after
a restore asks for a key a restored row already holds. Seen red:

```
ConstraintException: Duplicate key "food_item_id: 1" violates primary key constraint.
```

So nothing new can be added to any of those seven tables — food, water, recipes,
charts, import log — until enough keys have been burned to get past the restored
data. It fails loudly only because nothing upserts into a sequence-keyed table
today: the one upsert in the application is on `activity`, whose key is a
VARCHAR from the FIT file. A writer following this project's own
`ON CONFLICT DO UPDATE` convention on a sequence-keyed table would overwrite the
restored row instead, and say nothing.

Measured on DuckDB 2.0.1: `CREATE OR REPLACE SEQUENCE` is refused while a table
depends on the sequence, `ALTER SEQUENCE ... RESTART WITH` is a parser error, and
`ALTER SEQUENCE ... START WITH` is not implemented. `SELECT setval('<seq>', <n>)`
works, and the next `nextval` returns `n + 1`, so the argument is the highest id
restored, not the next free one. Which sequence feeds which column is
discoverable from `duckdb_columns()`, so the list is read from the database
rather than written down where a migration could outgrow it.

## `shutil.move` onto a directory does not fail, it moves into it

The encrypted write assembled the archive in the staging area and moved it over
the partial name. With a directory sitting under that name — the driver the
cleanup test uses — `shutil.move` put the archive *inside* the directory, and
`Path.replace` then renamed the directory itself to the final name. The backup
reported success and left a **folder** named like a backup, holding the real
archive. The test caught it only because it had been built to fail when the
write succeeds.

The fix is not a better move: the plain path writes the archive straight to the
partial name, as it always did, and only the encrypted path stages, because its
source and destination may be on different filesystems. Each therefore fails at a
different point and each has its own cleanup test.

## The parameter caps do not cover the library's own limits

Reading an encrypted file caps the key derivation parameters before deriving
anything, because the header is read before it can be authenticated. The caps are
upper bounds — a file asking for 64 GiB of memory must not be attempted — and
they say nothing about values that are too *small*. Argon2 refuses memory below
eight kibibytes per lane, and it does so with `HashingError`, which escaped
`decrypt_file` as something that was not a crypto error at all.

A header the library will not accept is a header this build cannot use, which is
the same answer as a header asking for too much.

## Argon2id at the required parameters costs 21 ms, not half a second

Measured on this machine: Argon2id with 64 MiB, three iterations and four lanes —
the RFC 9106 set ADR 0011 requires — derives a key in **21 ms**, and AES-256-GCM
runs at about **8.4 GiB/s**, so encryption adds nothing measurable to writing a
backup.

21 ms is also roughly 48 guesses per second for anyone attacking the file. The
parameters are a speed bump; the password is the lock. Anyone tempted to treat
the KDF as the protection should read that figure first.

`memory_cost` is in **kibibytes**: 65536 is the 64 MiB asked for. Passing `64`
would be four orders of magnitude too weak and would satisfy every test an
outcome-based suite can write.

## A keyed `each` over four nulls renders nothing at all

Four error slots were rendered with `{#each [a, b, c, d] as code (code)}` so that
whichever request had failed would show its sentence. All four start `null`, so
all four keys are `null`: duplicate keys, and **the whole branch silently did not
render**. The panel sat on its loading state for ever, with an empty console, a
request that had plainly gone out and come back, and nothing on screen.

The diagnosis cost four rounds — page text, console, network — because the
symptom (stuck loading) is nowhere near the cause (a block further down that
never runs). A key is for identity across a list that reorders. Four distinct
variables are not a list; they are four variables, and `a ?? b ?? c ?? d` is what
was meant.

## Three dialogs on one screen break `dialog` as a selector

The Data screen had one `<dialog>` and a suite full of `Wait For Elements State
dialog visible`. Adding the backup panel made three, and Playwright's strict mode
turned every one of those lines into "resolved to 3 elements". The existing suite
would have gone red on a change that had nothing to do with it.

`ConfirmDialog` now takes a `testid` and names its own confirm button
`<testid>-confirm`. The rule is the one `SelectField` already had: **position is
not a name**, and neither is "the only one of its kind", because that stops being
true the moment a screen grows.

## `open={x !== null}` is not the same as `bind:open`

The restore dialog was opened with `open={summary !== null}`. `ConfirmDialog`
closes itself on Escape by setting its own `open`, which without `bind:` writes to
a copy: the dialog shut, `summary` stayed set, and the panel went on believing a
restore was pending — so it kept suppressing the error area underneath. A dialog
whose open state is derived from the data it shows needs that data cleared when it
closes, which means an explicit flag and `bind:open`.

## A test can be masked by another break in the same test

Four behaviours were removed at once to prove four assertions discriminate, and
four tests went red — but one of them went red for the *wrong* break: the missing
`data-testid` on the dialog's filename timed out before the assertion about the
refreshed row counts was ever reached. Breaking one thing at a time is slower and
is the only way the result means anything. The refresh was re-broken alone and the
test then failed with `'activity 1' contains '1'`, which is the sentence that
proves it.

## Twenty-five error codes had no sentence in either language, and key parity could not see it

The backend returns codes and the frontend turns them into sentences. The i18n test
compares `en.json` with `pl.json`, so a key missing from **both** is missing from
neither relative to the other: it passes. `t()` returns the key when it finds
nothing, so a user with a short password would have been shown the literal string
`error.password_too_short`.

Of thirty codes the backend can raise, twenty-five had no sentence anywhere — every
one added by the backup and encryption work. The check that finds this reads the
codes **from the backend's own source** (`detail="..."`, `BackupError(`,
`CryptoError(`) and asks each language for a sentence; a list kept by hand goes
stale exactly when a failure is added, which is when the sentence is missing. A
second test asserts no two codes share a wording, because "wrong password" and
"this file is damaged" send a person to different places.

## A cleanup warning for a file that was never created

`_discard` logged a warning with a full traceback whenever it could not remove the
partial archive — including when the write had failed *before* the partial existed,
which is every refused password. The traceback for a `FileNotFoundError` that means
nothing is noise in the one place a real cleanup failure has to be visible.
`unlink(missing_ok=True)` keeps the warning for the case that matters: a directory
in the way, which is a real bug this file has already had.

## Three sentences claimed more than their code knows

`wrong_password` said "The file itself is intact, so try the password again". AES-GCM
authenticates the header as associated data, so a wrong key and a changed header fail
identically — `crypto.py` says so in its own message, "wrong password, or the file's
header has been changed". The sentence told a person with a tampered file that their
file was fine.

`not_encrypted` said "This file is not encrypted, so it needs no password". Measured by
truncating a sealed file to 20 bytes: the same code comes back for an encrypted file cut
off mid-header ("the file ends before its header") as for a plain one ("does not begin
with the magic bytes"). So it sent someone with a damaged backup away satisfied.

`row_count_mismatch` said "Fewer rows arrived than the manifest promised". The source
compares `loaded != expected_rows` and reports both figures; it never establishes a
direction.

None of this is visible to key parity, to a type checker or to any test that asserts on
a code: all three sentences existed, in both languages, and said the wrong thing. A
sentence is a claim about behaviour and has to be read against the behaviour.

## A pinned column, and a border that collapse throws away

`DataTable` sets `white-space: nowrap` on every cell inside `overflow-x: auto`. A
46-character backup filename therefore made the table 815 px wide inside a 702 px panel,
and the *action* column — the only way to restore, which is the only way to undo a
restore — was what went off screen. Measured at 768 px: the button ran from x=747 to
x=836 against a 768 px viewport, with no scrollbar visible. A width the project reviews
at, a feature reviewed at 1366 only.

Pinning it with `position: sticky; right: 0` works, but `border-left` on that cell is
never painted: `border-collapse: collapse` gives the collapsed border to the table, and
the table is what scrolls. The column had no edge and the cell beneath it was cut
mid-word, which reads as a rendering fault. A `::before` hairline belongs to the cell and
survives.

## The undo looked like everything else in the folder

The copy written before a restore was named `open-garmin-insights-YYYYMMDD-HHMM`, the
same pattern as every manual backup. It is named once on screen, and the Reload the same
panel offers takes that line away. So a person who restored the wrong file, reloaded, and
came back tomorrow had a list of identical-looking names and no way to tell which one
held their data. The name now ends `-before-restore`. Nothing parses these names; they
exist for the person reading them, which is exactly why one of them has to say what it is.

## A browser test that passed alone and broke in company

Two new tests in `ui_backup.robot` were green run on their own and red in the suite,
for the same reason twice: the suite shares one backup folder across its tests and
never clears it.

The first picked a row with `tr:has-text("Encrypted")`. Playwright's `has-text` is a
case-insensitive **substring**, so it matches every `Not encrypted` row as well; with
one backup in the folder it matched one element, with five it matched five and
Playwright refused to click. Pick the row by the filename the test itself just wrote.

The second asserted that the first upload of a file is *not* reported as a rename.
`A Backup Of An Empty Database` names its file by the minute, so by the time the test
ran an earlier test had already written that name and the first upload was itself a
rename — the precondition was false and the test was asserting a lie about a true
screen. Copy the file to a name this test owns.

A browser test run alone is run in a world that does not exist. Both of these were
written and proved red-then-green in isolation, which proved only that the assertion
was live.

## A browser wait on a state the screen never settles in

`Going Back To The List Moves Focus Too` opened an activity and waited for
`locator('table')` to be **detached** before pressing Back. The activity detail has a
laps table of its own, so "no table exists" is a moment between two mounts, not a
state. It held on this machine and timed out on a CI runner after resolving to a
visible table 44 times.

The assertion the test wanted was "the detail screen is open". Waiting for something
to be *gone* says nothing about what arrived; wait for the thing that proves the step
happened.

## One `try` around two files, and the wrong one assumed to be broken

`_should_promote` read the creation time of `latest` and of `last-week` inside a single
`try`, and its `except BackupError` concluded that `last-week` was the unreadable one
and promoted. If `latest` was the damaged file instead — a half-synced download is the
obvious way — the good week-old backup was deleted to make room for a corrupt file.
The user would have had two files in the folder and no backup.

The two are read separately now, because what to do depends on *which* failed: an
unreadable `latest` is never promoted, only overwritten; an unreadable `last-week` is
replaced. The lesson is narrower than "catch exceptions precisely": an `except` that
spans two operations has to say which one it is handling, and if it cannot, it is
handling the wrong one some of the time.

Found by review, before it shipped. Nine rotation tests passed over it.

## "It cannot be tested from outside" was wrong twice over

The verify-before-promote order in `rotate_cloud_backup` was first recorded as an
untestable branch: nothing the application does makes a file it has just written fail
its own verification. That was true and beside the point. **The thing to simulate was
the disk, not the code** — run the real `write_backup`, flip a byte of the file it
produced, and the real `verify_backup` then fails on a really damaged file, which is
what a bad sector or a half-synced download looks like.

The project's own testing rules listed this case by name, which is the signal that
"cannot be tested" deserved another minute of thought. Deleting the `verify_backup`
call had left all seven tests green, measured; with the test it is red, and so is
moving verification after the renames.

## Two ways of matching a folder name, both of which make the detection useless

Measured, both of them, by replacing the matcher and watching the suite:

- **`lowered_name in lowered`** instead of an exact comparison. `~/Dropbox-old`
  contains `dropbox`, and so does any path with a `dropbox` component above it. A
  detection that answers yes for everything is not cautious, it is broken, and it
  would force a password on every user while proving nothing.
- **`str(path).startswith(str(root))`** instead of comparing resolved paths.
  `~/Dropbox-old` starts with `~/Dropbox` as a string, so the same folder is wrongly
  swallowed — and it costs the symlink case, which is a real one: a link into a
  synchronised folder is still a file the client uploads.

Both make *A Folder Beside One Of Them Is Not Inside It* red, which is why that test
exists; the others stay green under either, so it is the only one that catches them.
The rule is an exact match plus a `"<name> - "` prefix, which is the one real
variation — `OneDrive - Contoso` is what a work account produces.

A separate test caught the opposite mistake: `OneDrive` was in the
environment-variable table and nowhere else, so a work account's folder went
unrecognised unless the variable was set, and a launcher that does not pass the
session's environment through leaves it unset.

## A test that reads the environment is testing the machine it runs on

`cloud.robot` redirected `HOME` and put back what it changed, which looked like
enough. It was not: the detection also reads `OneDrive`, `OneDriveConsumer`,
`OneDriveCommercial`, `LOCALAPPDATA` and `APPDATA`, and those were left as the host
had them. On a machine with real OneDrive installed, *An Ordinary Folder Is Not
Mirrored By Anything* would have been passing because the real OneDrive folder
happens to be somewhere else — the machine being right, not the code.

Measured with `OneDrive=/tmp`, which is where the throwaway home is built: **six of
the eight tests fail** without the clearing and all eight pass with it. A setup that
restores what it touched is not the same as one that owns everything the code reads.

## A refusal inside `main()` is not red-proved the way the others are

Removing the start-up refusal does not make an in-process test fail: `main()` carries
on to `uvicorn.run` and blocks, so the test would hang rather than report anything,
and a hang is not evidence either way.

So the test launches the real command as a subprocess with a timeout and *reports*
`still_running` instead of asserting on it. Measured both ways: with the check the
process exits 2 in under a second; with it deleted the keyword kills it and the test
says "the application started and served from a folder a sync client mirrors", which
names the defect rather than the timeout.

## The endpoint was guarded and the two automatic copies were not

`POST /api/backup` refuses an unencrypted write into a synchronised folder, and that
felt like the rule being enforced. It is not: the copy taken before a restore and the
copy taken before a migration both call `write_backup` directly against
`settings.resolved_backup_dir`, so neither passes the guard. The migration copy has
no password available at all — it runs at start-up with nobody present to type one.

Guarding the endpoint a user clicks is the easy half. The copies the application
writes on its own behalf are the ones nobody is watching when they go wrong.

## Counting files in the data directory measures the other suites

*A Migration's Backup Is Not Written Into A Folder That Uploads It* asserted that
exactly one file was in the fallback folder, and failed: there were two. The second
was a `before-restore` copy left by `backup.robot`, because **every suite shares one
redirected data directory** and the automatic copies now land there.

The assertion was wrong, not the code. It was changed to list the folder before and
after and assert on what *appeared*, which is what the test was always about.
Clearing the folder would have been the other option and a worse one: it makes one
suite reach into a folder the others are using.

The general shape: a test that counts what is in a shared folder is testing every
suite that ran before it, in whatever order the runner chose.

## Both halves of a conditional need their own red

`automatic_copy_target` moves an unencrypted copy out of a synchronised folder and
leaves an encrypted one alone. Disabling the relocation proves the first half, and
leaves the second half passing — it asserts an absence, so it passes when nothing
moves at all. Making the relocation unconditional is what proves the second, and it
goes red with "an encrypted undo was moved out of the folder the user looks in".

Four runs for two behaviours. A test that asserts something did *not* happen is
green both when the code is right and when the feature is missing entirely.

## The screenshot pass is where the interface's lies are found

Three defects shipped past `svelte-check`, eslint, 44 unit tests and a passing browser
test, and all three were visible in the first screenshot:

- A whole sentence rendered in the uppercase caption style, filling the line in small
  capitals.
- A password field labelled "optional", with a hint offering to leave it empty,
  directly under a sentence saying a password was required and above a button that was
  disabled.
- Two fields in a row sizing to their own contents, so the pair mismatched when it
  wrapped at 768 px.

Every one is a thing the interface *said*, and no assertion was ever going to catch it,
because each test asserts what it already expects to be there. The process rule — take
light, dark, `en`, `pl`, 1366 and 768 after each screen, and look at them — is not
ceremony.

All three now have assertions in `ui_backup.robot`: the label and the hint, a computed
`text-transform` of `none` on the sentence, and the **two field widths matching** at
768 px — red at `[520, 197]`, green at `[343, 343]`. The last two were added a commit
later, because the first version of this entry claimed all three were covered when only
two were. A computed style and an element's width are both assertable, and "a screenshot
caught it" is not a reason to leave them unasserted.

The width assertion was wrong twice before it was right, and both ways are worth knowing.
It first measured `.controls .field`, which on the Data screen matches **four** fields
across two panels, so it compared controls that have no reason to match. It then guarded
on the pair having wrapped onto two rows — backwards, because it is the *missing* rule
that makes them wrap: with the rule they share one row. A guard on a symptom of the bug
passes only while the bug is there.

## Moving a file is half a fix; the other half is looking for it there

The copy taken before a restore was moved out of a mirrored backup folder so a sync
client could not upload it. Every endpoint still resolved a filename inside the
configured folder alone, so the moved file was listed nowhere, `POST
/api/backup/inspect` answered **404 `no_such_backup`**, and both user guides said "you
can still restore from it". The application had written somebody's only undo to a place
it would not itself look.

A review caught it; measuring confirmed it — inspect by name returned 404 and the undo
was not in the listing. The fix is an allow-list of exactly two folders resolved
everywhere a backup is named, with the folder shown per row.

Two things follow that are easy to miss:

- **Two folders read as one list can hold one name, and `avoid` alone does not stop
  it.** `unique_path` promises uniqueness within a folder, so a writer could take a name
  already used in the other one. Passing the other folder as `avoid` was the first fix —
  and it was applied to three of the four writers, missing `POST /api/backup`, which the
  next screenshot caught: two rows, one name, one Encrypted at 8.3 kB and one not at
  7.9 kB. Worse, `avoid` cannot be complete in principle: **the configured folder is
  written by a sync client**, which can drop a file there under a name the fallback is
  using. So the reading end is told which is meant — `elsewhere` on inspect and restore,
  taken from the row — and the writing end avoids collisions it can. One rule without
  the other leaves a row that restores the wrong file.
- **A helper that is cheap to call and loud when called gets called in a loop.** The
  folder resolution logs which folder it chose, and the lookup path calls it on every
  request: one page load wrote seven identical INFO lines. It takes `announce=False`
  now.

## A mark on every row answers nothing

The backup list marks rows kept in the other folder. A screenshot showed all
twenty-five rows carrying the mark, because the configured folder was empty — which is
not a test artefact but the ordinary state of a Windows user whose Documents have always
been in OneDrive: every undo went to the other folder and an unencrypted backup into the
mirrored one is refused. The per-row mark answers "which ones", and that is a question
only when the answer is "some". It is drawn only when the list is mixed, and a sentence
written for the other case says it once instead.

The assumption that failed was "the few rows that differ". Nothing measured it; it was
how the feature had been pictured. The screenshot pass is where that kind of assumption
is caught, which is the entry above this one.

## A marker file under the shared data directory silenced its own test

Every suite shares one `OGI_DATA_DIR`, and the newer-backup offer keeps its state in a
file there: `backup-seen.json`, one timestamp saying how new a backup has to be before it
is worth mentioning. An earlier run had left a **future** timestamp in it, so the feature
correctly concluded that nothing in the folder was newer and said nothing — and the test
written to prove the feature works passed anyway, because it asserted that no offer
appears after the application writes its own backup. The red-proof then "failed" exactly
as expected with the behaviour removed, which looked like the proof working and was
really the marker suppressing both runs.

What it cost: the suite could not fail. A test whose subject is switched off agrees with
every mutation. Both tests now call `Forget Which Backups Have Been Seen` in setup, and
the one that must see an offer asserts that it **appears**, not only that it goes away.

The general shape, already recorded twice above and load-bearing a third time: shared
state between suites is not only a source of flaky counts, it can disable a feature
wholesale. Anything stored outside the database still lives in the shared directory.

## A screenshot taken during the theme transition is not evidence

A dark-mode shot of the new notice appeared to show an unreadable button: pale text on a
pale fill. Reading the computed colours instead gave `rgb(233,235,239)` on
`rgb(26,29,35)`, which is correct and passes AA comfortably. The shot had been taken
immediately after the theme toggle, inside the 150 ms transition the design rules allow,
so the button was still on its light fill while the page behind it had already turned.

The rule that follows: a suspected contrast problem is checked by reading
`getComputedStyle`, not by looking harder at the image, and any script that toggles the
theme settles before it shoots. Fixing the image was a one-line `Sleep`; believing the
image would have meant redesigning a component that was already right.

## The frontend build deletes the files the interface suite is serving

A full run came back 336 of 337, with one interface test timing out after 20 seconds
waiting for the navigation to appear. Re-run alone it passed, which is the point at
which "flaky" becomes the tempting answer and the wrong one.

The times say otherwise. The test began at 15:59:52.70; `src/open_garmin_insights/static/index.html`
was written at 15:59:53.18, half a second later. `vite.config.ts` builds **into that
directory with `emptyOutDir: true`**, and the interface suites serve the application out
of it. The gates had been started in parallel with the suite to save time, so the build
emptied the directory the browser was loading from: the hashed asset the page asked for
no longer existed, the application never mounted, and the navigation never appeared.

Nothing was wrong with the test or the feature. **`npm run build` and the interface
suites cannot run at the same time**, because one of them owns that directory while the
other reads it. Running the gates concurrently with the suite is otherwise fine, and the
backend suites do not care; it is the build alone that collides, and only with the
suites that drive a browser.

The reason to write this down rather than shrug: the failure is intermittent by nature,
it points at the wrong component, and the obvious reading — "the browser was slow under
load" — is plausible, unfalsifiable and false. Two timestamps settled it in a minute.

## One watermark cannot mean both "I wrote this" and "I have seen everything older"

The offer of a backup found in the folder kept a single forward-only timestamp,
advanced by every write and by every dismissal. It passed its four tests, and it was
wrong in a way none of them could see.

Measured before it was committed: a backup that had arrived from another computer an
hour earlier, and had **never been dismissed**, stopped being offered the moment this
computer wrote a backup of its own. Advancing the mark to the time of our write silences
every older file, and an arrival can easily be older than our newest backup without
having been seen. A second measurement found the same hole from the other side: only the
folder's **newest file** was ever considered, so a backup written here sitting on top of
an arrival hid it regardless of the mark.

What makes it more than untidy is the flow the user guide itself prescribes. A backup
from a newer build is reported with "update first, then come back". The update brings a
migration. The migration writes a safety copy of its own, without being asked. The mark
jumps to now, and the file the user was explicitly told to return for is gone — from the
notice, silently, with no error anywhere. The application would have broken its own
promise through a write the user never requested.

The fix is to stop conflating the two: `backup-seen.json` now records
`dismissed_through`, which the user moves, and `written`, the creation times of the
backups this installation made, pruned past the dismissal mark and capped. The folder is
walked newest first, skipping our own. The general lesson is the one the name gives away
— a watermark answers "everything before this point", so using it to answer "this
particular thing" silences a whole class of cases, and only the ones nobody tested.

## A notice computed once at start-up has to be refreshed where its answer changes

`/api/meta` must not scan a folder — it is on the path to the first paint of every
screen — so the offer is computed at start-up and held in application state. The
dismissal endpoint cleared that state; the restore endpoint did not. Measured through
the API: restoring the very backup that had been offered left the offer standing, so the
application went on inviting the user to restore the file they had just restored, for
the rest of the session.

Both now **recompute** rather than clear, because a folder can hold more than one backup
from elsewhere and clearing swallows the next one. Caching an answer at start-up is a
fair trade for a fast first paint; the price is that every place the answer can change
has to say so, and missing one of them is invisible until somebody drives the real flow.

## A test keyring backend is discovered by the library and ends up in the real one

The keyring suite installs backends of its own — one that works in memory, one that reports
itself locked — and put the platform's choice back afterwards by asking `keyring` to rediscover
it: clear the override, call `get_all_keyring()`, take the highest priority.

That does not restore anything. `get_all_keyring()` finds **every subclass of
`KeyringBackend`**, and the suite's own classes are subclasses, so it found them too. Worse, the
`ChainerBackend` it then assembles chains the viable backends and reports a priority of 10 —
higher than SecretService's 5 — so "restore" installed a chainer **with a locked test backend
inside it**. Measured on a desktop whose real keyring was unlocked: after the restore,
`get_keyring()` was `ChainerBackend` and a read reported `locked`.

Two further things were measured before settling it. Giving the test backends a `priority`
property that raises `RuntimeError` does **not** hide them from discovery in this version. And
reading an account under a service name that was never used returns `None` cleanly on
SecretService, so a harmless read is a valid liveness probe — the earlier `locked` answer had
been the polluted chainer, not the platform.

The fix is not to rediscover: capture the backend object at module import, before the test
classes exist, and put that exact object back.

What it cost beyond the wrong restore: a platform probe added to measure what Windows
Credential Manager does — the one thing this project cannot test locally — reported `ready` from
both CI platforms and that reading was **worthless**, because it was describing a chainer the
test library had built. A measurement taken through a broken fixture is not a measurement, and it
is more dangerous than no measurement, because it looks like one.

## A state reset at the top of a loop is a state the user never sees

The backup schedule reports what it is doing so the Data screen can say it out loud. When it
cannot run — a mirrored folder and no password stored in the keyring — it set
`needs_password`, then waited for the next attempt, and the next pass round the loop set
`waiting` again.

Arithmetically that state is correct for all but a moment. Practically it is never true when
anybody looks: the schedule spends a day waiting and a few microseconds reporting, and the screen
reads the status at first paint. The user would have seen a schedule that looks healthy and never
runs, with nothing anywhere saying why.

The test caught it, which is the only reason it is a footnote rather than a bug report: the
assertion was on the state after several wakeups, not on the state in the instant after the
attempt. Had it asserted immediately after one attempt it would have passed and proved nothing.

The rule now is that **a state which tells the user something is wrong survives the wait**, and
only a run that worked clears it. The general shape is worth remembering: a status field written
every pass round a loop reports the loop's most common moment, not its most important one.

## A background task that captures the settings object never sees a change

`scheduled_backups(database, running.state.settings, ...)` looked right and was
wrong: `set_settings` replaces the object, so the task kept the one from
start-up. Turning the schedule off left it writing every night, turning it on did
nothing until restart, a new backup folder was ignored, and storing the password a
blocked schedule was waiting for changed nothing for up to a week.

Pass a **getter**, not the object, to anything that outlives a request — and when
the task may be asleep for a week, give it a way to be woken. `off` runs no task,
so the hook has to be able to *start* one, not only wake one.

## A retry interval is not a grace period, and reusing one as the other is a busy loop

The schedule took its next-attempt time from "a backup is owed now, so wait out
the grace period". After a failure that is still true, for ever: measured on a
fresh install whose every write failed, it asked for twenty seconds five times
running — an export attempt three times a minute against a folder that has gone
away. A failure has to set its own next attempt.

## Deleting by name needs two tests, not one

Keep-last-N checked that this installation wrote a file, against the list in
`backup-seen.json`, and that its name was a plain timestamp. Both are true of a
backup **the user made by hand**, so `keep=1` deleted one — while the ADR, the
changelog and the user guide all promised that only scheduled copies are removed.
Whatever a delete is keyed on, write down what else matches that key.

## Cancelling a task does not stop the thread it was awaiting

`asyncio.to_thread` hands back a future. Cancelling the task that awaits it raises
in the task and returns at once, while the thread carries on. "Cancellation is
awaited on shutdown" was therefore a claim about a thread nobody was waiting for,
and a scheduled export running at exit would still have been writing into a folder
a sync client watches. Hold the future separately and await **that**.

A test of this is easy to write and easy to get wrong: the first version of ours
spent the whole test in the schedule's twenty-second grace sleep, so no export
ever started and the test passed while proving nothing. It now asserts that the
export started before it asserts anything about stopping.

## A cache of "what the folder holds" goes stale when something else writes to the folder

`/api/meta` serves `arrived`, the offer of a backup from another computer, worked
out at start-up and recomputed after a restore and after a dismissal — but not
after a scheduled run. The rotation promoted the foreign `…-latest` to
`…-last-week` and wrote its own `latest`, so the offer went on naming a file that
by then held this computer's data. Every writer to the folder has to refresh it,
not only the ones that obviously concern it.

## A wake-up is not a due time

The settings getter fixed one defect and introduced another. `_wait` raced the
sleep against a wake event and returned nothing, so the loop could not tell why it
had woken and fell straight through to the write. `set_settings` is called for
**any** settings change, so switching the interface to Polish took a backup —
burning a keep-last-N slot, or rewriting `latest` in a folder a sync client
uploads.

Whatever wakes a loop early has to say so. And narrow what wakes it: a change to a
setting the loop does not read is no reason to run a pass at all.

## One measurement is one arrangement

"The foreign backup survives under the other name" was measured with a foreign
`…-latest` and no `…-last-week`, which is precisely the case where step 3 of the
rotation promotes rather than overwrites. With **both** files foreign — what a
second computer that has been running a while leaves — the first scheduled run
destroys their newest backup.

An ADR was written on the first measurement and had to be reversed. Before a
measurement settles a decision, ask which of the inputs it happened to pick, and
measure the arrangement the code will actually meet.

## Two exception types are the two somebody thought of

`except BackupError` and `except OSError` covered the failures the author had in
mind. A `ValueError` from a library two levels down ended the task: the state
stayed on `running` for ever and `stop()` re-raised it at shutdown, so the user
would have seen a schedule claiming to write a backup that never wrote another.
A long-lived task needs a catch-all that reports and backs off.

## Reverting a mutation with `git checkout` reverts to HEAD, not to your work

A red proof was reverted with `git checkout src/.../deps.py`, which threw away the
uncommitted fix along with the mutation. Keep a copy of the file before mutating
it, and restore from that copy.


## The suites leaked a temporary directory per test, and a quota stopped the run

Every keyword library called `tempfile.mkdtemp` and only two of eight ever removed
what they made. On 2026-12-20 `/tmp` held **3592 `ogi-*` directories and 12.8 GB**.

`/tmp` here is a 16 GB `tmpfs` mounted with `usrquota`, so the failure did not look
like a full disk: `df` reported 3.1 GB free while every write failed with `EDQUOT`.
Commands returned nothing at all, because the harness could not write their output.

What it cost: a full suite run was killed mid-write, and its own `output.xml` ended
in a mismatched tag. The fragment that survived showed four backup tests failing.
Re-run on a clean `/tmp` against the same tree, **all four passed** — the failures
were the quota, not the code. Measured per run before the fix: **159 directories and
679 MB**, so roughly nineteen runs exhausted the quota.

- Prefer one root per run over per-test cleanup. The fix is
  `tests/libraries/ogi_temp.py`; see `docs/dev/testing.md`.
- A test fixture that writes to disk must say who removes it, or nothing does.
- When commands start returning empty output, check the quota before the code:
  `df -i`, `findmnt -no OPTIONS /tmp`, and whether a write of a few MB succeeds.
- Suspect the environment before a regression when a failure set is all one suite's
  disk-writing tests. Isolate them on a clean machine before reading the diff.

## A scratchpad copy silently became a different file

Copying files to a scratchpad with `cp "$f" "$dir/$(basename $f)"` collapsed
`src/open_garmin_insights/backup.py` and `src/open_garmin_insights/api/backup.py`
onto one name. The survivor was the 15 KB API router; the 52 KB core module it had
replaced was gone, under a name that still read `backup.py`.

Nothing warned. Restoring "backup.py" after a mutation would have overwritten the
core module with a router, and the next run would have failed somewhere unrelated to
the change being tested — the same failure mode as restoring a stale copy.

- Copy by a name that carries the path, not `basename`, when two files can share one.
- `cmp -s` each copy against its source before relying on it to restore anything.

## A rejected body put the password in the log

The validation handler in `app.py` replaced pydantic's `detail` with `{"code": "invalid"}`,
so the **answer** never echoed anything. It then logged `exc.errors()` whole, and a
pydantic error carries `input`: the value it rejected.

What `input` holds depends on the mistake, and every shape leaks something different:

| the mistake | what `input` holds |
|---|---|
| a required field is missing | **the whole body**, every other field included |
| a field has the wrong type | that value on its own |
| the body is not an object | the body |
| a field violates `min_length` | that value on its own |

`BackupInspectRequest` and `RestoreRequest` both carry `password` beside a **required**
`filename`, so a request that forgot the filename wrote the backup password into the log in
clear. Hard constraint 7 says secrets never reach the logs, and the Windows build has no
console window, so the log file is the only place a user can read anything.

- Log an error's **kind and location**, never its value. `msg` goes too: it is generated
  from the rule, and a custom validator may quote the value inside it.
- **A password field must never carry `min_length`.** Check the length in the handler and
  return the code that already exists, `password_too_short` from `crypto.check_password`.
- **A field whose absence is an error must not sit in a model beside a secret.** Give it a
  default and refuse it in the handler, as `acknowledged` already does.
- Check the log and the answer separately. Here one was safe and the other was not, and a
  test that read only the response body would have passed throughout.

## An interface suite reaches the real keyring, and nothing warns you

Suites that drive the application in this process can replace `secret_store`
with a recorder, and `backup.robot` does. `ui_schedule.robot` cannot: it starts
the application as a **separate process**, which resolves `keyring` for itself.

Measured on the machine this was written on: that resolves to a live
SecretService wallet. A test that clicked "remember this password" would have
written a test password into the developer's own keyring and left it there, and
nothing in the test output would have said so — the test would simply pass.

The fix is `OgiProcess._isolate_the_keyring`, which sets keyring's own
`PYTHON_KEYRING_BACKEND` and a file under the run's temporary root, on **every**
process it launches. Add a launcher and it must call that helper.

Two traps inside the fix:

- **Do not red-proof the isolation by unsetting the variable.** The proof would
  consist of writing into the real wallet. Point it at
  `keyring.backends.fail.Keyring` instead.
- **The test backend must not default its file path.** A default would let a
  misconfigured suite store secrets somewhere nobody chose; it raises instead.

## A sticky status is correct, and reading it blindly is not

`schedule.py` keeps `status.code` across a wait on purpose: a schedule blocked
for want of a password spends a day waiting and a moment reporting, so clearing
it each pass would mean the Data screen almost never showed the reason.

The consequence, measured against the running application: while a backup is
being written the state is `running` and `code` is **still** the code of the
problem that was just fixed. A screen that rendered `code` whenever it was
present said "the scheduled backup needs a password" over an encrypted backup
in progress. `scheduleProblem` in `api.ts` reads the code only for the states
that are genuinely blocked.

The same measurement produced a second fact worth keeping. Storing the password
wakes the schedule, but the schedule notices at its **next attempt**, about
twenty seconds later for one that has never run. A first measurement that
waited seven seconds concluded the wake did not work at all and nearly bought a
"fix" to a module that was already correct — the existing
`Storing The Password And Waking It` test had proved it. Measure past the
grace period before believing a schedule is stuck.

## "Not ready yet" is not "busy", and one dialog prop for both locks Cancel

`ConfirmDialog` disables its buttons on `busy`, Cancel included, which is right:
while something is in flight neither button should start a second one.

`SchedulePanel` passed `busy={saving || !usable}` — "a valid password has not
been typed yet" expressed as busy. So until the user typed a password that
passed validation, **Cancel was disabled**, and the only way out of the dialog
was Escape.

Every test in `ui_schedule.robot` cancelled with Escape, so all of them passed.
A keyboard user was fine and a mouse user was trapped in a dialog asking for a
password they may have opened by mistake. The fix is a separate
`confirmDisabled` prop; the test that now covers it clicks Cancel.

The general shape: when one flag drives two controls, check what it means for
the control you were not thinking about.

## `OgiProcess` has TEST scope, so a test that starts a process must stop it

`ROBOT_LIBRARY_SCOPE = "TEST"` gives every test its own instance. Two
consequences bit in one session:

- A test that calls a `Start The Application …` keyword gets a *different*
  instance from the one the suite setup used, so the **suite teardown stops the
  wrong process** and the one the test started is left running. Three servers
  were found still listening after a few suite runs. A test that starts its own
  process needs `[Teardown]    Stop The Application Process`.
- `Read Stored Settings` returns `{}` in such a test, because the per-test
  instance knows no data directory. Read the file through a suite variable
  instead.

`pgrep -af no-browser` after a run is the check.

## `visibility: hidden` does not stop the printer: the layout is what paginates

The printable reminder was built by hiding `body` and revealing the dialog's
subtree. Every check passed — under print media the reminder was visible, the
Data screen was not, and the dialog's own buttons were gone — and the printout
was **three sheets**: the reminder, then two blank ones. Hidden content keeps
its layout, and the printer paginates the layout rather than what is visible.

Clipping it away does not help either. `overflow: hidden` on the application's
root and then on `html` were both tried, and both left the page count exactly
where it was: the print layout paginates what is laid out. Only `display: none`
removes the pages, and that removes a modal `<dialog>` nested inside the hidden
subtree along with them — the top layer changes where a dialog is *painted*, not
whether an ancestor's `display: none` applies to it. So the dialog has to be
moved out to `<body>` first.

Three things made this invisible for a whole commit:

- **A screenshot cannot see a printout.** The one taken to document the print
  output was a blank image, which was read as a quirk of the harness rather than
  as the evidence it was. Save a PDF and read it.
- **A PDF is rendered in whatever media the page is pinned to.** Saving it after
  `Emulate Media media=screen` prints the ordinary screen, which looks like the
  print rules failing when it is the test that is wrong.
- **A viewport screenshot of a panel below the fold is a picture of the top of
  the page.** Two state shots recorded the export panel instead of the schedule
  and were filed as evidence of states nobody had looked at. Pass a selector.

## Saving the *running* settings makes every one-off flag permanent

`PUT /api/settings` wrote `save_settings(settings.with_values(**changes))`, where
`settings` is the object the application is running on. That object is the stored
settings **plus the command line**: `--offline`, `--port`, `--no-browser`, and the
free port the application picked for itself when the chosen one was busy.

Measured, not supposed: started with `--offline --port 9999 --no-browser` and sent
nothing but `{"language": "pl"}`, the file came back holding `offline: true` and
`port: 9999`. A user who tried offline mode once and then changed the language
would have had no way back to online but to find and edit a JSON file.

`startup.robot` already had a test named for this invariant, and it passed
throughout: it only looked at the file **after start-up**, where nothing had been
saved yet. The commit that put a language control at the top of every window is
what made a save reachable from everywhere, and the test did not notice because
nothing in it ever saved.

Write the changed fields onto **what is on disk** — `load_settings().with_values(**changes)` —
and keep the running object for the response and for `app.state`, so a flag stays
in force for the run it was given in and is forgotten afterwards. A setting the
user really changed is a change like any other and is saved.

## A setting that reaches the server leaks between the tests of one suite

One application serves a whole interface suite, so anything a test stores is still
stored for the next one. That was harmless while the language and the unit system
lived in `localStorage` alone: every test opens a fresh browser context, and a
fresh context has none.

The moment choosing either began to reach the server, a test that took a Polish
screenshot left the application in Polish, and the next test read Polish back from
`/api/meta` and failed against its English locators. **46 tests across five
suites**, none of them touched by the change that broke them, and the failures
look nothing like their cause: a timeout waiting for an English section, a
`437 yd != 400 m`, a dialog whose Cancel button "was disabled".

The shape of the failure is the clue: in `ui_activities.robot` every test from the
one after "Choosing Imperial" onwards was red, and everything before it green.

`tests/robot/interface.resource` puts the two settings back **before** each test
rather than after it, so a test that fails halfway cannot poison the rest. It is
`GLOBAL`-scoped (`OgiInterface`) because `OgiProcess` is `TEST`-scoped: the
instance a test holds is not the one the suite setup started the application with
and knows no port.

## A test must not find an element by a word that gets translated

`Open The Application` in `ui_activities.robot` waited for
`nav[aria-label="Main"]`. The label is `t('nav.label')`: **`Main` in English and
`Menu główne` in Polish**. The selector therefore only ever matched an English
interface, and nobody noticed, because a fresh browser context discarded the
Polish chosen by the iteration before it.

Once the language reached the server, the fresh context read Polish back from
`/api/meta` and the fourth iteration of the screenshot loop sat waiting twenty
seconds for an English word. The failure says `waiting for locator(...) to be
visible`, which reads like a slow page; the failure screenshot the Browser
library saves is what showed the page rendered perfectly, in Polish. **Look at
that screenshot before theorising.**

The hook is `data-testid`, as everywhere else in this interface. An `aria-label`
is written for a person using a screen reader, in their language, and is the one
attribute on an element guaranteed to change when the interface does.

## `httpx.InvalidURL` is not an `httpx.HTTPError`

`discover_models` caught `httpx.TimeoutException`, then `httpx.HTTPError` as the
catch-all, on the assumption that the second covers everything the library can
raise about a request. It does not: `httpx.InvalidURL` derives from `Exception`
directly. Checked rather than assumed —
`issubclass(httpx.InvalidURL, httpx.HTTPError)` is `False`, while
`issubclass(httpx.UnsupportedProtocol, httpx.HTTPError)` is `True`.

So `http://127.0.0.1:abc` and `http://[::1` escaped every `except` and arrived at
the client as **HTTP 500**: a crash report, for a letter typed in a port. Build
the URL inside the `try`, or catch `InvalidURL` by name, and give it a code of
its own. "Something went wrong" and "that is not an address" send a user to very
different places.

## An address written without a scheme parses with no host at all

`httpx.URL("127.0.0.1:11434")` gives scheme `''`, host `''`, and the whole string
as the path. `httpx.URL("localhost:11434")` gives scheme `localhost` and host
`''`. Both measured.

The offline guard asks whether the host is a loopback address. With no host there
is nothing to recognise, so offline mode refused a local model with
`llm_offline_blocked` — telling someone who had typed a loopback address to use a
loopback address. A code can be perfectly consistent and still say something
false.

Assume `http://` when there is no `://`, as a browser does with the same text,
and only then ask about the host.

## `llm_base_url` is stored exactly as it was typed

The settings file may therefore hold `127.0.0.1:11434` with no scheme. It is
validated on the way in — `PUT /api/settings` runs the same `models_url` as
discovery and refuses with `llm_not_an_address` — but validation does not rewrite
it, because a stored setting that differs from what the user typed is its own
confusion.

**Whoever builds the assistant must normalise it before use** and must never hand
the raw string to `httpx` or to an OpenAI-compatible SDK. Pass it through
`models_url`, or apply the same rule, or the offline guard will see an empty host
again and refuse a model running on the same computer.

## A save that writes the server's answer back into the field fights the typist

`saveModel` set `endpoint = settings.llm_base_url` after a successful `PUT`, on
the reasoning that the field should show what was stored. It showed it, and it
also reverted anything typed while the request was in flight: clearing the
address immediately after saving left the old address in the field and the Save
button disabled for good, because the component now believed nothing had changed.

Measured on a local server, where the window is milliseconds — which is exactly
why it reads as a mystery rather than a race. The server stores these fields as
typed, so the answer only ever repeats what was sent, and writing it back buys
nothing. Compare with `.trim()` instead, and leave the field alone.

**The backup panel in the same screen still does this**, with
`backupDir = settings.backup_dir` and `backupKeep = String(settings.backup_keep)`.
Same shape, same reproduction: press Save and keep typing.

## A port just released is usually the next port handed out

`an_address_nothing_is_listening_on` binds port 0, reads the port and closes the
socket. Called twice in a row it returned **the same address both times**, so a
test that needed two different silent addresses typed the address it had already
saved — and then failed on a Save button that was correctly disabled, because
nothing had changed.

The failure blames the button. Keep every port handed out and skip it.

## An exact assertion against a wall-clock interval passes until the runner is busy

`A Due Backup Is Written, And Then It Sleeps A Whole Day` asserted the sleep was
`86400` exactly. The schedule sleeps `due - now()`, so every second the pass
itself takes comes off the sleep. On an idle Linux runner the whole pass is
sub-second and the assertion holds; **CI measured 86398 on windows-latest with
Python 3.12**, on a commit that changed nothing in the schedule. The same job on
3.13, in the same run, passed.

Three other assertions in that suite had the same shape. They assert a range now,
through `A Sleep Of About A Day`: within a minute of a day, and never more than a
day. The claim being made is "a day, not a poll", and anything polling asks for
seconds, so a minute of slack costs the test nothing — proved by mutating the
schedule to wake every minute, which turns six tests red.

Note the failure mode. It is not that the test was wrong about the behaviour: it
was wrong about how precisely it could measure it, and that only shows on the
slowest machine in the matrix, usually in somebody else's commit.

## A test whose fixture cannot tell the two implementations apart

`A Row Outside The Window Is Outside Every Window` was written to prove that a
trend's window is counted back from today and not from the newest row. The
mutation that counts from `max(day)` left it **green**: every row in the fixture
ended on today, so the two queries return the same rows. The claim lived in the
documentation and in none of the assertions.

A fixture whose newest row is today can never see that difference. The test that
can is ten days ending two hundred days ago: a 90-day window must find none and a
365-day window all ten.

The general shape: when a mutation that reverts the behaviour leaves the test
green, the fixture is the suspect, not the mutation. Write the fixture in which
the two implementations disagree, or admit in the test's own documentation that
it does not cover the claim.

## A failing test that names Robot's rules instead of the behaviour

`The Three Streams Are Read Independently` read `${body}[daily][day]` straight.
Under the mutation that forces the three streams onto one shared date it failed
correctly — with `Variable '${body}[daily]' is None, which is not subscriptable`.

That names Robot's subscript rules. Somebody reading it in CI learns nothing
about what broke. Check for presence first, with the sentence that says what the
absence means, and the same mutation now reports "the day of 2026-12-18 was
dropped because another stream was further ahead".

## An axis tick is not as wide as uPlot assumes

uPlot's default `space` between x ticks is 50 px, which fits about six characters
of the 11 px mono face. Every x label in this application is longer: `1:23:45` is
seven, and a date is eleven or more.

Measured on the first Recovery screenshot: the dates overlapped into unreadable
mush — `Nov 12, N20214, N20216` — at whatever tick density uPlot chose. The
activity charts had the same defect, less visibly, because a duration is only one
character too wide.

`space: 86` on the x axis, and a trend formats its dates as day and month: the
year is four characters that repeat on every tick. The y axis is 56 px, which
does not fit `7:30:00` either, so a duration on a trend is drawn in hours.

**A screenshot caught all three. No assertion would have**: every testid was
present, every value correct, and the screen was unreadable.

## A figure labelled with a window it was not computed over

The Recovery screen first read `−7.8 bpm over 90 days`. The change is computed
across the measured span — the distance between the first and last day carrying a
value — and forty days of rows in a 90-day window span 39. The label overstated
it by more than twice.

The fix was not in the screen. The field was renamed `change_over_span` and
`span_days` added beside it, so the number arrives carrying what it is a change
across and the screen cannot pick the wrong one. A field named for the thing it
is **not** is an invitation to repeat the mistake downstream.

## A trademark used as a label

`Body Battery` is a registered Garmin trademark and the name of a Garmin feature,
and it was sitting on the Recovery screen as a stat label in both languages — in
Polish capitalised differently, which is itself the tell that it was being treated
as a brand rather than as a word.

Hard constraint 8 forbids Garmin branding in this interface. The label is now
`Energy reserve` / `Zapas energii`; the stored column keeps `body_battery_*`,
which is the field the source provides and which a migration may never rename.

Naming **Garmin Connect** as where the data comes from is a different thing and
stays: it is a factual statement about the source, which the reader needs.

## A chart that contradicts the rule the code enforces

`analytics/recovery.py` refuses to fit a line below seven measured days, the
guide chapters say so in both languages, and the changelog says so. The chart
drew a connected polyline through every sample anyway, in every case, and never
drew the fit at all. Measured afterwards: over five days the line covered **994
of 1052** canvas columns.

Sixteen backend tests and nine browser tests passed throughout. They asserted
the *sentence* beside the chart — "a trend line needs 7 days" — which was
correct, and the figure under it, which was correct. Nobody asserted the
picture, and the picture said the opposite.

The lesson is not "add an assertion". It is that **a refusal stated in words
beside a drawing that ignores it is worse than no refusal**, because the reader
believes the drawing. Where the code declines to make a claim, the drawing has
to decline with it.

## An assertion that was false, written to strengthen a test

Reviewing "Every Metric Reads Its Own Column" I replaced a `Log` with
`Should Be Equal As Integers ${their}[days_with_data] 0` — the other four
metrics must come back empty — because the test's own documentation said that
is what it checked. It failed immediately on untouched code: the sleep seeder
writes `duration_s` **and** `sleep_score` on every night, so "only one metric
was seeded" was never true for that pair.

The documentation had been wrong since the test was written, which is presumably
why it only logged. Two things follow. Emptiness can only be asserted **across
tables**; within one table the *value* is what separates two metrics, and
swapping sleep's duration with its score is caught by `75.0 != 27000.0` and by
nothing else. And a test's prose is not evidence of what it checks — turning its
claims into assertions is how you find out whether they were ever true.

## A Svelte effect that writes what it reads

Keeping the old figures on screen while a new window loads meant asking whether
any had been drawn: `reloading = data !== null`, inside the `$effect` that ends
by writing `data`. In Svelte 5 that read is tracked, so the write re-runs the
effect, which fetches again. **Measured on the shipped commit: 118 requests in
two seconds**, against a budget that says no polling and near-zero idle cost for
both the tab and the server.

Nothing on the screen showed it. The figures were always correct, nothing ever
flickered, and all ten browser tests passed. It took counting
`performance.getEntriesByType('resource')` to see it at all, and that count is
now a test: one request after a load, exactly one more after a window change.

The fix is a plain `let`, not `$state`: a flag the effect may read without
depending on it.

There was a warning sign I misread first. Reverting this fix for a red proof, I
wrote the tracked read *and* `data = null` together; the screen never finished
loading and the test timed out waiting for `recovery-trends`. I filed that as a
bad mutation and moved on. It was the loop, already visible, in a form that
happened to blank the screen as well. **A red proof that fails for an unexpected
reason is evidence about the code, not only about the mutation** — the faithful
revert, which failed cleanly with "the window selector was replaced", hid what
the clumsy one had shown.

## A test that passes only on the day it was written

`One Metric Can Be Asked For On Its Own` seeded twenty days ending on
`FIXED_TODAY` and then asked over HTTP, where the endpoint resolves its own
today from the clock. The two agreed on 21 December 2026 and on no other day.
Moving `FIXED_TODAY` back three days reproduced it: `11 != 14`.

Anything that goes through the application resolves its own today. A fixture for
it ends on the **real** today, not on the constant the in-process tests use, and
the newest day in the answer is worth asserting: a fixture that ends a day early
still reports fourteen days and quietly stops containing today.

## A relationship that holds whether or not the code works

`Today Is The Athlete's Day` asserted `auckland >= utc`. True whenever it runs —
and equally true if `local_today` ignored its time-zone argument altogether,
because then both sides are the same date. The test could not fail.

Zones differ by at most a day, so only a **fixed instant** gives each zone one
right answer. At 23:30 UTC on 21 December, Warsaw and Auckland are both already
on the 22nd and UTC is not. `local_today` takes an optional `now` for this;
mutating it to ignore the zone now fails with `2026-12-21 != 2026-12-22`.

## Saying one true sentence eight times

Each of the three panels and each of the five trend sections carried the same
23-word explanation of where the figures come from. Every copy was correct, no
assertion objected, and the screen read as a malfunction. It came from a rule I
had followed too literally — every empty state names its own cause — applied to
a screen where one cause explains all eight.

The empty states stayed and kept naming their own stream; the explanation moved
to the screen, once, and the test now asserts the **count** is one.

## `bind:value` on `<input type="number">` makes the value a number

Svelte coerces it. `TextField` declared `value?: string`, so the type said string
and the runtime handed over a number the moment anyone typed. On the Nutrition
screen the handlers parsed with `grams.replace(',', '.')`, which on a number
throws a TypeError **out of an async click handler**: an unhandled rejection, not
a console error. The symptom was a button that did nothing at all — no request,
no message, no entry, and `Get Console Log` empty. It took a probe that counted
the POSTs the page had made to see that none had been sent.

The same coercion would spring on Settings' "keep N backups" field, whose dirty
check compares `backupKeep !== String(settings.backup_keep)`: once typing turns
the value into a number, `3 !== "3"` is true for ever and the save button never
goes back to disabled. **That one was never observed** — no commit of
`Settings.svelte` ever used `type="number"`, and the history says so
(`git log -- frontend/src/routes/Settings.svelte` finds no such line in any
version). It is written down as the next place the same coercion would land, not
as something that happened. An earlier version of this entry stated it as
measured; it was not.

`type="number"` is wrong for this application for a second reason, and here the
measurement contradicts what this entry used to claim. It does **not** reject a
decimal comma. Measured in the Chromium this project tests in (HeadlessChrome
159), a Polish `1,5` typed into one comes back as `15` — ten times too large —
while setting the value directly, as a paste does, leaves it empty. In both
cases `validity.valid` is `true`, so nothing marks the field as wrong. Silent
and wrong beats loudly rejected, which is why this is the worse failure of the
two and why it was worth measuring rather than repeating.

`TextField` therefore has **no `number` type**. It has `numeric`, which renders
`type="text" inputmode="decimal"`: the value stays a string, a comma is accepted,
and the numeric keypad still appears on a phone.

## Two component props that look independent and are not

`ProgressBar` takes `figures` (a written-out replacement for the numbers) and
`unit`. The default case needs both. A written-out figure puts the unit between
the numbers — "73.0 / 140 g" — so passing both printed "73.0 / 140 g g" on every
macronutrient row of the diary. No test saw it; a screenshot did.

The fix is in the component, not in the caller: `unit` is printed only when the
component is drawing the numbers itself. Asking every caller to drop a prop it
already passes would leave the trap armed for the next one.

Then the opposite bit, one screenshot later: with `unit` suppressed, a `figures`
string that had been relying on it lost its unit — "Left 1,548" with no `kcal`.
A string that replaces the unit has to carry it.

## A Robot pattern is split on two consecutive spaces

`Get Regexp Matches    ${text}    (\\d[\\d  ]*) kcal    1` never reached the regular
expression engine intact: Robot separates arguments on two or more spaces, so the
character class was cut in half and the engine reported `unterminated character
set at position 3`. Reading a formatted number out of rendered text is a bad idea
anyway — `Intl` writes a non-breaking space for thousands in Polish and a comma
for the decimal mark — so the figure is now read from the progress bar's
`aria-valuenow`, which is the same number in every language.

## One application serves a whole interface suite

`ui_nutrition.robot` starts the application once, so a test that accepts the only
estimate leaves every later test with nothing waiting to be accepted, and a test
that counts today's entries counts whatever the tests before it left. Both failed
exactly that way on the first run. The fixes are to seed more of the state than
one test consumes (three estimates, not one) and to read a count before acting
rather than hard-coding it.

## A test that cannot fail: scaling and recomputing agree

"A new portion is recomputed from the product, not scaled" asserted that 150 g of
a 370 kcal product is 555 kcal. So is 50 g scaled by three. The test passed
against an implementation that scaled the stored figures — found by mutating the
code, not by reading it. The two part company only when the product changes in
between, so the test now corrects the product first.


## A query parameter spelled wrong makes an assertion that cannot fail

A browser test asserted that a refused product had not been stored anyway, by
asking the application's own search:

```
fetch('/api/food?q=Something')
```

The parameter is `query`, not `q`. An unknown parameter is ignored, `query`
falls back to its empty default, and `search_food` returns `[]` for an empty
query **by design** — an empty search is not an error, it is a search for
nothing. So the assertion read zero whatever the database held, and passed in
every world.

It was caught only by the red proof: with the defect reintroduced the test still
failed, but on the *next* assertion rather than on this one, and that mismatch
is what gave it away. A test that fails for the wrong reason is evidence that
something about it is not what it claims — here, that the first assertion had
never been doing anything.

The lesson is narrower than "check your URLs": **an endpoint whose empty input
is a legitimate, successful, empty answer will absorb a misspelled parameter
without a murmur.** `/api/food` is exactly that. A parameter name is worth
reading off the handler rather than remembering, and a red proof is worth
reading past its first line.

## A day heading that changes before the day's data does

Clicking the diary's back arrow sets the day immediately and fetches it after,
so for one paint the heading reads yesterday's date above today's entries. On
localhost that is a few milliseconds and no user will see it, but a browser test
that waited on the heading and then counted rows read the wrong day's rows and
failed with `4 != 2`.

Tests therefore wait on **something the day's own data brings with it** — here,
the number of entries the seeded day holds — rather than on the heading, which
is optimistic. The interface itself is left as it is: the alternative is to hold
the old date on screen until the new data lands, which trades a flicker nobody
sees for a lag everybody does.

## Restoring a mutated Python file can leave the mutation running

The red-proof loop is: mutate a file, watch the test fail, restore the file,
watch it pass. The restore is a `cp` from a copy taken beforehand, and
`cmp -s` proves the bytes are identical afterwards. That is not enough.

CPython decides whether a cached `.pyc` is stale by comparing the source's
**modification time and size** against the pair recorded in the cache. A
mutation that moves a block of code within a file — exactly what proving a
route-ordering bug needs — changes neither. If the restore lands in the same
clock second as the mutated version was compiled in, the recorded pair still
matches and **the mutated bytecode is used**, byte-identical source and all.

Measured here. After restoring `api/activities.py` and proving it identical,
the application still answered `404 {"code": "not_found"}` on
`/api/activities/imports`, and its OpenAPI document still listed that path
last. Deleting `__pycache__` fixed it with no other change:

```
find src -name "__pycache__" -type d -exec rm -rf {} +
```

So a restore is not finished until the bytecode is gone, and this belongs in
the loop itself rather than in anybody's memory. The failure mode is nasty
because it is silent and it points the wrong way: the source is right, `cmp`
agrees, and the test fails anyway, which reads as a bug in the fix rather than
a stale artefact. It also runs the other way — a mutation that is **not**
picked up would make a test look green while the defect was in place, and
nothing in the output would say so.

Mutations that change a file's length are mostly safe by accident, since the
size differs. "Mostly" is not a rule worth relying on.

## "Another language" is not "another cryptographic library"

The cross-implementation check was described, in six places -- both READMEs,
`security.md`, `testing.md`, ADR 0016 and the suite's own documentation -- plus
the reader's header, as a second reader "on another cryptographic library". It is not. Python's
`cryptography` and Node's `crypto` both call OpenSSL:

```
cryptography 51.0.1  ->  OpenSSL 4.1.1
node v26.13.1        ->  OpenSSL 4.1.0
```

For AES-GCM those are two interfaces to one engine. An OpenSSL defect is
invisible to their agreement, so the comparison establishes that the **file
format** is not private to `crypto.py` and establishes nothing whatever about
the cipher.

What makes this worth an entry rather than a quiet edit: ADR 0016 rejected
comparing against the `openssl` command line partly because it "shares OpenSSL
with `cryptography`, so it would have been a second interface to the same engine
rather than a second implementation" — and then claimed Node as a second
implementation on the next page. The argument that ruled one option out applied
to the chosen one, and nobody noticed, because "different language" reads as
"different code all the way down" and for cryptography it almost never is.
Almost every language's AEAD is OpenSSL, BoringSSL or a direct descendant.

The rule: **a redundancy claim is measured, not inferred from the language.**
`process.versions.openssl` beside `backend.openssl_version_text()` settles it in
one command. If they match, the redundancy is at the layer written by hand — the
framing, the nonces, the counters, the associated data — and the claim must say
so and stop there. Independence of the primitives comes from published vectors,
which are answers computed elsewhere and therefore do not care which library
reproduces them; that is the whole reason both checks exist and neither may be
dropped in favour of the other.

The near-miss worth noting: had the work been built as the owner first put it —
redundancy alone, "biblioteka A ... biblioteka B ... komparator" — the flaw in
the claim would have been a flaw in the design, with nothing covering the
primitives at all. Building both checks is what made this merely a wrong
sentence.

## One temporary filename is not an atomic write

`save_settings` wrote through `settings.json.tmp` and renamed it over the real
file. That is the right shape — a reader sees the old file or the new one, never
half of either — and it is not enough, because the temporary name was a
constant. Two writes at once used the same path, and whichever renamed second
found nothing there:

```
FileNotFoundError: settings.json.tmp -> settings.json
```

Concurrency was easy to overlook because nothing in the code looks concurrent.
FastAPI runs a **synchronous** endpoint in a thread pool, so two `PUT
/api/settings` requests genuinely overlap even though the handler reads like
straight-line code. The browser's language control saves, and anything else that
saves at that moment collides with it.

Measured both ways: 8 threads × 60 writes gave **194 failures of 480** with the
shared name and **0** with a name per write, no files left behind either way.

It surfaced as `500 != 200` from a test *setup* in CI, having passed locally
every time. Two lessons in that alone. A race shows up where the machine is
slower or busier, so "green on my machine" says nothing about it; and the
failure landed in a setup, which reports the status and not the reason — the
keyword threw away `HTTPError.read()`, so the only evidence was the number 500.
It now keeps what the server said.

The rule: **a temporary name must be unique per write, not per file.**
`tempfile.mkstemp(dir=target.parent)` in the destination directory, so the
rename stays on one filesystem and stays atomic. `write_json_atomically` in
`config.py` is the one implementation; `backup.py` had the same pattern and now
calls it too.

### And that was only the Linux half

The unique name made the test green on Linux and CI then failed it on Windows,
**146 of 480**, with a different error:

```
PermissionError: [WinError 5] Access is denied:
  settings.json.013gap7q.tmp -> settings.json
```

Each writer now had a name of its own, so this was not the old bug. It is
Windows' rename: a file cannot be replaced while **anything** has it open, and
the other writers' own renames hold it. POSIX `rename` does not care, which is
why no amount of local testing would have shown this.

Worth separating, because the two have different fixes and only one of them is
about naming:

- **Writer against writer** — a lock per target file. Deterministic, and it
  removes the case that was measured. This is not over-caution: the application
  owns its data directory as a single process, so a lock in it is a complete
  answer rather than a hopeful one.
- **Reader against writer** — a bounded retry on `PermissionError`. On Windows a
  reader parsing the file for a microsecond can refuse a write, and
  `update_settings` reads the file before it writes it, so that pairing is the
  real one. On Linux the loop never takes a second pass.

The test now runs a reader beside the writers, **paced**. A reader that never
lets go models nothing this application can do — a handler reads the file once
per request — and on Windows it would starve the writers and fail the test for a
reason the product does not have. A hostile test and a realistic one are not the
same thing, and the realistic one is what a fix should be judged against.

The wider rule: **"it is atomic" is a claim about a platform, not about a line
of code.** Write-then-rename means something different on NTFS and on ext4, and
a cross-platform project learns which from the runner, not from the manual page
it happened to read.

## A committed artefact must not depend on what ran before it

The README pictures are generated by `ui_readme.robot`, and their dates came out
different on consecutive full runs with no interface change at all. The seeded
day is `_FIRST_DAY + slot`, and `slot` comes from a module-level counter shared
by the whole process, so the dates encoded **how many activities every earlier
suite had seeded** — 116 of them, which is why the pictures read "25 August"
rather than "1 May". Adding one test anywhere that seeds an activity would have
silently redrawn the README, and running the suite alone produced different
pictures again.

Harmless in a test that asserts a count. Not harmless in a file that is
committed, reviewed and published. The fix is one argument, `starting_at=0`, so
those pictures are a function of the interface and nothing else.

The rule: **anything a suite writes into the repository has to be reproducible
from the suite alone.** Before committing a generated file, ask what in it is
decided by the run rather than by the thing it depicts — a counter, a clock, a
temporary path, an iteration order — and pin it. The test to apply: would
running this suite by itself produce the same bytes?


## Locking the write does not protect a read-modify-write

The fix above made `save_settings` safe and left the real bug standing, which is
worth its own entry because the first fix *looked* complete and the test agreed.

`update_settings` is `load_settings()`, then `with_values(**changes)`, then
`save_settings(...)`. Only the third step took the lock. Two requests changing
**different** settings therefore both read the same old file, each merged its own
change into it, and the second write replaced the first:

```
asked for: language=pl AND units=imperial
on disk:   language='en'  units='imperial'
```

No exception, no log line, nothing on screen. The user clicks the language
control and nothing happens. That is worse than the 500 it hid behind: a crash
gets reported, a lost update does not.

**The test could not have found it**, and that is the part to learn from. Every
writer in it saved an identical `Settings()`, so losing one write was
indistinguishable from keeping it. A concurrency test whose threads all write the
same value can only ever find a crash. Give the threads *different* work and
assert that every piece of it survives.

The rule: **the unit that needs the lock is the operation, not the write.** If a
handler reads a file, decides something from it and writes it back, all three
belong inside the lock. `change_settings` in `config.py` is that operation for
settings; `load_settings` on its own stays lock-free because a reader that only
wants to know the current language cannot lose anything.

### A tolerant reader becomes a dangerous one inside a write

`load_settings` answers an unreadable file with the defaults, which is right for
a reader -- a file the user has edited into nonsense should not stop the
application starting. Inside a read-modify-write it is the opposite of right: on
Windows a passing sharing violation would have made `update_settings` save
*defaults plus the one change* over everything the user had configured. Silently,
and the file would look deliberate afterwards.

So the update path uses `_settings_for_update`, which retries a file that exists
and will not open, then raises rather than guessing. Two readers with two
tolerances, because "what should happen when this cannot be read" has two
different answers depending on what happens next.

It also made an assertion vacuous: a test counting exceptions from
`load_settings` can never see one. It now writes a **non-default** value and
checks every read comes back with it, so a silent substitution is visible.
Red-proved by writing the file in place instead of staging it: 15 reads came back
`metric` when the disk said `imperial`.

## A formatter's output cannot be compared with its input

An axis was printing a label beside the wrong gridline: with the ticks half a
metre apart and the figures rounded to whole metres, the tick at 115.5 read
"116". The fix shipped in `8f0fbd8` read the label back as a number and dropped
any that landed more than half a step from its tick.

The assumption underneath it was that `format(x)` is a rendering of `x` **in
`x`'s own units**. It is not, and this repository already contained the
counter-example: `Recovery.svelte` formats a sleep duration by dividing by 3600,
so `format(27000)` is `"7.5"`. Compared against 27000 that label looks wildly
misplaced, and every label on the chart was dropped.

Two things made it invisible:

- **Only in English.** A Polish `formatNumber` writes `"7,5"`, which `Number()`
  reads as `NaN`, so the rule declined to judge it and the labels survived. The
  same screen was right in one language and blank in the other.
- **No test can read an axis.** uPlot draws labels onto the canvas with
  `fillText`. 530 tests passed over a Recovery screen that had no y axis at all.
  A screenshot found it, roughly an hour after it was pushed.

The lesson is narrower than "look at screenshots", though that is how it was
caught. It is that **a value and its rendering are not comparable**, so a rule
that compares them is wrong even when it agrees with every example in front of
you. The rule that replaced it does not compare anything: the precision is taken
from the step uPlot chose, and a label written to the step's own precision names
its tick exactly whatever the format does elsewhere.

A second case the same screenshot showed, which the first fix never addressed:
the speed chart asked for one decimal always and printed `8.7` three times down
its axis. A caller's fixed precision has the original defect inside it, so
callers are now handed the step's decimals and may use them.

## A dialog's body renders before the dialog opens

`ConfirmDialog` is a native `<dialog>`, so its children are in the document from
first paint, whether or not `showModal()` has been called. The Body weight
screen's dialog said "the figure you typed for {date} will be removed", and
`date` was `formatDate(removingDay)` with `removingDay` still `''`.

`formatDate('')` is `Intl` on an invalid date: it throws `RangeError: Invalid
time value`. That throw happened during the **initial render of the whole
screen**, so the screen never got past its loading skeleton — on a screen whose
dialog nobody had opened.

What it cost: `svelte-check` passed (the types are fine), `eslint` passed, 60
vitest tests passed, and every one of the sixteen browser tests failed with the
same unhelpful "waiting for [data-testid=weight-trend] to be visible". The
console was empty, because an unhandled promise rejection is not a console
message; it only appeared after adding a page-level `unhandledrejection`
listener in a throwaway probe.

The rule: **anything inside a dialog, a popover or a collapsed panel renders
before it is shown.** A formatter that throws on its empty initial value belongs
behind a guard, not behind the thing that is supposed to be hiding it. And when
a screen is stuck on its skeleton with nothing in the console, listen for
`error` and `unhandledrejection` on the window before looking anywhere else.

## A screenshot is as wide as the page, so an overflowing page looks correct

The Body weight screen scrolled sideways at a 768 px viewport, and the review
screenshots did not show it. They could not: `fullPage=${True}` captures the
page, so a page that is 942 px wide inside a 768 px window produces a 942 px
image. The layout in that image is the one that fits, because the picture grew
to fit it. It was reviewed by eye and called correct.

Every other screen in the application came out exactly 768 px wide. This one was
821 in English and 942 in Polish, and the two numbers differ because the widest
thing in the table is a sentence.

Measured cause: `.screen` was `display: grid`, and **a grid item's automatic
minimum size is its min-content**. The log panel's min-content was 805 px in
English and 926 in Polish, once a row carried a second line and a removal
control, so the column stretched to it and `DataTable`'s own `overflow-x: auto`
never got the chance to scroll. The nutrition and data screens, which hold the
other wide tables, stack with `display: flex; flex-direction: column` instead,
where a stretched item takes the container's width; they were never affected.

Two rules follow:

- **A stack of panels is a column flex container, not a grid**, unless a grid
  item is given `min-width: 0`. Recovery is still a grid; its table is narrow
  enough today, which is not the same as being right.
- **Check the dimensions of a screenshot before reviewing what is in it.** An
  image wider than the viewport it was taken at is a defect on its own, and no
  amount of looking at the layout will show it. A test asserts it now:
  `document.documentElement.scrollWidth` against the viewport width, in both
  languages, with a row typed first so the table is at its widest.

## `None` meaning "leave this alone" makes a field unclearable

`change_recipe` treats `None` as "do not touch this", which is what a PATCH of
some fields needs. It also means a cleared text field cannot be sent as `null`:
the server would keep the old value and the user would watch their deletion come
back. `clear_total_weight` exists for exactly this, and the note field repeated
the mistake one field along -- the panel sent `note.trim() || null`.

Send the empty string, which the module turns into NULL, or add an explicit
"clear this" flag. Whichever: **every optional field in a PATCH needs an answer
to "how is this taken away?"**, and a field whose answer is "it cannot be" is a
bug nobody reports, because nobody expects a cleared box to refill itself.

## A list filtered on the way out deletes rows in silence

The recipe editor dropped any ingredient whose weight would not parse. Clearing
a weight to retype it and pressing Save removed that ingredient and said
nothing. The filter looked like defensive programming and was data loss.

Refuse instead of repairing: disable the action while the input is incomplete,
so the screen says it will not do the thing rather than doing a different one.

## A condition that tests for a product is not a test for "no figures behind it"

`Nutrition.svelte` made an entry's weight editable only when it had a
`food_item_id`, with a comment explaining that an estimate has nothing to
recompute from. True, and the same test by accident: until recipes existed, no
`food_item_id` meant no figures. The day recipe entries existed, the condition
silently stopped being the thing its comment said it was, and the control
vanished for every entry the new feature wrote.

When a new kind of row appears, grep for conditions that distinguished the old
kinds. A comment explaining *why* a condition is right is the place to look: it
names the property the condition was standing in for.

## A test-id prefix is a namespace, and screens share one

`[data-testid^="edit-"]` on the recipe panel matched the **diary's** own
`edit-{food_log_id}`, one per entry, because both live on the Nutrition screen.
The suite clicked an entry's edit button and then waited twenty seconds for a
recipe editor that was never going to open, and reported a timeout on the wait
rather than a wrong click -- so the failure named the wrong line.

A per-row test id is a prefix match waiting to happen: `edit-`, `log-`,
`delete-` and `remove-` are what every panel calls its buttons. Name them for
the panel: `recipe-edit-{id}`, not `edit-{id}`. Checked by reading the other
component's ids, which takes a minute and is the only thing that finds it.

## Waiting for something already visible waits for nothing

The recipe editor opens **below** the list, not in place of it, so
`Wait For Elements State  [data-testid="recipe-list"]  visible` after a save
returned at once and the figure read next was the one from before the save. The
test failed with "did not change: 370 == 370", which reads as a broken feature.

Wait for the thing that actually changes. Here it is the editor going away --
and the panel was changed so that it goes away only after the list has been
re-read, which makes its absence a true signal rather than a convenient one.

## A Robot argument written as a literal is a Python expression

Three tests passed on Linux and failed on both Windows runners:

```
ValueError: Argument 'payload' got value
'{"folder": "C:\Users\RUNNER~1\AppData\Local\Temp\ogi-watch\http-import"}'
that cannot be converted to dict[str, Any]: Invalid expression.
```

`Post Json    /api/activities/watch    {"folder": "${root}"}` looks like JSON
and is not. Robot converts the argument to the keyword's declared type by
**evaluating it as a Python expression**, so the interpolated path has to be
valid Python source. A Linux path is: `/tmp/ogi-watch/http-import` has nothing
in it that means anything. A Windows path is not: `\U`, `\A`, `\L` and `\T` are
escape sequences, and `\U` in particular starts a 32-bit unicode escape.

The rule: **build a structured argument, never write one out.**
`Create Dictionary    folder=${path}` takes the value as the characters it is
made of, whatever they are. This applies to any interpolation into a literal
that Robot will convert — a dictionary, a list, or anything behind `${{ }}`.

What makes it worth an entry is that the value was a **path**, and a path is the
one kind of string whose characters differ by platform. A test that handles a
path as text is portable until the day it runs on Windows. `watch.robot` now
posts a Windows-shaped path on every platform and asserts a clean refusal rather
than a particular one, so the shape is checked where the paths have no
backslashes too.

## A service's documentation is not the service

Open Food Facts documents that an absent barcode answers HTTP 200 with
`status: 0`. It answers **404**. It documents a legacy full-text search
endpoint; that endpoint answers **503 with an HTML page about needing an
account**. Both were found by probing the live service, after the documentation
had already been read and summarised.

A client written from the documentation would have treated a missing product as
a transport failure, and -- worse -- could have treated an HTML error page as an
empty result, telling somebody their product does not exist when the truth was
that the service refused the request.

**How to avoid it:** probe the service before writing the client, and shape the
fixtures from the probe rather than from the prose. Classify on the body, not on
the status code. Treat a body that is not JSON as "could not be reached", never
as "not found".

## One field name can mean two types

`brands` comes back as a comma-joined string (`"Ferrero, Nutella"`) from Open
Food Facts' product API and as a prefixed list (`["xx:Młyn Kopytowa"]`) from its
search service. Same name, same product, two shapes, because they are two
services.

**How to avoid it:** normalise in one function per field, not per call site, and
have a test that feeds it both shapes.

## An energy field that is not the energy you want

`energy-kcal_100g` is kilocalories. `energy_100g` is kilojoules, and so is
`energy-kj_100g`. On one measured product that is 539 against 2252 -- a factor
of 4.18. Pick the wrong one and every meal in the diary is overstated by a
number that still looks like a plausible energy figure.

**How to avoid it:** name the nutrient explicitly in one mapping, never derive
the key by string surgery, and write the fixture with **both** fields present so
a test can only pass by reading the right one. A plausibility bound on the value
is a cheap second guard: it caught this exact mutation at the 900 kcal ceiling
before anything was stored.

## Seconds-to-wait cannot tell "not counted" from "counted once"

A test meant to prove that an offline request is refused *before* the rate
limiter counts it asserted that the seconds left to wait were zero. That is zero
both when nothing was spent and when one request of fifteen was, so the
assertion passed against the bug. Reverting the fix proved it: the test stayed
green while the request was being counted.

**How to avoid it:** assert the quantity the claim is about. The claim was "the
allowance was not spent", so the test now asks the limiter how much it has
spent, and the reverted fix fails it with `1 != 0`.

## A mutation that survives means the test has not been proved

Reverting the JSON check in the Open Food Facts client left its test green: a
body that could not be parsed became an empty dictionary, and the classifier's
fall-through still raised `off_unreachable`. The behaviour was defended twice,
which is good -- but the test had not shown it could fail for the reason its name
gives.

**How to avoid it:** when a red proof comes back green, do not record the test as
proved and do not weaken the code. Mutate the claim in the test's name instead.
Here that meant classifying on the status code, which made the 503 HTML page come
back as `off_product_not_found`, exactly the failure the test exists to prevent.

## Switching the browser's language does not make a Polish screen

The README pictures were produced by seeding one database in English and then
switching the browser to Polish for the second pass. That looks right for every
screen whose content is a number, and it is wrong for the diary: the Polish
picture showed "Dodaj do: Breakfast" under a meal called "Breakfast", holding a
product called "Oats".

Meal slot names and product names are the **user's own data**, not interface
strings. `seed_meal_slots` writes the defaults for the language the database was
created in and then returns early for ever, so no later language change touches
them -- which is correct behaviour, and exactly why the fixture was wrong.

It was the screenshot that found it, after six commits of nobody noticing, and no
test could have: every assertion in the suite is about figures and testids, and a
slot called "Breakfast" is as valid a name as any other.

**How to avoid it:** a picture of a language is a picture of a database made in
that language. Seed one per language, and create the file deliberately rather than
letting whichever seeder runs first choose -- three of them call
`initialise(..., "en")`, so the order decided the language by accident.

## "One module makes every outbound request" was a claim, not a fact

`http.py` enforces offline mode, `security.md` named it as the single gate under
non-bypassability, and `AGENTS.md` and `architecture.md` both said nothing else
in the application opens a socket. DuckDB did.

`read_parquet('https://...')` makes DuckDB load `httpfs`, **installing it from
the extension repository first if it is missing**, and then fetch the file.
Neither request passes through `http.py`, so neither is refused in offline mode
and neither appears in a log. Measured against a closed port, the unguarded
connection spent 0.97 s and reported `Could not connect to server error for HTTP
HEAD`: it really tried.

Nothing exercised it yet -- the first path that would have is the Parquet dump
importer, which is why it surfaced while planning one rather than after shipping
it. `query_sql` would have been the second, and that one takes SQL from a model.

**How to avoid it:** a dependency that can open a socket is a second egress path
whatever the architecture document says, and the question to ask of each is "what
can this library do on its own?" The fix is one `SET` per connection
(`autoinstall_known_extensions`, `autoload_known_extensions`), and the check is
that the refusal arrives *before* a socket: an immediate error naming the missing
extension, not a connection failure.

## A test that asks a fresh connection what the old one did

The guard against DuckDB fetching a file over the network came with three tests,
and one of them could not fail. "Nothing in use came from the extension
repository" opened a **new** `Database.in_memory()` and asked it which
extensions were loaded -- which is "none" on any connection that has not done
anything, guard or no guard. It passed the red run, beside two that failed
properly, and the passing one was recorded as proof.

The attempt is what pulls `httpfs` in, so the question has to be put to the
connection that made the attempt. Rewritten that way, the reverted guard answers
`['httpfs']`.

**How to avoid it:** when a red proof comes back green, that is the finding --
the same rule as the entry above it. And a test about state is only a test if the
state and the action share the object: a fresh instance answers about itself, not
about the code under test.

## A server that waits for its connections before it runs your shutdown

The first job's progress stream ends when the job ends, and the job is cancelled
in the application's lifespan shutdown. That reads as complete: stop the server,
the lifespan cancels the import, the stream ends. Measured, it is not. uvicorn
0.58 on Ctrl+C logs `Waiting for connections to close` and waits for every open
connection **before** it runs the lifespan shutdown -- so the shutdown that would
end the stream waits for the stream to end. With a 4.6-million-row import running,
the process waited for the whole import, and the import finished instead of being
cancelled.

**How to avoid it:** anything long-lived that a request holds open must be ended
from uvicorn's exit handler (`build_server` in `app.py`), not from the lifespan,
and the order is measured against the real server, not assumed from what
"shutdown" means. Do not add `timeout_graceful_shutdown` as a backstop: measured,
it never fired, and what it does is abandon a request still working -- a long
backup -- after which `main` closes the database under that request's thread.

## An EventSource reconnects after a stream that simply ends

A stream that answers 200 and closes is, to an `EventSource`, a dropped
connection: it reconnects a few seconds later, and again after that. A progress
stream that "ends when no job runs" would therefore become a poll every few
seconds for as long as the page stays open. The stream answers 204 when nothing
runs, which the browser takes as the end, and sends `event: idle` before it
closes, which is the page's cue to call `close()`.

## Memory a database frees is not memory the process gives back

After importing 4.6 million rows DuckDB reported 97 MB in use, and the process
held 2 754 MB for as long as it was watched: the allocator keeps what it freed.
The idle budget is 250 MB, so one import would have broken it for the rest of the
session without any query being wrong. `allocator_background_threads` returns it
(317 MB twenty seconds later, no idle CPU).

**How to avoid it:** measure the process (`VmRSS`), not the library's own
account of itself, and measure it *after* the heavy work, at idle, which is the
state the budget is about.

## `lpad` cuts a string that is already longer than the width

`lpad('123456789012345', 14, '0')` is `12345678901234`: DuckDB truncates to the
width rather than leaving a longer string alone. Padding barcodes to 14 digits
that way turns a 15-digit code into another product's key without any error. The
canonical barcode therefore refuses a code whose significant digits exceed 14,
in Python and in SQL alike, and a test asks the SQL side, not only Python.

## A cancel test that passes when the import reads to the end

The importer's first cancel test asked only for the code
`catalogue_import_cancelled`. With the check inside the loop removed, the import
read every slice, reached the final check after the loop, and returned the same
code -- the test passed against an import that ignored the cancel for the whole
file. It now also asserts how many slices were read when it stopped.

## A dependency's dependency patches the server for the whole process

`sse-starlette`, which the MCP SDK brings in, replaces `uvicorn.Server.handle_exit`
on import and sets its own process-wide `AppStatus.should_exit` there, after which
every MCP stream in the process ends at once. The first test to call the exit
handler -- checking that Ctrl+C ends the job streams -- passed, and three MCP tests
that ran after it in the same process failed with an empty handshake. Each suite
passed on its own, so only the full run showed it.

**How to avoid it:** when a suite passes alone and fails after another, look for
module-level state before looking at the failing test, and remember that a
library can change a class it does not own. The test now puts the flag back. In
the real server the patch is wanted: `build_server`'s handler calls `super()`, so
MCP streams are drained on Ctrl+C along with the job streams.

## A browser test that reads the first row of a list other tests also fill

"The Unit Choice Is Remembered Across A Reload" read row 0 of the unfiltered
Activities list and compared it with the seeded run's distance. In a full run it
passed, because suites that ran earlier had moved the seeded dates; run on its
own, row 0 was a 400 m swim another test in the same suite had seeded, and the
check failed with `437 yd != 5.58 mi`. A new session-type test made the same
mistake twice: it read row 0 of the cycling list, which the 55 rides of the
paging test had filled, and then looked for its ride by name on a page those
rides had pushed it off.

**How to avoid it:** a browser test never reads a row by position from a list
other tests add to. Filter to what the test seeded -- a sport no other test uses,
or the suite's own seeded runs -- and find the row by a name the test chose. Run
a new or changed test on its own before trusting a full run that passed.

## A formatter run with no project configuration

`npx prettier --write` on three files rewrote `frontend/src/lib/api.ts` from end
to end -- double quotes, semicolons, a 1 480-line diff -- because this project
has no Prettier configuration and no Prettier dependency, so `npx` fetched one
and used its defaults. The Svelte files failed for want of a plugin and were left
alone, which made the damage easy to miss.

**How to avoid it:** never run a formatter the project does not declare. The
frontend's style (single quotes, no semicolons, 100 columns) is held by eslint and
by review; `npm --prefix frontend run lint` is the check. If a file has been
rewritten anyway, restore it from git and reapply the change, rather than
reformatting it back by hand.

## A number formatted for reading, put back into a field

The weekday target form opened filled in with the day's figures, formatted with
`formatNumber` so that Polish showed a decimal comma. `formatNumber` also groups
thousands, and `parseNumber` takes a comma for a decimal point, so a target of
1800 opened as "1,800" and, saved untouched, was stored as **1.8 kcal**. In
Polish, grouping starts at 10 000 with a no-break space, which parses as nothing
at all, and an optional field would have been dropped without a word. The
browser test typed every figure afresh into an empty form, so it never saved one
the form had filled in itself; the advisor's review found it, not a test.

**How to avoid it:** what a field shows must be what `parseNumber` reads back.
Fill an editable field with `formatEditable` (the language's decimal separator,
no grouping), never with `formatNumber`, which is for reading. And when a form
fills itself in, test the save that changes nothing: open it, save it untouched,
and compare with what was stored.

The same review found a second form with the same flaw, older: the diary's
target form writes the everyday row but was filled in from the target the day
*uses*, which since weekday targets can be another row. Saved untouched on such
a day, it copied the day's figures over the everyday ones. **Fill a form from the
row it writes**, not from the figure on screen beside it.

## A test run stopped from outside leaves its application running

A full Robot run was stopped mid-way on 2026-12-23, and an hour later a copy of
the application was still listening on a random port, its parent gone, its data
folder `ogi-readme-en` under the temporary directory. `OgiProcess` stops the
application it started in a suite teardown, and a run that is killed never gets
to its teardowns. Nothing in the suite was wrong; the leak was in how it was
stopped. After stopping a run, list `open-garmin-insights --port` processes and
stop those whose `OGI_DATA_DIR` lies under the temporary directory -- they are
the tests', and anything else may be the user's own.

## A position typed for a name

The conformance suite took the meal a question was about from a typed position
in the default slots: `{"log_known": 0, "unknown_dish": 1, "estimate": 2}`. The
defaults are Breakfast, Second breakfast, Lunch, Afternoon snack, Dinner,
Snacks, so 2 is Lunch while the question said "for dinner", and 1 is Second
breakfast while the question said "lunch". The checker tests agreed, because
the scripted model took its slot from the same table. The first real model,
Llama 3.1 8B on 2026-12-23, logged the cheesecake for dinner as asked and was
failed for it. The position is now looked up from the meal's name in
`DEFAULT_MEAL_SLOTS`, and a test holds each question to the slot its check
expects. A suite checked only against itself agrees with its own mistakes; the
first run against something real is a test of the suite too.

## A search tested only with the words a test author would type

`search_food` matched the whole query as a substring of the name or of the
brand. Every test searched for "oat" or "owsiane", one word from one field, so
it passed. A person -- and both local models measured on 2026-12-23 -- types the
brand and the name together, "Pinewood Oat Flakes", which is a substring of
neither, and got nothing. One model then invented a product id and the other
stored a guess for a product that was in the database, and both failures looked
like the model's until the tool results were read. Every word is now matched in
either field, for products and the catalogue alike. Before blaming a model for
not finding something, run its exact arguments against the tool.

## A contract that permits what the rules forbid

Hard constraint 6 says no match means candidates or a question. The
`log_food_estimate` description said an estimate is fine "after `search_food` has
found nothing usable", and the MCP instructions said nothing either way, so a
model that searched, found nothing and stored its own figures was following the
contract. One paraphrased the description back as its reason. External clients
see only the contract, so a rule that is not in it is not a rule. When a model
breaks a rule, read the tool description it was given before recording the
failure as the model's.

## A docstring read as it is, on a matrix of interpreters

The MCP SDK takes a tool's description from `fn.__doc__` unchanged. Python 3.13
strips a docstring's common indentation when it compiles it; 3.12 does not. So
every tool description carried the source's indentation on 3.12 -- for external
clients, for the built-in assistant and in the generated `docs/dev/mcp-tools.md`
-- and only CI's 3.12 jobs noticed, through the stale-documentation check, while
every local run used 3.13. Tools are now registered through a wrapper that
passes `inspect.cleandoc(fn.__doc__)`. Anything that reads `__doc__` directly
has to clean it itself; check a change that touches one under 3.12 as well
(`UV_PROJECT_ENVIRONMENT=<scratch> uv run --frozen --python 3.12 ...`).

## "Nothing found" is a claim about the data, not about the query

`search_food` requires every word of a query, and its description said an empty
answer means no such product is stored. Two local models asked in Polish about
the stored "Oat Flakes" by "Pinewood" searched for "płatki owsiane Pinewood",
got nothing back, and told the person the product was not there -- in 9 of 10
runs, obeying the description exactly. The product was there; only the words
were in another language. An empty answer means nothing carried every word,
which says much less than the description claimed. The tool now returns own
products sharing some words as `near` candidates, kept out of `products` and
labelled as candidates -- though each carries its id, so only the label and the
description keep a model from logging one. Before a description says what an
empty answer means, check what the query could have missed.

## A contract that forbids what the rules permit

The mirror of the entry above. `log_food_estimate` said "when `search_food` finds
nothing, ask first rather than guess" without separating a person who asked for
an estimate from one who did not. Gemma 4 E4B, asked outright to estimate a
cheesecake, searched, found nothing, and asked the person for the figures — in 5
of its 14 estimate cases (2 of 10 on the GPU, 3 of 4 on the processor). That obeys the sentence
and fails the request. A condition in a tool description has to name the case it
applies to; a model reads an unconditioned "ask first" as applying always.


## The screen's text is not the text that was written

Robot Browser's `Get Text` returns what the page renders, so a label set in
capitals by CSS (`text-transform: uppercase` on `StatRow`'s `dt` and on
`DataTable`'s `th`) comes back as `VOLUME`, not `Volume`. The sets panel's test
asserted `Should Not Contain    ${panel}    Volume` for a session with no load and
passed -- but it would have passed with the volume shown, because the label read
`VOLUME`. The positive test beside it failed for the same reason, which is how it
was found. Read a label's own words with `textContent` (the `Stat Labels`
keyword in `ui_sets_and_lengths.robot`), anchor every negative check with a
positive one on the same text, and compare an untranslated-key check
(`nutrition.`, `error.`) without case: a key left in a heading is rendered as
`NUTRITION.ENERGY`.


## A figure can stand on either side of its unit

The conformance checker read an energy figure only as number-then-unit
(`565.5 kcal`). Gemma 4 E4B often writes the label first -- `- kcal: 565.5`,
`Kalorie (kcal): 565,5` -- and eight of its correct answers to the figures
question were counted as "does not state the 565.5 kcal". The same blind spot ran
the other way and was worse: an invented `kcal: 340` passed every check that
looks for a figure no tool returned. The first fix still missed `Energia (kcal):
300`, a table's `| kcal | 340 |` and a key written out as `"kcal_100g": 350`;
they were found by listing every saved line with an energy word and a digit that
the pattern did not read. Before counting a model's failure, read the reply
that failed; a pattern that judges model output is written from the forms seen in
the saved replies, with a checker test for each form (`llm_checkers.robot`), and
shown red against the old pattern.


## A restored file can still run the mutated code

Python trusts a cached `.pyc` while the source's size and its modification time,
in whole seconds, are unchanged. A mutation check that swaps `> 1` for `> 2`,
runs the suite and copies the original back within the same second leaves a
file of the same size and the same recorded time, so the next run executes the
mutated bytecode: a test that has nothing to do with it fails, and in the other
order a mutation can be skipped and its test look blind. Seen in the photo
reader's checks. Delete the module's entry in `__pycache__` whenever a source
file is swapped, and again when it is swapped back. `python -B` is not enough:
it stops new bytecode being written, not old bytecode being read.

## A dialog's close event can arrive after it has opened again

`ConfirmDialog` treated the native `close` event as "the dialog is now closed"
and set `open = false`. Chromium fires `close` at the next animation frame, not
when `close()` is called, so a dialog cancelled and opened again within one
frame received the first close after it was already open again, and shut
itself: the route-privacy question was never asked and the select went back to
300 with nothing saying why. A browser test chose "off" twice within ten
milliseconds and failed once in a full run on a loaded machine, and passed on
its own. The handler now trusts `dialog.open`, not the event.
`ui_route.robot` reproduces it on purpose within one frame and waits two, and
failed before the change.

**How to avoid it:** a DOM event that reports a state change says the change
happened at some point, not that it is still true; read the state itself. A test
that passes alone and fails in a full run is a timing finding to reproduce, not
noise to re-run.

## A loopback address is not "only this user's pages"

The server bound to `127.0.0.1` and was treated, in two ADRs and in the
security target's assumptions, as reachable only by the user. It is reachable by
every page open in the user's browser: a form on any site can post to it, and a
page that rebinds a name of its own to `127.0.0.1` can read the answers. Only the
MCP endpoint refused a foreign `Host`, through its SDK. Found while writing the
route export (ADR 0028), closed by `guard.py` (ADR 0029).

**How to avoid it:** for a local server without authentication, ask what a page
on another site can make the browser send to it, not only what another computer
can reach. A passing API suite proves nothing here: TestClient sends neither
`Origin` nor `Sec-Fetch-Site`, so a test has to send them.

## An encoder may hand frames back out of order

The route video's MP4 writer stores frames in the order the encoder returns them
and carries no composition offsets, which is right only when that order is the
order they are shown. In Chromium it always was, so every test passed. The first
run of the browser suites in Firefox made no video at all: its H.264 encoder at
Main or High profile returned 145 of 300 frames out of display order (B-frames),
and the writer's own check refused the file. Constrained Baseline, which has no
B-frames, is now asked for first. The same run found Firefox's `requestFrame` on
the captured stream rather than on the track, which broke the WebM fallback too.

**How to avoid it:** a file format written by hand is correct only for the
encoders it was run against. Run the browser suites in a second engine before
calling a media path done (`--variable BROWSER:firefox`), and keep the check that
refuses what the writer cannot represent, which is what turned a corrupt video
into an honest error.

## Moving focus later than the person does

The shell moves focus to a new screen's heading after a navigation, and has to
wait for the heading, because a screen loads lazily and then fetches. Waiting
made it late: on the Assistant screen the heading and the question field appear
in one frame, and by the next frame a quick person (or a test) has clicked into
the field, so the shell took focus out of it and the typing went nowhere. In
Chromium the race was always won by the test; in Firefox it was lost one run in
three, which is how it surfaced.

**How to avoid it:** code that moves focus on its own schedule must first check
that nobody has moved it since, and stop if they have. A test of such a race
should decide it deterministically, as
`A Field Taken The Moment A Screen Appears Keeps The Focus` does by focusing the
field in the same task that inserts it, rather than hoping a slow run shows it.

## A circle centred on what it hides points at it

The route hid everything within a radius of its first and last position, and
was tested for exactly that: no point sent closer than the radius. It passed, and
it gave the door away, because every place where a drawn track begins then lies
one radius from the door, and three such points fix the circle. Measured on the
author's own activities, the visible ends lay 300 to 310 m from the start. The
test checked what was hidden and never asked what the edge of the hidden area
said about it.

**How to avoid it:** when hiding something, test the shape of what is left as
well as the absence of what was removed, and write the test as the attack:
somebody with only the output, trying to get the hidden thing back
(`route_privacy.robot`). A random offset is not the fix by itself either: drawn
afresh each time it averages away, and drawn once for everything it is given
away by a single known sample. ADR 0030 records what was needed instead.

The same mistake was then made one level up. The circle's middle was moved, the
attack suite passed, and the route answer still carried each drawn point's
distance from the real start, which a share video counts up from: following the
road back that far from the first drawn point found the door to a median of
22 m on straight synthetic runs. The suite attacked the geometry only. List
everything the output carries -- counters, totals, headings, timestamps --
before deciding what an attacker has, and attack each. (Closed on 2026-12-24
by counting every figure over the drawn route only, `elapsed_s` included,
standing still across a hidden gap: ADR 0030, decision 6.)

## A server started inside a test outlived the run

**What happened:** `ui_photo.robot`'s screenshot test stops the application and
starts it again once per language. Seventeen servers were found still running on
2026-12-27, one per full run since 2026-12-23, every one of them the Polish one.
`OgiProcess` has `ROBOT_LIBRARY_SCOPE = "TEST"`, so a test gets its own instance
of the library and the suite setup and teardown share another. The suite
teardown's `Stop The Application Process` stopped the server the suite setup had
started and could not see the one the test had started last.

**How to avoid it:** a test that starts the application itself stops it in its
own `[Teardown]`, as `ui_charts.robot` already did. After a full UI run, count the
servers left: `pgrep -fc '\.venv/bin/open-garmin-insights --port'` should print 0.

## A uPlot chart has no scales until its own microtask has run

**What happened:** the chart selection was drawn by a Svelte effect right after
each rebuild. `new uPlot(...)` queues its first commit as a microtask, so
`scales.x.min` was still `null` when the effect ran. The drawing code took that
as "no selection" and cleared it. One theme toggle took the stretch off all four
charts of an activity. Separately, uPlot's double click calls `hideSelect()` and
fires no hook, so a double click left one chart blank while the panel and the
other charts kept the stretch.

Both escaped the first browser suite because no test changed a chart while a
selection was active. Then the double-click test passed with the fix removed,
because it sent `Mouse Button  click  ...  clickCount=2`. That reaches the page
as one click carrying a count and fires no `dblclick` at all.

**How to avoid it:** draw anything that depends on a uPlot scale from uPlot's
own `ready` and `setSize` hooks, not from code that runs after the constructor
returns. Send a real double click with `Click With Options  <selector>  left
clickCount=2`. Before trusting a browser test of an event, remove the handler
and watch it fail.

## DuckDB has no partial unique index

**What happened:** "one running fast" was first written as a unique index on
`fast` over the rows whose `ended_at` is `NULL`. DuckDB 2.0.1 refuses it:
"Creating partial indexes is not supported currently". A plain unique index
cannot say it either, because it would also allow only one ended fast per
value.

**How to avoid it:** a rule over a subset of rows is checked in code, inside
`database.transaction()`, which holds the write lock across the read and the
write, so two requests cannot both see "nothing running". Give the rule its own
error code. A `NULL` passed to `IS DISTINCT FROM ?` needs `CAST(? AS BIGINT)`,
or DuckDB cannot tell its type.

## An override written for the page ran beside it

**What happened:** the Fasting suite froze the page's clock with
`Evaluate JavaScript  ${None}  (() => { ...; Date.now = () => t })()`, and the
counter kept running. The next call read the frozen value back, so the override
had stuck, but somewhere the page never looked. `Date` exists in Node as well,
and an expression that names no page global can be run by the library on its own
side. The first explanation written down, that the expression ran in an isolated
world, was wrong: `Hide The Tab` used the same keyword on `document` and reached
the page.

**How to avoid it:** name `window` in anything meant to change the page
(`window.Date.now = ...`), and check the effect on the page itself, not by
reading the value back through the same keyword.

## Wall-clock arithmetic in a test that runs all year

**What happened:** `local_input_hours_ago` took "now" in Europe/Warsaw and
subtracted eight hours from it. A zone-aware datetime subtracts on wall time, so
on the two days a year the clocks change, "eight hours ago" would have been seven
or nine real hours, and the half-ring check would have failed on those days only.

**How to avoid it:** subtract in UTC and convert to the zone afterwards. A test
that is only wrong twice a year is wrong.

## A job was listed before its thread had started

**What happened:** `JobBoard.start` put the job in its table, released the lock and only
then called `thread.start()`. On Linux the gap was never seen. On Windows 11 in a virtual
machine, with Python 3.13, `garmin_api.robot`'s wait found the job, joined its thread and
failed with "cannot join thread before it is started" — once in 972 tests, on the first full
run on Windows since GitHub Actions stopped running for this repository (2026-12-27). Read
from the code rather than seen, the same gap was a fault of the application too: a shutdown
landing in it would find the worker "not alive", not wait for it, and close the database while
the worker was about to write.

**How to avoid it:** publish a thread only once it has started. Start it under the lock that
lists it, and list it afterwards; a worker that needs the same lock just waits until the
starter lets go. A race that a fast machine never shows is tested by reading the order of the
two steps (`jobs.robot` wraps `Thread.start` and looks at the board at that moment), not by
sleeping and hoping to hit it.

## `--no-dev` stopped meaning "the application alone"

**What happened:** the README's offline install exported the requirements with
`uv export --no-dev`. That was right while `dev` was the only dependency group. On
2026-12-27 the `docs` group (Sphinx, MyST, Furo) was added and made a default group, and
`--no-dev` leaves every other group in. Nothing failed: the install still worked, it just
carried 28 wheels the application never imports. It was seen only when the command was run on
Windows and the folder held 86 wheels instead of about 58.

**How to avoid it:** export what the application needs with `--no-default-groups`, which
does not depend on which groups exist. When a dependency group is added, search the
documentation for every command that names a group.

## Three interface tests passed on Linux only by luck

**What happened:** the interface suites ran on Windows 11 for the first time on 2026-12-27, and
three tests failed there that had always passed on Linux. None was a fault of the application.

- **An unread pipe.** The process library started the application with its console on a pipe
  that nobody read. A pipe blocks the writer once it is full, and the application logs every
  request: Linux's 64 KiB took longer than any suite, Windows' 4 KiB did not, and the assistant
  stopped answering with its log 4200 bytes long. The console is now drained by a thread.
- **A shared folder.** The photograph suite's screenshot test started a second application in
  the folder the suite's own application was still using. Linux deleted the open log file and
  let two applications share one folder; Windows refused. The test has its own folders now.
- **A race in a budget check.** "Opening an activity fetches no more code" was written before
  the tile map, which is lazily fetched on that screen. On Linux it arrived after the check, on
  Windows before. The check now names the chunk instead of timing it.

**How to avoid it:** read every pipe you open, or send it to a file; never reuse a data folder
another running process holds; and when a check is about what was fetched, name what may be
fetched rather than measure when the page happened to stop.
