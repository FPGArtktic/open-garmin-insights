"""Put activities into a running application, the way a user does.

The interface suite starts the real application as a subprocess, and that process owns the DuckDB
file: one process owns the database, so a test cannot open it to insert rows. The only way in is
the one a user has, so this library builds FIT files in memory with
:mod:`fit_fixtures` and uploads them to ``POST /api/activities/import``.

That makes the seeding itself worth something: a suite that could not upload would fail here
rather than show an empty screen and call it an empty state.

No assertions live here. Every keyword returns plain data and the ``.robot`` suite decides what
it means.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import random
import urllib.error
import urllib.request
import uuid
from typing import Any

import fit_fixtures

#: Every seeded activity gets a distinct day and serial number so that none of them deduplicate
#: against another by accident. A test that wanted two files to be the same recording asks for it
#: explicitly by passing the same ``serial`` and ``time_created``.
_FIRST_DAY = dt.datetime(2026, 5, 1, 6, 30, tzinfo=dt.UTC)

#: Slots handed out so far. The library is TEST-scoped, so Robot builds a fresh instance for
#: every test; the counter is module level on purpose, to stay unique across a whole suite.
_NEXT_SLOT = 0


def _multipart(files: list[tuple[str, bytes]]) -> tuple[bytes, str]:
    """Encode *files* as a multipart body under the field name the endpoint expects."""
    boundary = f"----ogi{uuid.uuid4().hex}"
    parts: list[bytes] = []
    for name, payload in files:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="files"; filename="{name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode()
        )
        parts.append(payload)
        parts.append(b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


class OgiSeed:
    """Keywords that upload synthetic activities to a running application."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    @staticmethod
    def _coerce(fields: dict[str, Any]) -> dict[str, Any]:
        """Turn Robot's strings into what the fixture builder expects.

        Robot hands ``laps=0`` over as the string ``'0'``. A test can still pass a real value
        with ``${0}`` or ``${None}``, and that comes through untouched.
        """
        integers = {"records", "laps", "serial", "file_number", "avg_hr", "max_hr", "kcal"}
        floats = {
            "duration_s",
            "distance_m",
            "avg_speed_mps",
            "record_interval_s",
            "local_offset_h",
        }
        out: dict[str, Any] = {}
        for key, value in fields.items():
            if isinstance(value, str) and key in integers:
                out[key] = int(value)
            elif isinstance(value, str) and key in floats:
                out[key] = float(value)
            else:
                out[key] = value
        return out

    def upload_activity_files(
        self, base_url: str, files: list[tuple[str, bytes]]
    ) -> dict[str, Any]:
        """POST the given files to the running application and return its report."""
        body, content_type = _multipart(files)
        request = urllib.request.Request(
            f"{base_url.rstrip('/')}/api/activities/import",
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return {"status": response.status, "body": json.loads(response.read())}
        except urllib.error.HTTPError as exc:
            return {"status": exc.code, "body": {"detail": exc.read().decode(errors="replace")}}

    def seed_one_activity(self, base_url: str, filename: str = "seeded.fit", **fields: Any) -> str:
        """Build one activity from *fields*, upload it, and return its activity id.

        The id is what a deep link needs, so a test can go straight to the detail screen for an
        activity whose shape it chose. The argument is ``filename`` and not ``name`` because
        ``name`` is one of the builder's own fields: the activity's title.
        """
        payload = fit_fixtures.build_activity(**self._coerce(fields))
        report = self.upload_activity_files(base_url, [(filename, payload)])
        files = report.get("body", {}).get("files") or []
        if report.get("status") != 200 or not files:
            raise AssertionError(f"seeding {filename} failed: {report}")
        entry = files[0]
        if not entry.get("activity_id"):
            raise AssertionError(f"seeding {filename} produced no activity: {entry}")
        return str(entry["activity_id"])

    def _upload_plan(
        self, base_url: str, plan: list[tuple[str, int]], extra: dict[str, Any], offset: int
    ) -> dict[str, Any]:
        """Build one file per activity in *plan* and upload the lot in a single request.

        Every file gets its own day and its own serial number, so no two of them deduplicate
        against each other by accident; *offset* keeps two calls in one suite from colliding. A
        test that wants two files to be the same recording says so by passing one ``serial`` and
        one ``time_created`` itself.
        """
        files: list[tuple[str, bytes]] = []
        index = offset
        for sport, how_many in plan:
            for _ in range(how_many):
                arguments: dict[str, Any] = {
                    "start": _FIRST_DAY + dt.timedelta(days=index),
                    "time_created": _FIRST_DAY + dt.timedelta(days=index),
                    "serial": 900_000_000 + index,
                    "sport": sport,
                    "name": None,
                }
                arguments.update(extra)
                files.append((f"seeded-{index:03d}.fit", fit_fixtures.build_activity(**arguments)))
                index += 1
        report = self.upload_activity_files(base_url, files)
        body = report.get("body", {})
        return {
            "status": report.get("status"),
            "imported": body.get("imported"),
            "duplicates": body.get("duplicates"),
            "unsupported": body.get("unsupported"),
            "errors": body.get("errors"),
            "activity_ids": [
                entry.get("activity_id")
                for entry in body.get("files") or []
                if entry.get("activity_id")
            ],
        }

    def seed_sports(self, base_url: str, **plan: Any) -> dict[str, Any]:
        """Seed a named number of activities per sport: ``running=3    kayaking=2``.

        The plan is spelled out rather than derived, so a suite that asserts "Running (3)" can be
        read against the line that put three runs there.

        ``starting_at`` pins the first day instead of taking the next free slot, and exists for
        one reason: the pictures in the README. Days normally come from a counter that runs
        across the whole process, so the dates a suite produces depend on how many activities
        every suite before it seeded -- harmless for an assertion about a count, and not harmless
        for a committed image. The README pictures were regenerated with dates starting on 25
        August purely because 116 slots had been handed out first, and adding a test anywhere
        that seeds one activity would have moved them again. Pinned, the pictures change when the
        interface changes and at no other time, which is the only reason to commit them.
        """
        start = plan.pop("starting_at", None)
        counts = [(sport, int(how_many)) for sport, how_many in plan.items()]
        total = sum(n for _, n in counts)
        offset = int(start) if start is not None else self._next_offset(total)
        return self._upload_plan(base_url, counts, {}, offset)

    def seed_a_season_of_runs(
        self, base_url: str, easy: int = 6, starting_at: int = 20
    ) -> dict[str, Any]:
        """*easy* even runs and then one interval session, each a day apart, with real samples.

        The rest of this library's runs are three records long, which is all a test of a table
        needs and too short for a session type to say anything but "too short". These are long
        enough to be typed: 40-odd minutes at 6:00/km and about 140 bpm, then 10 minutes easy, six
        repeats of 2:00 at 3:58/km with 2:00 jogged between them, and 10 minutes easy. Heart rate
        follows each change with a 20 s lag, as a heart does. Deterministic: the noise is seeded.
        Each goes once round a circle as long as the run, so its route has a shape and leaves the
        privacy radius, rather than sitting on one point the radius hides whole.

        Returns the ids, the interval session's last.
        """
        files: list[tuple[str, bytes]] = []
        plans = [[(2400.0 + 120.0 * n, 2.778, 140.0)] for n in range(int(easy))]
        repeats = [(600.0, 2.778, 140.0)]
        for _ in range(6):
            repeats += [(120.0, 4.2, 168.0), (120.0, 2.2, 135.0)]
        repeats.append((600.0, 2.7, 140.0))
        plans.append(repeats)
        for index, plan in enumerate(plans):
            generator = random.Random(500 + index)
            values: list[tuple[float, int]] = []
            heart = plan[0][2]
            for seconds, speed, target in plan:
                for _ in range(int(seconds / 2)):
                    heart += (target - heart) * (1.0 - math.exp(-2.0 / 20.0))
                    values.append(
                        (
                            max(0.0, speed * (1.0 + generator.uniform(-0.03, 0.03))),
                            round(heart + generator.uniform(-1.0, 1.0)),
                        )
                    )
            duration = 2.0 * len(values)
            distance = sum(speed * 2.0 for speed, _ in values[1:])
            day = int(starting_at) + index
            files.append(
                (
                    f"season-{day:03d}.fit",
                    fit_fixtures.build_activity(
                        start=_FIRST_DAY + dt.timedelta(days=day),
                        time_created=_FIRST_DAY + dt.timedelta(days=day),
                        serial=900_000_000 + day,
                        sport="running",
                        name=None,
                        duration_s=duration,
                        distance_m=round(distance, 2),
                        avg_speed_mps=round(distance / duration, 3),
                        max_speed_mps=round(max(speed for speed, _ in values), 3),
                        avg_hr=round(sum(h for _, h in values) / len(values)),
                        max_hr=max(h for _, h in values),
                        records=len(values),
                        record_interval_s=2.0,
                        record_values=values,
                        loop_m=round(distance, 2),
                    ),
                )
            )
        report = self.upload_activity_files(base_url, files)
        body = report.get("body", {})
        ids = [entry.get("activity_id") for entry in body.get("files") or []]
        if report.get("status") != 200 or body.get("imported") != len(files) or not all(ids):
            raise AssertionError(f"seeding the season failed: {report}")
        return {"activity_ids": ids, "intervals": ids[-1]}

    def seed_improving_runs(
        self,
        base_url: str,
        count: int = 12,
        every_days: int = 4,
        gain_per_session: float = 0.02,
        first_speed: float = 2.6,
        starting_at: int = 100,
        double_last: bool = False,
        then_intervals: bool = False,
    ) -> dict[str, Any]:
        """*count* 40-minute runs at 140 bpm, *every_days* apart, each a little faster.

        The progress view's planted slope, uploaded rather than written into the database:
        efficiency rises by ``gain_per_session * 60 / 140`` metres per beat from one run to the
        next. The first five have no history to be typed against, so twelve leave seven easy
        runs -- exactly the minimum for a line.

        *double_last* adds a second run at the last one's pace six hours after it, so one day
        holds two sessions of the type. *then_intervals* adds, two days after the last run, ten
        minutes easy, six repeats of 2:00 at 4.2 m/s with 2:00 jogged between them, and ten
        minutes easy, with the heart following each change with a 20 s lag.

        Returns the ids in upload order, the runs oldest first and the extras after them.
        """
        plans: list[tuple[str, int, float, list[tuple[float, float, float]]]] = []
        for n in range(int(count)):
            speed = float(first_speed) + n * float(gain_per_session)
            day = int(starting_at) + n * int(every_days)
            plans.append((f"Steady {n + 1:02d}", day, 0.0, [(2400.0, speed, 140.0)]))
        last_day = int(starting_at) + (int(count) - 1) * int(every_days)
        if double_last:
            speed = float(first_speed) + (int(count) - 1) * float(gain_per_session)
            plans.append(("Second run", last_day, 6.0, [(2400.0, speed, 140.0)]))
        if then_intervals:
            repeats = [(600.0, 2.778, 140.0)]
            for _ in range(6):
                repeats += [(120.0, 4.2, 168.0), (120.0, 2.2, 135.0)]
            repeats.append((600.0, 2.7, 140.0))
            plans.append(("Repeats", last_day + 2, 0.0, repeats))
        files: list[tuple[str, bytes]] = []
        for index, (name, day, hours, plan) in enumerate(plans):
            generator = random.Random(700 + index)
            values: list[tuple[float, int]] = []
            heart = plan[0][2]
            for seconds, speed, target in plan:
                for _ in range(int(seconds / 2)):
                    heart += (target - heart) * (1.0 - math.exp(-2.0 / 20.0))
                    values.append(
                        (
                            max(0.0, speed * (1.0 + generator.uniform(-0.03, 0.03))),
                            round(heart + generator.uniform(-1.0, 1.0)),
                        )
                    )
            duration = 2.0 * len(values)
            distance = sum(value * 2.0 for value, _ in values[1:])
            start = _FIRST_DAY + dt.timedelta(days=day, hours=hours)
            files.append(
                (
                    f"improving-{index:03d}.fit",
                    fit_fixtures.build_activity(
                        start=start,
                        time_created=start,
                        serial=950_000_000 + index,
                        sport="running",
                        name=name,
                        duration_s=duration,
                        distance_m=round(distance, 2),
                        avg_speed_mps=round(distance / duration, 3),
                        max_speed_mps=round(max(value for value, _ in values), 3),
                        avg_hr=round(sum(h for _, h in values) / len(values)),
                        max_hr=max(h for _, h in values),
                        records=len(values),
                        record_interval_s=2.0,
                        record_values=values,
                    ),
                )
            )
        report = self.upload_activity_files(base_url, files)
        body = report.get("body", {})
        ids = [entry.get("activity_id") for entry in body.get("files") or []]
        if report.get("status") != 200 or body.get("imported") != len(files) or not all(ids):
            raise AssertionError(f"seeding the improving runs failed: {report}")
        return {"activity_ids": ids}

    def seed_activities(self, base_url: str, count: int = 3, sport: str = "walking", **fields: Any):
        """Seed *count* activities of one sport, with any builder argument applied to all of them.

        This is the bulk case: enough rows to page through, or a whole set built without
        heart-rate zones.
        """
        count = int(count)
        return self._upload_plan(
            base_url, [(sport, count)], self._coerce(fields), self._next_offset(count)
        )

    def _next_offset(self, how_many: int) -> int:
        """Hand out a block of day-and-serial slots that no earlier call has used."""
        global _NEXT_SLOT
        start = _NEXT_SLOT
        _NEXT_SLOT += how_many
        return start
