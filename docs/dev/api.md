# HTTP API

Everything under `/api`. JSON in, JSON out, loopback only, no authentication,
because the server is reachable only from the machine it runs on.

Describes: `src/open_garmin_insights/api/router.py`, `schemas.py`, `deps.py`.

## Rules

- **The backend returns error codes and data, never translated sentences.** A
  client turns `{"code": "not_found"}` into a message in the active language.
  This is what keeps the two UI languages honest.
- Units are in the key names: `distance_m`, `duration_s`, `kcal`, `kg`.
- Unknown paths under `/api` return `{"code": "not_found"}` with status 404, not
  the HTML index. Anything outside `/api` falls through to the frontend so
  client-side routes survive a refresh.
- Routers are thin: they validate and call business logic.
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
| GET | `/api/settings` | the settings the UI may edit |
| PUT | `/api/settings` | applies the fields sent, returns the new settings |
| GET | `/api/meal-slots` | the user's meal slots, in display order |
| GET | `/api/activities` | one page of activities, newest first |
| GET | `/api/activities/sports` | the sports present, with counts and totals |
| GET | `/api/activities/{activity_id}` | one activity, with laps, zones and series |
| POST | `/api/activities/import` | multipart upload of `.fit` files and `.zip` archives |
| GET | `/api/export` | the tables a plain export would write, with row counts |
| POST | `/api/export` | writes one CSV or JSON archive into the exports folder |

`GET /api/health` is also the CI smoke test: every workflow that starts the
application asks for it and shuts the application down again.

`PUT /api/settings` applies only the fields present in the body. Secrets are not
settings: the Garmin password is used once and discarded, and API keys go to the
OS keyring, so neither can be read or written here.

`GET /api/activities` pages with `limit` (1-200, default 50) and `offset`, and
filters with `sport`. `GET /api/activities/sports` is declared before
`/api/activities/{activity_id}` so the literal path wins over the parameter.

`GET /api/activities/{activity_id}` returns its time series **already aggregated
to at most 2 000 points**, averaged per bucket in DuckDB rather than in Python.
`sampled_from` says how many records the activity actually holds, so the
interface can state what it is showing. A column absent for the whole activity -
a kayak has no cadence and no power - comes back as `null` rather than as a list
of nulls, so the screen knows not to draw that chart at all.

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

**Every figure the API returns is SI** - metres, seconds, kilograms, degrees
Celsius - with the unit in the field name. Imperial units are a display setting
(`units` in `/api/settings` and `/api/meta`) that the frontend applies; no stored
value and no response ever changes with it.

## Schemas

`HealthResponse`, `MetaResponse`, `SettingsResponse`, `SettingsUpdate`,
`MealSlot`, `ActivitySummary`, `ActivityPage`, `ActivityLap`, `HeartRateZone`,
`ActivityRecordSeries`, `ActivityDetail`, `ImportedFile`, `ImportReport`,
`ExportTable`, `ExportTableList`, `ExportRequest`, `ExportResultResponse`. They
are Pydantic models in `api/schemas.py`; the generated OpenAPI document at
`/api/openapi.json` is the exact contract.

## Progress reporting

Sync and import progress will arrive on **one server-sent-events stream**, opened
only while a job runs. There is no polling anywhere in this application: an idle
tab and an idle server must cost nothing.
