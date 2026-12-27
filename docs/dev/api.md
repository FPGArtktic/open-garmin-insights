# HTTP API

Everything under `/api`. JSON in, JSON out, loopback only, no authentication:
the server is reachable only from the machine it runs on, and within it only
from its own page or a program that is not a browser (`guard.py`).

Describes: `src/open_garmin_insights/api/` — `router.py`, `activities.py`,
`export.py`, `backup.py`, `garmin.py`, `balance.py`, `photo.py`, `fasting.py`,
`schemas.py`, `deps.py`.

## Rules

- **Only this application's own page, and programs that are not a browser, get
  an answer** (`guard.py`, [ADR 0029](../adr/0029-another-site-is-kept-out.md)).
  A `Host` that is not `127.0.0.1`, `localhost` or `::1` is answered
  `{"code": "foreign_host"}` with 421, on every path. A write whose `Origin`
  differs from the page's own scheme, name and port, and an `/api` or `/mcp`
  request whose `Sec-Fetch-Site` is not `same-origin` or `none`, are answered
  `{"code": "foreign_origin"}` with 403. A test client must therefore use
  `http://127.0.0.1` as its base address: Starlette's `testserver` is refused.
- **The backend returns error codes and data, never translated sentences.** A
  client turns `{"code": "not_found"}` into a message in the active language.
  This is what keeps the two UI languages honest.
- Units are in the key names: `distance_m`, `duration_s`, `kcal`, `kg`.
- Unknown paths under `/api` return `{"code": "not_found"}` with status 404, not
  the HTML index. Anything outside `/api` falls through to the frontend so
  client-side routes survive a refresh.
- Routers are thin: they validate and call business logic.
- **A body that does not fit a schema is answered `{"code": "invalid"}` with
  status 422, and what was wrong is logged as its kind and location only.**
  Pydantic's own `detail` would reach the frontend as `error.[object Object]`,
  which is why it is replaced. It is not logged either, because a pydantic error
  carries `input`, the value it rejected -- and for a missing field that `input`
  is the whole body. Two requests here take a password beside a required
  `filename`, so logging the error whole put the backup password in the log.
  Two rules follow for any schema that carries a secret: **no password field
  carries `min_length`** (the length is checked in the handler, against
  `crypto.check_password`), and **no field whose absence is an error sits beside
  one** -- it is defaulted and refused in the handler, as `acknowledged` is.
- **There is no interactive documentation page.** FastAPI's Swagger UI loads its
  CSS and JavaScript from `cdn.jsdelivr.net`, which breaks the rule that nothing
  comes from a CDN, and since those are the browser's own requests the offline
  guard in `http.py` cannot stop them: an offline user opening the page would
  still reach the internet. So `docs_url` and `redoc_url` are `None`, and a test
  checks that nothing the application serves links outside the machine.
  The schema itself is local and stays available at `/api/openapi.json`.

## Endpoints

| Method | Path | Returns |
|---|---|---|
| GET | `/api/health` | liveness, schema version, offline flag |
| GET | `/api/meta` | everything the frontend needs on first paint |
| POST | `/api/folders/{which}/open` | show `backups` or `exports` in the system's file manager, by name only; `404 unknown_folder`, `409 folder_missing`, `503 folder_open_unavailable` |
| POST | `/api/quit` | stop the application after answering 202; `409 quit_unavailable` where there is no server to stop |
| GET | `/api/settings` | the settings the UI may edit |
| PUT | `/api/settings` | applies the fields sent, returns the new settings |
| GET | `/api/meal-slots` | the diary's meals, in display order, each with how many entries it holds |
| POST | `/api/meal-slots` | add a meal, last in the order; `409 meal_slot_name_taken`, `meal_slot_needs_a_name`, `too_many_meal_slots` (12) |
| PUT | `/api/meal-slots/order` | every meal's id in the new order, each once; `409 meal_slot_order_incomplete` |
| PUT | `/api/meal-slots/{meal_slot_id}` | rename a meal; its entries stay with it; `404 unknown_meal_slot`, `409 meal_slot_name_taken` |
| DELETE | `/api/meal-slots/{meal_slot_id}` | remove an empty meal; `409 meal_slot_in_use` when it holds entries, `409 last_meal_slot` |
| GET | `/api/activities` | one page of activities, newest first |
| GET | `/api/activities/sports` | the sports present, with counts and totals |
| GET | `/api/activities/{activity_id}` | one activity, with laps, zones, series and its session type |
| PUT | `/api/activities/{activity_id}/session-type` | set the athlete's own session type, or clear it with `null` |
| GET | `/api/activities/{activity_id}/sets` | a strength session's sets, with flags and a summary |
| PUT | `/api/activities/{activity_id}/sets/{set_index}` | the athlete's own exercise label, load and exclusion for one set |
| GET | `/api/activities/{activity_id}/lengths` | a pool session's lengths, with flags, a summary and each stroke's figures |
| PUT | `/api/activities/{activity_id}/lengths/{length_index}` | leave one length out of the figures, or put it back |
| GET | `/api/activities/{activity_id}/range` | what a stretch of the activity was, computed over its stored records |
| GET | `/api/activities/{activity_id}/route` | the recorded positions, with everything near the start and the finish already removed |
| POST | `/api/activities/{activity_id}/route-export` | writes a route video or image the page drew into the exports folder |
| GET | `/api/tiles/{z}/{x}/{y}.png` | one map tile under the route, from the disk or fetched once from the tile server |
| GET | `/api/session-types` | typed sessions, newest first, with how many of each type |
| GET | `/api/progress` | one metric across one sport's sessions of one type, in comparable series |
| GET | `/api/progress/catalogue` | typed sports with their sessions per type, and each type's metrics |
| GET | `/api/activities/imports` | the import log, newest first, with totals |
| POST | `/api/activities/import` | multipart upload of `.fit` files and `.zip` archives |
| GET | `/api/activities/watch` | folders that hold `GARMIN/Activity`, and the one last used |
| POST | `/api/activities/watch` | import every activity file in a mounted watch folder |
| GET | `/api/recovery` | the newest sleep, variability and all-day row, and every trend |
| GET | `/api/recovery/{metric}` | one recovery metric over a window |
| GET | `/api/weight` | the body-weight log and its trend, one entry per day |
| PUT | `/api/weight` | records or replaces the athlete's own figure for a day |
| DELETE | `/api/weight/{day}` | removes the athlete's own figure for a day |
| GET | `/api/fasts` | the running fast, one page of the ended ones, and the last goal |
| POST | `/api/fasts` | starts a fast, now or at a time already past |
| POST | `/api/fasts/{fast_id}/end` | ends the running fast, now or at an earlier time |
| PATCH | `/api/fasts/{fast_id}` | corrects a fast's start, end, goal or note |
| DELETE | `/api/fasts/{fast_id}` | deletes a fast, running or ended |
| GET | `/api/export` | the tables a plain export would write, with row counts |
| POST | `/api/export` | writes one CSV or JSON archive into the exports folder |
| GET | `/api/backup` | the backup folder, its files and which is newest |
| POST | `/api/backup` | writes one `.ogibackup` into the backup folder |
| POST | `/api/backup/inspect` | verifies one backup and describes what it holds |
| POST | `/api/backup/restore` | replaces every row from one backup |
| POST | `/api/backup/seen` | stops offering one backup that arrived from elsewhere |
| POST | `/api/backup/upload` | multipart upload of one `.ogibackup` into the folder |
| GET | `/api/backup/password` | whether a password is stored, and whether the keyring answered |
| PUT | `/api/backup/password` | stores the password the schedule uses, after consent |
| GET | `/api/nutrition` | one day of the diary: slots, entries, totals, target, water |
| GET | `/api/balance` | energy eaten against energy burned, day by day, with a summary |
| GET | `/api/charts/catalogue` | every metric a chart may show, with its ranges, marks and point budget |
| GET | `/api/charts/series` | one chart's points, computed by the function its screen uses |
| GET | `/api/charts/layouts` | saved layouts by name, each read without trusting it |
| POST | `/api/charts/layouts` | saves a new layout; 201 |
| PUT | `/api/charts/layouts/{layout_id}` | replaces a layout's name and charts |
| DELETE | `/api/charts/layouts/{layout_id}` | deletes a layout; 204 |
| POST | `/api/nutrition/entries` | logs a portion of a product; no energy field |
| PATCH | `/api/nutrition/entries/{food_log_id}` | changes a portion, or accepts an estimate |
| DELETE | `/api/nutrition/entries/{food_log_id}` | removes one entry |
| POST | `/api/nutrition/estimates` | stores several guessed portions in one meal, all or none; 201 |
| POST | `/api/nutrition/photo` | sends one photograph to the local model and returns its proposal; stores nothing |
| POST | `/api/nutrition/copy` | adds one meal or a whole day onto another date |
| POST | `/api/nutrition/water` | records a drink |
| DELETE | `/api/nutrition/water/{water_log_id}` | undoes one drink |
| GET | `/api/nutrition/targets` | the default target and any weekday overrides |
| GET | `/api/nutrition/targets/day` | the target in force on one day, and whether it is an override |
| PUT | `/api/nutrition/targets` | sets the default target or one weekday's |
| DELETE | `/api/nutrition/targets/{weekday}` | drops a weekday override |
| GET | `/api/food` | searches this installation's own products |
| GET | `/api/food/recent` | the products this diary actually uses |
| GET | `/api/food/ean/{ean}` | one product by barcode |
| POST | `/api/food` | adds the user's own product |
| GET | `/api/recipes` | every recipe, with what each one holds |
| POST | `/api/recipes` | adds a recipe, which may start empty |
| GET | `/api/recipes/{recipe_id}` | one recipe and its ingredients |
| PATCH | `/api/recipes/{recipe_id}` | changes a recipe; entries already written are untouched |
| DELETE | `/api/recipes/{recipe_id}` | removes a recipe; entries made from it stay |
| POST | `/api/nutrition/recipe-entries` | logs a portion of a dish, in grams of the finished dish |
| POST | `/api/off/lookup` | finds a product by barcode: own products, the imported catalogue, then Open Food Facts |
| POST | `/api/off/search` | searches Open Food Facts by name; returns candidates only |
| GET | `/api/catalogue` | the imported catalogue's size, newest import, and the running or last import |
| POST | `/api/catalogue/check` | checks a dump on disk from its footer, without reading its rows |
| POST | `/api/catalogue/import` | starts importing a dump in the background; 202 |
| DELETE | `/api/catalogue/import` | cancels the running import; the catalogue stays as it was |
| DELETE | `/api/catalogue` | removes every product from the catalogue |
| GET | `/api/catalogue/search` | searches the catalogue by name or brand; returns candidates only |
| GET | `/api/jobs/events` | server-sent events from every running job; 204 when none runs |
| GET | `/api/garmin` | whether Garmin is connected, how the last sync ended, when the next runs, each stream's last day, the running or last sync |
| POST | `/api/garmin/login` | signs in with an email and a password; says whether Garmin wants a second factor |
| POST | `/api/garmin/login/code` | finishes a sign-in with Garmin's code |
| POST | `/api/garmin/logout` | forgets the tokens on this computer; returns the status |
| POST | `/api/garmin/sync` | starts a sync in the background; 202 with the job's state |
| POST | `/api/garmin/sync/cancel` | asks the running sync to stop before its next request |
| POST | `/api/llm/models` | asks a model endpoint what it serves |
| GET | `/api/assistant/status` | the backend and model the assistant would use, and the first thing missing; reads no secret |
| GET | `/api/assistant/prompt` | the system prompt exactly as it would be sent today, for the read-only view |
| POST | `/api/assistant/chat` | asks one question and runs the tools the model calls; returns the answer and every call made |
| POST | `/api/assistant/test` | asks the chosen model one trivial question with no tools and times the answer |
| GET | `/api/assistant/claude-key` | whether a Claude API key is stored, and whether the keyring could be asked; never the key |
| PUT | `/api/assistant/claude-key` | stores the key in the OS keyring |
| DELETE | `/api/assistant/claude-key` | removes it from the keyring |
| POST | `/api/assistant/claude-models` | lists the Claude models the stored key may use |
| DELETE | `/api/backup/password` | removes it, so the schedule asks for one again |

Every route the application serves is in that table, and a test says so: it reads
the generated OpenAPI document and compares it with the table, because this list
had fallen behind the code once already -- the whole nutrition family was missing
from it for as long as it existed, and only a reader counting rows would have
found that.

`GET /api/health` is also the CI smoke test: every workflow that starts the
application asks for it and shuts the application down again.

`PUT /api/settings` applies only the fields present in the body. Secrets are not
settings: the Garmin password is used once and discarded, and API keys go to the
OS keyring, so neither can be read or written here.

**`backup_dir` is checked in the handler, not in the schema**, because the answer
has to be a code the interface can turn into a sentence and a `422` from pydantic
carries a validation error instead. Three refusals, each `400` with a `code`:

| code | what was sent |
|---|---|
| `path_not_absolute` | a relative path, which would resolve against whatever folder the application was started from |
| `path_not_a_folder` | a path that exists and is a file |
| `destination_unwritable` | a folder that could be neither found nor created, such as a path inside a file |

Writability is established by writing: the folder is created if it is missing,
then a probe file is written and removed. An accepted folder therefore exists
when the request returns, and holds nothing the application put there.

Changing `backup_dir` **recomputes the offer of a backup from another computer**.
That offer is otherwise worked out at start-up and after a scheduled write, which
was enough while only a hand-edited settings file could change the folder. The
schedule reads the folder on every run, so without this the notice would go on
describing the old folder while the schedule held for a backup the Data screen
was not offering, with no way out but a restart.

`POST /api/llm/models` asks an OpenAI-compatible endpoint for `GET /v1/models`,
so nobody has to type a model identifier. A `POST` although it reads: it reaches
out to something outside the application and is pressed deliberately, and a `GET`
would invite a client to ask on every page load. The address is in the body
rather than read from the settings, because the button is pressed on a field the
user is still typing in.

Three measurements against running runtimes decide what the answer may be assumed
to be, and they are recorded in `llm/discovery.py` beside the code that relies on
them:

- **Only `id` is always present.** One runtime returned `{id, object, created,
  owned_by}` and nothing else; the other added `name`, `description` and a
  `status`. The list is built from `id`; the rest is passed through when it
  happens to be there.
- **`loaded` is three-valued.** `true`, `false`, and `null` for an endpoint that
  said nothing about it. Only `status: unloaded` was observed, so only that is
  read as "not loaded".
- **The address is normalised.** Both runtimes serve the list at `/v1/models`,
  but a user pastes either the base or the OpenAI-compatible root, and appending
  blindly asks for `/v1/v1/models` and gets a `404` -- which this endpoint would
  then report, correctly and uselessly, as "not an OpenAI-compatible endpoint".
- **The scheme is assumed, and an address that is not one is refused here.** An
  address is commonly written without one -- `127.0.0.1:11434` -- and `httpx`
  parses that with **no host at all**: measured, `httpx.URL("127.0.0.1:11434")`
  gives scheme `''`, host `''` and the whole thing as the path, while
  `httpx.URL("localhost:11434")` gives scheme `localhost` and host `''`. With no
  host the offline guard saw no loopback address and answered
  `llm_offline_blocked`, telling a user who had typed a loopback address to use a
  loopback address. `http://` is assumed instead, as a browser does with the same
  text. In the other direction, `httpx.InvalidURL` is **not** an
  `httpx.HTTPError`, so `http://127.0.0.1:abc` escaped every `except` below and
  came back as `500`: a crash report for a typing mistake. It is caught and named.
- **The address is judged where it is stored too**, not only where it is asked.
  Naming a model by hand is for a runtime that will not answer `/v1/models`, so
  that path never asks and nothing else would look at the address until the
  assistant tried to use it. `PUT /api/settings` runs the same `models_url` and
  refuses with `400 llm_not_an_address`.

Every failure is `502` with its own code, because the six are fixed by six
different things: `llm_no_endpoint`, `llm_not_an_address`, `llm_offline_blocked`,
`llm_refused`, `llm_timed_out`, `llm_not_compatible`. They are declared in
`DISCOVERY_CODES` rather than left to be found, because they reach `detail=`
through a variable and the sentence-parity test reads literals out of the source.

**Discovery is allowed in offline mode**, because a model on a loopback address
is not a network service and a local runtime is what offline mode is for.
`http.py` draws that line; this endpoint only reports which side of it the
address fell on. `measured` is `false` for every model and stays false until the
`llm` conformance suite has been run against it.

`GET /api/activities` pages with `limit` (1-200, default 50) and `offset`, and
filters with `sport`. `GET /api/activities/sports` is declared before
`/api/activities/{activity_id}` so the literal path wins over the parameter.

`GET /api/activities/{activity_id}` returns its time series **already aggregated
to at most 2 000 points**, averaged per bucket in DuckDB rather than in Python.
`sampled_from` says how many records the activity actually holds, so the
interface can state what it is showing. A column absent for the whole activity -
a kayak has no cadence and no power - comes back as `null` rather than as a list
of nulls, so the screen knows not to draw that chart at all. `last_elapsed_s` is
the last record's time: each drawn x is the **first** time in its bucket, so the
last one can stop short of the end, and a selection dragged to the edge reaches
this instead.

**A stretch of an activity** ([ADR 0031](../adr/0031-selecting-a-range-on-a-chart.md)).
`GET /api/activities/{activity_id}/range?start_s=&end_s=` returns what the
records between two elapsed times were, computed in `analytics/selection.py`
over the stored records and never over the points a chart drew. Both bounds are
required, from 0 to 10 000 000 s; a bound outside that, `nan`, `inf` or a missing
one is `422`, and an unknown activity `404 not_found`. Bounds given backwards are
swapped. The stretch snaps to the records inside it: `start_s` and `end_s` are
the first and last of them, beside `requested_start_s` and `requested_end_s`, and
`record_count` says how many. Fewer than two records is no stretch, and every
figure that needs an interval is then `null`, never `0`. The figures:
`elapsed_s`, `moving_s` (the session types' moving rule, except that in a swim
only a speed of nought stands still), `distance_m` (covered from the first record
to the last), `moving_distance_m` and `avg_speed_mps` (that distance over the
moving time that carried it), the time-weighted `avg_hr_bpm`, `avg_cadence_rpm`,
`avg_power_w` and `avg_temperature_c`, `start_altitude_m`, `end_altitude_m`,
`elevation_gain_m` and `elevation_loss_m` (the route's hysteresis, scaled to the
watch's own climb), `hr_zones` (time in each of the file's zones, a reading on a
boundary in the zone below) and `lap_indexes` (the laps the stretch shares time
with).

**The route** ([ADR 0027](../adr/0027-the-route-and-its-privacy-radius.md)).
`GET /api/activities/{activity_id}/route` returns the positions with every one
within `privacy_radius_m` of the first **or** the last stored position already
taken out, by great-circle distance computed in DuckDB. That radius is a
minimum: each end's hidden circle is centred on a point moved off it by a keyed
shift of up to half the radius, and is wider by as much
([ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md)); neither
the shift nor the middle is in the answer. The radius is the
setting, never a parameter: the only parameter is `points` (10 to 2 000, default
2 000), and anything else in the query is ignored. The answer carries
`privacy_radius_m`, `positioned_records` (positions stored), `hidden_records`
(positions removed), `sampled_from` (positions left before thinning), `segments`,
`bounds` (`south_deg`, `west_deg`, `north_deg`, `east_deg`, of what is sent, or
`null` when nothing is) and `track`: parallel lists `latitude_deg`,
`longitude_deg`, `elapsed_s`, `altitude_m`, `distance_m`, `moving_s`, `ascent_m`
and `segment`. A stretch
removed in the middle of the activity starts a new `segment` rather than being
bridged.

`distance_m`, `moving_s` and `ascent_m` are counters for the route video
([ADR 0028](../adr/0028-the-route-video-and-image.md)). **With anything hidden
they count the drawn route only** ([ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md),
decision 6): each starts at zero on the first point sent, stands still across a
hidden gap, and `totals` are the drawn stretches' sums, so no figure says how long
a hidden stretch was; `elapsed_s` then counts the drawn stretches' time the same
way, from zero and standing still across a gap. With the radius off they count from the start of the activity, over every
record. Moving time uses the session types' rule (an interval of at most 10 s at no
less than 0.5 m/s, or with no speed recorded). Climb counts a rise only once the
altitude stands 1 m above a reference height that follows a fall only once the
fall reaches 1 m: a plain sum of every rise came to 3.3 times the watch's own
gain at the median over the author's activities, which is the barometer's noise.
Each counter is scaled by the activity's own figure over the records' figure for
the whole activity. With the radius off, `totals` (`distance_m`, `moving_s`,
`ascent_m`) carries the activity's own figures, with `avg_speed_mps`, the average
speed the activity screen shows; with anything hidden, the drawn route's, with
their distance over their moving time. An activity with no elevation gain of its own gets `null` for every
`ascent_m` and for `totals.ascent_m`; one whose gain is 0 counts 0 throughout.

**A map tile.** `GET /api/tiles/{z}/{x}/{y}.png` answers one 256-pixel PNG of the
standard OpenStreetMap map, for the route map to draw under the track (ADR 0007).
It is served from the disk while the tile server's caching headers allow it, and
for seven days when they say nothing; otherwise this one tile is fetched through
`http.py`, conditionally if an older copy is kept, and nothing else is: no
neighbour, no other zoom. The header `X-Tile-Cache` says `hit` or `miss`.
Refusals: `404 tile_out_of_range` for a zoom above 19 or a column or row outside
the world, before anything is asked; `409 tiles_offline` in offline mode when the
tile is not already on disk -- offline, nothing is fetched; `502 tiles_unreachable`
when the tile server failed, refused or sent something that is not a PNG, and no
copy is kept. After a `403` or `429` from the tile server nothing is fetched for
ten minutes, and kept tiles are still served.

**Writing a route video or image.**
`POST /api/activities/{activity_id}/route-export?size=portrait|square|landscape`
takes the finished file as the raw request body, as the page rendered it, and
writes it into `<documents>/open-garmin-insights/exports/` as
`route-<YYYYMMDD>-<size>.<kind>`, the date being the activity's local date and a
counter appended when the name is taken; nothing already there is replaced. It
answers `{filename, directory, kind, bytes}`. The kind comes from the first bytes
(`png`, `mp4` by its `ftyp` box, `webm` by its EBML header), never from the
request. The body must be declared as `application/octet-stream`, `image/png`,
`video/mp4` or `video/webm`: the three content types an HTML form can send are
refused with `415 unsupported_media_type`, as is a request that declares none, so
a page on another site cannot have a browser send one without asking first. Other
refusals: `400 not_a_route_export` (empty, or none of the three kinds),
`413 too_large` (over 256 MiB), `409 nothing_visible` (the privacy radius hides
the whole route), `404 not_found`, and `422` for a size that is not one of the
three. The file is written under a partial name and renamed into place, so a sync
client never sees half of it; a refused or failed upload leaves nothing behind.
Nothing is rendered here and the file is never served back. When more positions are left than `points`, every *n*-th is sent, so
every point is a stored record, never an average. An activity with no positions
answers with empty lists; an unknown one with `404 not_found`. The setting
`privacy_radius_m` is an integer from 0 to 5 000, 0 being off; `PUT /api/settings`
refuses anything else with 422, and a stored value outside that range is read as
300.

**Session types** ([ADR 0024](../adr/0024-session-types.md)). Each summary in
`GET /api/activities` carries `session_type` -- the athlete's own type when they
set one, else the rules' -- and `session_type_overridden`; both are `null` and
`false` for a sport the rules do not type. The detail adds a `session_type`
object: the type that counts, `rules_type`, `override_type`, the `rule` that
fired, its `features` and `thresholds` (units in the keys) and the window of
earlier sessions they came from, with `window_days` and `min_sessions`. Every one
of these reads brings the stored types up to date first, which costs one query
when nothing changed. `PUT /api/activities/{activity_id}/session-type` takes
`{"session_type": "race"}` or `{"session_type": null}` and answers with the
object; it refuses `session_type_unknown`, `activity_not_found` (404) and
`session_type_not_for_sport`. `GET /api/session-types` filters by `sport`,
`since`, `until` and `session_type`, pages with `limit` and `offset`, and counts
each type over the other filters; it is the MCP tool `session_types`, answer for
answer. No MCP tool sets a type.

**Sets and lengths** ([ADR 0010](../adr/0010-sets-and-lengths.md)). The detail
carries `strength` when the file held `set` messages and `pool` when it held
`length` messages, each `null` otherwise; they are the answers of
`GET /api/activities/{activity_id}/sets` and `.../lengths`, and of the MCP tools
`strength_sets` and `pool_lengths`, answer for answer. A set keeps the file's
figures (`weight_kg` only when the file's weight was above zero) beside the
athlete's `exercise_label` and `load_kg`; `effective_load_kg` is the one that
counts and `load_source` says whose it is (`athlete`, `watch` or `null`).
`watch_suggestion` is the watch's `category` array without `unknown`, a guess to
word as one. Each set and length carries `flags`, each with a `code`, the `value`
and what it was held to (`limit` for a set; `median` and `ratio` for a length):
`reps_too_fast`, `reps_too_slow`, `set_too_long`, `rest_too_long`,
`strokes_far_below_session`, `strokes_far_above_session`. Summaries count the
rows not `excluded`; `volume_kg` is `null` when no set carries a load. An idle
length counts in `rest_s` and never in a distance, a speed or a SWOLF;
`distance_m` is counted lengths times `pool_length_m`, as `basis` says.
`PUT .../sets/{set_index}` takes `{"exercise_label": ..., "load_kg": ...,
"excluded": false}`, replacing all three (a label of only spaces is none; a load is
above 0 and at most 1000 kg), and refuses `label_too_long` and `set_not_found`
(404); `PUT .../lengths/{length_index}` takes `{"excluded": true}` and refuses
`length_not_found` (404). Both answer with the whole block, since the summary
moves. No MCP tool writes either.

**Progress** ([ADR 0025](../adr/0025-progress.md)). `GET /api/progress` takes
`sport` and `session_type`, and optionally `metric`, `since` and `until`; it is
the MCP tool `progress_trend`, answer for answer. Without dates the window is the
365 days ending at the type's newest session. The answer names the `metric`, the
`metrics` the type offers and which way is `better`, and splits the sessions into
`series` of comparable ones: each with `held_constant` (`measure`, `indoor`, and
`rep_m`, `rep_s` or `distance_m` where they apply), a `unit` for every point's
`value` (`m_per_beat`, `w_per_bpm`, `pct`, `mps`, `w`, `bpm`, `s`), the points
with their `figures` and `confounders`, and a Theil-Sen `trend` -- or `null`
with `withheld` set to `too_few_sessions` or `water_moves_the_boat`.
`excluded` lists every session of the type that could not be measured, with its
`reason`: `too_little_heart_rate`, `no_threshold`, `no_sustained_block`,
`segments_need_speed_or_power`, `no_work_segments`, `too_few_recoveries` or
`no_distance`. Refusals: `sport_not_typed`, `session_type_unknown`,
`session_type_not_comparable` (unclassified), `metric_not_for_type`,
`date_range_invalid`. `GET /api/progress/catalogue` tells the progress view which
sports and types have sessions, so it never asks for a series that cannot exist.

`GET /api/activities/imports` returns the log newest first, with `limit`
(default 50) over the rows and the four totals counted over the **whole** log
rather than the page. Like `/api/activities/sports` it is declared above
`/api/activities/{activity_id}`: FastAPI matches in declaration order and a path
parameter takes any single segment, so a literal path added below it becomes a
request for an activity of that name.

Its `detail` column holds one of two things, and they are told apart by shape. A
lowercase code such as `not_a_fit_file` is a decision this application made, and
the interface has a sentence for it in each language; anything else is the words
of a library that failed and is shown as it came. A duplicate carries no detail
at all, because the result already is the reason. `api.robot` compares the codes
the importer writes against the ones the interface translates, both read from
their own source, so a code added on one side and forgotten on the other fails a
test rather than reaching a Polish screen in English.

`POST /api/activities/import` never fails the batch: every file comes back with
`imported`, `duplicate`, `unsupported` or `error`, and the same outcomes are
written to `import_log`.

**Today `unsupported` means "no session message", so every monitoring, sleep and
HRV file is refused** — `parse_activity` raises on a file without one, and the
author's own 193-file corpus therefore imports as 191 imported and 2
unsupported. *That is the current behaviour, not the intended one.* These types
are meant to be parsed **best-effort** and to fill `daily_summary`, `sleep` and
`hrv`, whose schemas already accept `fit` as a source. Until they are, the
Recovery screen has no way to be filled in offline mode, where FIT upload and
manual entry are the only ways in. Unknown types are still skipped without
failing the batch; that half is already true. *Planned with the Recovery screen;
not implemented yet.*

### Importing from a mounted watch

`POST /api/activities/watch` takes one field, `folder`, and imports every FIT
file in the `GARMIN/Activity` folder at or under it. It answers with the same
`ImportReport` an upload does, because it is the same importer: each file goes
through `import_fit`, so the deduplication, the per-file outcome and the
`import_log` row are the upload path's and not a second copy of them. Importing
the same folder twice therefore reports every file as a duplicate.

Four rules live in the contract rather than in the interface:

- **Read-only, always.** Files are opened for reading; nothing on the watch is
  written, moved or deleted. A failed import cannot cost the athlete data that
  exists nowhere else, which is the only reason reading the device is allowed at
  all. `watch.robot` compares the tree by name, size and modification time
  before and after, on the refused path as well as the successful one.
- **The path must be absolute**, for the reason `backup_dir` learned: a relative
  path resolves against the server's working directory, which is the
  application's own folder and not anywhere the user meant.
- **Only that one folder is read, never below it.** The watch's `Activity`
  folder is flat, and not recursing is what stops a mistyped path from becoming
  a scan of the disk.
- **A folder is remembered only when the import succeeded**, and it is stored
  through `change_settings`, never by saving the running settings object: the
  two differ by the one-off flags (`--offline`, `--port`, `--no-browser` and the
  free port the application picked), and saving the running one makes every one
  of them permanent.

Refusals are `422` with a code: `folder_not_absolute`, `folder_not_found`,
`not_a_watch_folder`, `folder_has_no_activities`, `folder_unreadable`.
`folder_has_no_activities` is deliberately not the same answer as "imported 0
files": a watch straight out of the box has the folder and no files in it, and
the user needs to be told which of the two happened.

`GET /api/activities/watch` offers folders to save typing. **An empty list is an
ordinary answer** and means only that nothing was found where the application
looks -- under `$XDG_RUNTIME_DIR/gvfs` and `kio-fuse`, the usual media roots, and
on Windows the drive letters. A watch held by a desktop MTP client is invisible
to this process, so "no watch connected" is a claim the application cannot make.

This is stage 1 of "Watch import over USB". Talking MTP directly is stage 2 and
needs an ADR first: it would mean the Windows Portable Devices COM API and
`libmtp`, two platform-specific implementations plus a packaging problem, for
something drag-and-drop already covers.

`GET /api/export` and `POST /api/export` are the plain export: CSV or JSON that
any program can open, described in
[ADR 0013](../adr/0013-the-plain-export.md). Two rules live in the contract
rather than in the interface, because anything may call an endpoint:

- **The destination is the configured exports folder and nothing else.** No
  request names a path, so there is no path to traverse.
- **`acknowledged` must be `true`.** The archive is not encrypted and holds every
  GPS position in the database, among them the ones at the user's front door, so
  a caller states that the user was shown that before a file is written. Without
  it the answer is `400 not_acknowledged` and nothing is written.

`tables` empty means every table; naming one puts that table in the file name, so
a single-table export cannot be mistaken for, or overwrite, a whole one. The
answer carries the file name, the folder it landed in, the schema version and a
row count per table.

**An error code comes from the router, not from the status.** `HTTPException`
raised with a lower-case code — `not_acknowledged`, `no_such_table`,
`write_failed`, `destination_unwritable` — is returned as that code;
`{"code": "bad_request"}` is only the fallback for a status raised without one.
Two different 400s have to be two different sentences on screen.

`/api/backup` is restore, where the plain export is readability: the format is
described in [ADR 0012](../adr/0012-the-backup-file.md) and its encryption in
[ADR 0011](../adr/0011-backup-encryption.md). Three rules live in the contract,
because an MCP client or a script never sees the dialog that would otherwise
carry them:

- **A backup is named, never pathed.** Every request names a file inside one of
  **at most two** folders: the configured backup folder, and — only when that one
  is mirrored by a sync client — the fallback under the data directory where an
  unencrypted automatic copy lands instead. A name containing a separator, or not
  ending in `.ogibackup`, is `400 not_a_backup_name` before anything touches the
  disk, so `../../.ssh/id_rsa` is not readable through this endpoint and a file
  outside those two folders cannot be restored by naming it. The second folder is
  in the list because the application writes there: a file it put somewhere it
  will not then look for is not a backup but a dead end, and the file in question
  is a restore's undo. The two are an allow-list, never a search.

  **Nothing this application writes takes a name the other folder is using**: all
  four writers — the undo, the pre-migration copy, an upload and `POST /api/backup`
  — pass the other folder to `unique_path` as `avoid`. That is not the whole story,
  because **the configured folder is written by a sync client too**, so a file can
  arrive there under a name the fallback already uses and no care at the writing end
  prevents it. So a request can say which it means: `elsewhere` on
  `/api/backup/inspect` and `/api/backup/restore` is what the listing reported for
  the row, and it decides only which folder is tried first. Both are always tried,
  so a caller that sends nothing — an MCP client, a script — reaches every file as
  before. A restore replaces every row in the database, and "you got the other one"
  is not an answer there.
- **An unencrypted backup needs `acknowledged`.** Its Parquet members are
  readable by anything, GPS positions included, so the warning the plain export
  carries applies unchanged. A request with a password is the safe case and needs
  no acknowledgement.
- **A restore always needs `acknowledged`, whatever the file.** It replaces every
  row in the database, and in a single-user application those rows exist nowhere
  else.
- **Storing the schedule's password needs `consent`.** The password leaves this
  application's keeping for the platform's own store, where it stays between
  sessions so the schedule can read it with nobody at the keyboard, so it is not
  stored on a single click. `DELETE` removes it again, so the consent is
  revocable. Like `acknowledged`, the field is **defaulted and refused in the
  handler**: a required field would make a request that omits it a validation
  error, and a validation error carries the body that caused it.

The three password endpoints never report the password and offer no way to check
one: the answer is the keyring's `state` and whether something is `stored`, and
verifying a password means writing a backup with it. `GET` is deliberately **not
folded into `/api/meta`**, which is asked on every page load: reading a secret
can make the platform put an unlock prompt in front of the user, and a prompt
nobody asked for on every load is worse than the question it answers. All three
are plain `def`, not `async`, because the keyring call can block while the
platform asks the user to unlock it, which on the event loop would hold up every
other request in the process. `PUT` and `DELETE` both wake the schedule: its
no-password branch backs off for a whole interval, so without that a password
stored now would leave it reporting `needs_password` for up to a week.

`GET /api/backup` describes those folders **without any password**: an encrypted
backup carries its creation time in its plaintext header on purpose, so the
screen can be drawn, and a file newer than the local database noticed, before
anyone types anything. A file in the folder that is not a readable backup is left
out rather than shown as broken — the folder is the user's own and may hold
anything, a *directory* named like a backup included, which an earlier bug
produced. It also returns this build's own `schema_version`, because comparing it
with a backup's is the only reason either number is worth showing: lower in the
file means the restore migrates it forward, higher means it cannot be restored at
all.

`directory` at the top level is the configured folder, the one the screen names.
`files` covers both folders, and each file carries its own `directory`: `null` for
the configured one, the path for the fallback. Repeating the folder already shown
at the top against every row would bury the handful that are somewhere else, which
is the only thing worth saying.

It also reports `synchronised_by` and `synchronised_because` when the folder looks
like one a desktop sync client mirrors, so the screen can say *why* a password has
become compulsory. The reason is phrased as something the user can check — "the
OneDrive environment variable points at it" — rather than something they have to
take on trust, because the detection is a guess. There is no switch that turns a
wrong guess off: the recourse is to choose a different folder, which is why the
reason has to be specific enough to act on. Both are `null` for an ordinary
folder. See
[database.md](database.md#deciding-that-a-folder-is-one-a-sync-client-mirrors) for how the
guess is made.

`POST /api/backup` then refuses an unencrypted write into such a folder with
`cloud_needs_password`, *before* the acknowledgement is considered. The
acknowledgement covers a readable file that stays on this computer; it cannot
cover one that leaves it, because the dialog the user answered did not say it
would be uploaded. The folder itself is not refused and is still listed: it is the
unencrypted write that stops being possible, and a password still writes there
normally. The screen reads `synchronised_by` and requires the password *before*
enabling the button, so the refusal is something the user is told rather than
something they discover by pressing a button that cannot work.

`POST /api/backup/inspect` verifies the checksums *and* returns the manifest, in
one call, because the summary a user confirms must be a summary of a file already
shown to be whole. That is what lets someone notice they are about to restore
last month's file instead of yesterday's: the answer carries the creation time,
the schema version and a row count per table.

`POST /api/backup/restore` writes a safety backup of the current database first and
reports its name. The copy is named `-before-restore`, because it is the undo and
the screen that names it offers a reload that clears the line. It inherits the
request's password **only when the file being restored is itself encrypted**, so a
restore from an encrypted file never leaves an unencrypted copy behind, and a
password typed for one row never locks the undo for another. `schema_version_restored`
and `schema_version_now` differ when an older backup was migrated forward.

A restore is refused with `job_running` (409) while a background job runs, and no
job starts while a restore does: a restore closes the connection a worker reads
through. See [Progress reporting](#progress-reporting).

When that copy would be unencrypted *and* the backup folder is synchronised, it is
written under the data directory instead and `safety_backup_directory` says where —
set only in that case, so an unchanged folder is not repeated back. See
[database.md](database.md#where-an-automatic-copy-lands). This is the one path by
which an unencrypted copy of everything could have reached a folder that uploads it
without anybody being asked, since it does not go through `POST /api/backup`.

`POST /api/backup/upload` only *places* a file; it restores nothing. The name is
checked, `unique_path` guarantees it never replaces a file already in the folder,
and the file is read back once to confirm it is a backup at all — an upload that
is not one is deleted again and answered `400`. It lands in the **second** folder
whenever there is one, and `directory` in the answer says so: the user handed the
file over to restore from, not to publish, and writing it into a mirrored folder
would upload a readable copy of somebody's whole history within seconds of them
choosing it. Refusing instead would mean an unencrypted backup could not be
restored at all on a machine whose Documents are in OneDrive, which is most Windows
machines; since both folders are listed and both can be restored from, the second
one costs the user nothing. Uploads above 512 MiB are refused
as `upload_too_large`: one person's training history is megabytes, and an
unbounded upload into the backup folder is a way to fill the disk.

`/api/meta` carries `arrived`: a backup in the configured folder that **this
installation did not put there**, or `null`. Two computers sharing a folder through
a sync client is last-backup-wins, and the one that was switched off has no way of
knowing a newer file turned up, so the application looks when it starts.

It is computed **at start-up**, and held on the application state. The question it
answers — "did something arrive while this computer was off" — is a question about
starting up, and computing it per request would put a folder scan on the path to
every screen's first paint. It is worked out **again, not cleared**, after a restore
and after a dismissal, because those are the two moments its answer changes and a
folder can hold more than one backup from elsewhere: clearing would swallow the next
one. Without the refresh after a restore the application goes on offering the backup
the user has just restored, for the rest of the session.

`schedule` beside it reports what the backup schedule is doing: its state, the
configured interval, when the next backup is due, when the last one ran, how many
it has written, and an **error code** rather than a sentence, because the backend
returns codes and data and the frontend holds the wording in both languages.
`needs_password` and `holding` are states, not failures. A mirrored folder with no
stored password is something the user has not finished setting up; `holding` means
a backup from another computer is still being offered and rotating would destroy
it, so `POST /api/backup/seen` and the restore endpoint both release it. Its code says *why*
the password is missing — `no_password`, `keyring_locked` or
`keyring_unavailable` — because those send the user three different ways and
`secret_store` exists so they are never collapsed into one. `detail` is
deliberately **not** served — it can name a path or a keyring backend.

`arrived` is recomputed after each scheduled run as well, not only after a restore
and a dismissal. Measured: the rotation promoted a foreign `…-latest` to
`…-last-week` and wrote its own `latest`, and the offer went on naming `latest`,
which by then held this computer's data.

What it compares against is a marker file beside the database, never a row in it:
see [database.md](database.md#which-backups-this-computer-has-already-seen). Its
`schema_version` and `created_at` come from the plaintext header, so an encrypted
backup is described without a password, and `too_new` means the restore endpoint
would refuse it — the interface then says "update first" rather than offering
something that cannot work.

`POST /api/backup/seen` takes `filename` and `elsewhere`, exactly as inspect and
restore do, and records that file's **creation time** as seen. By time rather than
by name, so one dismissal silences everything older too; by name alone the same
offer would return at every start.

### Recovery

`GET /api/recovery?days=` answers with the newest row of `sleep`, `hrv` and
`daily_summary` and with a trend for each of the five metrics in
`analytics.recovery.RECOVERY_METRICS`. The three rows are read **independently**:
sleep arrives in the morning and a daily summary fills up as the day goes on, so
demanding one shared date would blank the screen on most days.

One request rather than five: the screen draws five charts, and five round trips
for a handful of numbers each would cost more in latency than the numbers are
worth.

Each trend carries `days_with_data` and `days_needed`. Below `days_needed` —
seven — `trend` is `null` and the points are **still sent**: what is withheld is
the claim about direction, not the measurements. The fit is a Theil-Sen line, a
median of the pairwise slopes, so one forgotten watch cannot swing it.

`change_over_span` is the change across `span_days`, the distance between the
first and the last measured day. That is **not** `window_days`: a 90-day window
over forty days of rows spans 39, and labelling the change with the window would
overstate it by more than twice. The field is named for what it is so the mistake
cannot be repeated downstream.

The window ends on the **athlete's** today, resolved from `Settings.timezone` by
`analytics.recovery.local_today`, not on the server's date. An unknown zone name
falls back to UTC rather than failing, as the FIT importer does.

`GET /api/recovery/{metric}` serves one metric. An unknown name is a **404**
(`unknown_metric`), not a 400: the path names a thing and there is no such thing.
`days` is bounded on the endpoint (1 to 365), so an impossible window never
reaches the database.

**Nothing in the application writes these three tables yet.** There is no Garmin
sync, and an activity file carries neither sleep nor variability nor the all-day
figures, so every panel reports its empty state until a later version adds the
connection. The endpoints and the screen are built against that, not around it.

**Every figure the API returns is SI** - metres, seconds, kilograms, degrees
Celsius - with the unit in the field name. Imperial units are a display setting
(`units` in `/api/settings` and `/api/meta`) that the frontend applies; no stored
value and no response ever changes with it.

### Body weight

Described by `api/weight.py` over `analytics/weight.py`.

`weight` is keyed on `(day, source)`, so **a day can hold more than one figure**:
a smart scale syncing through Garmin and the athlete typing a number both write
the same date. Something has to decide which one the day *is*, and that decision
lives in `analytics/weight.py` rather than in a query here, because the assistant
and an external MCP client must reach the same answer.

The order is `manual`, `garmin`, `fit` — the athlete's own entry first. That is
the rule this project already applies to an exercise label and to a session type:
a figure somebody typed on purpose outranks one that arrived by itself, and a
file is the least deliberate of the three.

**The winning row is taken whole, never field by field.** On a day where the
scale recorded 79.4 kg with 18 % fat and the athlete typed 79.0 with no fat
figure, the answer is 79.0 kg and *no* fat figure. Borrowing the 18 % would
report a body composition at a weight it was not measured at — the same fault as
inventing a nutrition value. What the other sources recorded is returned beside
it under `others`, so choosing one hides nothing, and `editable` says which rows
this application owns.

`GET /api/weight?days=` answers with the log and the trend in one request: two
would let the table and the chart disagree for as long as the second was in
flight. It also carries `today`, the athlete's own date resolved from their time
zone. The screen needs that day **before** it writes anything -- it defaults the
entry to today and refuses to step past it -- and the browser's clock is the
computer's, which is a different date for anyone whose machine sits in another
zone. The trend obeys the same honesty rule as a recovery trend — below
`days_needed` no line, with the points still sent — and its `better` is
**`null`**. Neither direction is good in itself: the same half-kilogram is a win
to one person and a loss to another, and this application does not decide which.

`PUT /api/weight` writes `(day, 'manual')` and only that, so an entry made here
can never overwrite what a sync brought in, and writing the same day twice
replaces — which is what makes a correction possible and the write idempotent. A
day after the athlete's today is refused (`day_in_the_future`): every window ends
at today, so a figure for tomorrow would save and then be invisible, which reads
as the save having failed.

Figures outside the column's own range are refused with a reason
(`weight_out_of_range`, `body_fat_out_of_range`) rather than arriving as a
constraint violation the interface can only call "invalid". The bounds are the
table's, **mirrored and not tightened**: a narrower rule here would let a sync
store a row this screen then refuses to accept, and the log would hold a figure
the user cannot edit.

`DELETE /api/weight/{day}` removes the `manual` row only, and a day with nothing
of the athlete's own is a **404** (`unknown_weight_entry`). Deleting a synced row
would be undone by the next sync and would read as the application losing data.
Removing a typed figure reveals the synced one again, so nothing is lost by
choosing.

**Kilograms, always.** Pounds exist in the browser and nowhere else: not in a
request, not in a response, not in the database. The API never rounds, because a
weight entered as 165 lb is 74.84274 kg and a rounded round trip would make a
pound-reading athlete watch their weight drift on every save.

The screen is identical in offline mode: a scale and a keyboard need no network.

### Fasting

Described by `api/fasting.py` over `analytics/fasting.py`; the decision is
[ADR 0032](../adr/0032-a-fasting-counter.md).

**A fast is a span, and nothing on the server counts.** The table holds
`started_at` and `ended_at` (`null` while the fast runs). The screen computes the
running counter from `started_at` and its own clock, so a closed application, a
reloaded tab or a clock change in the night leaves it right. `duration_s` is
returned only for an ended fast, and it is always the difference of two instants:
a fast from 20:00 to 12:00 across the night the clocks go back lasts 17 hours,
not the 16 the wall clock shows.

**Every time carries an offset, in and out.** Responses are UTC. A request time
without an offset is refused (`time_without_zone`), never read as the server's
zone or as UTC, because which instant "06:00" means cannot be known. The browser
turns what the person typed into an instant in its own zone, which is the
computer's, since the server runs on the same machine.

The rules a span must keep are checked in one transaction, each with its own code,
so the screen can say which rule was broken:

| Rule | Code | Status |
|---|---|---|
| at most one fast runs at a time | `fast_running` | 409 |
| no two fasts share any time; touching is allowed | `fast_overlaps_another` | 409 |
| an ended fast stays ended | `fast_already_ended` | 409 |
| a fast ends after it starts | `fast_ends_before_it_starts` | 422 |
| no time later than now, beyond one minute of slack | `fast_in_the_future` | 422 |
| a goal from 1 to 168 hours, or none | `goal_out_of_range` | 422 |
| a note of at most 500 characters | `note_too_long` | 422 |
| a fast that does not exist | `unknown_fast` | 404 |

The first rule cannot be held by the database: DuckDB 2.0.1 refuses a partial
unique index (`... WHERE ended_at IS NULL`), so it is held in code under the
write lock. A running fast reaches to the present for the overlap rule, which is
what stops a past fast from being stretched into it.

`PATCH /api/fasts/{fast_id}` changes only what the body names. `goal_hours` and
`note` sent as `null` clear them; `started_at` and `ended_at` cannot be cleared,
so `null` keeps those. A running fast is ended with `POST .../end` and never by a
correction (`fast_running`), so ending is always one deliberate act; and an ended
fast is not reopened, because a reopened fast would have to be checked against
the next one's start. A fast started by mistake is deleted.

`GET /api/fasts?limit=&offset=` returns ended fasts newest first, a page at a time
(`limit` at most 100), with `ended_total`. It also carries `has_fasted` and
`last_goal_hours`, the goal of the most recent fast. The screen offers that goal
again; the two fields together tell "no goal last time" apart from "never
fasted", which a `null` alone cannot. The application never chooses a goal.

Offline mode changes nothing: a clock needs no network.

### Nutrition

Described by `api/nutrition.py` over `nutrition/diary.py`. The router is thin:
every figure is computed in the package, so the screen, the assistant and an
external MCP client cannot disagree about what a portion contains.

**`POST /api/nutrition/entries` has no energy or macronutrient field**, and that
absence is the contract rather than an omission. `LogFoodRequest` carries `day`,
`meal_slot_id`, `food_item_id` and `grams`; the server reads the product and
computes the rest. The MCP tool is bound by the same rule, so nothing outside
this process can put a figure into the diary that the database did not produce.
`tests/robot/nutrition.robot` asserts the field list of the model itself, not the
behaviour of the handler behind it.

`GET /api/nutrition?day=` answers with the whole day in one round trip: every
meal slot with its entries and its own totals, the day's totals, the target in
force and the water. Six slots and a handful of rows in each would otherwise be
seven requests, and the budget forbids polling. Without `day` it answers for the
**athlete's** today, resolved from `Settings.timezone`, never the server's date.

A day's totals keep `kcal` and `estimated_kcal` apart, and count `unconfirmed`
separately. One total would lose the distinction the whole application rests on.

`PATCH /api/nutrition/entries/{id}` changes a portion or accepts an estimate. A
new weight is **recomputed from the product**, never scaled from the stored
figures: scaling compounds their rounding and, for a product corrected since,
carries the old values forward for ever. An entry with no product behind it -- an
estimate -- cannot be rescaled at all (`portion_needs_a_product`, 409), because
scaling a guess about 300 g into a precise-looking claim about 450 g is the one
thing this application refuses. Accepting an estimate sets `confirmed` and leaves
`estimated` alone: accepting means "roughly right", not "measured".

`POST /api/nutrition/copy` **adds** to the target day. It never clears it, there
is no undo for clearing, and copying a day onto itself is refused
(`copy_to_the_same_day`). An empty source reports `nothing_to_copy` rather than
writing zero rows silently.

Targets are keyed by weekday, with `-1` for the default. **The weekday is
Python's** -- Monday 0 through Sunday 6, computed in `diary.weekday_of` and never
in SQL: measured on 2026-12-27, a Sunday, Python's `weekday()` says 6, DuckDB's
`dayofweek` says 0 and its `isodow` says 7. `GET /api/nutrition/targets/day`
answers with the one in force and an `is_override` flag saying whether it was
chosen or inherited. The default cannot be deleted (`cannot_clear_the_default`):
removing the last target is a different decision from removing an override.

`GET /api/food` searches this installation's **own** products. An empty query
returns an empty list, not the table: a pick list opened by accident must not
pull hundreds of thousands of rows across once an Open Food Facts dump has been
imported. `GET /api/food/recent` orders by how often a product was logged, with
recency breaking the tie, because a diary is habit before it is history.

#### A photograph of a meal

Described by `api/photo.py` over `llm/photo.py`, and decided in
[ADR 0015](../adr/0015-reading-a-meal-from-a-photograph.md). Two endpoints, because reading a
photograph and saving what was read are two acts with the person between them.

`POST /api/nutrition/photo?language=` takes **the image itself as the body**, with its type in
`Content-Type` (`image/jpeg`, `image/png` or `image/webp`), not a multipart form: Starlette
spools a form's file larger than 1 MiB to a temporary file, and a picture of somebody's table
has no business on disk even for a moment. It answers `PhotoProposal`: the model's name, the
seconds it took, one `PhotoRow` per food -- `name`, `grams` and the four figures per 100 g,
any of them `null` -- and `limits`, the diary's own ranges, so the screen can mark a figure as
it is typed. **It stores nothing**: neither the image nor the answer, and the log gets only
counts.

- **A wrong figure marks its row, never the whole answer.** Each row carries `problems`, a
  list of `{field, code}`: `field` is `name`, a figure's key, or `macros` when protein,
  carbohydrate and fat come to more than 100 g per 100 g; `code` is `missing`,
  `not_a_number`, `out_of_range` or `too_long`. Measured: Gemma 4 12B gave a biscuit 103 g of
  macronutrients per 100 g beside four correct foods, and refusing the whole answer would have
  thrown the four away. The answer is refused whole only when it cannot be read as rows at all
  (`photo_no_json`, `photo_several_json`, `photo_bad_structure`, 502) or stopped early
  (`photo_answer_cut`, 502).
- **This computer only, in either mode.** The endpoint is the assistant's OpenAI-compatible one
  and must be on a loopback address, judged from the address alone; the client carries the same
  rule as a guard on every request, so a redirect cannot carry the photograph elsewhere.
  Anything else is `photo_needs_local_model` (400): the Claude backend, no backend, or a model
  on another machine, the person's own network included. Offline mode changes nothing here,
  because a local model is not a network service.
- `photo_model_cannot_see` (502) when the runtime refuses images. Measured with llama-server
  started without the model's projector, which answers 500 "image input is not supported"; that
  wording is the only one known, and another runtime's refusal arrives as
  `assistant_reply_failed`.
- Before anything is sent: `photo_unsupported_type` (415), `photo_empty` (400),
  `photo_too_large` (413, over 4 MiB, refused while the body is still arriving),
  `assistant_no_model` (400).

`GET /api/assistant/status` carries `reads_photographs`: a local model on this computer is
chosen and nothing is missing. The diary offers the photograph only then -- hidden, not left to
fail.

`POST /api/nutrition/estimates` stores what the person accepted: `day`, `meal_slot_id` and
1-20 `estimates`, each either a `name`, `grams` and the four figures per 100 g, or a
`food_item_id` and `grams` alone for a food the person matched to one of their products; each
with a `basis` of 3-500 characters saying what the guess rests on. A row that names a product
and also carries a name or a figure, or a row with no product that lacks one, is refused with
`invalid` (422): the server reads a product's name and figures itself, so the browser can never
send others in their place. **All of them or none**: every row is checked before
the first is written, inside one transaction, so a meal is never half saved. Every row is
stored with `estimated = true` and `confirmed = false`, the same as `log_food_estimate`
writes, and the day's totals keep it apart from measured energy. A figure out of range is
`estimate_out_of_range` (409) and nothing is written; an unknown meal is `unknown_meal_slot`
(404). The screen writes a basis naming the model and what it proposed for that row, so a
corrected figure can always be compared with the original guess.

**A matched row is still an estimate** (ADR 0015, decided 2026-12-27). It is stored with the
product's id, name and figures, `estimated = true` and `confirmed = false`, because its weight
is the model's guess; the day's totals count its energy as estimated until the person accepts
it. An unknown product is `unknown_food_item` (404) and, like an impossible figure, stores none
of the rows.

#### Recipes

A recipe is a **rule for assembling stored products, not a record of figures**.
`recipe` keeps a name, a portion count, an optional finished weight and a note;
`recipe_ingredient` keeps a product and a weight per row. Nothing else is stored,
and in particular no energy and no macronutrient: those are recomputed from the
ingredients' `food_item` rows on every read, so correcting a product corrects
every recipe that uses it. That is the whole reason to keep a recipe rather than
a copy of its numbers, and it is why `GET /api/recipes` returns the figures
rather than a separate endpoint computing them on demand.

**The divisor of a per-100 g figure is the finished weight.** Two hundred grams of
dry rice become about six hundred of cooked rice, because water is taken up; three
hundred grams of batter become about two hundred and fifty of bake, because water
leaves. `total_weight_g` is what the cook weighed when it came out, and it is what
the per-100 g figures are divided by whenever it is known; the sum of the
ingredients' weights stands in only when it is not. A `Recipe` therefore returns
**three** weights -- `ingredient_weight_g` (what went in), `total_weight_g` (what
came out, or null) and `weight_g` (whichever was used) -- so a screen can show
"300 g in, 250 g out" instead of presenting one as the other. `portion_g` is
`weight_g / portions`.

**A recipe with no ingredients has every figure null, never zero.** Zero
kilocalories is a measurement of an empty dish; "nothing has been entered yet" is
not a measurement at all, and the two must not read alike. The same rule a
strength session with no load entered is held to. Logging such a recipe is
refused with `recipe_has_no_ingredients` (409) rather than writing a row of
zeros.

`POST /api/nutrition/recipe-entries` takes `day`, `meal_slot_id`, `recipe_id` and
`grams` **of the finished dish** -- no energy field here either. Grams rather
than portions, because a portion is itself a weight the cook chose and the diary
speaks in grams throughout; a screen offering "one portion" converts it with
`portion_g` first, so the number stored is always one a user can check against a
scale. The entry is **not** an estimate: every figure in it came from a stored
product through a weight the user entered, which is exactly what makes an entry
measured.

A recipe entry **can** be rescaled by `PATCH /api/nutrition/entries/{id}`, from
the recipe as it is now, for the same reason a product entry is rescaled from the
product. Only an entry with neither behind it cannot.

`PATCH /api/recipes/{id}` leaves entries already written alone, exactly as
correcting a product does. Every field is optional and `None` means "leave this
as it is", so `clear_total_weight` is how a finished weight entered by mistake is
taken away again. An ingredient list given replaces the whole list, because
`position` is the order the cook chose and a diff would have to renumber the rows
anyway; deleting and re-inserting the same `(recipe_id, position)` keys inside
one transaction was measured against the installed DuckDB (2.0.1) before the code
was written.

`DELETE /api/recipes/{id}` removes the recipe and its ingredients and **leaves
diary entries made from it**, readable, with the name and the figures they were
written with: a diary records what was eaten. Their `recipe_id` is left pointing
at a recipe that is gone rather than cleared, because `food_log` requires every
entry that is not an estimate to name a product or a recipe and clearing it would
turn a measured entry into a row the schema refuses. A later attempt to change
such an entry's portion reports `recipe_was_deleted` (409), which is a different
situation from an entry that never had a recipe and has a sentence of its own.

Codes: `unknown_food_item`, `unknown_meal_slot`, `unknown_entry`,
`unknown_recipe` and
`unknown_water_entry` are **404** -- the thing named does not exist. Everything
else the diary raises is a **409**: the request conflicts with what is there.
`nutrition.DIARY_CODES` declares them all and is checked against the literals in
the module's own source, so a code added without a sentence in both languages
fails a test rather than reaching a screen as a bare identifier.

### Energy balance

Described by `api/balance.py` over `analytics/balance.py`.
`GET /api/balance?days=&last=` answers with `days` days (1 to 365, default 7)
ending on `last` (default: the athlete's today, from `Settings.timezone`),
oldest first, and a summary. A range outside those bounds, or a `last` that is
not a date, is a **422** from validation; there is no error code of its own.

- **Eaten** (`intake_kcal`) is the sum of the day's `food_log.kcal`, and
  `intake_estimated_kcal` is how much of it was a guess, reported beside it as
  the diary reports it. **Burned** (`expenditure_kcal`) is
  `daily_summary.total_kcal` as Garmin stored it, with `active_kcal` and
  `bmr_kcal` beside it. **`balance_kcal` is eaten minus burned**, so a deficit
  is negative.
- **A day gets a balance only when `gaps` is empty.** `not_logged`: the diary
  has no entry (a day of drinks only included), so intake is `null`, never 0.
  `no_expenditure`: Garmin stored no total; it is not rebuilt from the resting
  and active parts, because that Garmin's total is their sum has not been
  measured, and no formula of the application's own stands in for it.
  `day_not_over`: the day is today or later, when both figures still grow.
- **The summary covers the days with a balance and no others** (`counted_days`),
  with every energy figure `null` when there are none; `gap_days` counts each
  reason separately, so one day can count under two.

Only Garmin sync fills `daily_summary`, so offline or without a login every day
reads `no_expenditure`; the endpoint itself answers in both modes from what is
stored. The `daily_balance` MCP tool calls the same function.

### Charts

Described by `api/charts.py` over `analytics/charts.py`; the decisions are in
[ADR 0023](../adr/0023-charts.md).

`GET /api/charts/catalogue` is the whole of what a chart may show: per metric,
its `period` (`week` or `day`), its `marks` (`bars` for a sum, `points` for a
measurement, never a joining line), the `ranges` it offers, whether it takes a
`sport` and whether it carries a fitted line. `max_points` is the budget a
series never exceeds.

`GET /api/charts/series?metric=&range=&sport=` answers with one chart, ending
on the athlete's today. Every series comes from the function the matching
screen already calls -- `weekly_load`, `recovery_trend`, `weight_trend`,
`daily_balance` -- so a chart cannot disagree with its screen:

- A weekly sum lists **every** week of the range; a week with nothing stored is
  `0`, and the week still running has `complete: false`.
- An energy day the diary holds nothing for is `null` with the balance's own
  `gaps`, never `0`. `estimated_kcal` is the guessed part of what was eaten.
- A measured metric lists only the days that carry a value, and `fit` is
  present only with `days_needed` of them, exactly as on its own screen.

Refusals are a **400** with `chart_unknown_metric`, `chart_bad_range`,
`chart_sport_not_allowed` (a sport on a metric that has none) or
`chart_bad_sport` (not a FIT sport identifier). A series that would exceed the
point budget is refused with `chart_too_many_points`, a **500**, because only a
change to the catalogue can produce one.

A layout is written as `{"name", "charts": [{"metric", "range", "sport"}]}`,
**strictly**: every chart must be one the catalogue offers, at most
`max_charts` of them (`chart_too_many_charts`), and the name is trimmed, at most
80 characters and free of control characters (`chart_layout_name_invalid`).
A name another layout holds is a **409** `chart_layout_name_taken`; saving a
layout under its own name is not a clash. An unknown id is a **404**
`chart_layout_not_found`. The row stores `{"version": 1, "charts": [...]}` and
nothing else: no label, unit or date, which would all be wrong after a change of
language, units or day.

A stored layout is read **tolerantly**, so a row this version cannot draw never
stops the screen: a layout that is not a version-1 object comes back with
`problem` set (`layout_unknown_version`, `layout_unreadable`, or
`layout_too_many_charts` for one holding more charts than this version allows --
never cut to the first ones, which a save would then make permanent) and no charts,
and a chart within one that cannot be drawn keeps its place with its own
`problem` (`chart_unknown_metric` or `chart_unreadable`).

### The assistant

Described by `api/assistant.py` over `llm/backends.py`, `llm/claude.py`,
`llm/local.py`, `llm/toolbox.py` and `llm/prompts.py`; the decisions are in
[ADR 0022](../adr/0022-the-assistant.md).

`POST /api/assistant/chat` takes `message`, an optional `conversation_id` and
the `language` and `units` the screen is showing, and answers with
`conversation_id`, `reply` (plain text), `steps` (each tool called, its
arguments, whether it worked and its error code: the code the tool raised,
`invalid_arguments` for arguments that are not JSON or do not fit the tool's
schema, `unknown_tool` for a name the server does not have, `tool_failed` for
a tool that broke), `stop` (`done`, `truncated`,
`refused` or `too_many_steps`), `backend` and `model`. Without a
`conversation_id` it starts a conversation. Conversations live in memory only,
so a restart, or a change of backend or model, ends them with
`assistant_conversation_gone` (404).

The checks run in the order of what costs least and reveals least: the
question, then the settings, then the keyring, and only then anything that
leaves the application. So the Claude backend is refused in offline mode
(`assistant_claude_offline`) before the keyring is asked for its key, and a
missing key is `assistant_no_key` with no request made. A turn the model or the
endpoint fails is reported with a code and leaves the conversation as it was:

| code | status | meaning |
|---|---|---|
| `assistant_no_backend`, `assistant_no_model` | 400 | nothing, or no model, is chosen in Settings |
| `assistant_no_key`, `assistant_key_malformed` | 400 | no Claude key is stored; the key sent has whitespace in it |
| `assistant_claude_offline` | 400 | Claude asked for while offline |
| `llm_offline_blocked` | 400 | a local address, or a redirect, that leaves this computer while offline |
| `assistant_key_rejected`, `assistant_no_credit` | 502 | Anthropic refused the key; the account has no credit |
| `assistant_unknown_model` | 502 | the endpoint does not know the model |
| `assistant_rate_limited`, `assistant_unavailable`, `assistant_bad_request` | 502 | too many requests; the service is down or overloaded; any other refusal (the reason is logged) |
| `llm_refused`, `llm_timed_out`, `llm_not_compatible` | 502 | nothing answered; it answered too slowly; it answered in a shape that is not the API |
| `assistant_busy` | 409 | the same conversation is still answering |
| `assistant_empty_message`, `assistant_message_too_long` | 400 | nothing to send; more than 8 000 characters |

`POST /api/assistant/test` sends one fixed question ("Reply with the single word
OK.") with no tools and none of the person's data, and answers with `backend`,
`model`, `elapsed_ms` and the first 200 characters of the reply. It starts no
conversation, and fails with the same codes as a question does.

`GET /api/assistant/status` is asked when the screen opens and reads no secret,
because reading the keyring can put an unlock prompt in front of the person. Its
`reads_photographs` is described under "A photograph of a meal" above;
whether a key is stored is `GET /api/assistant/claude-key`, asked by the one
panel that offers to store one. The key itself is never returned.

## Open Food Facts

`POST /api/off/lookup` and `POST /api/off/search` are the only endpoints in this
application that contact anything outside it. Both are `POST` although both
read, for the same reason `POST /api/llm/models` is: each reaches out to a
service, takes seconds when that service is slow, and is pressed deliberately.
A `GET` would invite a client to ask on every page load.

What the service actually answers was measured on 2026-12-22 rather than taken
from its documentation, which was wrong on two points that decide code. The
measurements and the decisions are in
[ADR 0017](../adr/0017-open-food-facts.md); the parts a caller must know:

- **Not found is decided by the body.** An absent barcode answers HTTP 404 with
  `result.id: "product_not_found"`, so the status code is a hint. A body that is
  not JSON comes back as `off_unreachable` and **never** as `off_product_not_found`:
  the legacy search endpoint answers 503 with an HTML page about needing an
  account, and reading that as an empty result would tell somebody their product
  does not exist.
- **Energy is read from `energy-kcal_100g` only.** `energy_100g` is kilojoules —
  539 against 2252 on one measured product — so reading it would overstate every
  meal by about 4.18 times.
- **A product must carry energy and all three macronutrients, each a figure that
  could be true.** Missing or impossible figures come back as
  `off_product_incomplete` (422) and nothing is stored. `food_item` holds the
  macronutrients as `NOT NULL DEFAULT 0`, so storing an incomplete product would
  record zero grams of protein as though somebody had measured it.
- **`lookup` asks three places, in order, and says which one answered.** The
  user's own products, then the imported catalogue (`off_product`, see
  [database.md](database.md#the-open-food-facts-catalogue)), then the service.
  `origin` is `database`, `catalogue` or `service`, and `from_cache` is true for
  the first two, because only the third sends anything out and the screen says
  so. A product found in the catalogue is copied into `food_item` under the
  barcode as asked for, exactly as a fetched one is. A product already in
  `food_item` is **never** refreshed: recipes recompute from it on every read, so
  a silent refresh would silently change the energy of every recipe it appears
  in, and a product the user corrected would lose their correction.
- **A barcode is matched however it was spelled.** `0737628064502` from the
  dump and `737628064502` typed off a UPC-A packet are one product: both the
  catalogue and `food_item` are searched by the code's digits left-padded to 14,
  after an exact match on `food_item.ean` is tried first.
- **`search` returns candidates, never products.** Nothing is written until a
  barcode is confirmed through `lookup`. The search index answers 32-bit figures
  (6.8 g of fat as `6.80000019073486`) and some hits carry no figures at all, so
  `kcal_100g` on a candidate is there to tell two products apart and `complete`
  says whether the product has what the diary needs.
- **Rate limits are the service's own**: 15 product reads a minute and 10
  searches, per address, and this application is one address. Over the limit is
  `off_rate_limited` (429). The limiter **refuses rather than sleeps**, because
  one process owns the database. Search therefore cannot be wired to a
  keystroke; it gets a button.
- **Offline, `lookup` still answers from this computer.** The user's products
  and the catalogue are both local, so they are asked as online; a barcode in
  neither is refused with `off_is_offline` (409), before the limiter is touched,
  so a request that never leaves does not spend one of the minute's fifteen.
  `search` asks only the service and is refused offline outright. The interface
  hides what offline mode cannot do rather than letting it fail, as everywhere
  else.

The `User-Agent` is `open-garmin-insights/<version> (<contact address>)`, the
form the service asks for. The address is the project's, chosen by the owner,
and one constant in `http.py` (`CONTACT_EMAIL`): the same in every copy and never
the address of whoever runs one. While it is empty the header names the
repository instead, `(+<repository URL>)`. The tile requests send the same header.

## The imported catalogue

`/api/catalogue/...` reads a Parquet dump of Open Food Facts from a path on this
computer into `off_product`, and searches it. Nothing here reaches the network, so
every endpoint answers the same in offline mode, which is what the catalogue is
for. What the import accepts and why is
[ADR 0018](../adr/0018-the-open-food-facts-dump.md); the table is in
[database.md](database.md#the-open-food-facts-catalogue).

- **The path is checked inside the request.** `POST /api/catalogue/import` reads
  the file's footer before it answers, so a mistyped path is a 422 with its own
  code, never an event on a stream: `catalogue_path_not_local` (an address, such
  as `https://` or `hf://`), `catalogue_path_relative`, `catalogue_path_unusable`
  (a wildcard), `catalogue_path_is_folder`, `catalogue_file_missing`,
  `catalogue_file_unreadable` (not Parquet) and `catalogue_file_unexpected` (a
  column missing or of another type). Surrounding quotes are removed, because
  Windows' "Copy as path" adds them.
- **The answer is 202 with the job's state**, `total` already set to the rows in
  the file. Progress, the result and a failure arrive on the job stream, and
  `GET /api/catalogue` reports the running or last import as `job`, so a page
  opened afterwards still sees how it ended.
- **A path need not be typed.** `GET /api/catalogue` also answers `last_file`,
  the file of the last import that passed the check (kept in the settings file
  as `catalogue_file`, written when the import is accepted, never for a refused
  path, and answered only while that file still exists), and `suggestions`, up to five `.parquet` files directly in the Downloads
  folder, newest first. Listing the folder reads no file; a missing or unreadable
  folder is an empty list. `OGI_DOWNLOADS_DIR` overrides the folder.
- **Removing the catalogue forgets the last import**, so `job` is `null`
  afterwards: its tally no longer describes anything, and a page opened later
  would show it beside an empty catalogue.
- **One import at a time.** A second import or a removal while one runs is
  `catalogue_busy` (409), refused rather than queued: the import builds its
  replacement from the catalogue as it stood, so anything in between would be
  undone.
- **Cancel stops the statement running now.** `DELETE /api/catalogue/import`
  interrupts the import's cursor, the catalogue is left exactly as it was, and the
  stream ends the job as `cancelled` with `catalogue_import_cancelled`. With
  nothing running it is `no_import_running` (409).
- **Names are taken in the interface language at the time of the import**,
  falling back to the dump's main language and then to the first readable name.
- **`search` returns candidates in the shape `POST /api/off/search` does.**
  Choosing one goes through `POST /api/off/lookup` with its barcode, which finds it
  in the catalogue (`origin: catalogue`) and copies it into `food_item`.

## Schemas

Every model in `api/schemas.py`, in the order the file declares them:

`HealthResponse`, `MetaResponse`, `ScheduleStatusResponse`,
`ArrivedBackup`, `SettingsResponse`, `SettingsUpdate`, `ModelsRequest`,
`DiscoveredModel`, `ModelsResponse`, `ErrorResponse`, `MealSlot`,
`ActivitySummary`, `ActivityPage`, `ActivityLap`, `HeartRateZone`,
`ActivityRecordSeries`, `ActivityDetail`, `ImportedFile`,
`ImportLogEntry`, `ImportHistory`, `ImportReport`, `WatchFolders`,
`WatchImport`, `ExportTable`,
`ExportTableList`, `ExportRequest`, `ExportResultResponse`,
`BackupFile`, `BackupFolder`, `BackupRequest`, `BackupPasswordState`,
`BackupPasswordRequest`, `BackupWrittenResponse`,
`BackupInspectRequest`, `BackupSeenRequest`, `BackupSummary`,
`RestoreRequest`, `RestoreResponse`, `SleepDay`, `HrvDay`,
`DailySummary`, `TrendPoint`, `TrendFit`, `MetricTrend`,
`RecoveryTrend`, `WeightTrend`, `WeightOther`, `WeightEntry`,
`WeightResponse`, `WeightWrite`, `RecoveryResponse`, `FoodItem`,
`UsedFoodItem`, `DiaryEntry`, `DiaryTotals`, `DiarySlot`,
`NutritionTarget`, `AppliedTarget`, `WaterEntry`, `DiaryDay`,
`LogFoodRequest`, `ChangeEntryRequest`, `LogWaterRequest`,
`CopyRequest`, `CopyResult`, `CreateFoodRequest`, `OffLookupRequest`,
`OffSearchRequest`, `OffLookup`, `OffCandidate`, `CataloguePath`,
`CatalogueDump`, `JobState`, `CatalogueStatus`, `CatalogueCleared`,
`RecipeIngredient`,
`Recipe`, `RecipeIngredientWrite`, `CreateRecipeRequest`,
`ChangeRecipeRequest`, `LogRecipeRequest`, `SetTargetRequest`.

They are Pydantic models, and the generated OpenAPI document at
`/api/openapi.json` is the exact contract. This list had fallen behind the file
once already -- the nutrition models were never added to it -- so it is now
written out in full rather than summarised.

## Garmin Connect

`/api/garmin/...` signs in to Garmin Connect and runs the read-only sync. The
decision, the account states and what is stored are
[ADR 0020](../adr/0020-garmin-connect-sync.md); the code is `garmin/auth.py`,
`garmin/sync.py` and `garmin/schedule.py`, and the router only calls them.

- **The password is used once.** `POST /api/garmin/login` hands it to the library
  and keeps nothing: not in the settings, not in the database, not in a log line
  (a body that fails validation is logged as its kind and location only, as
  everywhere). Only the tokens Garmin returns are stored, at
  `<data_dir>/garmin/garmin_tokens.json`, 0600 in a 0700 folder on POSIX, and
  they are in neither a backup nor an export.
- **A second factor is a second request.** When Garmin wants a code the answer is
  `{"second_factor": true, "login": "<id>"}`, and `POST /api/garmin/login/code`
  with that id and the code finishes it. The waiting sign-in lives in memory for
  ten minutes; a wrong code (`garmin_mfa_rejected`, 401) or a late one
  (`garmin_mfa_expired`, 410) ends it, and the user signs in again.
- **Codes and statuses.** `garmin_offline` and `garmin_not_connected` are 409,
  `garmin_auth_rejected` 401, `garmin_rate_limited` 429, `garmin_unreachable`
  and `garmin_not_found` 502. A sync already running is `job_running` (409), and
  cancelling with none running is `no_sync_running` (409).
- **Offline mode refuses before anything is built.** Every endpoint that would
  reach Garmin answers `garmin_offline` without importing the library. A sync
  already running reads the setting before each request, so switching offline
  mode on stops it there, as `failed` with `garmin_offline`.
- **`state` is how the account stands after its last run**: `never`, `ok`,
  `cancelled`, `rate_limited`, `auth_rejected` or `unreachable`, with `code`
  beside it. `next_due` is when the schedule runs next, `null` in offline mode,
  without a login and after `auth_rejected`; a due time already past is reported
  as now. A new sign-in clears the account's state and **starts the first sync
  in the same request**, so the status read after it already shows the job; a
  sync already running is left alone.
- **The sync is a job** of kind `garmin_sync` on the stream below. Its `done` and
  `total` count activities to download plus days to fetch; `result` is
  `{"days": {"daily_summary", "sleep", "hrv"}, "activities": {"imported",
  "duplicate", "unsupported", "error", "skipped"}}`. A cancel ends it as
  `cancelled` with `garmin_sync_cancelled`, and every day stored before it
  stays.
- **The schedule** runs a sync twenty seconds after start-up at the earliest,
  then every `sync_interval_hours` (a setting, 1 to 168). A sign-in, a logout and
  a change to `offline`, `sync_interval_hours` or `backfill_days` wake it; it
  never polls.

## Progress reporting

Work that outlives a request runs as a **job** in a thread of its own, and every
job reports on **one server-sent-events stream**, `GET /api/jobs/events`, open
only while a job runs. Importing an Open Food Facts dump is the first job and
Garmin sync the second. There is no polling anywhere in this application:
an idle tab and an idle server must cost nothing. The decision and what was
measured behind it are [ADR 0019](../adr/0019-background-jobs-and-the-progress-stream.md);
the code is `jobs.py`.

- **With no job running the answer is 204.** An `EventSource` takes a 204 as the
  end and does not reconnect; a stream that opened and ended at once would be
  reconnected to every few seconds, which is polling by another name.
- **`event: job`** carries one job's state as JSON, in the `JobState` shape
  `GET /api/catalogue` returns: `kind`, `state` (`running`, `finished`, `failed`,
  `cancelled`), `started_at`, `finished_at`, `done`, `total`, `code`, `result`.
  The first events are every running job as it stands, so a page opened halfway
  through an import shows how far it has got.
- **`event: idle`** comes once no job runs, and then the stream ends. It is the
  browser's cue to call `close()`: an `EventSource` reconnects after a stream that
  simply ends. After `idle`, read the status endpoint for the final word; a job
  that finished before the stream opened is not repeated on it.
- **Changes are sent as they happen, never on a timer.** A worker wakes each
  open stream through the event loop; several changes between two sends may
  arrive as one, carrying the latest state.
- **Stopping the application ends every stream.** uvicorn waits for open
  connections before it runs the application's shutdown, so the exit handler
  cancels every job and ends every stream itself first, and shutdown then waits
  for the worker threads before the database is closed.
