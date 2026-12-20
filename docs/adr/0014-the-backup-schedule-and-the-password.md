# 0014. The backup schedule is one asyncio task, and its password lives only in the OS keyring

Status: Proposed

Date: 2026-12-20

## Context

`Settings.backup_schedule` has accepted `off`, `daily` and `weekly` since
milestone 1, and `Settings.backup_keep` has accepted a number of files to keep.
Both are served by `/api/settings` and both can be set. **Nothing acts on
either.** There is no timer and no pruning, so the application currently offers
the user a schedule it does not run and a retention limit it does not apply.

The rotation they would drive is written and tested: `rotate_cloud_backup` keeps
`latest` and `last-week` under fixed names, verifies each file before promoting
anything, and takes its age from the backup's own header
([ADR 0012](0012-the-backup-file.md)). What is missing is the thing that turns
it, and the thing that turns it without a user present needs a password, because
a backup written into a mirrored folder is always encrypted
([ADR 0011](0011-backup-encryption.md)).

So the schedule and the password are one decision, not two: a schedule that
cannot reach a password can only write into a folder that is not mirrored, and
on Windows the default backup folder is **already inside OneDrive** more often
than not.

Everything below stated as measured was measured on this machine with the
installed `keyring` 25.x and Python 3.13. Where it could not be measured here,
it says so.

## Decision

### The timer is an asyncio task in the lifespan that already exists

No scheduler library, no thread pool, no `cron`. `create_app` already has a
`lifespan`, and the task is started and cancelled there.

- It **sleeps until the next due time** and wakes once. It does not poll, which
  the performance budget forbids outright: "no background work except the
  configured sync and backup schedule", and an idle server must cost nothing.
- `backup_schedule: "off"` starts no task at all, rather than starting one that
  wakes up to decide it has nothing to do.
- Changing the setting **wakes** the task, which then re-reads the settings,
  rather than cancelling it and starting another. Cancelling races a write
  already in flight, and from a synchronous endpoint there is no safe way to
  await the old task. `off` runs no task, so turning the schedule on starts one.
  The settings are passed as a getter, never as the object: `set_settings`
  replaces it on every change.
- Cancellation is awaited on shutdown, and the **export is awaited separately**.
  A task still writing a backup when the process exits would leave a `.partial`
  file in a folder a sync client watches, which
  [ADR 0012](0012-the-backup-file.md) exists to prevent — but cancelling the task
  does not stop the thread the export runs in. `asyncio.to_thread` hands back a
  future and cancelling the await returns at once, so the export is held under
  its own future and `Schedule.stop` waits for that. Awaiting the task alone
  would have been a claim about a thread nobody was waiting for.
- **A failure backs off to the interval.** The grace period that catches up an
  overdue backup is not a retry interval: reusing it as one turns a reported
  failure into an export attempt three times a minute against a disk that is
  full or a folder that has gone away.

### When the last backup happened is read from state that already exists

No new timestamp file. `backup-seen.json` already records the creation times of
the backups **this installation wrote**
([database.md](../dev/database.md#which-backups-this-computer-has-already-seen)).
Due means the newest of those is older than the interval.

Reading the **folder** instead would be wrong in the one case that matters: a
mirrored folder also holds backups the *other* computer wrote, and another
machine's backup does not protect this machine's data.

But the list alone is wrong too, and this ADR said so only after the first
version was measured: it records a write to *any* folder, so a user who pointed
the setting at a new folder was told they were covered by a backup that had never
been in it, and the new folder stayed empty for a day. The answer is the
intersection — **the newest backup this installation wrote that is still in the
folder it is writing to** (`newest_written_here_in`). Each half alone fails in
its own direction.

A dismissal prunes that list, so an installation that has dismissed an offer and
written nothing since reads as "never backed up" and takes one backup it did not
strictly need. That is the right direction to fail in.

### A problem worth reporting survives the wait

The state is **not** reset to "waiting" at the top of each pass. A schedule
blocked for want of a password spends a day waiting and a moment reporting, so
resetting it means the Data screen — which reads the status at first paint —
practically always sees a schedule that looks healthy and never runs. Only a run
that worked clears a reported problem.

This was measured before it was committed, and the test that caught it asserts on
the state after several wakeups rather than in the instant after one attempt; the
latter would have passed and proved nothing.

### A run missed while the machine was off happens at start, once

If the interval has already elapsed when the application starts, the backup is
written shortly after start-up rather than at the next period boundary. The
point of a daily backup is to have a recent backup, and a laptop that is off at
midnight every night would otherwise never take one.

"Shortly after", not "during start-up": start-up has a 2 s budget and a backup
exports the whole database.

### One lock, and the write happens off the event loop

A manual write, a restore and a scheduled run all hold the single read-write
connection that `db.py` owns. They share **one lock**, and the scheduled run
takes it like any other caller rather than assuming it is alone. No new lock was
needed: `db.py` already holds a `threading.RLock` around every write and every
transaction, so a backup running in a worker thread serialises against a manual
one and against a restore by itself.

The write itself runs in `asyncio.to_thread`. `EXPORT DATABASE` is synchronous
and takes seconds on a real database; on the event loop it would freeze every
request, including the screen the user is looking at.

### Without a stored password, the scheduled cloud backup is a visible disabled state

A backup written into a mirrored folder must be encrypted, so a schedule
pointing at one needs the password while nobody is at the keyboard. The only
acceptable place for it is the OS keyring, and only after the user has said so.

- Without consent, **scheduled backup to a mirrored folder is shown as
  disabled, with the reason**, and manual backup with the password typed each
  time still works.
- It is **not** silently redirected to the unmirrored fallback folder. The
  fallback exists so that a copy the application takes on its own behalf is not
  uploaded by a sync client; using it to paper over a missing password would
  quietly give the user a local-only backup while the interface said "cloud".
- Consent is per password, not forever: changing the password asks again.
- The consent is for the password becoming something **kept** rather than
  something typed: it stays in the platform's store between sessions, so the
  schedule can read it with nobody present. It is revocable, by `DELETE` on the
  same path.
- **The consent is a field on the request, defaulted and refused in the handler**,
  exactly as `acknowledged` is for an unencrypted backup. Making it a required
  field would be the obvious choice and is the wrong one: a request that omits a
  required field is a validation error, and a validation error carries the body
  that caused it. Measured on this application on 2026-12-20, that body reached
  the log in clear. The same reasoning forbids `min_length` on the password
  field, so the length is checked in the handler through `crypto.check_password`
  -- which also means a password accepted for the schedule can never be one an
  encrypted backup would refuse. See
  [PITFALLS](../ai/PITFALLS.md), "A rejected body put the password in the log".
- **Storing or removing the password wakes the schedule.** The no-password
  branch backs off for a whole interval, so without a wake the user would set a
  password, be told it was stored, and watch the schedule go on reporting that
  it needs one for up to a week. Pinned by *Storing Or Removing The Password
  Asks The Schedule To Think Again*.

### What the keyring actually does, measured

| Where | Backend | Measured |
| --- | --- | --- |
| This Linux desktop | `SecretService.Keyring`, priority 5 | Set, get and delete round-trip. A read for a service name never used returns `None` cleanly rather than raising, so a harmless read is a valid liveness probe. |
| Linux with no session, as a CI runner | the probe reports `unavailable`, and a real read raises `NoKeyringError` | **Measured on `ubuntu-latest`, both Python 3.12 and 3.13.** The cheap probe and the real read agree, so the screen can ask the cheap one before offering anything. |
| Windows | `WinVaultKeyring` (Credential Manager) | **Measured on `windows-latest`, both Python 3.12 and 3.13**: the probe reports `ready` and a real read answers `None` cleanly. No Windows machine is available to this project, so this comes from the CI artifact that `keyring.robot` writes. An earlier reading of that same figure was **void** — the test library's own restore had installed a chainer with a test backend inside it, so both platforms reported `ready`; see [PITFALLS](../ai/PITFALLS.md). |

So both supported platforms can keep a password, and a machine with no session —
a server, a locked desktop — says so plainly rather than pretending. The one
thing not measured is a Windows machine outside CI, which is a different
environment from a runner only in ways that would make the keyring *more*
available, not less.

Consequences that follow from the measurement rather than from hope:

- A keyring call can fail, and the failure is **not** an application error. A
  scheduled backup that cannot read its password reports that state on the Data
  screen and the application carries on. `KeyringLocked` and `NoKeyringError`
  are distinguished: "the keyring is locked, unlock it" and "this system has no
  keyring" are different problems with different answers.
- The keyring is read **when the backup is written**, not cached in memory at
  start-up. A password held in process memory for the life of the application is
  a longer window than the few seconds the write needs.
- No fallback store. If the keyring is unavailable there is no file, no
  environment variable and no obfuscated blob: those would be a password stored
  in the clear with extra steps, and the rule is that secrets never reach the
  database, the logs or the repository.

### Keep-last-N never deletes a backup it did not make

`backup_keep` prunes the **local** timestamped backups in
`<documents>/open-garmin-insights/backups/` and nothing else. It must never
delete:

- `-before-restore` and `-before-migration` copies. They are the undo for an
  operation that destroys data on purpose, and they are the one file the user
  cannot recreate.
- A backup the user uploaded from elsewhere. They put it there deliberately.
- A backup written into the folder by a sync client, which was made on another
  computer and may be the only copy of what that computer held.
- Either file of the cloud pair, which the rotation already manages by itself.

So pruning works from the list of backups this installation wrote, by the same
`backup-seen.json` the schedule reads, intersected with what is still in the
folder — not from a glob over the folder, which cannot tell the four cases
above apart.

### Tests use an injectable clock and a keyring that is not the user's

- The clock is injected exactly as `rotation.robot` already does: a test that
  waits seven days is a test nobody runs.
- The keyring is replaced with an **in-memory backend for the duration of the
  suite**. A test must never write to the developer's or the CI runner's real
  credential store, must never leave an entry behind, and must not fail because
  a runner has no secret service. The unavailable case is tested by installing a
  backend that raises, not by hoping CI has none.

### Retention deletes only what the schedule itself wrote

Keep-last-N is the one place a bug deletes data on purpose, so a file passes
**two** tests before it may go: this installation wrote it, by the creation time
in its own header against the `written` list, **and** its name carries the
schedule's own `-scheduled` label.

Either test alone lets something through, and the first version had only the
first. Measured: a backup the user had made by hand was in the written list and
matched the plain-timestamp pattern, so `keep=1` deleted it — while this ADR, the
changelog and the user guide all said only scheduled copies are removed. The
label is also what a person sees when they open the folder, which is the second
reason for it.

### The "a backup arrived" offer is recomputed after every scheduled run

Not only after a restore and a dismissal. Measured: the rotation promoted a
foreign `…-latest.ogibackup` to `…-last-week.ogibackup` and wrote its own
`latest`, and `/api/meta` went on offering `latest`, which by then held this
computer's data. The foreign backup survived under the other name; the name in
the offer was the lie, and accepting it would have restored a different file from
the one the user agreed to.

### A cloud run is held while a backup from elsewhere is still offered

This reverses what the previous draft of this ADR said, because the measurement
behind it covered one arrangement only.

That measurement put a foreign `…-latest` in the folder with no `…-last-week`,
and the foreign file survived: step 3 of the rotation promotes `latest` to
`last-week` when `last-week` is missing. **Re-measured with both files foreign**
— what a second computer that has been running a while actually leaves — their
`latest` is **destroyed by the first scheduled run**, and the offer is left
naming their older file. Their `last-week` goes within about four days more,
when `latest` is finally seven days newer and the promotion overwrites it.

The window decides it. The offer is computed at start-up; nothing of ours is in
the folder yet, so `newest_written_here_in` is `None` and the first run fires
twenty seconds later. Twenty seconds is not a decision.

So a scheduled run into a **mirrored** folder is held while `arrived` names one of
the two rotation files — state `holding`, code `backup_from_elsewhere_pending`,
visible on the Data screen like every other reason the schedule is not running.
`POST /api/backup/seen` and the restore endpoint both wake the schedule, so the
hold ends the moment the user answers rather than at the next due time, which for
a weekly schedule is a week away.

An ordinary folder is not held: there the schedule writes under a fresh timestamp
and overwrites nothing.

Holding costs a backup that is late. Writing costs the only copy another computer
held. Last-backup-wins is still the rule for two computers sharing a folder, and
the user guide still says so — but it is a rule about the user's own choices, not
a licence to destroy a file while the application is asking them about it.

### The Data screen re-reads once when the schedule's next attempt falls due

Added when the screen was built, because without it the panel is a photograph.

The schedule only discovers a missing password **when it first tries to run**,
which is `GRACE` — twenty seconds — after being turned on. Measured against the
running application: turn on a daily schedule over a mirrored folder and the
status reads `waiting` for twenty seconds, then `needs_password`. A screen read
once at load would therefore say "waiting" for ever and never tell the user the
one thing they have to do. The same measurement in reverse: after a password is
stored the schedule clears the blocker at its next attempt, so a screen that
never re-read would keep accusing the user of not having stored one.

So `SchedulePanel` arms a single `setTimeout` from `next_due`, which the
`/api/meta` payload already carries, and re-reads once when it fires.

**This is not polling, and the no-polling rule in
[the architecture notes](../dev/architecture.md) stands.** The distinction is
that nothing here runs on a cadence of its own choosing: the time comes from the
server rather than from a number picked here, the timer is cleared when the
panel is unmounted, and a screen showing a schedule that is off arms nothing at
all. An idle tab makes no requests, which is what the rule is for.

Measured rather than claimed. Turning a daily schedule on over a mirrored
folder, letting it block for want of a password, storing one through the dialog
and letting it write cost **four** `/api/meta` requests in all — one per state
the schedule actually moved through — and none over the following 25 seconds.

There is one case where the time cannot come from the server: while the schedule
is mid-attempt, `next_due` is in the past, and it only moves forward once the
attempt is over. The panel re-reads on a floor of 1.5 s then, which on the
measured database happens at most once, because a write takes about a second.
"About a second" is a property of a small database, though, so those catch-up
reads are counted and capped at five; after that the screen waits for the user
instead of asking again. That bound is the one number here chosen rather than
read from the server, and it exists so that a slow write cannot turn this into
the thing the rule forbids.

Between storing a password and the schedule noticing, the panel says so in its
own words rather than showing a stale blocker beside a stored password. Two true
statements that read as a contradiction are worse than one that admits it does
not know yet.

## Consequences

- Two settings that are currently accepted and ignored start doing what they
  say. Until this is implemented, the Settings screen must not present the
  schedule as working.
- The application gains **no dependency**: `keyring` is already in the stack
  table and `asyncio` is in the standard library.
- A scheduled run competes with the user for the database. It takes the same
  lock, so the worst case is a screen that waits for an export rather than two
  writers at once.
- On a system with no keyring the feature degrades to manual backup, visibly.
  That is a real limitation of self-hosting without a password manager, and
  saying so is better than inventing a place to put the password.
- **A wake is not a due time.** The first wake implementation reported nothing
  back to the loop, which fell straight through to the write — so every interface
  language change took a backup, because `set_settings` is called for any change
  at all. `_wait` now says whether it was woken, and only `backup_schedule`,
  `backup_dir` and `backup_keep` wake it in the first place.
- Six of the rules above are written from **measurement, not foresight**: the
  first version of `schedule.py` was committed, reviewed, and found to capture its
  settings, retry a failed write every twenty seconds, delete hand-made backups,
  leave the arrival offer stale and claim a cancellation nobody awaited. Each has
  a test that was seen to fail before the fix landed. An implementation that
  passes a suite is not thereby correct, and this ADR is the record of that.
- The schedule is the last piece of the milestone 2 backup story. The Recovery
  screen and the Data screen's own contents — FIT upload, import history, Garmin
  sign-in status — are after it, not before.
