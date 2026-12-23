"""A stand-in for ``garminconnect.Garmin``, with the surface the application uses and no network.

Describes nothing in ``src/``: test plumbing for ``OgiGarmin``. Tests never reach the network,
by rule, so the account here is scripted -- its password, whether it asks for a second factor,
what each day holds and which request fails. It raises **the library's own exception classes**,
so the application's mapping of them to codes is tested against the real ones.

The answers are shaped from the library's pydantic models in ``garminconnect/typed.py``, field
for field. They are not recorded from Garmin, and nothing here claims they are.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Any, ClassVar

from garminconnect import exceptions as library


class _Format(Enum):
    ORIGINAL = auto()
    TCX = auto()


@dataclass
class Account:
    """One scripted Garmin account. Shared by every instance the application builds."""

    password: str = "correct horse battery staple"
    mfa_code: str | None = None
    tokens_rejected: bool = False
    #: Day -> {"summary": dict | None, "sleep": dict | None, "hrv": dict | None}
    days: dict[dt.date, dict[str, Any]] = field(default_factory=dict)
    #: (activity id, day, bytes or None for "no original file")
    activities: list[tuple[int, dt.date, bytes | None]] = field(default_factory=list)
    #: Activity id -> the weather answer. Invented: the real shape is what the probe is for.
    weather: dict[int, dict[str, Any]] = field(default_factory=dict)
    #: Request number (1-based, counting data requests only) -> exception to raise instead.
    failures: dict[int, BaseException] = field(default_factory=dict)
    #: Called before every data request; lets a test switch offline mode mid-run.
    before_request: Any = None
    calls: list[tuple[str, tuple[Any, ...]]] = field(default_factory=list)
    instances: list[FakeGarmin] = field(default_factory=list)
    requests: int = 0

    def record(self, name: str, *arguments: Any) -> None:
        self.calls.append((name, arguments))


class _Client:
    def __init__(self, account: Account) -> None:
        self._account = account

    def dump(self, path: str) -> None:
        target = Path(path)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_text(json.dumps({"di_token": "fake-access", "di_refresh_token": "fake"}))
        self._account.record("dump", path)


class FakeGarmin:
    """What ``garminconnect.Garmin`` offers the application, answering from :class:`Account`."""

    ActivityDownloadFormat = _Format
    account: ClassVar[Account | None] = None

    def __init__(
        self,
        email: str | None = None,
        password: str | None = None,
        return_on_mfa: bool = False,
        **_: Any,
    ) -> None:
        account = self._account()
        account.record("construct", email is not None, password is not None)
        account.instances.append(self)
        self.username = email
        self.password = password
        self.return_on_mfa = return_on_mfa
        self.client = _Client(account)

    @classmethod
    def _account(cls) -> Account:
        if cls.account is None:
            raise RuntimeError("no scripted account")
        return cls.account

    # -- signing in --------------------------------------------------------------------------

    def login(self, tokenstore: str | None = None) -> tuple[str | None, Any]:
        account = self._account()
        account.record("login", tokenstore)
        if self.username and self.password:
            if self.password != account.password:
                raise library.GarminConnectAuthenticationError("Authentication failed (401)")
            if account.mfa_code is not None and self.return_on_mfa:
                return "needs_mfa", {"cookies": "pending-session"}
            self.password = None
            # A sign-in with the password brings new tokens, which Garmin then accepts.
            account.tokens_rejected = False
            return None, None
        if not tokenstore or not Path(tokenstore).is_file():
            raise library.GarminConnectAuthenticationError("Username and password are required")
        if account.tokens_rejected:
            raise library.GarminConnectAuthenticationError("Invalid user settings found")
        return None, None

    def resume_login(self, client_state: Any, mfa_code: str) -> tuple[Any, Any]:
        account = self._account()
        account.record("resume_login", mfa_code)
        if client_state != {"cookies": "pending-session"} or mfa_code != account.mfa_code:
            raise library.GarminConnectAuthenticationError("MFA code rejected")
        account.tokens_rejected = False
        return None, None

    # -- reading -----------------------------------------------------------------------------

    def _request(self, name: str, *arguments: Any) -> None:
        account = self._account()
        account.record(name, *arguments)
        if account.before_request is not None:
            account.before_request(account.requests)
        account.requests += 1
        failure = account.failures.get(account.requests)
        if failure is not None:
            raise failure

    def get_activities_by_date(
        self,
        startdate: str,
        enddate: str | None = None,
        activitytype: str | None = None,
        sortorder: str | None = None,
    ) -> list[dict[str, Any]]:
        self._request("get_activities_by_date", startdate, enddate, activitytype, sortorder)
        first = dt.date.fromisoformat(startdate)
        last = dt.date.fromisoformat(enddate) if enddate else dt.date.max
        listed = [
            {
                "activityId": activity_id,
                "activityName": "Run",
                "startTimeGMT": f"{day.isoformat()} 06:00:00",
                "activityType": {"typeKey": "running"},
            }
            for activity_id, day, _ in self._account().activities
            if first <= day <= last
        ]
        return listed if sortorder == "asc" else list(reversed(listed))

    def download_activity(self, activity_id: str, dl_fmt: _Format = _Format.TCX) -> bytes:
        self._request("download_activity", activity_id, dl_fmt)
        for known, _, data in self._account().activities:
            if str(known) == activity_id:
                if data is None:
                    raise library.GarminConnectNotFoundError("404 Not Found")
                return data
        raise library.GarminConnectNotFoundError("404 Not Found")

    def _day(self, cdate: str, part: str) -> Any:
        return self._account().days.get(dt.date.fromisoformat(cdate), {}).get(part)

    def get_user_summary(self, cdate: str) -> dict[str, Any]:
        self._request("get_user_summary", cdate)
        return self._day(cdate, "summary") or {}

    def get_sleep_data(self, cdate: str) -> dict[str, Any]:
        self._request("get_sleep_data", cdate)
        return self._day(cdate, "sleep") or {}

    def get_hrv_data(self, cdate: str) -> dict[str, Any] | None:
        self._request("get_hrv_data", cdate)
        return self._day(cdate, "hrv")

    def get_activity_weather(self, activity_id: str) -> dict[str, Any]:
        self._request("get_activity_weather", activity_id)
        return self._account().weather.get(int(activity_id)) or {}


def summary_for(day: dt.date, n: int) -> dict[str, Any]:
    """A ``DailyStats`` answer, field names as ``typed.py`` declares them."""
    return {
        "calendarDate": day.isoformat(),
        "totalSteps": 8000 + n,
        "totalDistanceMeters": 6000.5 + n,
        "floorsAscended": 7.0,
        "activeKilocalories": 600.0 + n,
        "bmrKilocalories": 1700.0,
        "totalKilocalories": 2300.0 + n,
        "restingHeartRate": 48,
        "minHeartRate": 45,
        "maxHeartRate": 160,
        "averageStressLevel": 30,
        "maxStressLevel": 90,
        "bodyBatteryLowestValue": 20,
        "bodyBatteryHighestValue": 95,
        "moderateIntensityMinutes": 30,
        "vigorousIntensityMinutes": 15,
    }


def sleep_for(day: dt.date, n: int) -> dict[str, Any]:
    """A ``SleepData`` answer: the night that ended on *day*."""
    end = dt.datetime.combine(day, dt.time(6, 0), tzinfo=dt.UTC)
    start = end - dt.timedelta(hours=7, minutes=n % 30)
    return {
        "dailySleepDTO": {
            "calendarDate": day.isoformat(),
            "sleepTimeSeconds": int((end - start).total_seconds()),
            "deepSleepSeconds": 5400,
            "lightSleepSeconds": 12600,
            "remSleepSeconds": 6000,
            "awakeSleepSeconds": 1200,
            "sleepStartTimestampGMT": int(start.timestamp() * 1000),
            "sleepEndTimestampGMT": int(end.timestamp() * 1000),
            # The library warns these can be offset twice; a reader that used them would be wrong.
            "sleepStartTimestampLocal": int(start.timestamp() * 1000) + 2 * 3_600_000,
            "sleepEndTimestampLocal": int(end.timestamp() * 1000) + 2 * 3_600_000,
            "avgSleepHRV": 52.5,
            "avgSpO2": 95.0,
            "averageRespirationValue": 14.5,
            "sleepScores": {"overall": {"value": 80 + n % 10, "qualifierKey": "GOOD"}},
        }
    }


def hrv_for(day: dt.date, n: int) -> dict[str, Any]:
    """An ``HrvData`` answer."""
    return {
        "hrvSummary": {
            "calendarDate": day.isoformat(),
            "weeklyAvg": 55.0,
            "lastNightAvg": 50.0 + n % 5,
            "lastNight5MinHigh": 70.0,
            "status": "BALANCED",
            "baseline": {"lowUpper": 40.0, "balancedLow": 45.0, "balancedUpper": 62.0},
        }
    }
