"""When Garmin sync runs by itself: shortly after start-up, then every ``sync_interval_hours``.

One asyncio task, asleep until the next sync is due and woken early by anything that changes the
answer -- a login, a logout, offline mode, the interval. It decides nothing itself:
:func:`~.sync.due_at` says when, and that answer is ``None`` in offline mode, without a login,
and after Garmin refused the tokens, so in those states the task only sleeps. Nothing polls.

The first run waits a little after start-up, so a sync never stands between the user and the
first screen. See docs/adr/0020-garmin-connect-sync.md.

Describes: this module.
"""

from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import logging
from collections.abc import Awaitable, Callable
from typing import Any

logger = logging.getLogger(__name__)

#: How long after start-up the first scheduled sync waits.
FIRST_DELAY = dt.timedelta(seconds=20)
#: The least time between two scheduled starts, whatever the state says. A run that dies of
#: something nobody foresaw records nothing, and without this the schedule would start the next
#: one at once, for ever.
LEAST_GAP = dt.timedelta(minutes=15)


class SyncSchedule:
    """Starts a sync when one is due. Safe to wake from a request handler on another thread."""

    def __init__(
        self,
        *,
        due: Callable[[], dt.datetime | None],
        start: Callable[[], Any],
        until_idle: Callable[[], Awaitable[None]],
        first_delay: dt.timedelta = FIRST_DELAY,
        least_gap: dt.timedelta = LEAST_GAP,
        clock: Callable[[], dt.datetime] | None = None,
    ) -> None:
        self._due = due
        self._start = start
        self._until_idle = until_idle
        self._first_delay = first_delay
        self._least_gap = least_gap
        self._clock = clock or (lambda: dt.datetime.now(dt.UTC))
        self._loop: asyncio.AbstractEventLoop | None = None
        self._task: asyncio.Task[None] | None = None
        self._wake = asyncio.Event()
        self._last_start: dt.datetime | None = None

    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._task = asyncio.create_task(self._run(), name="garmin-sync-schedule")

    def wake(self) -> None:
        """Look at the state again now: something that decides it has changed."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        loop.call_soon_threadsafe(self._wake.set)

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _sleep(self, seconds: float | None) -> None:
        """Until *seconds* pass or somebody wakes the schedule; ``None`` waits only for a wake."""
        try:
            if seconds is None:
                await self._wake.wait()
            else:
                await asyncio.wait_for(self._wake.wait(), timeout=max(0.0, seconds))
        except TimeoutError:
            pass
        finally:
            self._wake.clear()

    async def _run(self) -> None:
        # A floor, not a nap: a wake during it (a sign-in on the first screen, say) must not
        # start a sync before the application has finished starting.
        earliest = self._clock() + self._first_delay
        while (left := (earliest - self._clock()).total_seconds()) > 0:
            await self._sleep(left)
        while True:
            try:
                due = self._due()
            except Exception:  # a schedule that dies stops syncing without a word
                logger.exception("could not work out when Garmin sync is due")
                due = None
            if due is None:
                await self._sleep(None)
                continue
            now = self._clock()
            if self._last_start is not None:
                due = max(due, self._last_start + self._least_gap)
            if due > now:
                await self._sleep((due - now).total_seconds())
                continue
            self._last_start = now
            try:
                self._start()
            except Exception as error:  # noqa: BLE001 - busy, or refused; try again later
                logger.info("scheduled Garmin sync did not start: %s", error)
            await self._until_idle()
