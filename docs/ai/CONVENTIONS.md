# Conventions

Patterns to follow in this repository, with the file that shows each one. Read
[PITFALLS.md](PITFALLS.md) as well: it is the list of things that looked right
and were not.

## Before writing a call

Check the installed version's own documentation or source for `garminconnect`,
the `mcp` SDK, Svelte 5 and DuckDB. All four change often and all four have
already broken an assumption here. Introspection in a shell is faster than a
guess that fails in CI.

## Layers

| Layer | Where | Rule |
|---|---|---|
| Business logic | `garmin/`, `nutrition/`, `analytics/` | returns plain data, units in key names |
| HTTP | `api/` | validates and calls business logic; nothing else |
| MCP | `mcp_server.py` | the same, and the contract carries the rules |
| Database | `db.py` | the only module that touches DuckDB |
| Outbound | `http.py` | the only module that makes a request |

A number must be identical whether it came through the UI, the assistant or an
external MCP client. That is only true while `api/` and `mcp_server.py` stay
thin.

## Where a rule is enforced

**In the contract, not in a prompt.** An external MCP client never sees the
built-in system prompt, so a rule that lives only there is not enforced. For
example `log_food` takes `food_item_id` or `recipe_id` plus `grams` and has no
kcal argument at all: the server computes the values, so a client cannot invent
them.

`query_sql` is the same rule with sharper teeth. It accepts **a single `SELECT`
statement and nothing else**, and it caps the rows it returns. Both halves are
checked by the server before the statement reaches DuckDB, because the
connection it would run on is the single read-write connection that owns the
only copy of the athlete's data: a `DELETE`, an `UPDATE`, an `ATTACH` or a
`COPY TO` handed in as "SQL" would be executed with full rights, and an
unbounded `SELECT` over `activity_record` would pull millions of rows back
through the tool. `docs/dev/testing.md` requires a test of "the `query_sql`
guard"; this is what the guard forbids, so the test has something to assert
against. *Milestone 5; not implemented yet.*

The same reasoning fixes what a user may add to the assistant's prompt. Settings
offer an **optional "additional instructions" field, appended after the fixed
system prompt**, and it can never replace or override a rule in it; the fixed
prompt is shown read-only in Settings so it is clear what the addition is being
added to. A field that could replace the fixed rules would let the safety rules
be removed by typing, which is exactly the failure the tool contract exists to
prevent. *Milestone 5; not implemented yet.*

## Data

- `DATE` for a day, `TIMESTAMPTZ` in UTC for an instant; the user's time zone is
  a setting applied for display.
- Units in the name: `distance_m`, `duration_s`, `kcal`, `kg`.
- Writes are idempotent: `INSERT ... ON CONFLICT DO UPDATE`.
- Every cursor pins `SET TimeZone = 'UTC'`.
- A migration is never edited once committed.

## Errors

The backend returns a code, never a translated sentence:

```json
{"code": "not_found"}
```

The frontend turns a code into a message from `frontend/src/lib/i18n/*.json`.
That is what keeps both languages honest.

## Frontend

- No literal user-visible string in a component. Everything comes from the i18n
  files, and a test fails when the two files disagree on keys.
- **The symbol of a measurement unit is not translated.** `km`, `kg`, `m`, `mi`,
  `ft`, `lb`, `yd`, `g`, `ml`, `kcal`, `W`, `rpm`, `%`, `km/h`, `mph`, `/100 m`,
  `/100 yd`, `°C` and `°F` read the same in both languages: the locale formats the number, and the
  unit system chooses which symbol. An **abbreviation of a word** is a different
  thing and is translated — `units.bpm` is `ud./min` in Polish and `units.hours`
  is `godz.`, both deliberately. Checked on 2026-12-20: those two are the only
  entries under `units` whose value differs between the files, and nothing
  enforces it, so do not "fix" either into English.
- No raw colour or pixel literal outside `tokens.css`.
- Every screen is a lazily loaded route with an empty, a loading and an error
  state.
- Format with `Intl`, including Polish plural forms. Do not concatenate a number
  and a noun.

## Tests

Robot Framework only, for the backend. A keyword library returns plain data and
never asserts; the suite asserts. A keyword never returns a secret, because
`log.html` is a CI artifact. Nothing reaches the network.

A `TestClient` uses `base_url="http://127.0.0.1"`. Starlette's default,
`testserver`, is not a loopback name, and `guard.py` refuses it with 421 on
every path (ADR 0029). A test of the guard sends the browser's headers itself
(`OgiApp.Request With Headers`), because TestClient sends no `Origin` and no
`Sec-Fetch-Site`.

## Secrets

The Garmin password is used once and discarded; only tokens are stored. API keys
go to the OS keyring. Nothing secret reaches the database, the logs, a backup, a
plain export or the repository. `.env` is for developer credentials, is
git-ignored, and the suite does not read it unless a test asks.

## Documentation

A change is not finished until the affected documents change in the same commit.
`docs/dev/mcp-tools.md` and the schema listing in `docs/dev/database.md` are
generated:

```
uv run python scripts/generate_docs.py
```

CI runs it with `--check` and fails on a difference. Record a significant
decision as an ADR; never edit an accepted one, supersede it.

## Commits

Conventional Commits. The message says what changed and why, and names anything
that was measured rather than assumed.
