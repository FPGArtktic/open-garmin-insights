"""Keywords for session types: synthetic sessions in, the rules' answers out.

Sessions are written straight into an in-memory database -- activity, samples and heart-rate
zones -- because the rules read nothing else, and a FIT file of each shape would only test the
importer again. One keyword goes through the real upload path, to prove an import types what it
brought in.

The shapes are modelled on what the author's own files showed, never copied from them:

* an athlete whose usual run is 6:00/km at 140 bpm, with zones on the boundaries a Fenix writes;
* a set of real repeats, and a run-walk block that is structured but slow;
* a sustained block, a long run, a short slow run;
* a paddle whose second half is far faster than its first at the same heart rate.

Every sample series is deterministic: noise comes from a seeded generator.

No assertions here: keywords return plain data and the suite asserts.
"""

from __future__ import annotations

import datetime as dt
import json
import random
import threading
from typing import Any

import fit_fixtures

from open_garmin_insights.analytics import classify, grade, progress, training
from open_garmin_insights.db import Database, initialise
from open_garmin_insights.garmin.fit_import import import_uploads

#: The day every history ends on; sessions are placed relative to it.
ANCHOR = dt.datetime(2026, 6, 1, 6, 0, tzinfo=dt.UTC)

#: Six boundaries, seven zones, as a Fenix set to a 193 bpm maximum writes them.
ZONE_BOUNDARIES = (95, 114, 133, 154, 174, 193)

#: The interval between two samples. The author's files have a median of 3 s; 2 s keeps a
#: session short in rows while leaving the smoothing several samples to work with.
SAMPLE_S = 2.0


class OgiClassify:
    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._count = 0

    # -- lifecycle -----------------------------------------------------------------------

    def open_an_empty_database(self) -> None:
        self.close_the_database()
        self._database = initialise(None, "en")
        self._count = 0

    def close_the_database(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None

    def _db(self) -> Database:
        if self._database is None:
            raise RuntimeError("open a database first")
        return self._database

    # -- writing sessions ------------------------------------------------------------------

    def _write(
        self,
        *,
        days_before: float,
        sport: str,
        segments: list[tuple[float, float, float]],
        seed: int,
        sub_sport: str | None = "generic",
        power: float | None = None,
        gap_after_s: float | None = None,
        zones: tuple[int, ...] = ZONE_BOUNDARIES,
        activity_id: str | None = None,
    ) -> str:
        """Write one session from (seconds, speed m/s, heart-rate target) segments.

        Heart rate approaches each segment's target with a 20 s time constant, as a heart does,
        so a rep shows the lag the rules have to live with. *gap_after_s* stops the watch for
        that long after the first segment.
        """
        generator = random.Random(seed)
        self._count += 1
        activity_id = activity_id or f"s-{self._count:03d}"
        start = ANCHOR - dt.timedelta(days=days_before)
        elapsed, speeds, hrs, powers, distances = [], [], [], [], []
        t, distance, hr = 0.0, 0.0, segments[0][2]
        for index, (seconds, speed, hr_target) in enumerate(segments):
            steps = int(seconds / SAMPLE_S)
            for _ in range(steps):
                t += SAMPLE_S
                v = max(0.0, speed * (1.0 + generator.uniform(-0.03, 0.03)))
                hr += (hr_target - hr) * (1.0 - 2.718281828 ** (-SAMPLE_S / 20.0))
                distance += v * SAMPLE_S
                elapsed.append(t)
                speeds.append(round(v, 3))
                hrs.append(round(hr + generator.uniform(-1.0, 1.0)))
                powers.append(round(power * v / 2.78) if power else None)
                distances.append(round(distance, 1))
            if index == 0 and gap_after_s:
                t += gap_after_s
        moving_s = sum(seconds for seconds, _, _ in segments)
        mean_hr = round(sum(hrs) / len(hrs))
        cursor = self._db().cursor()
        cursor.execute(
            "INSERT INTO activity (activity_id, source, sport, sub_sport, start_time, local_date, "
            "duration_s, moving_duration_s, distance_m, avg_hr_bpm, dedupe_key, has_records, "
            "elevation_gain_m) VALUES (?, 'fit', ?, ?, ?, ?, ?, ?, ?, ?, ?, true, 0)",
            [
                activity_id,
                sport,
                sub_sport,
                start,
                start.date(),
                t,
                moving_s,
                distance,
                mean_hr,
                f"k-{activity_id}",
            ],
        )
        cursor.execute(
            "INSERT INTO activity_record (activity_id, elapsed_s, speed_mps, hr_bpm, power_w, "
            "distance_m) SELECT ?, unnest(?::DOUBLE[]), unnest(?::DOUBLE[]), "
            "unnest(?::SMALLINT[]), unnest(?::INTEGER[]), unnest(?::DOUBLE[])",
            [activity_id, elapsed, speeds, hrs, powers, distances],
        )
        lowers = (0, *zones)
        uppers = (*zones, None)
        for index, (lower, upper) in enumerate(zip(lowers, uppers, strict=True)):
            cursor.execute(
                "INSERT INTO activity_hr_zone (activity_id, zone_index, lower_bpm, upper_bpm, "
                "duration_s) VALUES (?, ?, ?, ?, 0)",
                [activity_id, index, lower, upper],
            )
        return activity_id

    def add_a_history_of_easy_runs(
        self, count: int = 8, last_days_before: float = 2, every_days: float = 3
    ) -> list[str]:
        """*count* runs at 6:00/km and 140 bpm, 30 to 50 minutes, ending *last_days_before*."""
        written = []
        for n in range(int(count)):
            minutes = 30 + (n * 7) % 21
            written.append(
                self._write(
                    days_before=float(last_days_before) + n * float(every_days),
                    sport="running",
                    segments=[(minutes * 60.0, 2.778, 140.0)],
                    seed=100 + n,
                )
            )
        return written

    def add_an_easy_run(
        self,
        days_before: float = 0,
        minutes: float = 40,
        speed: float = 2.778,
        hr: float = 140,
        sub_sport: str = "generic",
    ) -> str:
        return self._write(
            days_before=float(days_before),
            sport="running",
            segments=[(float(minutes) * 60.0, float(speed), float(hr))],
            seed=7,
            sub_sport=sub_sport,
        )

    def add_a_season_of_improving_runs(
        self,
        count: int = 12,
        every_days: float = 4,
        gain_per_session: float = 0.02,
        first_speed: float = 2.6,
        last_days_before: float = 2,
    ) -> list[str]:
        """*count* 40-minute runs at 140 bpm, oldest first, each *gain_per_session* m/s faster.

        Efficiency then rises by ``gain_per_session * 60 / 140`` metres per beat from one run to
        the next: a slope planted before any code reads it.
        """
        written = []
        for n in range(int(count)):
            written.append(
                self._write(
                    days_before=float(last_days_before) + (int(count) - 1 - n) * float(every_days),
                    sport="running",
                    segments=[(2400.0, float(first_speed) + n * float(gain_per_session), 140.0)],
                    seed=500 + n,
                )
            )
        return written

    def add_a_drifting_run(self, days_before: float = 0) -> str:
        """22 minutes at 136 bpm, then 22 at 144, at one pace: a heart that drifts."""
        return self._write(
            days_before=float(days_before),
            sport="running",
            segments=[(1320.0, 2.778, 136.0), (1320.0, 2.778, 144.0)],
            seed=17,
        )

    def add_an_interval_session(
        self, days_before: float = 0, repeats: int = 6, rep_seconds: float = 120
    ) -> str:
        """10 min easy, *repeats* x (*rep_seconds* at 3:58/km, 2:00 jog), 10 min easy."""
        segments = [(600.0, 2.778, 140.0)]
        for _ in range(int(repeats)):
            segments += [(float(rep_seconds), 4.2, 168.0), (120.0, 2.2, 135.0)]
        segments.append((600.0, 2.7, 140.0))
        return self._write(
            days_before=float(days_before), sport="running", segments=segments, seed=11
        )

    def add_a_sprint_session(self, days_before: float = 0) -> str:
        """10 min easy, 8 x (20 s flat out, 1:30 walking), 10 min easy."""
        segments = [(600.0, 2.778, 140.0)]
        for _ in range(8):
            segments += [(20.0, 6.0, 165.0), (90.0, 1.4, 125.0)]
        segments.append((600.0, 2.7, 140.0))
        return self._write(
            days_before=float(days_before), sport="running", segments=segments, seed=12
        )

    def add_a_run_walk_session(self, days_before: float = 0) -> str:
        """Structured but slow: 6 x (5:00 jogging at 8:20/km, 2:00 walking), at 115 bpm."""
        segments = []
        for _ in range(6):
            segments += [(300.0, 2.0, 118.0), (120.0, 1.4, 108.0)]
        return self._write(
            days_before=float(days_before), sport="running", segments=segments, seed=13
        )

    def add_a_hilly_easy_run(self, days_before: float = 0) -> str:
        """An easy run whose downhill stretches are fast, of irregular lengths, at easy effort."""
        segments = [(400.0, 2.778, 140.0)]
        for downhill in (20.0, 150.0, 40.0, 240.0):
            segments += [(downhill, 3.5, 138.0), (300.0, 2.6, 142.0)]
        return self._write(
            days_before=float(days_before), sport="running", segments=segments, seed=14
        )

    def add_a_sustained_block(
        self, days_before: float = 0, minutes: float = 25, speed: float = 3.2, hr: float = 150
    ) -> str:
        """10 min easy, a block of *minutes* at *speed* and *hr*, 5 min easy."""
        segments = [(600.0, 2.778, 140.0), (float(minutes) * 60.0, float(speed), float(hr))]
        segments.append((300.0, 2.7, 140.0))
        return self._write(
            days_before=float(days_before), sport="running", segments=segments, seed=15
        )

    def add_a_run_with_a_stopped_watch(self, days_before: float = 0) -> str:
        """20 min, the watch stopped for 30 min, 20 min more."""
        return self._write(
            days_before=float(days_before),
            sport="running",
            segments=[(1200.0, 2.778, 140.0), (1200.0, 2.778, 140.0)],
            seed=16,
            gap_after_s=1800.0,
        )

    def add_a_history_of_paddles(self, count: int = 8, last_days_before: float = 2) -> list[str]:
        """*count* paddles at 6 km/h and 95 bpm, an hour or so each."""
        written = []
        for n in range(int(count)):
            written.append(
                self._write(
                    days_before=float(last_days_before) + n * 3.0,
                    sport="kayaking",
                    segments=[((50 + (n * 5) % 25) * 60.0, 1.67, 95.0)],
                    seed=200 + n,
                )
            )
        return written

    def add_a_paddle(
        self,
        days_before: float = 0,
        first_speed: float = 1.67,
        second_speed: float = 1.67,
        hr: float = 95,
        minutes: float = 60,
    ) -> str:
        """Two halves at their own speeds and one heart rate: the second half with the current."""
        half = float(minutes) * 30.0
        return self._write(
            days_before=float(days_before),
            sport="kayaking",
            segments=[
                (half, float(first_speed), float(hr)),
                (half, float(second_speed), float(hr)),
            ],
            seed=210,
        )

    def add_a_ride(self, days_before: float = 0, with_power: bool = True, seed: int = 300) -> str:
        return self._write(
            days_before=float(days_before),
            sport="cycling",
            segments=[(3600.0, 7.5, 135.0)],
            seed=int(seed),
            power=180.0 if with_power else None,
        )

    def add_a_walk(self, days_before: float = 0) -> str:
        return self._write(
            days_before=float(days_before),
            sport="walking",
            segments=[(2400.0, 1.4, 100.0)],
            seed=400,
        )

    # -- reading and changing types ---------------------------------------------------------

    def classify(self) -> int:
        return classify.refresh(self._db())

    def session_type_of(self, activity_id: str) -> dict[str, Any]:
        row = self._db().query_one(
            "SELECT session_type, rule, features, thresholds, window_sessions, "
            "window_first_day, window_last_day, classifier_version, override_type "
            "FROM activity_session_type WHERE activity_id = ?",
            [activity_id],
        )
        if row is None:
            return {}
        return {
            "session_type": row[0],
            "rule": row[1],
            "features": json.loads(row[2]) if row[2] else {},
            "thresholds": json.loads(row[3]) if row[3] else {},
            "window_sessions": row[4],
            "window_first_day": str(row[5]) if row[5] else None,
            "window_last_day": str(row[6]) if row[6] else None,
            "classifier_version": row[7],
            "override_type": row[8],
            "effective": row[8] or row[0],
        }

    def every_answer(self) -> list[tuple[Any, ...]]:
        """Every stored answer, keyed by what identifies a session whatever order it came in."""
        return [
            tuple(row)
            for row in self._db().query(
                "SELECT a.dedupe_key, t.session_type, t.rule, t.thresholds, t.window_sessions "
                "FROM activity_session_type t JOIN activity a USING (activity_id) ORDER BY 1"
            )
        ]

    def set_the_override(self, activity_id: str, session_type: str | None) -> dict[str, Any]:
        try:
            classify.set_override(self._db(), activity_id, session_type or None)
        except classify.ClassifyError as error:
            return {"code": error.code, "status": error.status}
        return {"code": None}

    def versions_after_reading(self, how: str) -> list[int]:
        """Read the types the way a screen or a tool does, then report every stored version."""
        if how == "the list":
            training.list_activities(self._db())
        elif how == "one activity":
            first = self._db().query_one("SELECT min(activity_id) FROM activity")
            training.activity_detail(self._db(), first[0])
        elif how == "progress_trend":
            progress.progress_trend(self._db(), sport="running", session_type="easy")
        elif how == "the progress catalogue":
            progress.progress_catalogue(self._db())
        else:
            classify.session_types(self._db())
        return sorted(
            row[0]
            for row in self._db().query("SELECT classifier_version FROM activity_session_type")
        )

    def reading_the_list_while_another_thread_holds(self, what: str) -> dict[str, Any]:
        """Read the list in one thread while another holds *what*, and report whether it waited.

        *what* is ``the classifying lock`` (another thread is reclassifying) or ``the write
        lock`` (another thread is writing). The read runs in a thread of its own and is given ten
        seconds, so a read that queues is reported as ``blocked`` instead of hanging the suite.
        """
        lock = classify._refreshing if what == "the classifying lock" else self._db()._write_lock
        held, release = threading.Event(), threading.Event()

        def hold() -> None:
            with lock:
                held.set()
                release.wait(60)

        holder = threading.Thread(target=hold, daemon=True)
        holder.start()
        held.wait(10)
        reader = threading.Thread(target=lambda: training.list_activities(self._db()), daemon=True)
        reader.start()
        reader.join(10)
        blocked = reader.is_alive()
        release.set()
        holder.join(10)
        reader.join(60)
        versions = sorted(
            row[0]
            for row in self._db().query("SELECT classifier_version FROM activity_session_type")
        )
        return {"blocked": blocked, "versions": versions}

    def oldest_session(self) -> str:
        row = self._db().query_one(
            "SELECT activity_id FROM activity ORDER BY start_time, activity_id LIMIT 1"
        )
        if row is None:
            raise RuntimeError("no session written")
        return str(row[0])

    # -- ground under a run, for grade-adjusted pace ------------------------------------------

    def _set_altitude(self, activity_id: str, expression: str, parameters: list[Any]) -> None:
        self._db().cursor().execute(
            f"UPDATE activity_record SET altitude_m = {expression} WHERE activity_id = ?",
            [*parameters, activity_id],
        )

    def give_the_run_a_gradient(self, activity_id: str, gradient: float) -> None:
        """Altitude rising (or falling) by *gradient* metres per metre of distance, throughout."""
        self._set_altitude(activity_id, "100.0 + distance_m * ?", [float(gradient)])

    def give_the_run_an_out_and_back(self, activity_id: str, gradient: float) -> None:
        """Up at *gradient* to the half-way distance, and back down at the same gradient."""
        half = self._db().query_one(
            "SELECT max(distance_m) / 2 FROM activity_record WHERE activity_id = ?", [activity_id]
        )[0]
        self._set_altitude(
            activity_id, "100.0 + ? * (? - abs(distance_m - ?))", [float(gradient), half, half]
        )

    def give_the_run_a_jittering_level(self, activity_id: str, metres: float) -> None:
        """Level ground read by a noisy sensor: *metres* up and down again on alternate samples."""
        self._set_altitude(
            activity_id,
            "100.0 + ? * (CAST(round(elapsed_s / ?) AS BIGINT) % 2)",
            [float(metres), SAMPLE_S],
        )

    def give_the_run_altitude_on_only(self, activity_id: str, share: float) -> None:
        """Level ground over the first *share* of the distance, and no altitude after it."""
        total = self._db().query_one(
            "SELECT max(distance_m) FROM activity_record WHERE activity_id = ?", [activity_id]
        )[0]
        self._set_altitude(
            activity_id, "CASE WHEN distance_m <= ? THEN 100.0 END", [float(share) * total]
        )

    def give_the_run_a_climb_while_stopped(self, activity_id: str, metres: float) -> None:
        """Level ground, *metres* higher after the watch's one long stop than before it."""
        stop = self._db().query_one(
            "SELECT min(elapsed_s) FROM (SELECT elapsed_s, elapsed_s - lag(elapsed_s) OVER "
            "(ORDER BY elapsed_s) AS dt FROM activity_record WHERE activity_id = ?) WHERE dt > 60",
            [activity_id],
        )[0]
        self._set_altitude(
            activity_id,
            "CASE WHEN elapsed_s >= ? THEN 100.0 + ? ELSE 100.0 END",
            [stop, float(metres)],
        )

    def grade_adjusted(self, activity_id: str) -> dict[str, Any] | None:
        """The run's speed and grade-adjusted speed over the same moving samples, or None."""
        with self._db().separate_cursor() as cursor:
            return grade.grade_adjusted(cursor, [activity_id]).get(activity_id)

    @staticmethod
    def minetti_running_cost(gradient: float) -> float:
        return grade.running_cost(float(gradient))

    @staticmethod
    def level_ratio(gradient: float) -> float:
        return grade.level_ratio(float(gradient))

    @staticmethod
    def the_cheapest_gradient() -> float:
        """The gradient, to a thousandth, at which the curve says running costs least."""
        grid = [round(-grade.GRADIENT_LIMIT + k / 1000, 3) for k in range(901)]
        return min(grid, key=grade.running_cost)

    # -- progress ----------------------------------------------------------------------------

    @staticmethod
    def _day(value: Any) -> dt.date | None:
        if value is None or value == "" or isinstance(value, dt.date):
            return value or None
        return dt.date.fromisoformat(str(value))

    def progress_trend(
        self,
        sport: str,
        session_type: str,
        metric: str | None = None,
        since: Any = None,
        until: Any = None,
    ) -> dict[str, Any]:
        return progress.progress_trend(
            self._db(),
            sport=sport,
            session_type=session_type,
            metric=metric or None,
            since=self._day(since),
            until=self._day(until),
        )

    def progress_refusal(
        self,
        sport: str,
        session_type: str,
        metric: str | None = None,
        since: Any = None,
        until: Any = None,
    ) -> str:
        """The code a request is refused with; an answer instead is reported as ``answered``."""
        try:
            self.progress_trend(sport, session_type, metric, since, until)
        except progress.ProgressError as error:
            return error.code
        return "answered"

    @staticmethod
    def the_four_lists_of_exclusion_reasons() -> dict[str, list[str]]:
        """Every exclusion reason as the code gives it, declares it, serves it and says it.

        Read from the source rather than from the constant alone: a reason written straight into
        an ``exclude(...)`` call or a ``return None, "..."`` would otherwise never be compared.
        """
        import re
        import typing
        from pathlib import Path

        from open_garmin_insights.api.schemas import ProgressExclusionReason

        root = Path(__file__).resolve().parents[2]
        source = (root / "src" / "open_garmin_insights" / "analytics" / "progress.py").read_text(
            encoding="utf-8"
        )
        given = set(re.findall(r'exclude\(row, "([a-z_]+)"\)', source))
        given |= set(re.findall(r'return None, "([a-z_]+)"', source))
        sentences = {}
        for language in ("en", "pl"):
            catalogue = json.loads(
                (root / "frontend" / "src" / "lib" / "i18n" / f"{language}.json").read_text(
                    encoding="utf-8"
                )
            )
            sentences[language] = sorted(catalogue["progress"]["reason"])
        return {
            "given": sorted(given),
            "declared": sorted(progress.EXCLUSION_REASONS),
            "served": sorted(typing.get_args(ProgressExclusionReason)),
            "en": sentences["en"],
            "pl": sentences["pl"],
        }

    @staticmethod
    def point_for(answer: dict[str, Any], activity_id: str) -> dict[str, Any] | None:
        """The session's point in whichever series holds it, or ``None`` when none does."""
        for series in answer["series"]:
            for point in series["points"]:
                if point["activity_id"] == activity_id:
                    return point
        return None

    def mark_classified_by_older_rules(self) -> None:
        self._db().execute("UPDATE activity_session_type SET classifier_version = 0")

    def mark_the_activity_changed(self, activity_id: str) -> None:
        """What a re-sync does to a row: the activity is rewritten, so its answer is stale."""
        self._db().execute(
            "UPDATE activity SET updated_at = now() + INTERVAL 1 SECOND WHERE activity_id = ?",
            [activity_id],
        )

    # -- the same sessions, two orders ---------------------------------------------------------

    def answers_after_writing_in_order(self, order: str, batch: int = 3) -> list[tuple[Any, ...]]:
        """Write a season of runs oldest-first or newest-first, typing after every *batch*.

        Returns every answer. Two orders must give the same answers, because a session's
        history is the sessions before it, however they arrived.
        """
        self.open_an_empty_database()
        plan: list[tuple[str, float]] = []
        for n in range(10):
            plan.append(("easy", 40.0 - n * 3))
        plan += [("intervals", 8.0), ("block", 6.0), ("easy", 4.0), ("long", 1.0)]
        if order == "newest first":
            plan = sorted(plan, key=lambda item: item[1])
        for written, (kind, days_before) in enumerate(plan, start=1):
            name = f"{kind}-{days_before}"
            if kind == "easy":
                self._write(
                    days_before=days_before,
                    sport="running",
                    segments=[((30 + int(days_before) % 20) * 60.0, 2.778, 140.0)],
                    seed=int(days_before * 10),
                    activity_id=name,
                )
            elif kind == "intervals":
                segments = [(600.0, 2.778, 140.0)]
                for _ in range(6):
                    segments += [(120.0, 4.2, 168.0), (120.0, 2.2, 135.0)]
                self._write(
                    days_before=days_before,
                    sport="running",
                    segments=segments,
                    seed=1,
                    activity_id=name,
                )
            elif kind == "block":
                self._write(
                    days_before=days_before,
                    sport="running",
                    segments=[(600.0, 2.778, 140.0), (1500.0, 3.2, 150.0)],
                    seed=2,
                    activity_id=name,
                )
            else:
                self._write(
                    days_before=days_before,
                    sport="running",
                    segments=[(4800.0, 2.75, 141.0)],
                    seed=3,
                    activity_id=name,
                )
            if written % int(batch) == 0:
                classify.refresh(self._db())
        classify.refresh(self._db())
        return self.every_answer()

    # -- the real import path --------------------------------------------------------------

    def upload_a_run_through_the_import(self) -> dict[str, Any]:
        """One FIT file through ``import_uploads``, the function the upload endpoint calls."""
        data = fit_fixtures.build_activity(records=40, record_interval_s=1.0)
        outcomes = import_uploads(self._db(), [("run.fit", data)], time_zone="UTC")
        activity_id = outcomes[0].activity_id
        return {"result": outcomes[0].result, "type": self.session_type_of(activity_id)}
