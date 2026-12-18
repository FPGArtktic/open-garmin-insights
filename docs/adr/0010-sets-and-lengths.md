# 0010. Storing sets and lengths, and who names the exercise

Status: Proposed

Date: 2026-12-18

## Context

The importer reads `session`, `lap`, `record` and `time_in_zone`. A strength file
carries `set` messages and a pool file carries `length` messages, and **both are
discarded today**, so the richest part of each is lost at import.

Measured against the author's own files on 2026-12-18, with
`garmin-fit-sdk` 21.223.0. These are the facts the decision rests on.

**Strength.** Five recordings exist with `sport=training`,
`sub_sport=strength_training`, carrying 34 `set` messages between them. There are
**no lap messages at all** in these files.

- **The load is never recorded.** `weight` is `0.0` on the 16 sets that carry the
  field and absent on the other 18. A barbell is not instrumented.
- **`category` is a three-entry array and its order is not stable.** Observed:
  `['unknown', 'curl', 'bench_press']`, `['curl', 'unknown', 'bench_press']`,
  `['sit_up', 'crunch', 'unknown']`, `['flye', 'unknown', 'curl']`, with
  `category_subtype` index-aligned beside it (`[2, None, None]`). Sets a person
  would call one movement carry different arrays, and `unknown` sits inside most
  of them. This is the watch recognising motion, not a record of the exercise.
- Raw fields `2` and `14` also appear and are in no published profile.
- `total_reps` on the session is the sum of the active sets' reps (77 =
  20+18+12+10+10+7; 68 = 12+10+12+12+12+10), so it is a check, not a measurement.
- **None of the five is a gym session.** Three are a forgotten timer (single sets
  of 715 s, 8392 s and 9868 s; one reports 2422 kcal for 11 reps). The remaining
  two are roughly five-minute trials at an average heart rate near 90, and one of
  those opens with 20 reps in 3.5 seconds.

**Pool swimming.** Two recordings, `sub_sport=lap_swimming`, `pool_length` 25 m,
with 13 and 27 `length` messages carrying `total_elapsed_time`, `total_strokes`,
`avg_speed`, `swim_stroke`, `avg_swimming_cadence` and `length_type`.

- **SWOLF is a length's seconds plus its strokes.** Computing the mean over
  active lengths reproduced the sessions' own `avg_swolf` exactly: 122.3 against a
  reported 122, and 89.9 against a reported 90.
- `avg_speed` is `pool_length / total_elapsed_time` and nothing more.
- Per-length speeds run **0.228 to 1.533 m/s**. The stroke changes within a
  session, and idle lengths are real and long — 714 s was observed.
- `total_reps` and `total_strokes` are not session fields in their own right: both
  are `total_cycles` resolved by `sport`. A fixture writes `total_cycles` and the
  decoder names it.

## Decision

**Store what the file says, verbatim, in two tables** — `activity_set` and
`activity_length` — and compute nothing the file cannot support.

- `weight` of `0.0` and an absent `weight` both store as `NULL`. A zero would
  produce a volume of zero kilograms that reads as a measurement.
- **No `category` entry is promoted to "the exercise".** The array is stored as it
  came and shown worded as a suggestion. **The athlete names the exercise**, and
  that label, with any load they enter, wins over the watch's array for ever and
  survives re-import — the same contract the session-type override already has.
- SWOLF is **computed, not trusted**, so a file without the field still gets one.
- Swimming is measured in **min/100 m**, or min/100 yd under imperial: a third
  case in `sport.ts` beside pace sports and speed sports. The 0.5 m/s floor in
  `paceSecondsPerUnit` does not apply to it, or most measured lengths would
  render as "–".
- A pool length belongs to the pool: 25 m stays 25 m in an imperial interface.
  SWOLF and pace compare **only within one pool length and one stroke**.
- A recording whose numbers are impossible is **flagged with its reason**, never
  silently averaged, and the athlete decides whether to exclude it.
- **No trend is drawn** from either sport. Two pool sessions and no real gym
  session is not a trend, and the statistical-honesty rule applies unchanged.

## Consequences

- Two new tables mean a new migration. No foreign keys, per
  [ADR 0003](0003-no-foreign-keys-in-duckdb.md).
- **Re-upload is a no-op by design, so this does not backfill.** Activities
  already imported will show no sets and no lengths until their files are read
  again. A re-read path is needed, and the user guide must say so, or the feature
  looks empty for everything imported before it existed.
- The sport mapping must read `sub_sport`. `sportColour()` receives `training`
  for a gym session, so the `--sport-strength` token is never reached today;
  pool swimming needs `sub_sport` anyway to tell a pool from open water.
- The athlete's label is a new kind of stored judgement. It is theirs, so a
  re-import must never overwrite it, and the schema has to keep it separate from
  anything the file supplies.
- Fixtures can cover all of this: `set` and `length` messages round-trip through
  the SDK's encoder, including a three-entry `category` and its parallel subtype,
  provided the FIT invalid sentinel (`65535`) is written where the real files
  decode as `None`. The encoder rejects `None` inside an array.
- The author's own files cannot validate per-exercise or load-based analysis,
  because none of them contains a load or a dependable exercise. That part stays
  unproven until a file exists that has both.
