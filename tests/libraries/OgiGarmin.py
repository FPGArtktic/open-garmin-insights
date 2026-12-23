"""Robot keyword library for the Garmin login and sync, against a scripted account.

Keywords script an account in ``fake_garmin``, drive the application's real ``garmin.auth`` and
``garmin.sync`` through it and return plain data. They never assert. Nothing here reaches the
network: the fake stands where ``garminconnect.Garmin`` would, and the application builds it
through the one factory it would build the real one with.
"""

from __future__ import annotations

import datetime as dt
import os
import stat
from pathlib import Path
from typing import Any

import fit_fixtures
from fake_garmin import Account, FakeGarmin, hrv_for, sleep_for, summary_for
from ogi_temp import temp_root

from open_garmin_insights.db import Database, initialise
from open_garmin_insights.garmin import auth, sync
from open_garmin_insights.jobs import JobBoard


def _day(value: Any) -> dt.date:
    return value if isinstance(value, dt.date) else dt.date.fromisoformat(str(value))


class OgiGarmin:
    """Scripts a Garmin account and reports what the application did with it."""

    ROBOT_LIBRARY_SCOPE = "TEST"

    def __init__(self) -> None:
        self._database: Database | None = None
        self._account: Account | None = None
        self._offline = False
        self._clock_offset = dt.timedelta(0)
        self._logins = auth.Logins(clock=self._clock)
        self._login_id: str | None = None
        self._previous_data_dir: str | None = None

    # -- lifecycle ---------------------------------------------------------------------------

    def start_a_garmin_test(self) -> str:
        """A fresh database, a fresh data directory for the token file, and a fresh account."""
        self.end_the_garmin_test()
        self._previous_data_dir = os.environ.get("OGI_DATA_DIR")
        data = temp_root("garmin")
        os.environ["OGI_DATA_DIR"] = str(data)
        self._database = initialise(None, "en")
        self._account = Account()
        FakeGarmin.account = self._account
        self._offline = False
        self._clock_offset = dt.timedelta(0)
        self._logins = auth.Logins(clock=self._clock)
        return str(data)

    def end_the_garmin_test(self) -> None:
        if self._database is not None:
            self._database.close()
            self._database = None
        FakeGarmin.account = None
        if self._previous_data_dir is not None:
            os.environ["OGI_DATA_DIR"] = self._previous_data_dir
            self._previous_data_dir = None

    @property
    def _db(self) -> Database:
        if self._database is None:
            raise RuntimeError("call 'Start A Garmin Test' first")
        return self._database

    @property
    def _acc(self) -> Account:
        if self._account is None:
            raise RuntimeError("call 'Start A Garmin Test' first")
        return self._account

    def _clock(self) -> dt.datetime:
        return dt.datetime.now(dt.UTC) + self._clock_offset

    def _is_offline(self) -> bool:
        return self._offline

    # -- scripting the account ---------------------------------------------------------------

    def the_account_asks_for_a_second_factor(self, code: str = "123456") -> None:
        self._acc.mfa_code = code

    def the_account_rejects_its_tokens(self) -> None:
        self._acc.tokens_rejected = True

    def the_account_has_data_from(self, first: str, last: str) -> int:
        """Every day from *first* to *last* holds a summary, a night and an HRV reading."""
        day, end, n = _day(first), _day(last), 0
        while day <= end:
            self._acc.days[day] = {
                "summary": summary_for(day, n),
                "sleep": sleep_for(day, n),
                "hrv": hrv_for(day, n),
            }
            day += dt.timedelta(days=1)
            n += 1
        return n

    def the_account_has_no_hrv_on(self, day: str) -> None:
        self._acc.days.setdefault(_day(day), {})["hrv"] = None

    def the_answer_for_a_day_is_about_another(self, day: str, other: str) -> None:
        """A summary whose ``calendarDate`` is not the day asked for."""
        self._acc.days.setdefault(_day(day), {})["summary"] = summary_for(_day(other), 99)

    def the_account_has_an_activity(self, activity_id: int, day: str, form: str = "zip") -> None:
        """*form*: ``fit`` (a bare file), ``zip`` (as Garmin's original download), ``none``."""
        start = dt.datetime.combine(_day(day), dt.time(6, 0), tzinfo=dt.UTC)
        fit = fit_fixtures.build_activity(start=start, serial=None, file_number=int(activity_id))
        data: bytes | None
        if form == "fit":
            data = fit
        elif form == "zip":
            data = fit_fixtures.build_zip([(f"{activity_id}_ACTIVITY.fit", fit)])
        else:
            data = None
        self._acc.activities.append((int(activity_id), _day(day), data))

    def the_activity_has_weather(self, activity_id: int) -> None:
        """A weather answer for *activity_id*, with values distinctive enough to find in text."""
        self._acc.weather[int(activity_id)] = {
            "issueDate": "2026-06-29T05:00:00.000+0000",
            "temp": 61377,
            "relativeHumidity": 84311,
            "windSpeed": 12.75,
            "weatherTypeDTO": {"desc": "Overcast skies"},
        }

    def the_fit_file_of_an_activity_on(self, day: str, activity_id: int) -> bytes:
        """The same file the account would send, for uploading it by hand."""
        start = dt.datetime.combine(_day(day), dt.time(6, 0), tzinfo=dt.UTC)
        return fit_fixtures.build_activity(start=start, serial=None, file_number=int(activity_id))

    def request_fails(self, number: int, error: str) -> None:
        """The *number*-th data request raises: ``rate``, ``auth``, ``network`` or ``missing``."""
        from garminconnect import exceptions as library

        made = {
            "rate": library.GarminConnectTooManyRequestsError("429 Too Many Requests"),
            "auth": library.GarminConnectAuthenticationError("401 Unauthorized"),
            "network": library.GarminConnectConnectionError("Connection reset"),
            "missing": library.GarminConnectNotFoundError("404 Not Found"),
        }[error]
        self._acc.failures[int(number)] = made

    def offline_mode_switches_on_during_request(self, number: int) -> None:
        """Request *number* is already on its way when offline mode is switched on."""

        def switch(made: int) -> None:
            if made + 1 >= int(number):
                self._offline = True

        self._acc.before_request = switch

    def offline_mode_is(self, value: bool) -> None:
        self._offline = bool(value)

    # -- driving the application -------------------------------------------------------------

    def sign_in(self, email: str, password: str) -> dict[str, Any]:
        try:
            self._login_id = self._logins.begin(
                email, password, offline=self._is_offline, factory=FakeGarmin
            )
        except auth.GarminError as error:
            return {"code": error.code, "second_factor": False}
        return {"code": None, "second_factor": self._login_id is not None}

    def send_the_second_factor(self, code: str, login_id: str | None = None) -> str | None:
        try:
            self._logins.finish(
                login_id or self._login_id or "",
                code,
                offline=self._is_offline,
                factory=FakeGarmin,
            )
        except auth.GarminError as error:
            return error.code
        return None

    def the_second_factor_has_expired(self) -> None:
        """Move this test's clock past the ten minutes a sign-in may wait."""
        self._clock_offset += auth.MFA_LIFETIME + dt.timedelta(seconds=1)

    def sync_on(self, today: str, backfill_days: int = 90) -> dict[str, Any]:
        try:
            result = sync.sync_now(
                self._db,
                offline=self._is_offline,
                factory=FakeGarmin,
                today=_day(today),
                backfill_days=int(backfill_days),
            )
        except auth.GarminError as error:
            return {"code": error.code, "result": None}
        return {"code": None, "result": result}

    def sync_as_a_job_and_cancel_after(self, today: str, steps: int) -> dict[str, Any]:
        """Run on a real board; ask it to stop once *steps* units of work are done."""
        board = JobBoard(after_progress=lambda job: _cancel_when(board, job, int(steps)))

        def work(job: Any) -> dict[str, Any]:
            return sync.sync_now(
                self._db,
                offline=self._is_offline,
                factory=FakeGarmin,
                today=_day(today),
                backfill_days=90,
                job=job,
            )

        board.start(sync.JOB_KIND, work)
        job = board._jobs[sync.JOB_KIND]
        if job.thread is not None:
            job.thread.join(timeout=60)
        return job.snapshot.as_dict()

    def log_out(self) -> None:
        auth.forget_tokens()

    # -- reading back ------------------------------------------------------------------------

    def data_requests(self) -> list[str]:
        """Every call that would have reached Garmin for data, by method name."""
        skip = {"construct", "login", "resume_login", "dump"}
        return [name for name, _ in self._acc.calls if name not in skip]

    def every_call(self) -> list[str]:
        return [name for name, _ in self._acc.calls]

    def days_asked_for(self, method: str) -> list[str]:
        return [str(arguments[0]) for name, arguments in self._acc.calls if name == method]

    def passwords_still_held(self) -> int:
        """How many clients the application built still hold a password."""
        return sum(1 for garmin in self._acc.instances if garmin.password)

    def rows_in(self, table: str) -> int:
        allowed = {"daily_summary", "sleep", "hrv", "activity", "import_log", "sync_state"}
        if table not in allowed:
            raise ValueError(table)
        return int(self._db.query_one(f"SELECT count(*) FROM {table}")[0])

    def row_for(self, table: str, day: str) -> dict[str, Any]:
        if table not in {"daily_summary", "sleep", "hrv"}:
            raise ValueError(table)
        rows = self._db.query_dicts(f"SELECT * FROM {table} WHERE day = ?", [_day(day)])
        return rows[0] if rows else {}

    def activity_sources(self) -> list[str]:
        return [row[0] for row in self._db.query("SELECT source FROM activity ORDER BY 1")]

    def garmin_log(self) -> list[dict[str, Any]]:
        return self._db.query_dicts(
            "SELECT filename, result, detail FROM import_log WHERE kind = 'garmin' "
            "ORDER BY import_log_id"
        )

    def upload_by_hand(self, data: bytes) -> str:
        from open_garmin_insights.garmin.fit_import import import_fit

        return import_fit(self._db, "by-hand.fit", data).result

    def sync_state(self) -> dict[str, dict[str, Any]]:
        return {
            stream: {
                "through": state.last_synced_through.isoformat()
                if state.last_synced_through
                else None,
                "status": state.last_status,
                "code": state.last_error_code,
                "cursor": state.cursor,
            }
            for stream, state in sync.read_state(self._db).items()
        }

    def next_sync_due(
        self, interval_hours: int = 6, *, connected: bool = True, offline: bool = False
    ) -> str | None:
        due = sync.due_at(
            self._db, interval_hours=int(interval_hours), connected=connected, offline=offline
        )
        return None if due is None else due.isoformat()

    def hours_until_the_next_sync(self, interval_hours: int = 6) -> float | None:
        state = sync.read_state(self._db).get(sync.ACCOUNT)
        due = sync.due_at(
            self._db, interval_hours=int(interval_hours), connected=True, offline=False
        )
        if state is None or state.last_run_at is None or due is None:
            return None
        return (due - state.last_run_at).total_seconds() / 3600

    def night_in_utc(self, day: str) -> dict[str, str | None]:
        row = self.row_for("sleep", day)
        return {
            key: row[key].astimezone(dt.UTC).isoformat() if row.get(key) else None
            for key in ("start_time", "end_time")
        }

    def last_run_of_the_account(self) -> str | None:
        state = sync.read_state(self._db).get(sync.ACCOUNT)
        return None if state is None or state.last_run_at is None else state.last_run_at.isoformat()

    def the_token_file_exists(self) -> bool:
        return auth.token_path().is_file()

    def the_token_file_is_private(self) -> bool:
        """Owner-only on POSIX. Windows has no mode bits to read, so it answers True there."""
        if os.name != "posix":
            return True
        mode = auth.token_path().stat().st_mode
        return not mode & (stat.S_IRWXG | stat.S_IRWXO)

    def files_holding(self, text: str, folder: str) -> list[str]:
        """Every file under *folder* whose bytes contain *text*."""
        needle = text.encode()
        found = []
        for path in Path(folder).rglob("*"):
            if path.is_file() and needle in path.read_bytes():
                found.append(str(path))
        return found

    def the_database_holds(self, text: str) -> bool:
        """Whether any text column of any table contains *text*."""
        for (table,) in self._db.query(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
        ):
            columns = [
                row[0]
                for row in self._db.query(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = ? AND data_type = 'VARCHAR'",
                    [table],
                )
            ]
            for column in columns:
                hit = self._db.query_one(
                    f'SELECT 1 FROM "{table}" WHERE "{column}" LIKE ? LIMIT 1',
                    [f"%{text}%"],
                )
                if hit:
                    return True
        return False

    def fields_the_mappers_read_that_sync_does_not_declare(self) -> list[str]:
        """Run every mapper over full answers and list each key it read outside `READ_FIELDS`.

        `READ_FIELDS` is what the provenance test checks against the library, so it is only worth
        something if it is the whole list. This catches a mapper reading a key nobody declared.
        """
        day = dt.date(2026, 6, 30)
        seen: set[str] = set()
        sync.daily_summary_row(_Recording(summary_for(day, 0), seen), day)
        sync.sleep_row(_Recording(sleep_for(day, 0), seen), day)
        sync.hrv_row(_Recording(hrv_for(day, 0), seen), day)
        declared = {name for names in sync.READ_FIELDS.values() for name in names}
        return sorted(seen - declared)

    def fields_read_that_the_library_does_not_model(self) -> list[str]:
        """Every field sync reads that the installed library's models do not declare."""
        from garminconnect import typed

        missing = []
        for model_name, names in sync.READ_FIELDS.items():
            model = getattr(typed, model_name)
            declared = {f.alias or name for name, f in model.model_fields.items()}
            missing.extend(f"{model_name}.{name}" for name in names if name not in declared)
        return missing

    # -- what an offline build loads ---------------------------------------------------------

    def modules_loaded_by_an_offline_build(self) -> dict[str, Any]:
        """In a fresh interpreter, build a client in offline mode and say what got imported.

        A fresh one because this process has imported ``garminconnect`` long since -- the fake
        raises the library's own exceptions -- so asking here would prove nothing.
        """
        import json
        import subprocess
        import sys

        program = (
            "import json, sys\n"
            "from open_garmin_insights.garmin import auth\n"
            "try:\n"
            "    auth.build(lambda: True)\n"
            "    code = None\n"
            "except auth.GarminError as error:\n"
            "    code = error.code\n"
            "print(json.dumps({'code': code,\n"
            "    'garminconnect': 'garminconnect' in sys.modules,\n"
            "    'curl_cffi': 'curl_cffi' in sys.modules}))\n"
        )
        done = subprocess.run(
            [sys.executable, "-c", program], capture_output=True, text=True, timeout=60, check=False
        )
        if done.returncode != 0:
            return {"error": done.stderr[-2000:]}
        return json.loads(done.stdout.strip().splitlines()[-1])

    # -- the probe script --------------------------------------------------------------------

    def run_the_probe_for(self, day: str) -> str:
        """``scripts/probe_garmin.py``'s report for *day*, against the scripted account."""
        import importlib.util

        path = Path(__file__).resolve().parents[2] / "scripts" / "probe_garmin.py"
        spec = importlib.util.spec_from_file_location("probe_garmin", path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"cannot load {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return "\n".join(module.probe(_day(day), factory=FakeGarmin))

    def values_of_the_day_in(self, text: str, day: str) -> list[str]:
        """Every value the account holds for *day* that appears in *text*, as text.

        Leaves of four characters or more only, so a single digit in a count is not taken for
        one, and not the day itself, which the report names because it was asked for it.
        """
        held = self._acc.days.get(_day(day), {})
        found: list[str] = []

        def walk(value: Any) -> None:
            if isinstance(value, dict):
                for item in value.values():
                    walk(item)
            elif isinstance(value, list):
                for item in value:
                    walk(item)
            elif value is not None and not isinstance(value, bool):
                shown = str(value)
                if len(shown) >= 4 and shown != str(day) and shown in text:
                    found.append(shown)

        for answer in held.values():
            walk(answer)
        for answer in self._acc.weather.values():
            walk(answer)
        return found


class _Recording(dict):  # type: ignore[type-arg]
    """A dict that notes every key read from it, and from every dict inside it."""

    def __init__(self, data: dict[str, Any], seen: set[str]) -> None:
        super().__init__(data)
        self._seen = seen

    def _wrap(self, value: Any) -> Any:
        return _Recording(value, self._seen) if isinstance(value, dict) else value

    def get(self, key: str, default: Any = None) -> Any:
        self._seen.add(key)
        return self._wrap(super().get(key, default))

    def __getitem__(self, key: str) -> Any:
        self._seen.add(key)
        return self._wrap(super().__getitem__(key))


def _cancel_when(board: JobBoard, job: Any, steps: int) -> None:
    if job.snapshot.done >= steps:
        board.cancel(job.kind)
