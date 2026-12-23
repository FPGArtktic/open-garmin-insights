"""Grade-adjusted pace: how fast a run would have been on the level, for the same energy.

A hilly run is slower than a flat one at the same effort, so a trend of runs over different
ground mixes form with terrain. The brief names grade-adjusted pace as a confounder to be
*shown*; it is shown beside the measured speed and never replaces a trend's own metric.

**The curve is Minetti and colleagues', 2002**, the energy cost of running per metre as a
fifth-order polynomial in the gradient, read from the paper rather than from a calculator that
quotes it (Minetti AE, Moia C, Roi GS, Susta D, Ferretti G, "Energy cost of walking and running at
extreme uphill and downhill slopes", J Appl Physiol 93:1039-1046, 2002, legend of Fig. 1, p. 1041)::

    Cr_i = 155.4 i^5 - 30.4 i^4 - 43.3 i^3 + 46.3 i^2 + 19.5 i + 3.6     (R^2 = 0.999)

in J kg^-1 m^-1, where ``i`` is the gradient as a fraction: rise over horizontal distance, since
the paper's own equation 1 takes ``sin(arctan |i|)`` of it. The fit was made **within the
investigated range** of -0.45 to +0.45 (Methods, p. 1040), on ten elite mountain runners, so a
gradient outside it is clamped to its edge rather than extrapolated.

A stretch of ``d`` metres at gradient ``i`` costs what ``d * Cr(i) / Cr(0)`` metres cost on the
level. The run's **flat-equivalent distance** is the sum of those over its moving stretches, and
its grade-adjusted speed is that distance **divided by the same moving time** -- not a mean of
adjusted samples, which would weigh a stretch by how often the watch happened to sample it.

What this does not claim, and the screen says so:

* The athletes measured were elite mountain runners; downhill, their cost was some 40% below
  what the literature reports for sedentary people (abstract). The curve is the paper's, not
  this athlete's.
* The gradient is taken over :data:`WINDOW_M` of horizontal distance, from the recorded altitude.
  The curve is convex, so averaging the gradient over a window before applying it slightly
  *under*-states the cost of rolling ground; a shorter window would put the altitude sensor's
  noise in its place. Wind, surface and footing are not in it at all.

Describes: this module. See ``docs/adr/0025-progress.md``.
"""

from __future__ import annotations

from typing import Any

import duckdb

from . import classify

#: Minetti et al. 2002, running: the coefficients of i^5 down to i^0, in J kg^-1 m^-1.
MINETTI_RUNNING = (155.4, -30.4, -43.3, 46.3, 19.5, 3.6)

#: The gradients the curve was measured over. Beyond them it is clamped, never extrapolated.
GRADIENT_LIMIT = 0.45

#: The horizontal distance a gradient is taken over.
WINDOW_M = 100.0

#: Below this share of the moving distance with an altitude, no grade-adjusted figure: an
#: adjustment over part of a run is not the run's.
MIN_COVERAGE = 0.8

#: The sports the curve is for. It was measured running; walking has its own curve in the same
#: paper and is not used here.
GRADE_ADJUSTED_SPORTS = frozenset({"running"})


def running_cost(gradient: float) -> float:
    """Minetti's energy cost of running, J kg^-1 m^-1, at *gradient* clamped to the fit's range."""
    i = max(-GRADIENT_LIMIT, min(GRADIENT_LIMIT, gradient))
    cost = 0.0
    for coefficient in MINETTI_RUNNING:
        cost = cost * i + coefficient
    return cost


def level_ratio(gradient: float) -> float:
    """How many level metres one metre at *gradient* is worth: ``Cr(i) / Cr(0)``."""
    return running_cost(gradient) / running_cost(0.0)


_INTERVALS = f"""
    WITH ordered AS (
        SELECT activity_id, elapsed_s, speed_mps,
               elapsed_s - lag(elapsed_s) OVER w AS dt,
               distance_m - lag(distance_m) OVER w AS dd,
               altitude_m - lag(altitude_m) OVER w AS da
        FROM activity_record
        WHERE list_contains(?, activity_id)
        WINDOW w AS (PARTITION BY activity_id ORDER BY elapsed_s)
    )
    SELECT activity_id, dt, dd, da
    FROM ordered
    WHERE dt > 0 AND dt <= {classify.MAX_SAMPLE_GAP_S}
      AND (speed_mps IS NULL OR speed_mps >= {classify.MIN_MOVING_SPEED_MPS})
      AND dd IS NOT NULL AND dd >= 0
    ORDER BY activity_id, elapsed_s
"""  # noqa: S608 - module constants only


def grade_adjusted(
    cursor: duckdb.DuckDBPyConnection, activity_ids: list[str]
) -> dict[str, dict[str, Any]]:
    """Per activity, its moving speed and its grade-adjusted speed over the same samples.

    Moving samples only, by the same rule as every other figure here: an interval longer than
    ``classify.MAX_SAMPLE_GAP_S`` is a pause and counts for nothing, and neither does its climb.
    Stretches are closed every :data:`WINDOW_M` of horizontal distance; the last, shorter one
    keeps its own gradient. An activity is left out when no interval has an altitude, or when
    those that do cover less than :data:`MIN_COVERAGE` of its moving distance.
    """
    if not activity_ids:
        return {}
    totals: dict[str, dict[str, float]] = {}
    open_stretch: dict[str, list[float]] = {}

    def close(activity_id: str) -> None:
        metres, climb, seconds = open_stretch.pop(activity_id, (0.0, 0.0, 0.0))
        if metres <= 0:
            return
        own = totals[activity_id]
        own["covered_m"] += metres
        own["covered_s"] += seconds
        own["level_m"] += metres * level_ratio(climb / metres)

    for activity_id, dt, dd, da in cursor.execute(_INTERVALS, [activity_ids]).fetchall():
        own = totals.setdefault(
            activity_id, {"moving_m": 0.0, "covered_m": 0.0, "covered_s": 0.0, "level_m": 0.0}
        )
        own["moving_m"] += dd
        if da is None:
            continue
        stretch = open_stretch.setdefault(activity_id, [0.0, 0.0, 0.0])
        stretch[0] += dd
        stretch[1] += da
        stretch[2] += dt
        if stretch[0] >= WINDOW_M:
            close(activity_id)
    for activity_id in list(open_stretch):
        close(activity_id)

    answer: dict[str, dict[str, Any]] = {}
    for activity_id, own in totals.items():
        if not own["covered_m"] or not own["covered_s"] or not own["moving_m"]:
            continue
        coverage = own["covered_m"] / own["moving_m"]
        if coverage < MIN_COVERAGE:
            continue
        answer[activity_id] = {
            "speed_mps": own["covered_m"] / own["covered_s"],
            "grade_adjusted_speed_mps": own["level_m"] / own["covered_s"],
            "coverage": coverage,
        }
    return answer
