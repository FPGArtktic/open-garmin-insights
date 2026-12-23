#!/usr/bin/env python3
"""List the field names Garmin actually sends, never their values, to check the sync against them.

The sync's mappers read the field names of the library's pydantic models
(``garminconnect/typed.py``), not of a real answer, because nobody building them had seen one
(ADR 0020). This script is how somebody with an account sees one without showing it to anybody:
it asks Garmin for one day of each answer the sync reads and prints, for each, which of the names
the sync reads are there and which are not, the type of each one it found, and how many other
names came with them. **Names and types only; no value is printed, and nothing is written.**

It signs in from the tokens the application stored, so sign in on the Data screen first. It never
takes a password. It refuses in offline mode, like the application. It makes six requests:
the session, one day's summary, sleep and HRV, the last week's activity list, and the weather
Garmin attaches to the first activity in it -- which the sync does not read, because what that
answer holds is described nowhere; this is how its names are seen once (ADR 0025).

    uv run python scripts/probe_garmin.py              # yesterday
    uv run python scripts/probe_garmin.py 2026-12-01   # a day of your choosing

Point ``OGI_DATA_DIR`` at another data folder to use the tokens stored there.
"""

from __future__ import annotations

import datetime as dt
import sys
from collections.abc import Callable
from typing import Any

from open_garmin_insights.config import load_settings
from open_garmin_insights.garmin import auth
from open_garmin_insights.garmin.sync import READ_FIELDS


def _type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        # Whether a timestamp is epoch milliseconds is the one thing about a value worth knowing,
        # and a magnitude says it without saying the value.
        return "int (epoch ms?)" if value > 10**11 else "int"
    return type(value).__name__


def _child(answer: dict[str, Any] | None, key: str) -> dict[str, Any] | None:
    value = (answer or {}).get(key)
    return value if isinstance(value, dict) else None


def _describe(model: str, answer: dict[str, Any] | None) -> list[str]:
    read = READ_FIELDS[model]
    if answer is None:
        return [f"{model}: no answer for this day"]
    present = [name for name in read if name in answer]
    missing = [name for name in read if name not in answer]
    others = sorted(set(answer) - set(read))
    lines = [f"{model}: {len(present)} of {len(read)} read names present"]
    lines += [f"    {name}: {_type(answer[name])}" for name in present]
    if missing:
        lines.append(f"    absent: {', '.join(missing)}")
    lines.append(f"    {len(others)} other names: {', '.join(others) if others else '-'}")
    return lines


def _names(label: str, answer: dict[str, Any] | None) -> list[str]:
    """Every name in an answer nothing reads yet, with its type: names and types, no value."""
    if answer is None:
        return [f"{label}: no answer"]
    lines = [f"{label}: {len(answer)} names"]
    lines += [f"    {name}: {_type(answer[name])}" for name in sorted(answer)]
    return lines


def probe(day: dt.date, *, factory: Callable[..., Any] | None = None) -> list[str]:
    """The report, as lines. Raises :class:`auth.GarminError` when it cannot sign in."""
    settings = load_settings()
    session = auth.open_session(lambda: bool(settings.offline), factory)
    summary = session.daily_summary(day)
    sleep = session.sleep(day)
    night = _child(sleep, "dailySleepDTO")
    scores = _child(night, "sleepScores")
    hrv = session.hrv(day)
    hrv_summary = _child(hrv, "hrvSummary")
    activities = session.activities_between(day - dt.timedelta(days=6), day)
    first = activities[0].get("activityId") if activities else None
    weather = session.activity_weather(first) if first is not None else None
    lines = [f"Field names Garmin sent for {day.isoformat()}; no value is shown.", ""]
    for model, answer in (
        ("DailyStats", summary),
        ("SleepData", sleep),
        ("DailySleepDTO", night),
        ("SleepScores", scores),
        ("SleepScoreValue", _child(scores, "overall")),
        ("HrvData", hrv),
        ("HrvSummary", hrv_summary),
        ("HrvBaseline", _child(hrv_summary, "baseline")),
        ("Activity", activities[0] if activities else None),
    ):
        lines += _describe(model, answer)
    lines += _names("ActivityWeather (not read by the sync)", weather)
    lines += ["", f"Activities in the week to {day.isoformat()}: {len(activities)}"]
    return lines


def main(argv: list[str]) -> int:
    try:
        day = (
            dt.date.fromisoformat(argv[0])
            if argv
            else dt.datetime.now(dt.UTC).date() - dt.timedelta(days=1)
        )
    except ValueError:
        print("The day must be written YYYY-MM-DD.", file=sys.stderr)
        return 2
    try:
        lines = probe(day)
    except auth.GarminError as error:
        print(f"Could not ask Garmin: {error.code}", file=sys.stderr)
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
