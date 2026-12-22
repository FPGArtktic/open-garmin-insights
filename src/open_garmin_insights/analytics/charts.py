"""Charts: a declared catalogue of what can be drawn, and saved layouts of it.

Every series comes from a function a screen already calls -- ``weekly_load``, ``recovery_trend``,
``weight_trend``, ``daily_balance`` -- so a chart and the screen it echoes can never show two
different numbers for one thing. The catalogue is the whole of what a chart may ask for: a layout
holds metric identifiers and a range, never SQL, an expression, a unit, a label or a date.

What is **not** in the catalogue is as deliberate as what is. Pace, speed and efficiency across
sessions wait for milestone 7, because a line through every run mixes an easy run with a sprint
session; until session types exist, the honest training figures are sums and counts. And no chart
draws two sports at once: several sport colours are too close to tell apart (measured in
``docs/ai/STATE.md``), so a weekly sum is either every sport together or one sport.

Describes: this module. See ``docs/adr/0023-charts.md``.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from ..db import Database
from .balance import daily_balance
from .recovery import recovery_trend
from .training import MAXIMUM_WEEKS, weekly_load
from .trend import MAXIMUM_WINDOW_DAYS, MINIMUM_DAYS_FOR_A_TREND
from .weight import weight_trend

#: The performance budget's ceiling on one series. The ranges below keep every series far inside
#: it; the check in :func:`series` is there so that a range added later cannot quietly break it.
MAX_CHART_POINTS = 2000

#: A layout is a screenful of charts, not a database. Twelve is more than fit on a 1366x768 screen
#: twice over, and each one is a request.
MAX_CHARTS_PER_LAYOUT = 12

#: The only layout format this version writes. A row in any other shape -- an older test seed, a
#: future version restored from a backup -- is read, reported and drawn as "cannot be shown".
LAYOUT_VERSION = 1

MAX_NAME_CHARS = 80

WEEK_RANGES = (8, 12, 26, MAXIMUM_WEEKS)
DAY_RANGES = (30, 90, 180, MAXIMUM_WINDOW_DAYS)

CHART_CODES: frozenset[str] = frozenset(
    {
        "chart_unknown_metric",
        "chart_bad_range",
        "chart_sport_not_allowed",
        "chart_bad_sport",
        "chart_too_many_points",
        "chart_too_many_charts",
        "chart_layout_name_invalid",
        "chart_layout_name_taken",
        "chart_layout_not_found",
    }
)

#: Codes a stored layout can carry when it is read back. They describe a row, not a request, so
#: they are never raised: the layout is returned with the problem named instead.
LAYOUT_PROBLEMS: frozenset[str] = frozenset(
    {
        "layout_unreadable",
        "layout_unknown_version",
        "layout_too_many_charts",
        "chart_unreadable",
        "chart_unknown_metric",
    }
)


class ChartError(ValueError):
    """A chart or a layout this module will not take. Carries a code, never a sentence."""

    def __init__(self, code: str, status: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass(frozen=True)
class ChartMetric:
    """One thing a chart can show, and how.

    ``marks`` follows the metric, not the user: a sum is a bar per period, a measurement is a
    point per day, and neither gets a joining line -- a line between two weigh-ins is a claim
    about the days in between that nobody measured.
    """

    id: str
    group: str
    unit: str
    period: str
    marks: str
    ranges: tuple[int, ...]
    default_range: int
    by_sport: bool = False
    fit: bool = False
    #: Where the value comes from in the backing function's rows.
    source: str = ""


def _weekly(metric_id: str, unit: str, field: str) -> ChartMetric:
    return ChartMetric(
        metric_id, "training", unit, "week", "bars", WEEK_RANGES, 12, by_sport=True, source=field
    )


def _daily(metric_id: str, group: str, unit: str, source: str, *, fit: bool) -> ChartMetric:
    marks = "points" if fit else "bars"
    default = 90 if fit else 30
    return ChartMetric(
        metric_id, group, unit, "day", marks, DAY_RANGES, default, fit=fit, source=source
    )


CATALOGUE: dict[str, ChartMetric] = {
    metric.id: metric
    for metric in (
        _weekly("weekly_distance_m", "m", "distance_m"),
        _weekly("weekly_duration_s", "s", "duration_s"),
        _weekly("weekly_activities", "count", "activities"),
        _weekly("weekly_elevation_gain_m", "m", "elevation_gain_m"),
        _daily("sleep_duration_s", "recovery", "s", "sleep_duration_s", fit=True),
        _daily("sleep_score", "recovery", "", "sleep_score", fit=True),
        _daily("hrv_last_night_ms", "recovery", "ms", "hrv_last_night_ms", fit=True),
        _daily("resting_hr_bpm", "recovery", "bpm", "resting_hr_bpm", fit=True),
        _daily("avg_stress", "recovery", "", "avg_stress", fit=True),
        _daily("weight_kg", "body", "kg", "weight", fit=True),
        _daily("intake_kcal", "energy", "kcal", "intake_kcal", fit=False),
        _daily("expenditure_kcal", "energy", "kcal", "expenditure_kcal", fit=False),
        _daily("balance_kcal", "energy", "kcal", "balance_kcal", fit=False),
    )
}


def catalogue() -> list[dict[str, Any]]:
    """The catalogue as plain data, in the order a picker should offer it."""
    return [
        {
            "metric": metric.id,
            "group": metric.group,
            "unit": metric.unit,
            "period": metric.period,
            "marks": metric.marks,
            "ranges": list(metric.ranges),
            "default_range": metric.default_range,
            "by_sport": metric.by_sport,
            "fit": metric.fit,
        }
        for metric in CATALOGUE.values()
    ]


#: A FIT sport value as the importer stores it: ``running``, ``training``, ``rowing``.
#: Checked so that a layout cannot carry arbitrary text into a stored row; a well-formed sport the
#: athlete has never recorded is not an error, it is a chart of zeros, which is what it is.
_SPORT = re.compile(r"[a-z0-9_]{1,40}")


def _check(metric_id: str, range_: int, sport: str | None) -> ChartMetric:
    metric = CATALOGUE.get(metric_id)
    if metric is None:
        raise ChartError("chart_unknown_metric")
    if range_ not in metric.ranges:
        raise ChartError("chart_bad_range")
    if sport is not None:
        if not metric.by_sport:
            raise ChartError("chart_sport_not_allowed")
        if not _SPORT.fullmatch(sport):
            raise ChartError("chart_bad_sport")
    return metric


def series(
    database: Database, metric_id: str, *, range_: int, sport: str | None = None, today: date
) -> dict[str, Any]:
    """One chart's points, computed by the function the matching screen uses.

    A week with nothing recorded is a bar of 0, because no activity stored for a week is a fact
    about the records. A day the diary was not kept is ``None``, never 0, because 0 kcal eaten is
    a claim nobody made. A measured metric lists only the days that carry a value, and carries a
    fitted line only when enough of them do -- the rule the Recovery and Body weight screens
    already follow, with the same minimum.
    """
    metric = _check(metric_id, range_, sport)
    fit: dict[str, Any] | None = None
    days_with_data: int | None = None
    if metric.period == "week":
        loaded = weekly_load(database, weeks=range_, today=today)
        points = []
        for week in loaded["weeks"]:
            if sport is None:
                value = float(week[metric.source])
            else:
                rows = [row for row in week["sports"] if row["sport"] == sport]
                value = float(rows[0][metric.source]) if rows else 0.0
            points.append(
                {
                    "day": week["week_start"],
                    "value": value,
                    "complete": week["complete"],
                    "gaps": [],
                    "estimated_kcal": None,
                }
            )
        first_day, last_day = loaded["first_day"], loaded["last_day"]
    elif metric.group == "energy":
        balance = daily_balance(database, last=today, days=range_, today=today)
        points = [
            {
                "day": row["day"],
                "value": None if row[metric.source] is None else float(row[metric.source]),
                "complete": "day_not_over" not in row["gaps"],
                "gaps": list(row["gaps"]),
                # The guessed part of what was eaten, so a chart of energy can say how much of a
                # bar is an estimate. Burned energy holds no estimate of the athlete's own.
                "estimated_kcal": (
                    None
                    if metric.id == "expenditure_kcal" or not row["intake_estimated_kcal"]
                    else float(row["intake_estimated_kcal"])
                ),
            }
            for row in balance["days"]
        ]
        first_day, last_day = balance["first_day"], balance["last_day"]
    else:
        if metric.group == "body":
            trend = weight_trend(database, days=range_, today=today)
        else:
            trend = recovery_trend(database, metric.source, days=range_, today=today)
        points = [
            {
                "day": point["day"],
                "value": point["value"],
                "complete": True,
                "gaps": [],
                "estimated_kcal": None,
            }
            for point in trend["points"]
        ]
        fit = trend["trend"]
        days_with_data = trend["days_with_data"]
        first_day, last_day = today - timedelta(days=range_ - 1), today

    if len(points) > MAX_CHART_POINTS:
        raise ChartError("chart_too_many_points", status=500)
    return {
        "metric": metric.id,
        "unit": metric.unit,
        "period": metric.period,
        "marks": metric.marks,
        "range": range_,
        "sport": sport,
        "first_day": first_day,
        "last_day": last_day,
        "points": points,
        "fit": fit,
        "days_with_data": days_with_data,
        "days_needed": MINIMUM_DAYS_FOR_A_TREND if metric.fit else None,
    }


# --------------------------------------------------------------------------------------------
# Layouts
# --------------------------------------------------------------------------------------------


def check_charts(charts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The charts of a layout about to be written: strict, and normalised to the stored shape."""
    if len(charts) > MAX_CHARTS_PER_LAYOUT:
        raise ChartError("chart_too_many_charts")
    cleaned = []
    for chart in charts:
        sport = chart.get("sport") or None
        metric = _check(str(chart.get("metric", "")), int(chart.get("range", 0)), sport)
        cleaned.append({"metric": metric.id, "range": int(chart["range"]), "sport": sport})
    return cleaned


def _clean_name(name: str) -> str:
    text = " ".join(name.split())
    if not text or len(text) > MAX_NAME_CHARS:
        raise ChartError("chart_layout_name_invalid")
    if any(unicodedata.category(character).startswith("C") for character in text):
        raise ChartError("chart_layout_name_invalid")
    return text


def read_layout(raw: Any) -> dict[str, Any]:
    """A stored layout, read without trusting it.

    Strict on write and tolerant on read: a row written by an older test seed, by a hand, or by a
    future version and then restored from a backup must never stop the Charts screen from opening.
    So nothing here raises. A layout that cannot be read says so with ``problem`` and holds no
    charts; a chart within it that cannot be drawn keeps its place and says why.
    """
    try:
        data = json.loads(raw) if isinstance(raw, str | bytes) else raw
    except ValueError:
        return {"charts": [], "problem": "layout_unreadable"}
    if not isinstance(data, dict):
        return {"charts": [], "problem": "layout_unreadable"}
    if data.get("version") != LAYOUT_VERSION:
        return {"charts": [], "problem": "layout_unknown_version"}
    entries = data.get("charts")
    if not isinstance(entries, list):
        return {"charts": [], "problem": "layout_unreadable"}
    if len(entries) > MAX_CHARTS_PER_LAYOUT:
        # Never cut it to the first twelve: the screen would show those, a save would store them,
        # and the rest would be gone without anyone having removed them.
        return {"charts": [], "problem": "layout_too_many_charts"}
    charts = []
    for entry in entries:
        if not isinstance(entry, dict):
            charts.append({"metric": "", "range": 0, "sport": None, "problem": "chart_unreadable"})
            continue
        metric_id = entry.get("metric")
        range_ = entry.get("range")
        sport = entry.get("sport")
        shaped = (
            isinstance(metric_id, str)
            and isinstance(range_, int)
            and not isinstance(range_, bool)
            and (sport is None or isinstance(sport, str))
        )
        if not shaped:
            charts.append({"metric": "", "range": 0, "sport": None, "problem": "chart_unreadable"})
            continue
        try:
            _check(metric_id, range_, sport)
        except ChartError as error:
            known = error.code == "chart_unknown_metric"
            problem = "chart_unknown_metric" if known else "chart_unreadable"
            charts.append(
                {"metric": metric_id, "range": range_, "sport": sport, "problem": problem}
            )
            continue
        charts.append({"metric": metric_id, "range": range_, "sport": sport, "problem": None})
    return {"charts": charts, "problem": None}


def _row(row: dict[str, Any]) -> dict[str, Any]:
    read = read_layout(row["layout"])
    return {
        "chart_layout_id": int(row["chart_layout_id"]),
        "name": row["name"],
        "charts": read["charts"],
        "problem": read["problem"],
        "updated_at": row["updated_at"],
    }


def list_layouts(database: Database) -> list[dict[str, Any]]:
    """Every saved layout, by name."""
    rows = database.query_dicts(
        "SELECT chart_layout_id, name, layout, updated_at FROM chart_layout ORDER BY name"
    )
    return [_row(row) for row in rows]


def _name_taken(cursor: Any, name: str, besides: int | None) -> bool:
    found = cursor.execute(
        "SELECT 1 FROM chart_layout WHERE name = ? AND chart_layout_id IS DISTINCT FROM ?",
        [name, besides],
    ).fetchone()
    return found is not None


def _payload(charts: list[dict[str, Any]]) -> str:
    return json.dumps({"version": LAYOUT_VERSION, "charts": charts}, ensure_ascii=False)


def _one(database: Database, layout_id: int) -> dict[str, Any]:
    rows = database.query_dicts(
        "SELECT chart_layout_id, name, layout, updated_at FROM chart_layout "
        "WHERE chart_layout_id = ?",
        [layout_id],
    )
    if not rows:
        raise ChartError("chart_layout_not_found", status=404)
    return _row(rows[0])


def create_layout(database: Database, *, name: str, charts: list[dict[str, Any]]) -> dict[str, Any]:
    """Save a new layout. Its name must be free: two layouts called "Week" cannot be told apart."""
    text = _clean_name(name)
    cleaned = check_charts(charts)
    with database.transaction() as cursor:
        if _name_taken(cursor, text, None):
            raise ChartError("chart_layout_name_taken", status=409)
        created = cursor.execute(
            "INSERT INTO chart_layout (name, layout) VALUES (?, ?) RETURNING chart_layout_id",
            [text, _payload(cleaned)],
        ).fetchone()
    assert created is not None
    return _one(database, int(created[0]))


def update_layout(
    database: Database, layout_id: int, *, name: str, charts: list[dict[str, Any]]
) -> dict[str, Any]:
    """Replace a layout's name and charts. Renaming onto another layout's name is refused."""
    text = _clean_name(name)
    cleaned = check_charts(charts)
    with database.transaction() as cursor:
        exists = cursor.execute(
            "SELECT 1 FROM chart_layout WHERE chart_layout_id = ?", [layout_id]
        ).fetchone()
        if exists is None:
            raise ChartError("chart_layout_not_found", status=404)
        if _name_taken(cursor, text, layout_id):
            raise ChartError("chart_layout_name_taken", status=409)
        cursor.execute(
            "UPDATE chart_layout SET name = ?, layout = ?, updated_at = now() "
            "WHERE chart_layout_id = ?",
            [text, _payload(cleaned), layout_id],
        )
    return _one(database, layout_id)


def delete_layout(database: Database, layout_id: int) -> None:
    with database.transaction() as cursor:
        found = cursor.execute(
            "DELETE FROM chart_layout WHERE chart_layout_id = ? RETURNING chart_layout_id",
            [layout_id],
        ).fetchone()
    if found is None:
        raise ChartError("chart_layout_not_found", status=404)
