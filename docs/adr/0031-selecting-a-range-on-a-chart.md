# 0031 — Selecting a range on a chart: the figures come from the records, by the rules the rest of the application uses

Status: Proposed
Date: 2026-12-27

**The feature is the owner's request; how it was built is the agent's, and this record is
Proposed for the owner.** On 2026-12-18 the owner asked for it ("najechac na wykres, kliknac i
przejechac, i z danego zaznaczenia jest srednia wartosc") and then deferred it ("ktoregos dnia
usiadziemy"). It was specified in the roadmap and left unbuilt. On 2026-12-27 the owner said
"rob dalej" (carry on), which was read as permission to build it, and it was built that day.
Every decision below was taken while building it, so the owner may change any of them.

## Context

The roadmap section [Selecting a range on a chart](../roadmap.md#selecting-a-range-on-a-chart-6)
set the requirements, from measurements of 191 of the author's activities. Only 36.5% of record
intervals are one second; the median is 3 s and the longest single gap 7 163 s. 45 activities
hold more than the 2 000 points a chart receives, so for them the browser holds only bucket
means, over buckets of equal sample count and unequal duration. An average taken over the drawn
points would be wrong twice over: it would weigh densely sampled stretches more, and it would be
an average of averages over unequal times.

Three rules already exist elsewhere in the application, and a selection that used different ones
would disagree with the screen around it:

- **Moving samples** (`analytics/classify.py`). A record stands for the interval ending at it,
  and an interval counts as moving when it lasts more than 0 and at most `MAX_SAMPLE_GAP_S`
  (10 s) and its speed is unknown or at least `MIN_MOVING_SPEED_MPS` (0.5 m/s).
- **Climb** (`analytics/route.py`). The barometer's noise is dropped by a hysteresis of
  `CLIMB_THRESHOLD_M` (1 m), and the result is scaled so the whole activity matches the watch's
  own figure.
- **Heart-rate zones** come from the file, and each boundary is a zone's *high* boundary.

## Decision

**1. The browser sends a time range; the server computes the figures over the stored records.**
`GET /api/activities/{activity_id}/range?start_s=&end_s=`, in `analytics/selection.py`, with
`api/activities.py` only calling it. The drawn points decide what the reader selected and never
what the answer is. Both bounds are required, at least 0 and at most 10 000 000 s, so NaN,
infinity and a missing bound are refused with 422. An unknown activity returns 404.

**2. The range snaps to the records inside it, and the answer says which ones it used.** It runs
from the first record at or after `start_s` to the last at or before `end_s`. The bounds are
swapped if given backwards. The answer returns both the range asked for and the range used,
plus `record_count`. Fewer than two records leaves no interval, so every figure that needs one is
`null`, never `0`. That is the honest answer to a selection too short to mean anything.

**3. Records *a* to *b* cover the intervals ending at the records after *a*, up to *b*.** Two
adjacent stretches therefore add up exactly to the stretch spanning both: moving time, distance,
climb, descent and time in zones. Measured on the author's import, splitting each of the 191
activities at its middle record and adding the halves gave a largest difference of 1.8·10⁻¹²
over all five figures.

**4. Moving is the session types' rule, except in a swim.** A pool length can be slower than
0.5 m/s: one session's lengths ran from 0.228 to 1.533 m/s. So in `swimming` an interval stands
still only at a speed of 0. Everywhere else the floor is the one `classify.py` uses. Intervals
that are not moving count in neither the numerator nor the denominator of any mean.

**5. Every mean is weighted by time**, over the moving intervals. Heart rate counts only above 0,
since 0 is a missing reading. Cadence and power count when they are 0: the pedals stopped while
the bike kept rolling. Temperature counts whenever it is recorded.

**6. Speed is distance over time, both taken over the same intervals**: the moving intervals that
carry a distance. It is never a mean of the speed samples. The answer also gives `distance_m`,
the distance covered from the first record to the last, including any stretch where the watch was
stopped. Next to it is `moving_distance_m`, the part that went into the speed.

**7. Altitude has no mean.** The answer gives the altitude at either end, plus the climb and the
descent. These come from the route's hysteresis, run from the start of the activity rather than
the start of the stretch, so the reference height at the stretch's start is the same one the
stretch before it ended with. Both are then scaled by the factor that brings the whole
activity's climb to the watch's figure. A selection of the whole activity therefore climbs what
the header above it says. A watch that wrote a climb of nought is trusted, as the route's counter
trusts it, so no stretch of it climbs; but nought is no factor, so its descent is left as the
hysteresis counted it rather than multiplied away. On the author's data one activity of 191 has
a nought, a walk whose altitude spans 1.4 m.

**8. Time in zones uses the file's boundaries.** A heart rate on a boundary belongs to the zone
below it, as the boundary's name (`hr_zone_high_boundary`) says.

**9. The laps a stretch touches are the laps it shares time with, not an instant.** A lap runs
from its own start to the next lap's start. The last lap runs to the last record, because a lap's
`duration_s` is timer time, which a pause shortens. A stretch ending on the second the next lap
starts has not touched that lap.

**10. The interface.**

- On an activity's charts, a drag selects; uPlot's own drag would zoom. The rectangle stays on
  every chart of the activity until it is cleared.
- Every other chart in the application keeps uPlot's drag-to-zoom unchanged. Selection is a
  property a chart opts into (`selectable`).
- The selection is drawn on each chart without rebuilding it, and drawn again from uPlot's own
  `ready` and `setSize` hooks, because uPlot settles its scales in a microtask after it is built:
  drawn straight after a rebuild, the stretch found no scale, and one theme toggle took it off all
  four charts. uPlot's own double click hides its rectangle without a hook, so a listener after
  it draws the shared stretch back; a double click changes nothing, like a single one.
- A drag that reaches the plot's right edge ends at the last record, not at the last drawn x.
  Each drawn x is its bucket's *first* time. For that, the series answer gained
  `last_elapsed_s`.
- A click without a drag changes nothing. Only **Clear selection** removes the selection.
- Two labelled sliders select the same stretch without a mouse. Their values are announced as
  durations. The summary is read out through a polite live region once it arrives.
- A request is sent 200 ms after the last change. A newer request aborts the older one, so a
  late reply never overwrites a newer selection.
- The laps table marks the laps touched, with hidden text for a screen reader, because colour
  alone says nothing to one.
- Nothing animates.

**11. No MCP tool, for now.** The roadmap does not ask for one. The assistant can already read
per-lap figures. A `range_summary` tool would be a thin wrapper over `selection.summarise` and
can be added if a use appears.

> **Revised on 2026-12-27, the same day, by the agent under the owner's "podejmuj sam
> decyzje": the tool is added, as `activity_range`.** The use that appeared is the one this
> record exists for: an external client asked for an average over part of an activity has only
> `query_sql` otherwise, and a plain mean of the samples is the wrong answer this module was
> written to avoid. The tool calls `selection.summarise` and nothing else, and a test holds its
> answer equal to the endpoint's. It takes seconds from the start, the same arguments as the
> endpoint. It adds a nineteenth tool to every request a local model receives; the local-model
> report found the step from sixteen to eighteen not shown to change the results, and was not
> re-run for nineteen.

## What the author's data showed

Measured on 2026-12-27 over a throwaway copy of the author's 191 imported activities. Only counts
and ratios were read, never a position. Each figure is a whole-activity selection against what
the file itself says:

| | n | p10 | median | p90 |
|---|---|---|---|---|
| distance against the session's distance | 184 | 1.000 | 1.000 | 1.000 |
| moving time against the session's timer time | 191 | 0.689 | 0.937 | 0.998 |
| time in zones against the file's `time_in_zone` | 191 | 0.689 | 0.937 | 0.999 |
| a lap's climb against the lap's own figure (laps of 5 m or more) | 120 | 0.729 | 0.980 | 1.210 |
| time to summarise a whole activity | 191 | 8 ms | 9 ms | 10 ms |

**Moving time is shorter than the watch's timer, and that is not a fault.** The session's
`moving_duration_s` is its `total_timer_time`, which keeps counting while the athlete stands
still, as long as the timer is running. By sport, the median ratio was:

- 0.998–0.999 for runs, swims and gym sessions;
- 0.937 for walks;
- 0.917 for kayaking;
- 0.801 for hikes.

The shortfall comes from gaps over 10 s (12.8 h across the walks, 11.1 h across the hikes) and
from intervals below 0.5 m/s (13.6 h and 17.4 h).

Lower floors were tried, judged on each interval's own distance over its time. At 0.3, 0.2 and
0.1 m/s, the hikes' median rose only to 0.828, 0.849 and 0.882. The difference is real standing
still, not a threshold set too high. So the rule stays the one the session types use, and the
panel says in one sentence why its moving time can be shorter than the one above it. Time in
zones falls short for the same reason, since it is counted over the same intervals.

## Consequences

- One stretch's figures agree with the rest of the application: its moving time is the session
  types' moving time, its climb is the route's, and its zones are the file's. A whole-activity
  selection matches the header's distance and climb exactly. Its moving time does not match the
  header's, for the reason above, and the panel says so.
- The browser receives a handful of numbers per selection, never a second copy of the series.
- **Nothing about a selection leaves the computer.** It is not part of the share video, the
  image or either export. Every figure it returns is already in the activity's own series
  (distance and altitude per point), which the screen loads anyway. So it adds nothing to what
  [ADR 0030](0030-the-hidden-circle-is-shifted-by-a-secret.md) keeps out of a shared file.
- Out of scope, as the roadmap says: comparing two selections, saving or exporting one, and
  selecting across several activities.
- Tests: `tests/robot/selection.robot` checks the arithmetic against planted records. Each test
  also computes the tempting wrong answer, so passing shows the shortcut was not taken. Each
  rule was then broken in the module one at a time, and every break failed at least one test.
  `tests/robot/ui_selection.robot` covers the drag, the laps, the sliders, clearing, a click,
  and screenshots in both languages and themes.
