"""Keywords for the job board itself (`open_garmin_insights.jobs`), with no application around it.

The board is otherwise tested through the endpoints that use it. This library looks at one
property those tests can only trip over by chance: when a job becomes visible to anyone else, its
thread has already started.
"""

from __future__ import annotations

import threading
from typing import Any

from open_garmin_insights.jobs import JobBoard

PATIENCE_S = 10.0


class OgiJobs:
    ROBOT_LIBRARY_SCOPE = "TEST"

    def start_a_job_and_watch_when_it_is_listed(self) -> dict[str, Any]:
        """Start one job and report whether the board listed it before its thread was started.

        ``Thread.start`` is wrapped for the length of the call, and the wrapper looks at the board
        at the moment the job's thread is about to start. No sleep and no timing: the order of the
        two steps is read, not raced.
        """
        board = JobBoard()
        seen: dict[str, Any] = {}
        hold = threading.Event()
        real_start = threading.Thread.start

        def start(thread: threading.Thread) -> None:
            if thread.name == "job-probe":
                listed = board._jobs.get("probe")
                seen["listed_before_start"] = listed is not None and listed.thread is thread
            real_start(thread)

        def work(job: Any) -> dict[str, Any]:
            hold.wait(PATIENCE_S)
            return {"done": True}

        threading.Thread.start = start  # type: ignore[method-assign]
        try:
            board.start("probe", work)
        finally:
            threading.Thread.start = real_start  # type: ignore[method-assign]
        listed = board._jobs.get("probe")
        seen["listed_thread_alive"] = (
            listed is not None and listed.thread is not None and listed.thread.is_alive()
        )
        hold.set()
        if listed is not None and listed.thread is not None:
            listed.thread.join(PATIENCE_S)
        snapshot = board.latest("probe")
        seen["state"] = snapshot.state if snapshot is not None else None
        return seen
