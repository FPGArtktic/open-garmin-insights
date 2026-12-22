# 0024 — Session types from the samples, against the athlete's own earlier sessions

Status: Proposed
Date: 2026-12-23

Written by the agent for the first half of milestone 7. The brief fixes the
frame; every rule, constant and order below is the agent's and has not been put
to the owner.

## Context

The brief (training analysis) asks for a session type before any progress is
measured, derived from `activity`, `activity_lap`, `activity_record` and
`activity_hr_zone` rather than from a name; thresholds that are the athlete's
own percentiles over a rolling window plus their heart-rate zones; rule-based
and explainable answers that store their features, thresholds and window; an
override that wins for ever; and `unclassified` as a real answer.

What the author's own files (193, run locally, never committed) showed before
any rule was written:

- **25 runs and 47 paddles**, in clumps: 4 runs in late December, 19 between
  May and July after a four-month break, 2 in December.
- **Stored laps say nothing about structure.** `activity_lap` keeps no trigger
  and no intensity, and the May–July runs are 1 km auto-laps. The four December
  runs were structured workouts (6 active and 5 recovery laps) at about 9:45/km
  with no time in the upper zones: structure without intensity.
- **Heart-rate zones come as seven rows** -- below the first boundary, five
  numbered zones, above the last -- and the boundaries differ between files (95,
  114, 133, 154, 174, 193 in one; 91 ... 186 in another).
- **A boat's speed follows the water.** Between the first and second half of the
  47 paddles, the efficiency factor (speed per heartbeat) changed by -53% to
  +51%, and that change followed the change in speed at r = -0.86, while heart
  rate barely moved. The same-day pairs look like out-and-back legs.

Three first drafts were run over those files and each produced a confident
wrong label, which is what decided the rules below:

1. A 180-day window put the December run-walk block into the history of the May
   runs, and every May run came out `threshold` or `tempo` against it.
2. Pooled pace percentiles alone made every run of an athlete who was getting
   fitter "faster than usual": the May trail runs matched no rule at all.
3. Heart-rate percentiles alone called 110 bpm in a kayak `threshold`: above
   that paddler's usual, and 57% of their maximum.

## Decision

**Store the answer, with its explanation.** Migration `0003_session_type.sql`
adds `activity_session_type`, one row per activity of a sport the rules know:
the type, the rule that fired, the features it read and the thresholds it
compared them with (JSON), the window's first and last day and session count,
the classifier version, and -- written by nobody but the athlete --
`override_type`. The rules' upsert names its own columns only, so reclassifying
cannot touch an override; a test proves it by reclassifying under newer rules
after a simulated re-sync.

**Thresholds come from earlier sessions only, over 90 days, from at least five
of them.** Below five there is no "usual", and the answer is `unclassified`
with the count (`no_history`, 3 of 5). Ninety days, not 180, because of finding
1.

**The answer does not depend on import order.** `refresh()` reclassifies a sport
from its earliest new, changed (`updated_at` after `classified_at`) or
older-version session onward, so an older file arriving late is folded into the
history of every session after it. Measured on the author's files: imported
newest-first in ten batches, typed after each, all 72 answers and thresholds
were identical to one pass from scratch. A test does the same with a synthetic
season.

**It runs after an import and before a read, never at start-up**: at the end of
an upload batch, a watch-folder import and a Garmin sync, once per batch, and
again whenever types are read (the list, an activity, `session_types`), where it
costs one query -- 2 ms on the author's 193 activities -- when nothing changed.
The read is what catches a new `CLASSIFIER_VERSION` after an upgrade, once,
instead of making every start-up pay for it. A failure in either place is logged;
it never fails the import, and a read then serves what is stored. Typing all 72
sessions took 2.4-3.0 s on this machine; a new session alone is typed in a
fraction of that.

**The worst case is the first read after an upgrade that changes the rules**, and
it is stated rather than hidden. At about 35 ms a session it grows with the
history: a thousand typed sessions would hold that one read for roughly half a
minute, and the database's write lock with it, so a diary entry made in that half
minute waits too. It happens once per change of the rules, never per start-up and
never per read. Two things keep it from compounding: the check for stale types
takes no lock, so an ordinary read never waits on a write; and while one thread
is reclassifying, a read in another serves what is stored instead of queueing
behind it. If a real history makes the half minute a problem, the fix is to
reclassify after the upgrade in the first import or sync instead of the first
read -- not to run work in the background, which the brief does not allow.

**Intensity per sport.** Running: speed. Cycling: power where a meter covered
half the session, otherwise speed. Paddling (kayaking, paddling,
stand-up paddleboarding): **heart rate only**, because of the r = -0.86 above;
speed is stored as a feature and never decides a paddling type.

**Effort is heart rate where there is one.** "Hard" means a mean heart rate at
or above the athlete's own 80th percentile for the sport; only without heart
rate does it fall back to speed. This is finding 2: a fitter heart beats slower
at the same pace.

**Samples are time-weighted, and a gap over 10 s counts nothing.** Measured: the
median interval is 3 s and the 95th percentile 6 s. Each measure is smoothed
over 7.5 s either side before stretches are cut.

**The rules, first match wins:**

1. `unclassified` / `too_short`: under 10 minutes moving.
2. `unclassified` / `no_<measure>`: the intensity measure covers under half the
   session.
3. `unclassified` / `no_history`: under five earlier sessions in the window.
4. `sprint` or `intervals` (speed or power only; heart rate lags a rep by most
   of a minute): at least three work segments -- stretches of 15 s or more at
   or above the athlete's 80th-percentile pace, dips under 10 s forgiven -- that
   are regular (durations or distances vary by a coefficient under 0.5), take
   no more than 60% of the moving time, and stand at least 15% faster than the
   recovery between them. `sprint` when the median segment is 30 s or less and
   at or above the athlete's 95th percentile. The structure is found in the
   samples, never in the laps.
5. `long`: moving time in the top fifth of the athlete's own durations and at
   least 1.25 times their median, at an effort that is not hard.
6. `threshold`: a block of 15 minutes or more at or above the athlete's 90th
   percentile, dips under 30 s forgiven, with the block's mean heart rate at or
   above their own 90th percentile **and** inside the top two numbered zones of
   that activity's own boundaries.
7. `tempo`: the same with the 80th percentile, 20 minutes, and the top three
   numbered zones. The zone check is finding 3. No rule names a zone by its
   index: the numbered zones are those with both boundaries, counted from the
   top.
8. `recovery`: no longer than the athlete's median duration, among their
   slowest quarter by pace **and** by heart rate (heart rate alone for
   paddling). Low heart rate alone picked the fastest run of a fortnight on the
   author's files.
9. `easy`: an effort that is not hard.
10. `unclassified` / `no_rule`.

**`race` is never assigned by a rule.** Nothing recorded tells a race from a hard
threshold session reliably, and a wrong `race` would put a training run into the
one trend where it does the most harm. It is the athlete's to set.

**What the rules said about the author's files**, as a check rather than a
target: runs 9 `easy`, 5 `long`, 11 `unclassified` (all `no_history`: the
first sessions of each clump); paddles 22 `easy`, 8 `long`, 4 `recovery`,
1 `tempo` (40 minutes at 129 bpm, in that file's third zone of five, against a
usual of about 95), 12 `unclassified`.

## Consequences

- **Intervals, sprint, tempo on a run, threshold and the cycling rules have no
  real example.** The author's files hold none, so those rules are tested on
  synthetic sessions only. Where a rule is unsure, the answer is
  `unclassified`, by design.
- Any change to a rule or a constant bumps `CLASSIFIER_VERSION`, which
  reclassifies every session; overrides survive it.
- The first sessions of every comeback are `unclassified` until five more have
  been recorded. That is visible, and correct.
- Lap `intensity` and `lap_trigger` (warmup, active, recovery, cooldown) are in
  the files but not stored. They would corroborate structure, and storing them
  needs a migration plus the same "a duplicate fills in what is missing" path as
  sets and lengths, because the application keeps no copy of an uploaded file.
  Not done here.
- Grade-adjusted pace is not computed yet; elevation gain per kilometre is
  stored as a feature so the progress view can show it as a confounder.
- **Every answer is explained in words, from stored figures only.** The rule,
  the features (including `hr_coverage`, so a sentence never credits a heart rate
  the rules did not use) and the thresholds are what the Activities screen turns
  into a sentence; the browser chooses the sentence and formats the figures, and
  computes none.
- **No MCP tool writes a type.** `session_types` reads; the athlete's type is set
  on the Activities screen or through `PUT /api/activities/{id}/session-type`.
- Not yet built on top of this: per-type progress (`progress_trend`).
