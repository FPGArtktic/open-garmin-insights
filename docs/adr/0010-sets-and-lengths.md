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

- **No load was recorded in any of them.** `weight` is `0.0` on the 16 sets that
  carry the field and absent on the other 18. The field can hold a load — a
  fixture writes `40.0` and it round-trips — and a watch can be told the weight
  per set, so this is the athlete never having entered one, not a limit of the
  format.
- **`category` is a three-entry array and its order is not stable.** Observed:
  `['unknown', 'curl', 'bench_press']`, `['curl', 'unknown', 'bench_press']`,
  `['sit_up', 'crunch', 'unknown']`, `['flye', 'unknown', 'curl']`, with
  `category_subtype` index-aligned beside it (`[2, None, None]`). Successive sets
  within one session carry different arrays, and `unknown` sits inside most of
  them. What the array means is not documented and was not established here; that
  it does not identify the exercise reliably is established.
- Raw fields `2` and `14` also appear and are in no published profile.
- `total_reps` on the session is the sum of the active sets' reps (77 =
  20+18+12+10+10+7; 68 = 12+10+12+12+12+10), so it is a check, not a measurement.
- **None of the five is a gym session.** Three have a timer left running: one
  holds sets of 715 s and 9868 s and reports 2422 kcal for 11 reps, one has a
  948 s "set", and one is a single 8392 s set of 4 reps. The remaining two are
  roughly four- and five-minute trials at an average heart rate near 90 and 27 to
  36 kcal, and one of those opens with 20 reps in 3.5 seconds.

**Pool swimming.** Two recordings, `sub_sport=lap_swimming`, `pool_length` 25 m,
with 13 and 27 `length` messages carrying `total_elapsed_time`, `total_strokes`,
`avg_speed`, `swim_stroke`, `avg_swimming_cadence` and `length_type`.

- **SWOLF is a length's seconds plus its strokes.** Computing the mean over
  active lengths reproduced the sessions' own `avg_swolf` exactly: 122.3 against a
  reported 122, and 89.9 against a reported 90.
- `avg_speed` is `pool_length / total_elapsed_time` and nothing more.
- **A length is the watch's detection of one, not a measured 25 m.** Within one
  session the strokes per active length ran from **5 to 47**, a ninefold spread,
  while seconds per stroke only doubled (1.52 to 3.26). A near-constant stroke
  rate cannot cross one fixed distance in 5 strokes and then in 47, so some
  boundaries are missed or phantom turns, or swimming that stopped mid-length.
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
- **A length is flagged on the same terms as an impossible set.** Distance, SWOLF
  and pace all derive from the length count, so they are presented as the watch's
  count of lengths, never as a measured distance.
- Swimming is measured in **min/100 m**, or min/100 yd under imperial: a third
  case in `sport.ts` beside pace sports and speed sports. The 0.5 m/s floor in
  `paceSecondsPerUnit` does not apply to it, or most measured lengths would
  render as "–".
- A pool length belongs to the pool: 25 m stays 25 m in an imperial interface.
  SWOLF and pace compare **only within one pool length and one stroke**.
- A recording whose numbers are impossible is **flagged with its reason**, never
  silently averaged, and the athlete decides whether to exclude it.
- **An idle length is rest, and never enters a pace.** It is valid data rather
  than an impossible recording, so the flagging rule above does not reach it:
  714 s was observed mid-session, and averaging that into a pace would make a
  swimmer look four times slower than they swam. Idle lengths are shown as the
  rest they are, and every pace is computed over the active lengths only.
- **The interface says which figures came from the file and which from the
  athlete.** Reps per set, time under load, rest between sets and the
  work-to-rest ratio are the watch's; load, volume in kilograms, an estimated
  one-rep maximum and any per-exercise trend exist only because the athlete
  typed them. Presenting the two alike would make an entered number look
  measured, which is the same error as storing a `0.0` load.
- **No trend is drawn** from either sport. Two pool sessions and no real gym
  session is not a trend, and the statistical-honesty rule applies unchanged.

## Consequences

- Two new tables mean a new migration. No foreign keys, per
  [ADR 0003](0003-no-foreign-keys-in-duckdb.md).
- **Re-upload is a no-op by design, so this does not backfill**, and the
  application keeps **no copy of the uploaded file** (`import_log` stores a
  filename, not bytes), so there is nothing to re-read. A duplicate upload must
  therefore fill in sets and lengths that are missing rather than report
  "duplicate" and do nothing. Clearing the database is **not** an acceptable
  alternative: it would destroy the athlete's exercise labels and entered loads,
  which exist nowhere else.
- The sport mapping must read `sub_sport`. **Done for the colour**, ahead of this
  ADR: `sportColour()` now takes `sub_sport`, so a gym session reaches
  `--sport-strength` instead of the neutral colour. Still open for the **name**:
  `sportLabel()` reads `sport` alone, so such a session reads "Training", and
  the sport filter groups by `sport` too, so changing one without the other
  would make them disagree. The pool-versus-open-water distinction is not needed
  for the unit - both are read per 100 m - only for SWOLF and the pool length.
- The athlete's label is a new kind of stored judgement. It is theirs, so a
  re-import must never overwrite it, and the schema has to keep it separate from
  anything the file supplies.
- Fixtures can cover all of this: `set` and `length` messages round-trip through
  the SDK's encoder, including a three-entry `category` and its parallel subtype,
  provided the FIT invalid sentinel (`65535`) is written where the real files
  decode as `None`. The encoder rejects `None` inside an array.
- The author's own files cannot validate per-exercise or load-based analysis,
  because none of them contains a load. Public corpora were surveyed for one that
  does, and **none can be committed**: the only corpus holding strength and pool
  files at scale has no licence at all, Garmin's own test files contain zero
  `set` and zero `length` messages and its licence forbids redistribution under a
  copyleft licence anyway, and the permissively licensed alternatives still carry
  a stranger's sex, height, body weight and resting pulse, because a licence is
  not consent. See [testing.md](../dev/testing.md) for the survey. The corpus is
  therefore a local check only, and its census goes into the fixtures: notably
  that **68 of 320 real active sets do carry a load**, which is why a positive
  `weight` is stored rather than ignored, and that **`session.num_lengths`
  disagrees with the `length` message count in 81 of 124 pool files**, which is a
  second reason not to read a length as a measured distance.

## Implementation, 2026-12-23

Built while this ADR is still Proposed, as ADRs 0024 and 0025 were: nothing
here is the owner's decision beyond what the sections above record, and the
choices below are the implementer's, written down so they can be overruled.

- **Migration `0004_sets_and_lengths.sql`** adds the two tables and four
  columns on `activity`: `pool_length_m` (metres whatever the pool was built
  in, so a 25-yard pool is 22.86), `pool_length_unit` (what the file says it
  was built in), and the session's own `num_lengths` and `total_reps`, kept to
  compare with the messages. `total_reps` is a sub-field of `total_cycles` in
  the FIT profile, chosen by `sub_sport`: a decoder names it, an encoder has to
  be given `total_cycles`.
- **A re-import never touches a set or a length.** `store()` replaces laps,
  zones and records as before, but inserts sets and lengths with
  `INSERT OR IGNORE`, so a row already there keeps every column, the athlete's
  included. A duplicate upload adds whichever sets and lengths are missing,
  fills the pool and the two counts only where empty, and reports `duplicate`
  with the detail `sets_and_lengths_added` when it added anything.
- **Two sets or lengths that share a `message_index` are both kept.** With
  `INSERT OR IGNORE` the second would otherwise vanish without a word, where
  two laps sharing a number fail the import. A file like that cannot say which
  of the two is right, so all its rows are renumbered by their place in the
  file. The same file always renumbers the same way, so a later fill-in still
  matches. No real file has been seen doing this; the rule is there because
  the failure would be silent.
- **Flag thresholds**, each returned beside the value it was compared with:
  - an active set faster than **2 reps a second** (`reps_too_fast`; the
    measured 20 reps in 3.5 s is 5.8);
  - an active set slower than **60 s a rep** (`reps_too_slow`; a slow tempo
    rep is ten or twenty seconds, the measured timers left running are
    hundreds or thousands);
  - an active set with no reps longer than **600 s** (`set_too_long`);
  - a rest longer than **1 800 s** (`rest_too_long`; one of 3 375 s was
    measured);
  - a length whose strokes are below **0.6x** or above **1.6x** the session's
    median for that stroke (`strokes_far_below_session`,
    `strokes_far_above_session`), compared only when the stroke has **at least
    4** active lengths. On the author's second pool file this flags 8 of 21
    active lengths; on the first, which has three of each stroke, none.
- A flagged row still counts in every sum until the athlete excludes it, and
  each summary says how many flagged and excluded rows it holds.
- **The screens** (`StrengthPanel.svelte`, `PoolPanel.svelte`):
  - A set's form always sends the label, the load and the exclusion together,
    because the endpoint replaces all three. A load field left untouched sends
    the stored kilograms back unchanged, so a load seen in pounds is never
    rounded into a different number of kilograms by being saved.
  - Every set can be named, loaded and left out; a length can be left out only
    when it is flagged, and counted again when it was left out. An unflagged
    length has no reason to be removed that the screen could state.
  - The pool is shown in the unit it was built in (`statute` as yards), never
    converted by the display setting; only the pace changes unit.
  - A pace cell carries its own unit, as the laps table does, because a heading
    set in capitals turns "/100 m" into "/100 M".
  - `sportLabel()` and `sportColour()` read `sub_sport`, so a gym session is
    "Strength" in the strength colour on the detail, the list rows and
    Overview. The sport filter, Charts and Progress stay keyed on the FIT
    `sport`, since the API and MCP contracts are: the filter's "Training" holds
    the rows labelled "Strength".
- **Not computed:** an estimated one-rep maximum. It needs a formula chosen on
  the athlete's behalf, and the scope above names the label, the load and
  min/100 m, not it.
