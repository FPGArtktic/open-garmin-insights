# 0023 — Charts: a declared catalogue, layouts of identifiers, and the Overview

Status: Proposed
Date: 2026-12-22

Written by the agent for milestone 6. Nothing in it has been put to the owner,
so it is proposed, not accepted.

## Context

Milestone 6 is "Chart builder with saved layouts; Overview". The brief fixes
the frame around it rather than the contents:

- charts never receive more than about 2 000 points per series, aggregated in
  DuckDB before they are sent;
- one shared chart theme from the tokens, a sport keeps its colour on every
  screen, axis units always shown;
- `api/` and `mcp_server.py` only call business logic, so the UI and MCP always
  return the same numbers;
- a trend is drawn only within one session type, with the basis stated and no
  line below the minimum sample (the training-analysis section);
- `chart_layout` stores saved dashboards as JSON, in a table that already exists
  in `0001_init.sql` with a unique name.

What the brief does not say is what a chart may show, what a layout holds, or
what the Overview contains. Those are decided here.

Also deferred by the owner, and **not** part of this decision: selecting a range
on a chart and reading its time-weighted summary. It is specified in the brief
and in the roadmap, and nothing here builds it or contradicts it. What a drag
does today is uPlot's default: it zooms the x scale, and a double click restores
it. That is so on **every** chart in the application, the Activities, Recovery
and Body weight screens included, and was so before this decision; it is left
alone here rather than changed on three screens nobody asked about, and range
selection, when the owner takes it up, replaces it as the brief says.

## Decision

**A declared catalogue, and nothing outside it.** `analytics/charts.py` lists
every metric a chart may show, and each one is computed by the function a screen
already calls:

| Group | Metrics | Computed by | Drawn as |
|---|---|---|---|
| Training | distance, time, activities, ascent per week; all sports or one | `weekly_load` | bars |
| Recovery | time asleep, sleep score, overnight variability, resting pulse, stress | `recovery_trend` | points, with the screen's own fit |
| Body | body weight | `weight_trend` | points, with the screen's own fit |
| Energy | eaten, burned, balance per day | `daily_balance` | bars |

So a chart and its screen cannot disagree: they are one calculation. A layout
can only name catalogue entries, never SQL, an expression or a column.

**Sums are bars and measurements are points; nothing gets a joining line.** A
weekly sum is a quantity per period, so it is a bar from zero, and a week with
nothing stored is a bar of 0 because that is a fact about the records. A daily
measurement is a point, because a line between two weigh-ins is a claim about
the days between them that nobody measured. A day the diary was not kept is no
bar at all, never a bar of 0, with the balance's own reason beside it. The
fitted line appears only where its screen would draw one, from the same minimum
number of days.

**Ranges are fixed per metric** -- 8, 12, 26 or 53 weeks; 30, 90, 180 or 365
days -- each counted back from the athlete's today in their own zone. The
longest is 365 points, far inside the budget; `series()` still refuses anything
over 2 000 with `chart_too_many_points`, so a range added later cannot quietly
break the budget, and a test reaches that check by widening a range for one
call.

**Left out on purpose:**

- **Pace, speed, efficiency and power across sessions.** A line through every
  run mixes an easy run with an interval session. Those trends need the session
  types of milestone 7 and belong to it.
- **Two sports on one chart.** Several sport colours are measured as too close
  to tell apart (see `docs/ai/STATE.md`); a weekly sum is either every sport
  together or one sport.
- Any figure the application computes for the chart alone. Charts convert units
  in the browser and do nothing else.

**A layout stores identifiers, versioned.** The row is
`{"version": 1, "charts": [{"metric", "range", "sport"}]}` and nothing else: no
label (wrong after a change of language), no unit (wrong after a change to
imperial), no date (wrong the day after it was saved). At most twelve charts.

**Strict on write, tolerant on read.** Writing checks every chart against the
catalogue, the count, and the name (trimmed, at most 80 characters, no control
characters, free among layouts -- a clash is a 409, checked inside the write
transaction, never the unique index's error as a 500). Reading never raises: a
row that is not a version-1 object, or that holds more than twelve charts, comes
back with `problem` set and no charts -- never cut to the first twelve, which a
save would then make permanent --
and a chart within one that cannot be drawn keeps its place with its own
`problem`. The screen shows such a layout as unreadable, will not save over it,
and lets it be deleted; a single unreadable chart blocks saving until the person
removes it, rather than being dropped behind their back. This is what lets a
backup made by a newer version, or the old test seed `{"charts": ["hr",
"pace"]}`, open without breaking the screen.

**Estimated energy is inside the bar, and counted beside it.** An energy bar is
the day's total as the diary and the balance report it, so a guessed portion is
part of it -- leaving it out would make the chart disagree with the Nutrition
screen. Under the chart, the number of days holding an estimate is stated, and
each point carries `estimated_kcal`; the bar itself is not split. Splitting it
(a measured part and a guessed part, stacked) would show which bars, and is the
obvious next step if the owner wants guessed energy visible per day rather than
counted; this is the agent's choice, and theirs to overrule, because hard
constraint 6 is about exactly this distinction.

**Colours.** A sum for one sport takes the sport's colour. A total over every
sport, and energy, take the accent: neither is a sport nor a status, and the
accent is what the Nutrition screen already draws energy in. Every measurement
keeps its own metric token. No new token was added.

**The Overview is composed, not computed.** Four panels, each from an endpoint
another screen already uses, each linking to that screen, each loading and
failing on its own:

1. training time per week for the last eight weeks (the chart catalogue's own
   series);
2. the five newest activities;
3. the newest sleep, overnight variability and resting pulse, each labelled with
   its own day, because the three streams arrive on different days;
4. today: energy eaten against the target, with any estimated part said apart,
   water, and the newest body weight with its day.

On a new installation, where every panel would be empty, the screen says so once
and links to the Data screen.

## Consequences

- Adding a chart is a catalogue entry and a translation, not an endpoint. A
  metric that needs a new calculation needs the calculation in its own screen's
  module first.
- A layout written by this version opens in any later one that keeps version 1;
  a later format must bump the version, and this version will then show it as
  unreadable rather than misread it.
- Unit and language changes need no migration of stored layouts.
- The Overview makes five requests on load. Measured in the interface suite on
  the seeded season, headless Chromium on this machine: every panel filled
  678-683 ms after navigation started, over three runs, inside the one-second
  budget. Not measured on the reference laptop or on Windows.
- Range selection, comparisons between selections, exports of a chart and
  per-type progress trends are not here. The last is milestone 7.
