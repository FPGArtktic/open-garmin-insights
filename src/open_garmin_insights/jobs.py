"""Work that outlives a request, run in a thread of its own, and the stream that reports it.

One board for the whole process, held on ``app.state.jobs``. A job is a function run in a worker
thread; while it runs it reports progress, and every change reaches the browser through one
server-sent-events stream, ``GET /api/jobs/events``, which is open only while a job runs. Importing
an Open Food Facts dump is the first job; Garmin sync is meant to be the second.
See docs/adr/0019-background-jobs-and-the-progress-stream.md.

Three things here were measured rather than assumed, and each one decides code below:

- **uvicorn waits for every open connection to close before it runs the application's shutdown.**
  A stream that ends only when its job ends therefore kept Ctrl+C waiting for the whole import,
  with the shutdown code that would have cancelled it never reached. So :meth:`JobBoard.stop_all`
  is called from uvicorn's own exit handler, ahead of that wait, and it ends every stream.
- **DuckDB stops a statement from another thread** through ``interrupt()`` on the cursor running
  it. The statement fails with ``duckdb.InterruptException``, a transaction around it rolls back
  and the write lock is released. So a cancel stops a job within a statement, not after the
  250 000-row slice it happened to be reading. An interrupt that reaches an idle cursor is lost
  rather than kept for the next statement, which is why a job also asks
  :attr:`Job.cancel_requested` between its steps.
- **The worker is a thread and the stream a coroutine**, so the worker never touches the event
  loop: it pokes each stream through ``call_soon_threadsafe``. Nothing waits on a timer, so an idle
  stream and an idle server cost nothing.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import json
import logging
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import asdict, dataclass, replace
from typing import Any, Literal

logger = logging.getLogger(__name__)

State = Literal["running", "finished", "failed", "cancelled"]

#: The code a job ends with when it raised something that carried none. Logged with its traceback,
#: because it is by definition a failure nobody foresaw.
UNEXPECTED = "job_failed"

#: Codes about jobs themselves, which the interface needs a sentence for: refused because a job
#: runs or because the application is stopping, and a job that failed with no code of its own.
JOB_CODES: frozenset[str] = frozenset({"job_running", "shutting_down", UNEXPECTED})


class JobBusyError(Exception):
    """Something already holds what this would need. ``holder`` names it: a job kind or a hold."""

    def __init__(self, holder: str) -> None:
        super().__init__(f"{holder} is running")
        self.holder = holder


@dataclass(frozen=True)
class JobSnapshot:
    """One job as it stands. Immutable, so a stream can compare what it sent with what is now."""

    kind: str
    state: State
    started_at: dt.datetime
    finished_at: dt.datetime | None = None
    #: Units of work done and in all, in whatever the job counts: rows, for an import.
    done: int = 0
    total: int | None = None
    #: Set when the job failed or was cancelled: an error code, as the API's codes are.
    code: str | None = None
    #: Set when it finished: what the work returned, as plain data.
    result: dict[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)

    def as_json(self) -> str:
        return json.dumps(self.as_dict(), default=_json_default, separators=(",", ":"))


def _json_default(value: object) -> str:
    if isinstance(value, dt.datetime):
        return value.isoformat()
    raise TypeError(f"{type(value).__name__} is not JSON serialisable")


class Job:
    """One run of one piece of work. The worker reports through it; the board reads it."""

    def __init__(self, board: JobBoard, kind: str, started_at: dt.datetime) -> None:
        self.kind = kind
        self._board = board
        self._cancel = threading.Event()
        self._interrupt: Callable[[], None] | None = None
        self.snapshot = JobSnapshot(kind=kind, state="running", started_at=started_at)
        self.thread: threading.Thread | None = None

    @property
    def cancel_requested(self) -> bool:
        """Whether somebody asked this job to stop. A job asks this between its steps."""
        return self._cancel.is_set()

    @property
    def running(self) -> bool:
        return self.snapshot.state == "running"

    def stop_with(self, interrupt: Callable[[], None]) -> None:
        """Say how to stop this job at once, mid-step. Called by the work, in its own thread.

        For a job that runs SQL this is ``interrupt`` of its thread's cursor. A cancel that came
        before this was registered is passed on straight away, so it is never lost in between.
        """
        with self._board._lock:
            self._interrupt = interrupt
            already = self._cancel.is_set()
        if already:
            _quietly(interrupt)

    def progress(self, done: int, total: int | None = None) -> None:
        """Report how far the work has got. Called by the work, in its own thread."""
        self._board._update(self, done=int(done), total=None if total is None else int(total))
        hook = self._board._after_progress
        if hook is not None:
            hook(self)

    def _request_cancel(self) -> None:
        with self._board._lock:
            self._cancel.set()
            interrupt = self._interrupt if self.running else None
        if interrupt is not None:
            _quietly(interrupt)


def _quietly(call: Callable[[], None]) -> None:
    try:
        call()
    except Exception:  # pragma: no cover - an interrupt of a cursor that has just closed
        logger.debug("stopping a job raised", exc_info=True)


class _Listener:
    """One open stream, woken from any thread."""

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.wake = asyncio.Event()

    def poke(self) -> None:
        # A RuntimeError means the loop has closed, and the stream went with it.
        with contextlib.suppress(RuntimeError):
            self.loop.call_soon_threadsafe(self.wake.set)


class JobBoard:
    """Every job of this process: at most one of each kind at a time, and one stream for all.

    *after_progress* is called in the worker after every progress report. The application passes
    nothing; the test suite passes a gate, so that a job on a 41-row file can be held "running"
    for as long as a test needs it to be, without a sleep and without a race.
    """

    def __init__(
        self,
        *,
        clock: Callable[[], dt.datetime] | None = None,
        after_progress: Callable[[Job], None] | None = None,
    ) -> None:
        self._clock = clock or (lambda: dt.datetime.now(dt.UTC))
        self._after_progress = after_progress
        # Re-entrant, because `stop_all` can be reached from a signal handler, which runs in the
        # main thread between two bytecodes -- possibly of code that already holds this lock.
        self._lock = threading.RLock()
        self._jobs: dict[str, Job] = {}
        self._held_by: str | None = None
        self._closing = False
        self._listeners: set[_Listener] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    # -- starting and stopping ------------------------------------------------------------

    def attach(self, loop: asyncio.AbstractEventLoop) -> None:
        """Remember the event loop, so a signal handler can hand `stop_all` to it."""
        self._loop = loop

    def start(
        self, kind: str, work: Callable[[Job], dict[str, Any]], *, total: int | None = None
    ) -> JobSnapshot:
        """Run *work* in a new thread and return its first snapshot.

        *total* is how much work there is, when that is known before starting: the rows of a
        file, for an import. The first answer and the first event then already carry it.

        Refused with :class:`JobBusyError` while a job of the same kind runs, while something
        holds the board (:meth:`holding`), and once the application is stopping. Decided under one
        lock, so two requests that arrive together cannot both start one.
        """
        with self._lock:
            if self._closing:
                raise JobBusyError("shutdown")
            if self._held_by is not None:
                raise JobBusyError(self._held_by)
            current = self._jobs.get(kind)
            if current is not None and current.running:
                raise JobBusyError(kind)
            job = Job(self, kind, self._clock())
            if total is not None:
                job.snapshot = replace(job.snapshot, total=int(total))
            # Not a daemon: the database is closed once the server has stopped, and a daemon
            # thread could still be writing to it then. Shutdown waits for it instead.
            job.thread = threading.Thread(
                target=self._run, args=(job, work), name=f"job-{kind}", daemon=False
            )
            # Started before the job is listed, and under the lock: a job anyone can see always
            # has a live thread. Listed first and started after the lock, a test that joined it
            # found it not started (seen on Windows, 2026-12-27), and by the code a shutdown in
            # the same gap would not have waited for it. The worker takes this lock to report
            # progress and to finish; until this block lets go it waits, and nothing here waits
            # on the worker, so it cannot deadlock.
            job.thread.start()
            self._jobs[kind] = job
            self._changed()
        return job.snapshot

    def cancel(self, kind: str) -> JobSnapshot | None:
        """Ask the running job of *kind* to stop. Returns its snapshot, or None if none runs."""
        with self._lock:
            job = self._jobs.get(kind)
            if job is None or not job.running:
                return None
        job._request_cancel()
        return job.snapshot

    def stop_all(self) -> None:
        """Cancel every job and end every stream. The application is stopping.

        Called before uvicorn waits for open connections, because a stream ends only when its
        jobs do and uvicorn will not run the application's shutdown until every stream has ended.
        """
        with self._lock:
            self._closing = True
            running = [job for job in self._jobs.values() if job.running]
            self._changed()
        for job in running:
            job._request_cancel()

    def stop_all_soon(self) -> None:
        """`stop_all`, from a signal handler: handed to the event loop when there is one."""
        loop = self._loop
        if loop is not None and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(self.stop_all)
                return
            except RuntimeError:  # pragma: no cover - the loop closed in between
                pass
        self.stop_all()

    async def wait_for_workers(self) -> None:
        """Wait until every worker thread has returned. After `stop_all`, at shutdown."""
        with self._lock:
            threads = [job.thread for job in self._jobs.values() if job.thread is not None]
        for thread in threads:
            if thread.is_alive():
                logger.info("waiting for %s to stop", thread.name)
                await asyncio.to_thread(thread.join)

    @contextlib.contextmanager
    def holding(self, holder: str) -> Iterator[None]:
        """Keep every job from starting while the block runs, and refuse if one already runs.

        For work that runs inside a request but must not overlap a job, such as a restore, which
        closes the database connection a worker would be reading through.
        """
        with self._lock:
            running = [job.kind for job in self._jobs.values() if job.running]
            if running:
                raise JobBusyError(running[0])
            if self._held_by is not None:
                raise JobBusyError(self._held_by)
            self._held_by = holder
        try:
            yield
        finally:
            with self._lock:
                self._held_by = None

    # -- reading -------------------------------------------------------------------------

    def latest(self, kind: str) -> JobSnapshot | None:
        """The running job of *kind*, or the last one to run since the application started."""
        with self._lock:
            job = self._jobs.get(kind)
            return job.snapshot if job is not None else None

    def forget(self, kind: str) -> None:
        """Drop the finished job of *kind*, so ``latest`` no longer reports it.

        For a result that no longer describes anything: once the catalogue is removed, the last
        import's tally would sit beside an empty catalogue on every page opened afterwards. A
        running job is never forgotten.
        """
        with self._lock:
            job = self._jobs.get(kind)
            if job is not None and not job.running:
                del self._jobs[kind]

    def any_running(self) -> bool:
        with self._lock:
            return any(job.running for job in self._jobs.values())

    async def events(
        self, serialise: Callable[[JobSnapshot], str] | None = None
    ) -> AsyncIterator[str]:
        """Server-sent events: each running job now, then every change, then ``idle``.

        *serialise* turns a snapshot into the event's JSON; the endpoint passes its own response
        model, so a job reads the same on the stream as in the status endpoint's answer.

        Sends a job as it stands on connecting, so a page opened halfway through an import shows
        how far it has got. Ends once no job runs, with an ``idle`` event, which is the browser's
        cue to close: an `EventSource` reconnects after a stream that simply ends, and reconnecting
        after every job would be polling by another name.
        """
        as_json = serialise or JobSnapshot.as_json
        listener = _Listener(asyncio.get_running_loop())
        with self._lock:
            self._listeners.add(listener)
            # What a finished job looked like when the stream opened, so that it is not sent: the
            # stream reports what happens while it is open, and the status endpoint the rest.
            sent: dict[str, JobSnapshot] = {
                kind: job.snapshot for kind, job in self._jobs.items() if not job.running
            }
        try:
            while True:
                # Cleared before reading, so a change between the read and the wait still wakes it.
                listener.wake.clear()
                with self._lock:
                    snapshots = [job.snapshot for job in self._jobs.values()]
                    closing = self._closing
                for snapshot in snapshots:
                    if sent.get(snapshot.kind) != snapshot:
                        sent[snapshot.kind] = snapshot
                        yield f"event: job\ndata: {as_json(snapshot)}\n\n"
                if closing or not any(snapshot.state == "running" for snapshot in snapshots):
                    yield "event: idle\ndata: {}\n\n"
                    return
                await listener.wake.wait()
        finally:
            with self._lock:
                self._listeners.discard(listener)

    # -- inside --------------------------------------------------------------------------

    def _changed(self) -> None:
        """Wake every stream. Called with the lock held."""
        for listener in self._listeners:
            listener.poke()

    def _update(self, job: Job, **fields: Any) -> None:
        with self._lock:
            job.snapshot = replace(job.snapshot, **fields)
            self._changed()

    def _run(self, job: Job, work: Callable[[Job], dict[str, Any]]) -> None:
        try:
            result = work(job)
        except Exception as error:
            code = getattr(error, "code", None)
            cancelled = job.cancel_requested or (
                isinstance(code, str) and code.endswith("_cancelled")
            )
            if cancelled:
                state: State = "cancelled"
                code = code if isinstance(code, str) else f"{job.kind}_cancelled"
                logger.info("%s was cancelled", job.kind)
            elif isinstance(code, str):
                state = "failed"
                logger.warning("%s failed: %s (%s)", job.kind, code, error)
            else:
                state = "failed"
                code = UNEXPECTED
                logger.exception("%s failed in a way that was not foreseen", job.kind)
            self._finish(job, state=state, code=code)
        else:
            # Finished even if a cancel arrived after the last step: the work is done and its
            # result stands, so saying "cancelled" would describe something that did not happen.
            self._finish(job, state="finished", result=result)

    def _finish(self, job: Job, **fields: Any) -> None:
        with self._lock:
            job._interrupt = None
            job.snapshot = replace(job.snapshot, finished_at=self._clock(), **fields)
            self._changed()
