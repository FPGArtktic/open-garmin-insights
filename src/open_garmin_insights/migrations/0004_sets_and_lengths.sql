-- 0004_sets_and_lengths.sql - a gym session's sets and a pool session's lengths.
--
-- See docs/adr/0010-sets-and-lengths.md.
--
-- Until this migration the importer discarded every `set` and every `length` message. Both
-- tables hold what the file says, verbatim, and what the athlete says, and the two are written
-- by different hands, as in `activity_session_type`:
--
--   * The file's columns are written by the importer, which inserts a set or a length only when
--     the activity has none: its upsert never names the athlete's columns, and it never deletes.
--   * The athlete's columns -- `exercise_label`, `load_kg`, `excluded`, `edited_at` -- are written
--     only by the athlete and win for ever. The watch cannot say what was lifted (its `category`
--     array changes order between sets) and recorded no load in any file measured, so these are
--     the only source of either.
--
-- `weight_kg` is the file's weight only when it is positive. 0.0 and an absent field both mean
-- "no load known" and are stored as NULL: a zero would make a volume of zero kilograms look like a
-- measurement. `watch_category` is stored as the watch wrote it, `unknown` entries included, and
-- no entry is ever promoted to "the exercise".
--
-- A length is the watch detecting a turn, not a measured 25 m, so nothing here is a distance:
-- distance is the active lengths counted times `activity.pool_length_m`, and is presented as the
-- watch's count. `swolf` is computed at import as the length's seconds plus its strokes, for an
-- active length that has both, so a file without the session's own average still gets one.
--
-- The pool belongs to the activity. `pool_length_m` is in metres whatever the pool was built in
-- (a 25-yard pool is 22.86 m) and `pool_length_unit` keeps what the file says it was built in,
-- because a 25 m pool stays 25 m in an imperial interface. `num_lengths` and `total_reps` are the
-- session's own counts, kept to compare with the messages: they disagree often enough
-- (num_lengths against the length messages, in 81 of 124 pool files surveyed) to be worth showing.

ALTER TABLE activity ADD COLUMN pool_length_m DOUBLE;
ALTER TABLE activity ADD COLUMN pool_length_unit VARCHAR;
ALTER TABLE activity ADD COLUMN num_lengths INTEGER;
ALTER TABLE activity ADD COLUMN total_reps INTEGER;

CREATE TABLE activity_set (
    activity_id             VARCHAR     NOT NULL,
    set_index               INTEGER     NOT NULL,
    set_type                VARCHAR,
    start_time              TIMESTAMPTZ,
    duration_s              DOUBLE,
    repetitions             INTEGER,
    weight_kg               DOUBLE,
    watch_category          VARCHAR[],
    watch_category_subtype  INTEGER[],
    exercise_label          VARCHAR,
    load_kg                 DOUBLE,
    excluded                BOOLEAN     NOT NULL DEFAULT false,
    edited_at               TIMESTAMPTZ,
    PRIMARY KEY (activity_id, set_index)
);

CREATE TABLE activity_length (
    activity_id   VARCHAR     NOT NULL,
    length_index  INTEGER     NOT NULL,
    length_type   VARCHAR,
    start_time    TIMESTAMPTZ,
    duration_s    DOUBLE,
    strokes       INTEGER,
    swim_stroke   VARCHAR,
    cadence_spm   DOUBLE,
    swolf         DOUBLE,
    excluded      BOOLEAN     NOT NULL DEFAULT false,
    edited_at     TIMESTAMPTZ,
    PRIMARY KEY (activity_id, length_index)
);
