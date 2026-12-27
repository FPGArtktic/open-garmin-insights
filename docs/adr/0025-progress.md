# 0025 — Progress inside one session type, measured at read time

Status: Proposed
Date: 2026-12-23

Written by the agent for the second half of milestone 7. The brief fixes the
metric per type and the rules every trend obeys; every constant, every split
and every refusal below is the agent's and has not been put to the owner.

## Context

The brief (training analysis) asks for progress measured per session type with
a metric that suits the type: efficiency and aerobic decoupling for easy, long
and recovery sessions; the pace held through the sustained block at a given
heart rate for tempo and threshold; work-segment pace at matched rep length and
heart-rate recovery for intervals and sprints; time at the distance for a race.
Every trend states its basis, shows its confounders, plots every session, draws
no line below a minimum, and fits robustly.

What the author's own files (run locally on a copy, never committed) gave once
the types existed:

- **Runs: 9 easy and 5 long.** The easy runs' efficiency is flat across 54 days
  (1.09–1.17 m per beat, a fitted change of -0.001); their decoupling runs
  0.1–5.3% with a fitted rise of about 2 points. The long runs are five, one
  short of a line under any minimum worth having.
- **Paddles: 22 easy, 8 long, 4 recovery, 1 tempo.** Decoupling on the easy
  paddles runs from **-60% to +34%** between sessions. A paddler's heart does
  not do that; a river does. The second half of an out-and-back is with or
  against the current, and on these files the change in efficiency followed the
  change in speed at r = -0.86 (ADR 0024).
- **No interval, sprint, threshold, race or ride** exists in the files, so those
  paths are checked against synthetic sessions only.
- A read takes **7–20 ms** for any of these series.

## Decision

**Every figure is computed at read time**, in `analytics/progress.py`, from
`activity_record` and the thresholds the classification stored with the session.
Nothing new is stored, so there is no migration, and a session the athlete typed
by hand is measured exactly as one the rules typed. A session that cannot be
measured -- too little heart rate, no threshold because it had no history, no
sustained block, fewer than three work segments, segments wanted from heart rate
alone, fewer than two measurable recoveries, no distance -- is **listed in
`excluded` with its reason**, never dropped and never given a figure. The reasons
are a fixed list (`EXCLUSION_REASONS`); a test compares the reasons the code
gives with that list, with the values the API declares and with the sentences in
both languages, so a new one cannot reach the screen as a raw key.

The metrics, each with the direction that is progress:

| Types | Metric | Unit | Better |
|---|---|---|---|
| recovery, easy, long | `efficiency`: speed per heartbeat over the moving samples that carry both | m per beat (W per bpm with power) | higher |
| recovery, easy, long | `decoupling`: the fall in efficiency from the first half of the moving time to the second | % | lower |
| tempo, threshold | `block_efficiency`: speed per heartbeat through the longest block above the stored `fast` (tempo) or `faster` (threshold) level | m per beat | higher |
| intervals, sprint | `work_rate`: the work segments' distance over their time, or their mean power | m/s or W | higher |
| intervals, sprint | `hr_recovery`: the median, over reps with a full minute after them, of the peak heart rate from 10 s before a rep's end to 5 s after, minus the heart rate a minute after the end | bpm | higher |
| race | `race_time`: elapsed time scaled to the matched distance | s | lower |

**A series is sessions comparable with each other**, and every series states
what it held constant: the measure (speed or power), indoors or out, and for
intervals the rep length (distance on a ladder from 100 m to 5 km for a speed
sport, duration from 15 s to 30 min for power, within 15%), for a race the
distance (the mile, 3, 5, 10 and 15 km, the half and the full marathon, within
5%, else the whole kilometres). 8 x 400 m and 5 x 1000 m are two series.

**A line needs seven sessions** (`MIN_SESSIONS_FOR_A_TREND`). The line is the
median of the pairwise slopes, so it holds while the pairs between good sessions
are the majority. With seven sessions and one bad one -- a cold, a hot afternoon
-- 15 of the 21 pairs are clean: that is the brief's "one bad day does not swing
it". **Two** bad sessions in seven leave 10 clean pairs of 21, a minority, and can
move it; surviving two would take eight (15 of 28). Seven is kept because it is
what the brief asks for and the minimum the daily trends already use
(`MINIMUM_DAYS_FOR_A_TREND`), so Recovery and this view agree on when a line is
worth drawing. Below it the series carries every point and
`withheld: too_few_sessions`. Two sessions on one day are both points; the pair
between them has no width and gives no slope, and every other pair still does.

**On the water no line is drawn from anything speed-derived**, at any number of
sessions: `withheld: water_moves_the_boat`. The points are shown, because hiding
them would hide the very swings that justify the rule. Heart-rate recovery is the
one figure free of speed and the only one a paddle may carry a line on -- but a
paddle's work segments would have to be found in heart rate, which lags a rep by
most of a minute, so in practice no paddle is measured for it either.

**Without dates the window is the 365 days ending at the type's newest
session**, not at today: a year off the water does not empty the chart, and the
answer does not change with the calendar.

**Confounders are carried, not corrected**: each point has its climbing per
kilometre and whether it was indoors, and indoor and outdoor never share a line.

## Grade-adjusted pace (added 2026-12-23)

`analytics/grade.py`. Shown beside the measured speed on every outdoor run, in the
point's `confounders` (`speed_mps`, `grade_adjusted_speed_mps`); never fitted.

- **The curve is Minetti and colleagues' (J Appl Physiol 93:1039-1046, 2002),
  read from the paper**, legend of Fig. 1, p. 1041:
  `Cr_i = 155.4i^5 - 30.4i^4 - 43.3i^3 + 46.3i^2 + 19.5i + 3.6` J/kg/m
  (R^2 = 0.999), with `i` rise over horizontal distance (eq. 1 takes
  `sin(arctan|i|)` of it), fitted over -0.45 to +0.45 (Methods, p. 1040). Both
  freely hosted copies the publisher and the university serve refused automated
  access (403); the copy read is the one hosted by runscribe.com, SHA-256
  `0ed69533...546793518`, and the coefficients agree with it character for
  character. The test suite types them in again from the paper and checks the
  fit against the paper's own Table 2: every fitted value lies within one
  standard deviation of the mean measured at that gradient.
- A stretch of `d` metres at `i` is worth `d * Cr(i) / Cr(0)` level metres;
  the session's figure is the flat-equivalent distance over the same moving
  time, not a mean of adjusted samples.
- **Gradient over 100 m of horizontal distance**, from moving intervals only; a
  pause's climb counts for nothing. Measured reason: a sensor jittering one
  metre between samples two seconds apart reads as +-0.18 per sample, and the
  convex curve then adds about 40% to level ground (a test plants exactly
  that). The price, stated in the module: averaging the gradient first slightly
  under-states rolling ground.
- **Clamped at +-0.45**, never extrapolated. **None** for an indoor session, a
  sport other than running (walking has its own curve in the paper, unused),
  or altitude on less than 80% of the moving distance.
- On the author's 25 real runs (1.6-7.3 m of climbing per km), grade-adjusted
  over measured speed runs from 0.997 to 1.017, median 1.005. These are flat
  runs; nothing hilly has been checked.
- It is computed at read time like everything else here, in Python over every
  moving interval: 38 ms for those 25 runs (60 666 records), 396 ms for twelve
  copies of them (300 runs, 727 992 records), best of three, linear. Some 750
  runs of one type would cost about a second per read; if a history ever gets
  there, the stretch sums belong in SQL.
- The curve was measured on ten elite mountain runners, whose downhill cost was
  some 40% below the literature's for sedentary people (abstract). The screen
  and the tool description say it is an estimate, not this athlete's.

## Not built, and why

- **No paddle gets a line at all, in practice.** The brief says paddle trends
  should prefer heart-rate metrics over speed. The only heart-rate metric here is
  the drop after a rep, and a paddle's reps cannot be found from heart rate, so
  every paddling series is points without a line. Most of the owner's sessions
  are paddles, so this is the owner's to decide: a heart-rate-only aerobic figure
  for the water -- for example the heart rate held at a steady effort, without
  speed -- would need a definition of "steady" that does not come from speed.

- **Temperature.** The brief says "where it is known (online only)", which is
  weather. The watch's own sensor reads the wrist, warmed by the body: on the
  author's files it recorded on all 47 paddles (17-35 C, median 26) and on only
  11 of 25 runs (13-25 C, median 16), and a 35 C reading on the water is the
  body, not the air. So it is not used. The installed `garminconnect` (0.3.22)
  has `get_activity_weather(activity_id)`, a bare request to
  `.../activity/{id}/weather` whose answer is an untyped dictionary described
  nowhere in the package; a parser for it would be written from memory, which
  the brief forbids for this library. Blocked on one real account answering
  it once: `scripts/probe_garmin.py` now asks for the first activity's weather
  and prints its names and types, never a value. Open.
- **Race equivalents across distances.** Riegel's power law
  (T2 = T1 x (D2/D1)^k, American Scientist 69:285-290, 1981) is a model of the
  athlete, not a measurement of them, and no race exists in the files to test
  one against. The exponent is not settled either: 1.06 is the figure usually
  quoted, but what could be read of the paper -- search excerpts only; the
  freely hosted copy refused automated access and was not read -- gives 1.08
  for world-class runners and 1.05-1.06 for men aged 40 to 70. Choosing between
  them is choosing which population the athlete belongs to, and it matters: a
  50:00 10 km becomes a marathon of about 3:50 at 1.06 and about 3:57 at 1.08.
  Open for the owner.

## Decided, 2026-12-27: neither open item is built

Both items above were left for the owner, who answered on 2026-12-27 "podejmuj
sam decyzje": decide them. **These are the agent's decisions, taken on the
owner's behalf, and they are the owner's to overrule.** Neither is built, for
the same reason: each would put a figure on screen that is not a measurement of
this athlete.

- **No paddling line.** A heart-rate figure for the water needs a definition of
  "steady" that does not come from speed, and none has been measured. The one
  candidate seen is the watch's stroke rate, an effort signal the current does
  not move; whether these files carry it on enough paddles, and whether heart
  rate at a held stroke rate behaves as a trend should, has not been measured,
  and a metric chosen before it is measured is a guess presented as one. Paddles
  stay plotted, without a line, with the reason on screen, as now. To revisit:
  count the paddles that carry stroke rate, then look at the spread of heart
  rate at a held rate across sessions before writing any rule.
- **No race equivalents.** Riegel's law is a model of a population, its exponent
  is a choice of population (1.06 or 1.08 move a 50:00 10 km marathon by seven
  minutes), and no race in the files can test it. A race's own time at its own
  distance is the race trend, and that is what is shown.


- A metric or a split can change without a migration or a reclassification,
  because nothing derived is stored. The price is that a read recomputes:
  7–20 ms per series on the author's history, linear in the sessions of one
  type.
- The MCP tool `progress_trend` and `GET /api/progress` are one function, and a
  test compares them. No tool writes anything. The screen
  (`/activities/progress`) draws exactly that answer and converts units only.
- A model asked about progress receives the basis with every answer and is told
  to state it, and to mention a confounder that differs between sessions.
- Intervals, sprints, threshold, races and every cycling path have only
  synthetic sessions behind them. The first real ones should be read against
  this ADR before it is accepted.
