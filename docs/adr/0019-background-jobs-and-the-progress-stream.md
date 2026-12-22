# 0019 — Background jobs run in a thread, and report on one stream that ends when they do

Status: Accepted
Date: 2026-12-22

Written by the agent while implementing [ADR 0018](0018-the-open-food-facts-dump.md),
and accepted by the owner on 2026-12-22 as it stands below. Asked at the same
time whether to bound the import's memory, the owner chose to leave it unbounded
until the real dump has been imported and measured (see Consequences).

## Context

Importing an Open Food Facts dump is the first thing in this application that
takes longer than a request should. Reading 4.6 million synthetic rows into a
database file took 3.7 s on the development machine, and the real dump is
7.88 GB with richer rows on a laptop that is slower. Garmin sync, still unbuilt,
will be the second such thing.

The project rules already decide the outline: one process owns the database, no
polling anywhere, "one server-sent-events stream for sync and import progress,
open only while a job runs", and an idle tab and an idle server must cost
nothing. What they do not decide is how work leaves the request, how a cancel
reaches it, and how it stops when the application does. Four things were
measured before any of that was written, because each one decides code.

## What was measured

All on 2026-12-22, uvicorn 0.58.0, Starlette 1.10.0, DuckDB 2.0.1, Linux.

1. **uvicorn waits for every open connection to close before it runs the
   application's shutdown.** A toy application whose stream ended in its lifespan
   shutdown, sent Ctrl+C with one stream open, logged `Waiting for connections to
   close` and was still running six seconds later; the shutdown never ran. With the
   real application importing 4.6 million rows and `curl -N` holding the stream,
   Ctrl+C took 3.4 s and **the import ran to completion** instead of being
   cancelled, because the code that would have cancelled it was the shutdown
   uvicorn was waiting to reach.
2. **DuckDB stops a statement from another thread.** `interrupt()` on the cursor
   running a statement makes it raise `duckdb.InterruptException`, a subclass of
   `duckdb.Error`, within half a second of a long join. Inside
   `Database.transaction()` the transaction rolls back, the rows are as they were
   and the application's write lock is released. The interrupted cursor is usable
   afterwards. An `interrupt()` that reaches an **idle** cursor is lost: the next
   statement runs normally.
3. **Starlette's TestClient streams.** A three-event stream with half a second
   between events arrived at 0.0, 0.5 and 1.0 s, so the suite can read the real
   stream through the real application without a server or a port.
4. **DuckDB's allocator keeps freed memory.** After the 4.6-million-row import the
   process stayed at 2 754 MB for as long as it was watched, although DuckDB
   reported 97 MB in use. With `allocator_background_threads` on, it was 317 MB
   twenty seconds later, and the idle process used no measurable CPU either way.
   **Measured on Linux only.** The allocator underneath differs by platform, and
   whether the setting returns memory the same way on Windows is not known.

## Decision

**A job is a function run in a thread of its own, on a board the process holds
once** (`jobs.py`, `app.state.jobs`).

- At most one job of each kind runs at a time. A second start is refused, not
  queued, and the decision is taken under one lock, so two requests arriving
  together cannot both start one. Refusing is what lets the screen say why.
- A restore **holds** the board: it is refused while a job runs, and no job starts
  while it does. A restore closes the connection a worker reads through; an
  import caught by it would fail halfway for a reason nobody could see.
- The worker is not a daemon thread. The database is closed as soon as uvicorn
  returns, so shutdown waits for workers instead of abandoning them mid-write.

**A cancel interrupts the statement running now.** A job registers how to stop
itself (`stop_with`), which for SQL is `interrupt` of its own thread's cursor, and
a cancel calls it at once. Because an interrupt of an idle cursor is lost, the job
also asks `cancel_requested` between its steps, and a cancel that arrives before
the job has registered is passed on when it does. The importer reports an
interrupted statement as `catalogue_import_cancelled`, never as a failure.

**One stream, `GET /api/jobs/events`, open only while a job runs.**

- No job running: **204**. An `EventSource` takes a non-200 answer as the end and
  does not reconnect. A 200 stream that ended at once would be reconnected to
  every few seconds, which is polling with extra steps.
- `event: job` per change, with the job's state in the same JSON shape as the
  status endpoint; the running jobs as they stand are sent first, so a page opened
  halfway shows how far an import has got.
- `event: idle` once no job runs, then the stream ends. That is the browser's cue
  to `close()`, because an `EventSource` reconnects after a stream that ends; if it
  misses the cue, the reconnect gets a 204 and stops there.
- The worker never touches the event loop. It records the new state and wakes each
  open stream through `call_soon_threadsafe`; nothing sleeps on a timer, so an idle
  stream costs nothing. Several changes between two sends arrive as one, carrying
  the latest state.

**Stopping the application ends every stream first.** `build_server` in `app.py`
gives uvicorn an exit handler that cancels every job and ends every stream
before uvicorn starts waiting for connections; the lifespan's shutdown then waits
for the worker threads. Measured after the change: Ctrl+C with the same import
running and the stream open exited in 0.2 s, the import was cancelled, and the
stream's last event was `idle`. There is **no** `timeout_graceful_shutdown`: a
first version set 5 s as a backstop and it never fired -- with an MCP client's
stream held open, Ctrl+C exited in 0.65 s with or without it, because the MCP
SDK's `sse-starlette` ends those streams on the same signal -- while what it would
do is abandon an ordinary request still working after 5 s, such as a manual
backup of a large database, and the database is closed as soon as the server
returns. That last part is reasoned from what the setting is for, not measured:
no request was made to run past 5 s. Without it the import case measured 0.22 s.

**The allocator gives memory back.** `db.py` turns `allocator_background_threads`
on for every connection, so a large import does not leave the application at
gigabytes for the rest of the session against an idle budget of 250 MB.

## Consequences

- Garmin sync gets progress, cancel, refusal and a clean stop for nothing: it is
  a function and a kind.
- The stream is plain `StreamingResponse`. `sse-starlette` would have been a new
  dependency, and the format is four lines.
- The test suite holds a job "running" with a gate after each progress report,
  so cancel, refusal and a page opened halfway are tested without a sleep. What a
  gate cannot show is that a real statement is interrupted midway; that is the
  measurement above, and the importer's handling of the exception it raises is
  tested by raising it at a known statement.
- **The import's peak memory is not bounded.** 4.6 million synthetic rows peaked
  at 3.3 GB; with `memory_limit = '1GB'` the peak was 1.27 GB and the import took
  5.5 s instead of 3.7 s, spilling to disk. A limit is instance-wide, so it would
  apply to every other query while it was set. It is left unset, by the owner's
  decision: the real dump has not been imported by anyone yet, and that is the
  measurement that decides.
- **The database file holds up to two catalogues.** A re-import deletes and
  rewrites every row, and DuckDB reuses the freed blocks on the next import
  rather than shrinking the file: 102, 203, 102 MB over three imports of the same
  4.6 million rows.
- Windows was not measured. Ctrl+C reaches uvicorn's handler there too, but the
  Windows build has no console, so its stop is the Quit action, which does not
  exist yet; when it is built it must call the same `stop_all` before telling
  uvicorn to exit.

## Alternatives considered

- **Running the import inside the request.** The browser would wait minutes on
  one request, a reload would lose it, and there would be nothing to cancel.
- **`asyncio.to_thread` per job, as the backup schedule does.** That suits work
  the schedule owns from start to end. A job here is started by one request,
  cancelled by another and reported to a third, so it needs a home that outlives
  all three; the board is that home.
- **Polling a status endpoint.** Ruled out by the project's rules, and it would
  keep a tab busy for the whole of a long import.
- **WebSockets.** Two-way, which nothing here needs, and more to get right than a
  stream the browser already knows how to read.
