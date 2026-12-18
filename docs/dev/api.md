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

`GET /api/health` is also the CI smoke test: every workflow that starts the
application asks for it and shuts the application down again.

`PUT /api/settings` applies only the fields present in the body. Secrets are not
settings: the Garmin password is used once and discarded, and API keys go to the
OS keyring, so neither can be read or written here.

## Schemas

`HealthResponse`, `MetaResponse`, `SettingsResponse`, `SettingsUpdate`,
`MealSlot`. They are Pydantic models in `api/schemas.py`; the generated OpenAPI
document at `/api/openapi.json` is the exact contract.

## Progress reporting

Sync and import progress will arrive on **one server-sent-events stream**, opened
only while a job runs. There is no polling anywhere in this application: an idle
tab and an idle server must cost nothing.
