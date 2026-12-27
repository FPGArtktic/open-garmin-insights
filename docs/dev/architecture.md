# Architecture

One process serves the API, the MCP endpoint and the built frontend, and owns the
only connection to the database. Business logic lives in its own modules so the
UI, the assistant and an external MCP client always get the same numbers.

Describes: `src/open_garmin_insights/app.py`, `config.py`, `db.py`, `http.py`,
`mcp_server.py`, `api/`.

## The stack

Anything not on this list needs asking about first; the ones that were added
without being planned are recorded in
[ADR 0005](../adr/0005-dependencies-outside-the-stack-table.md).

| Area | Choice |
|---|---|
| Backend | Python >= 3.12, FastAPI, uvicorn, type hints everywhere |
| Packaging | `uv`, `pyproject.toml`, committed `uv.lock`, hatchling |
| Frontend | Svelte 5 + TypeScript + Vite, built to static files |
| Charts | uPlot, bundled; hand-written SVG for rings and bars |
| MCP | the official `mcp` SDK, streamable HTTP, mounted at `/mcp` |
| Database | `duckdb`, one file in the user data directory |
| Garmin API | `garminconnect` (unofficial; needs `curl_cffi`) |
| FIT parsing | `garmin-fit-sdk` |
| LLM backends | `anthropic`; `openai` with a configurable `base_url` |
| Backup encryption | `argon2-cffi` (Argon2id), `cryptography` (AES-256-GCM); the construction is fixed in [ADR 0011](../adr/0011-backup-encryption.md) |
| Food data | Open Food Facts: API online, imported Parquet dump offline |
| Lint and test | `ruff`; Robot Framework for the backend; `eslint`, `svelte-check`, `vitest`, Playwright for the frontend |

**Do not add `garth`** as a direct dependency: it is deprecated.

## Process model

```
            browser (127.0.0.1)            MCP client (Claude Desktop, ...)
                   |                                    |
                   v                                    v
   +------------------------------------------------------------------+
   |  uvicorn, one process, bound to 127.0.0.1 only                    |
   |  guard.py     loopback Host, own-page Origin, same-origin fetches |
   |                                                                   |
   |  /            SpaStaticFiles  -> src/open_garmin_insights/static  |
   |  /api/...     FastAPI routers (thin)                              |
   |  /mcp         MCP server, streamable HTTP, same process           |
   |                                                                   |
   |  garmin/  nutrition/  analytics/   <- business logic              |
   |  llm/              <- model endpoints; nothing depends on it      |
   |  http.py           <- the only outbound client                    |
   |  db.py             <- the only DuckDB connection                  |
   +------------------------------------------------------------------+
                                   |
                                   v
                    <data>/open-garmin-insights.duckdb
```

**Every request passes `guard.py` first** ([ADR 0029](../adr/0029-another-site-is-kept-out.md)):
a `Host` that is not a loopback name, a write whose `Origin` is not the page's own,
or an `/api` or `/mcp` request a browser marks as coming from another site is
refused before any router runs. A program that is not a browser sends none of
those headers and passes, which is how MCP clients connect.

There is no second process, no queue and no broker. DuckDB allows one read-write
process, which decides the shape of everything else: heavy work either happens in
the browser (video rendering), in a thread of this process, or not at all.

**Work that outlives a request is a job, in a thread of its own.** `jobs.py` holds
one board for the process (`app.state.jobs`): at most one job of each kind at a
time, a cancel that interrupts the statement a job is running, and one
server-sent-events stream that every job reports on and that is open only while
one runs. Importing an Open Food Facts dump is the first job. The worker is a
thread and the stream a coroutine, so a worker never touches the event loop; it
wakes each stream through `call_soon_threadsafe`. A restore holds the board, so no
job runs while the connection a worker reads through is being replaced. See
[ADR 0019](../adr/0019-background-jobs-and-the-progress-stream.md).

**One process is not one thread, and the difference has already cost a bug.**
A FastAPI endpoint declared `def` rather than `async def` runs in Starlette's
thread pool, so two requests execute their handlers at the same time even though
every handler here reads like straight-line code. `PUT /api/settings` answered
500 in CI because two saves staged their file under one fixed temporary name and
the second rename found nothing there. Anything a handler touches outside the
database — a file, a module-level value, `app.state` — can be touched by another
handler in the same instant, and must be written as if it will be. Files go
through `write_json_atomically` in `config.py`, which gives each write a name of
its own. The database needs no such care: `db.py` hands out a cursor per thread
and is the only thing that talks to DuckDB.

**`llm/` is off to one side on purpose.** No screen, no import, no calculation
and no export may require a model to be reachable: eight of the nine screens
never touch one, and a user who never configures a model has a complete
application. Its modules are imported where they are used rather than at the top
of a router, because start-up is budgeted at under two seconds and nothing on the
critical path needs them.

## Start-up, in order

`main()` in `app.py`:

0. In a one-file build only, give back the `LD_LIBRARY_PATH` the bootloader
   replaced, so the programs started later (the browser, `xdg-open`) load the
   system's libraries; see `docs/dev/release.md`.
1. Read settings; apply command-line flags **without persisting them**, so
   `--offline` is not sticky and a one-off port does not become permanent.
2. Open the database at its real path and apply migrations. The path is a
   required argument of `db.initialise`: an earlier version defaulted to an
   in-memory database, the application ran perfectly and lost everything on exit
   while reporting healthy. The argument is required so that cannot recur.
   **If the file is held by another process** -- DuckDB's `IOException` --
   `instance.py` looks for the copy that owns it: the running copy writes
   `running.json` beside the database (its port and process id) just before it
   serves, and removes it when it stops. The second start asks that port's
   `/api/health` through `http.py`, waiting up to 15 s for a copy that is itself
   still starting, opens the browser there and exits 0. If nothing answers, it
   writes one sentence to the log and exits 2. Before this, a second start ended
   in a traceback, which on the windowless Windows build meant a double-click that
   did nothing.
3. Create the HTTP client with the offline flag it must enforce.
4. Build the FastAPI application and mount the MCP server.
5. Find a free port, starting at the configured one.
6. Start uvicorn on `127.0.0.1` and open a browser at the address.

Stopping runs the other way, and its order was measured rather than assumed. On
Ctrl+C uvicorn waits for every open connection to close **before** it runs the
application's shutdown, and the progress stream of a running import stays open
until the import ends. So `build_server` in `app.py` gives uvicorn an exit handler
that first cancels every job and ends every stream; the lifespan's shutdown then
waits for the worker threads; and only after uvicorn returns is the database
closed. On 2026-12-22, with a 4.6-million-row import running and its stream open,
Ctrl+C took 0.2 s to exit and the import was cancelled; without the handler the
process waited for the import to finish. There is no `timeout_graceful_shutdown`:
measured, an MCP client's open stream ends on the same signal (0.65 s to exit),
and a timeout would only abandon an ordinary request still running -- a long
manual backup -- with the database then closed under it. See `build_server`.

**Start-up and idle memory against the budget, measured on 2026-12-23** on the
development machine (not the reference laptop), an empty database, the frontend
built, `uv run --offline open-garmin-insights --no-browser`:

| | Figure | Budget |
|---|---|---|
| Launch to the first `200` from `/api/health` | 0.51 s, in each of four runs | under 2 s |
| The application's own process, idle 10 s | 203-205 MB RSS, 190-192 MB PSS | under 250 MB |
| The same after five page and API reads | 205-207 MB RSS, 193-194 MB PSS | |
| `uv` around it | 46 MB RSS, 31 MB PSS | |
| `uv` and the application together | 251-253 MB RSS, 223-225 MB PSS | |
| A screen's own content on screen, fresh browser context, server up | 58-102 ms, once 365 ms (15 loads) | under 1 s |

The application meets the memory target on its own. Counted with `uv` it is at
the line in RSS and under it in PSS, which counts a shared library once rather
than in each process; which of the two the budget means was never written down.
The last row is headless Chromium at 1366x768, five loads each of Overview,
Activities and Nutrition, timed from navigation to the first activity, list row
or meal being visible, with seven runs seeded and the diary empty (its meals are
the default ones); DOM-interactive came at 5 ms. A database holding years of activities was not measured, nor the
one-file build (which unpacks first and is exempt from the start-up target).

## Boundaries that matter

**`db.py` is the only module that touches DuckDB.** Everything else asks it for a
cursor. See [database.md](database.md).

**`http.py` is the only module that makes an outbound request.** It refuses any
non-loopback host while offline mode is on. The check runs on httpx's request
event hook, so it also catches a redirect to a different host, and the client is
built with `trust_env=False` when offline: a proxy is reached at its own address,
so even a loopback request would otherwise leave the machine. Hostnames are not
resolved before the check, because a DNS lookup is itself an outbound
connection.

**`db.py` takes away DuckDB's own road out.** DuckDB can load an extension by
itself, installing it from the internet first, and `httpfs` then reads an
`https://` path directly -- around `http.py`, so around offline mode. Every
connection and cursor therefore turns `autoinstall_known_extensions` and
`autoload_known_extensions` off. Everything the application uses is compiled in,
so nothing is lost; see [security.md](security.md).

**A failing Garmin sync degrades, it never takes the application with it.** The
client is unofficial, so it will break. Rate limiting is met with backoff, from
an hour doubling to a day. An authentication failure **stops syncing**, shows
that state plainly on the Data screen and leaves everything else working on the
data already imported, with FIT upload as the way in — which is why upload is the
primary path and not a fallback. A sync that cannot run is never a reason for a
screen not to open.

**Garmin sync is three modules and a router.** `garmin/auth.py` signs in, holds
a sign-in waiting for its second factor in memory, stores the tokens and is the
only place the library is imported; `garmin/sync.py` fetches activities and the
three daily streams day by day, committing each day with its cursor in
`sync_state`; `garmin/schedule.py` is one asyncio task that sleeps until
`sync.due_at` says a sync is due and is woken by a sign-in, a logout or a
setting that changes the answer. The sync runs as a job on the board of
[ADR 0019](../adr/0019-background-jobs-and-the-progress-stream.md), started by
the schedule or by `POST /api/garmin/sync`, and every activity it downloads goes
through `import_fit` like any other. Decision and alternatives:
[ADR 0020](../adr/0020-garmin-connect-sync.md).

**Every activity enters through one function.** `garmin/fit_import.py` holds
`import_fit`, and the three ways in all go through it: an uploaded file, a file
inside an uploaded archive, and `garmin/watch.py` reading a mounted watch folder.
The deduplication, the per-file outcome and the `import_log` row are therefore
written once and cannot drift between routes, which is why importing a watch a
second time reports duplicates without anything in `watch.py` knowing what a
duplicate is.

**`garmin/watch.py` never writes to the watch.** It opens files for reading and
does nothing else -- no move, no delete, no touch. That is the whole safety
argument for pointing the application at a device whose files exist nowhere
else, and `watch.robot` checks it by comparing the tree by name, size and
modification time around both a successful import and a refused one. It also
reads one folder and does not recurse, so a mistyped path cannot become a scan
of the disk. Talking MTP directly is a separate stage and needs an ADR.

**`api/` and `mcp_server.py` are thin.** They validate, call a function in
`garmin/`, `nutrition/` or `analytics/`, and return what it returns. A rule that
exists only in a prompt is not enforced, so a rule that matters is enforced in
the tool contract or in the business logic, never in the router.

**Business logic returns plain data**, with units in the key names. Charts are
built in the frontend; a model receives numbers, never an image.

**A session's type is stored, with why.** `analytics/classify.py` types each run,
ride and paddle from its samples against the athlete's own earlier sessions, and
stores the rule, the features and the thresholds beside the answer, because a
percentile that moves with fitness would otherwise make an old answer
unexplainable. It runs after an import batch or a sync, and again before types are read
(`classify.current`, one query when nothing changed), never at start-up; it
reclassifies a sport from its earliest new session onward so the result does not
depend on the order files arrived in. The athlete's override sits in the same row
and the rules never write it. See [ADR 0024](../adr/0024-session-types.md).

**Progress is measured inside one type, at read time.** `analytics/progress.py`
computes each figure from `activity_record` and the thresholds the classification
stored, so a session the athlete typed by hand is measured exactly as one the
rules typed, and nothing new is stored. Efficiency and decoupling for a whole type
are one query; blocks and work segments reuse the classifier's own stretch
finder, one session at a time. A series gets a Theil-Sen line only from seven
sessions up, and never from speed on the water. An outdoor run's grade-adjusted
speed (`analytics/grade.py`, Minetti et al. 2002) is computed in the same pass and
carried as a confounder beside its moving speed, never fitted. See
[ADR 0025](../adr/0025-progress.md).

**A chart is a screen's function, drawn again.** `analytics/charts.py` declares
every metric the Charts screen may show and computes each one with the function
its own screen calls, so a chart cannot disagree with that screen; a saved layout
holds catalogue identifiers only. See [ADR 0023](../adr/0023-charts.md).

**A tool is the screen's function, called again.** Every MCP tool wraps a
function the HTTP API also calls -- the activity list and detail live in
`analytics/training.py` for that reason, rather than in their router -- and a
test compares a tool's answer with the endpoint's. Three things follow from it:

- **No tool returns a position.** An activity's detail carries `has_route`, not
  the track. With the Claude backend a tool result leaves the computer, and a
  route starts at the athlete's door far more often than not.
- **The server reads the live settings at every call** (`create_mcp_server`
  takes a function returning `app.state`), because the settings object is
  replaced on every change: a server holding the one it was built with would
  keep looking barcodes up after offline mode was switched on.
- **The tool list is declared** in `TOOL_NAMES`, and a test holds the live list
  to it. The tools the brief names that are not offered yet are not offered
  empty: `strength_sets` and `pool_lengths` wait for ADR 0010, and
  `save_training_plan` for a table and a decision. `session_types` and
  `progress_trend` read; no tool writes a session type, so a model can describe a
  session but never decide what it was.
- **`query_sql` lives in `query.py`**, on a cursor of its own from
  `Database.separate_cursor`, because it changes that cursor's state (temporary
  views, a read-only transaction) and a worker thread's shared cursor serves the
  next request too. See [security.md](security.md) and ADR 0021.

**The built-in assistant is one more MCP client, in the same process.**
`llm/toolbox.py` lists and calls the tools through `MCPServer` itself, so the
assistant is offered exactly what Claude Desktop is offered and held to the same
contract. `llm/backends.py` runs the turn -- tools one after another, at most 8
requests, a failed turn removed whole -- and `llm/claude.py` and `llm/local.py`
only translate between that loop and each SDK. Both SDKs are imported when a
question is asked, never at start-up, and both are given a client from
`HttpClient.sdk_client`, which carries the offline guard on every request they
make. Conversations are held in memory and nowhere else. ADR 0022.

**A photograph of a meal goes through the same local client, held tighter.**
`llm/photo.py` sends it to the assistant's OpenAI-compatible endpoint through
`LocalProvider(local_only=True)`, whose client refuses any non-loopback request
whatever the mode, redirects included; `api/photo.py` reads the image from the
request body into memory and keeps nothing. What the person accepts is written by
`diary.log_food_estimates`, the writer behind `log_food_estimate`, all rows or
none. ADR 0015.

**A route leaves the server without its ends.** `GET .../route` calls
`analytics/route.py`, which removes every position within the privacy radius of
the first or the last stored one in DuckDB -- round a middle moved off each end by
a keyed shift and widened to cover it, so the gap does not point at the door
(ADR 0030) -- before anything is built from them,
and thins what is left to stored records, never averages. The radius is the
setting and nothing the request can carry. Online, `RouteTileMap.svelte` draws
what arrives over OpenStreetMap tiles with Leaflet, loaded only then; offline,
`RouteMap.svelte` draws it in hand-written SVG, in Web Mercator, and Leaflet is
never fetched. ADR 0027, ADR 0007.

**A stretch of a chart is read from the records, not from the chart.** A drag on
any chart of an activity, or the panel's two sliders, sends the time range to
`GET .../range`. `analytics/selection.py` computes the figures in DuckDB over every
stored record in that range, time-weighted and with `classify.py`'s moving rule,
because the chart's points are bucket means over unequal durations. The answer is
a handful of numbers. `Chart.svelte` draws the stretch on every chart of the
activity, and `RangeSelection.svelte` shows it. ADR 0031.

**A fast is a stored span; the counting happens in the browser.** The `fast` table
holds `started_at` and `ended_at` as instants, and `analytics/fasting.py` checks
the rules a span must keep (one running, no overlap, an end after its start, nothing
in the future) inside one transaction, because DuckDB has no partial unique index
to say "one running fast" for it. Every function there is handed `now`, so a test
can stand on either side of a change of the clocks. Nothing ticks in the server:
`Fasting.svelte` computes the elapsed seconds from `started_at` and the browser's
clock once a second, only while the tab is visible, so closing the application
loses nothing and a hidden tab costs nothing. ADR 0032.

**A map tile is fetched by the server, once, and kept.** The page asks
`GET /api/tiles/{z}/{x}/{y}.png`; `tiles.py` serves the tile from
`<data>/cache/tiles/` while its caching headers allow (seven days when they say
nothing), otherwise fetches that one tile through `http.py`, conditionally when an
old copy exists, and keeps it. Offline it reads the disk and nothing else. A
`403` or `429` stops every fetch for ten minutes. The tile server's address is
`OGI_TILE_URL` when set, which is how the browser suites point it at a fake on
this computer.

**A route video is made in the browser, and only its bytes reach the server.**
The route answer also carries, for each point, the moving time and the climb
from the start, computed in `analytics/route.py` over every record and scaled to
the activity's own figures, so the browser interpolates and never sums.
`frontend/src/lib/routeVideo/` plans the frames (`geometry.ts`, `scene.ts`:
pure functions of the route, the size and the frame number), draws them on a
canvas (`draw.ts`), encodes them with `VideoEncoder` and wraps them in an MP4 it
writes itself (`encode.ts`, `mp4.ts`), or records WebM with `MediaRecorder` where
WebCodecs is missing. `RouteExportDialog.svelte` is a chunk of its own, loaded
when it is opened. The finished file is posted to
`POST .../route-export`, and `route_export.py` checks its first bytes, writes it
to the exports folder through a partial file and returns the name. Nothing is
rendered in this process. ADR 0028.

**`nutrition/diary.py` is where the diary's one rule lives.** `log_food` takes a
product id and a weight and nothing else; it reads the product and computes the
entry. There is no energy or macronutrient parameter in the function, in the
request model or in the MCP tool, so there is no caller -- browser, assistant or
external client -- that can put a figure into the diary the database did not
produce. The exception is `estimated = true`, which carries a written basis and
stays visibly apart in every total.

The entry keeps its **own copy** of what it contained, so correcting a product
today cannot rewrite what last month said. A weight that changes is recomputed
from the product rather than scaled: scaling compounds the stored rounding and,
for a product corrected since, carries the old values forward for ever. An entry
with no product behind it cannot be rescaled at all.

Weekdays are computed in Python, never in SQL: measured on 2026-12-27, a Sunday,
Python's `weekday()` says 6, DuckDB's `dayofweek` says 0 and its `isodow` says 7.
One convention, in one function, `diary.weekday_of`.

**`analytics/` holds the judgements, not the routers.** `trend.py` holds the part
every metric shares — the minimum sample size, the robust fit, and the athlete's
own today — and `recovery.py` was the first module to use it. The shape they set
is the one the rest follow:

- A metric names its table, its column and **which way is better**, in one
  mapping. The direction travels with the figure so no screen can colour a
  rising resting pulse and a rising variability the same way, and the column
  name is never interpolated from a request.
- A trend returns the points, how many days carry a value, how many are needed,
  and a fit **only above the minimum**. Below it the points are still returned:
  what is withheld is the claim about direction, not the measurements.
- The fit is robust — a median of the pairwise slopes — because one forgotten
  watch must not move a line that a month of training barely does.
- The minimum, the fit and `local_today` live in `trend.py` rather than in each
  metric's module, so a second copy of the restraint cannot drift from the first.
  `weight.py` is the second module to read them, and it sets `better` to `null`:
  the same half-kilogram is a win to one person and a loss to another, so a
  metric is allowed to have no good direction at all.
- "Today" is an argument, never `date.today()`. There is no such thing as today
  without a zone, and the server's own is not the athlete's; `local_today`
  resolves it from the settings and the API passes it in.
- A figure that cannot be had is `null` and says why, never a zero.
  `balance.py` is the plainest case: a day with no diary entry has no intake
  rather than an intake of nothing, a day without Garmin's total has no
  expenditure rather than one rebuilt or estimated, and today has no balance
  because neither side is final. Each day carries the reasons as codes, and the
  summary covers only the days that had both figures.

These are the same honesty rules the training-analysis work will need, which is
why they live here and not in the screen that happens to show them first.

**`crypto.py` is the only module that touches a cipher, and it designs nothing.**
The construction is fixed by [ADR 0011](../adr/0011-backup-encryption.md),
because every outcome a test can check — a round trip, a wrong password refused,
a truncated file detected — is also satisfied by constructions that leak the
plaintext. So the module is read against that document rather than against
judgement, and nothing else in the application derives a key or calls a cipher.

**`secret_store.py` is the only module that stores a secret, and it stores it in
one place.** The operating system's keyring, through `keyring`, and nowhere else:
no file, no environment variable, no obfuscated blob, each of which is a password
in the clear with extra steps. It is read at the moment the secret is needed
rather than cached at start-up, because a password held in process memory for the
life of the application is a far longer window than the seconds a backup needs it
for.

What it reports matters as much as what it stores. A keyring that is **locked**,
a system with **no keyring**, and a password that is simply **not stored** are
three different answers that send the user three different ways, so they stay
three states rather than one error; and a keyring call that fails is a state to
report on the Data screen, never an exception that reaches the user, because
eight of the nine screens have nothing to do with backups.

Measured on both supported platforms rather than assumed: a `windows-latest`
runner reports a usable keyring and answers a read cleanly, and a headless
`ubuntu-latest` runner reports none and raises `NoKeyringError` from both
`get_password` and `set_password`. The cheap probe and a real read agree in both
cases, which is what lets Settings ask the cheap one before offering to remember
anything. See [ADR 0014](../adr/0014-the-backup-schedule-and-the-password.md).

The module is named for what it is rather than `secrets.py`, which would read as
the standard library's module to whoever opens the folder next.

**`schedule.py` is the only background work in the process**, and only when one is
configured. It is an asyncio task started in the lifespan: it sleeps until the next
backup is due and wakes once, because the performance budget allows no polling and
an idle server must cost nothing. `backup_schedule: "off"` starts no task at all.

Ten details carry weight. The first three were designed in; the other seven were
each **measured as a defect in a version of this module that had already been
committed and reviewed** and are written
down so the next person does not reintroduce one:

- **When this computer last backed up is read from what it wrote, in the folder
  it is writing to.** Two tests, not one. The folder alone is wrong because a
  mirrored folder also holds the *other* computer's backups, and treating one of
  those as "we are covered" would let this machine's data go unbacked for as long
  as the other kept writing. The `written` list in `backup-seen.json` alone is
  wrong because it records a write to *any* folder: measured, pointing the
  setting at a new folder reported it as covered by a backup that had never been
  in it, and the new folder stayed empty for a day.
- **The write runs in `asyncio.to_thread`.** `EXPORT DATABASE` is synchronous and
  takes seconds on a real database; on the event loop it would freeze every
  request. It then takes the same `threading.RLock` in `db.py` that serialises a
  manual backup against a restore, so no new lock was needed. Reading the keyring
  goes to a thread for the same reason: an unlock prompt blocks until somebody
  types into it.
- **A reported problem survives the wait.** The state is not reset to "waiting" at
  the top of each pass: a schedule blocked for want of a password spends a day
  waiting and a moment reporting, so the Data screen would otherwise always see a
  schedule that looks healthy and never runs. Only a run that worked clears it.
- **The settings are re-read on every pass, and a change wakes the task at once.**
  Measured: the first version captured the object at start-up, so turning the
  schedule on did nothing until restart, turning it off left it writing every
  night, a new backup folder was ignored, and storing the password a blocked
  schedule was waiting for changed nothing for up to a week. `set_settings` is the
  one hook; storing or forgetting the backup password calls `wake_the_schedule`
  directly. `off` still runs no task, so turning it on **starts** one.
- **A failure backs off to the interval.** Measured: a fresh install whose every
  write failed asked for twenty seconds over and over — an export attempt three
  times a minute against a full disk. The grace period is for a backup owed from
  before the machine was switched on; it is not a retry interval.
- **Retention deletes only what the schedule itself wrote.** Scheduled copies
  carry a `-scheduled` label and a file must match that *and* be in the `written`
  list before it may go. Measured with the first version, which tested only the
  list: a backup the user had made by hand qualified, and `keep=1` deleted it.
- **The "a backup arrived from another computer" offer is recomputed after every
  run.** Measured: the rotation promoted a foreign `…-latest` to `…-last-week` and
  wrote its own `latest`, and `/api/meta` went on offering `latest` — which by
  then held this computer's data. The file survived under the other name; the name
  in the offer was the lie.
- **A wake re-reads; it does not mean a backup is due.** Measured: the first wake
  reported nothing to the loop, which fell through to the write, so every
  interface language change took a backup — `set_settings` is called for any
  change. `_wait` now returns whether it was woken, and only the three settings
  the schedule actually reads wake it.
- **A run into a mirrored folder is held while a backup from elsewhere is still
  offered.** Measured with both rotation files foreign, which is what a second
  computer leaves: one run destroys their newest backup, and the offer appears at
  start-up twenty seconds before that run. State `holding`, released by a
  dismissal or a restore, both of which wake the schedule. An ordinary folder is
  never held — there the schedule writes under a fresh timestamp.
- **Shutdown waits for an export still running in its thread.** Cancelling the
  task does not stop the thread: `asyncio.to_thread` hands back a future and
  cancelling the await returns at once. So the export is held under its own future
  and awaited in `Schedule.stop`. Without that, "cancellation is awaited" would be
  a claim about a thread nobody was waiting for, and a write in progress at exit
  would leave a `.partial` file where a sync client would upload it.

A mirrored folder with no stored password is `needs_password`, a **visible state**
— never a quiet redirect into the unmirrored fallback, which would hand the user a
local-only backup while the interface said cloud.

## Serving the frontend

The built frontend is static files inside the package. `SpaStaticFiles` serves a
real file when one exists and `index.html` otherwise, so client-side routes work
on a refresh.

The fallback used to swallow unknown API paths: with the frontend built,
`/api/nonsense` returned the HTML index with status 200. The backend returns
error codes and data, never HTML, so `/api/{rest:path}` now answers
`{"code": "not_found"}` with status 404 and the fallback keeps to page paths.

The user guide rides along. `frontend/vite.config.ts` copies `docs/user/{en,pl}/*.md`
and the pictures those chapters show into `static/guide/` at build time, so the
wheel and the one-file executable carry it exactly as they carry the interface,
and the Help screen (`/help`, `/help/<chapter>`) works offline and describes the
installed version. The development server reads the same files from `docs/`
directly. `guide/` is exempt from the page fallback: a missing chapter is a 404,
where it had been the application's own page with a 200. The chapters are
rendered by `frontend/src/lib/markdown.ts`, a hand-written renderer for the subset
of Markdown the guide uses, which escapes every piece of text before marking it
up; `ui_help.robot` opens every chapter in both languages and fails on markup left
over or a picture that does not load, so a construct the renderer does not know
cannot reach a reader unnoticed.

## The MCP mount

The MCP server is mounted at `/mcp` in the same process. FastAPI's outer router
redirects `/mcp` to `/mcp/` with a 307 before a sub-application is reached, which
breaks clients that do not follow redirects on a streaming request. A pure-ASGI
middleware rewrites the path at the outer edge instead, so nothing buffers the
stream.

Resources are loaded with `importlib.resources`, never relative to `__file__`,
because a one-file executable unpacks to a temporary directory.
