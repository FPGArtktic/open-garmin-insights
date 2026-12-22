# 0020 — Garmin Connect sync: one guarded way in, and nothing claimed that was not seen

Status: Proposed
Date: 2026-12-22

Written by the agent for milestone 3. Nothing in it has been put to the owner,
so it is proposed, not accepted.

## Context

Milestone 3 is the login and the incremental sync. The stack table names
`garminconnect`; version 0.3.22 is installed and is what this record was written
against, from its source rather than from memory.

Three facts about that library decide most of what follows.

- **It is a third road out of the process.** `http.py` is the one gate hard
  constraint 5 names, and the DuckDB road was closed in `db.py` (see
  [security.md](../dev/security.md)). `garminconnect` makes its own requests,
  through `curl_cffi` -- its sign-in opens `cffi_requests.Session(impersonate=
  "chrome")` -- and through `requests`. None of them passes through `http.py`,
  so offline mode cannot be enforced on its traffic by the hook that enforces it
  everywhere else.
- **It holds the password longer than it has to.** `Garmin.login` sets
  `self.password = None` only on its success path. When the account needs a
  second factor and `return_on_mfa` is set, it returns `("needs_mfa", state)`
  before that line, with the password still on the instance. The `state` it
  returns holds session cookies, and its own docstring says to "store it as
  securely as a password".
- **It falls back to the environment.** `login(tokenstore=None)` reads
  `GARMINTOKENS`, so a variable set for some other tool would log this
  application into whatever account those tokens belong to.

And one fact about this repository: **nothing here can be run against the real
service.** Tests never reach the network, by rule, and the owner's password must
not pass through an agent's session. Every response shape below is therefore
taken from the library's own pydantic models in `garminconnect/typed.py`, and is
**not measured**.

## Decision

**One factory imports the library, and it refuses first.** `garmin/auth.py`
holds the only `import garminconnect` in the application, inside a function that
checks offline mode before the import runs. Login, the second factor, "Sync
now", the schedule and the run at start-up all reach the library through it, and
a test drives every one of them in offline mode against a fake that records
anything it is asked, expecting nothing.

**The library is wrapped in a read-only adapter.** The real class can add,
change and delete weigh-ins, workouts and gear. The adapter exposes the five
reads sync needs and nothing else, so a mistake in this application cannot write
to the user's Garmin account. It checks offline mode again before every request,
so switching offline during a sync stops it at the next request. A request
already sent finishes or times out (the library's own limits: 15 s for an API
call, 30 s on the sign-in pages).

**The password is used once.** It is handed to the library and to nothing else:
not stored, not logged, not returned, never in a validation error (`app.py`
already strips request values from those). The instance that held it is dropped
as soon as `login` returns, on every path. A pending second factor keeps only the
library's `state`, in memory, one at a time, for ten minutes; a wrong code ends
it and the user starts again.

**The tokens live in one file, written by the library.**
`<data_dir>/garmin/garmin_tokens.json`, through the library's own `dump`, which
writes `0600` inside a `0700` folder through a temporary name. A new login is
written under a second name and renamed over the old file only once it has
succeeded, so a mistyped password does not log anybody out. An explicit path is
always passed, so `GARMINTOKENS` is never read. The file is never in the
database, a backup, the plain export, the settings or a log. "Log out" deletes
it; like the library's own `logout`, that does not revoke the token at Garmin,
and the interface says so.

**Four streams, and weight is not one of them yet.**

- `activities`: listed by date, each downloaded as the original file, and every
  FIT file inside handed to `import_fit` -- the function an upload uses -- so a
  synced activity and the same file uploaded by hand deduplicate on the FIT file
  id. It is logged as kind `garmin` under the name `garmin-<id>.fit`, and an id
  already imported is not downloaded again. An activity with no original file
  (one typed in on the website) is that activity's `unsupported` outcome, not a
  failed run.
- `daily_summary`, `sleep`, `hrv`: one request per day each, mapped from the
  field names `typed.py` models. Columns it does not model stay `NULL`:
  SpO2 and respiration on `daily_summary`, average heart rate and restlessness
  on `sleep`. Sleep times are read from the `GMT` fields, because the library
  warns that the local ones can be offset twice. The range endpoints are not
  used: the library models only the single-day answers.
- **Weigh-ins are not synced.** The library models no weigh-in response, and a
  mapper written from memory of what Garmin returns is exactly what the project
  forbids. Body weight stays manual and FIT until somebody has seen a real
  answer.

**Incremental per stream, committed per day.** `sync_state` holds each stream's
`last_synced_through`. A first run goes back `backfill_days` (90). Each day is
written in one transaction together with its stream's progress, so a run stopped
by a rate limit, a cancel or a closed laptop resumes from the last stored day.
`last_synced_through` never passes yesterday, and every run fetches the three
days before it again, plus today: today's summary and last night's sleep are
still changing, and a watch can reach Garmin hours after the activity ended.

**Three ways to fail, each with its own consequence**, stored in a
`sync_state` row named `account`:

- `auth_rejected` -- the tokens were refused. Syncing stops until the user logs
  in again; the schedule does not try. Everything already imported stays, and
  FIT upload keeps working.
- `rate_limited` -- Garmin answered 429 (or 427 at sign-in). The next scheduled
  attempt waits one hour, doubling to a day. A login is never retried
  automatically.
- `unreachable` -- anything else on the way. The next attempt is at the normal
  interval.

**It runs as a job.** Kind `garmin_sync` on the board and the stream of
[ADR 0019](0019-background-jobs-and-the-progress-stream.md): shortly after
start-up, never before the server answers; every `sync_interval_hours`; and on
demand. Cancel is checked between requests.

**Offline mode hides it.** The Data screen says that sync is off and offers
nothing to press; the schedule does not run; every endpoint that would reach
Garmin answers `garmin_offline`.

## Consequences

- **The shapes are the library's, not Garmin's.** If Garmin answers differently
  from `typed.py`, a field reads as missing and a column stays `NULL`; nothing
  is invented. `scripts/probe_garmin.py` lists the field names (never the
  values) of one day of each answer, for whoever can log in, so the mappers can
  be checked against a real account.
- A first sync is about 270 daily requests plus one per activity. A rate limit
  part-way is expected, and is why progress is committed per day.
- The schedule wakes only when it is due, as the backup schedule does. Nothing
  polls. Its first wait after start-up is twenty seconds, so a sync never stands
  between the user and the first screen.
- **A sign-in starts the first sync itself**, in the same request, rather than
  waking the schedule to do it. The answer that says "signed in" is then one
  after which the status already shows a sync running; left to the schedule, a
  panel reading the status a moment too early offered "Sync now" for a sync
  about to start, and the click was refused as `job_running`.
- Garmin's own data stay `source = 'garmin'`, so a manual correction and a
  synced value can sit side by side where the table allows it.

## Alternatives considered

- **Routing the library's traffic through `http.py`.** Its sign-in depends on
  `curl_cffi`'s browser impersonation; replacing the transport would mean
  maintaining a fork of an unofficial client. Rejected for the guarded factory
  and the per-request check above.
- **The range endpoints for the backfill.** Fewer requests, but their answers
  are not modelled by the library, so their mappers would be written from
  memory. Rejected until a real answer has been seen.
- **`garth`.** Deprecated, and excluded by the stack table.
