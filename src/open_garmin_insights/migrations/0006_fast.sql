-- 0006_fast.sql - the fasting counter's log: one row per fast, the span it covered.
--
-- See docs/adr/0032-a-fasting-counter.md.
--
-- The span is stored, never a running timer: elapsed time is now minus started_at, computed by
-- whoever reads it, so a closed application, a reloaded tab or a clock change in the night
-- leaves it right. ended_at is NULL while the fast runs.
--
-- Two rules the database cannot hold are kept by analytics/fasting.py inside one transaction:
-- at most one fast runs at a time (DuckDB refuses a partial unique index), and fasts do not
-- overlap.

CREATE SEQUENCE fast_id_seq START 1;

CREATE TABLE fast (
    fast_id     BIGINT      PRIMARY KEY DEFAULT nextval('fast_id_seq'),
    started_at  TIMESTAMPTZ NOT NULL,
    ended_at    TIMESTAMPTZ CHECK (ended_at IS NULL OR ended_at > started_at),
    -- NULL is a fast with no goal: counted up, stopped when the person chooses.
    goal_hours  DOUBLE      CHECK (goal_hours IS NULL OR (goal_hours >= 1 AND goal_hours <= 168)),
    note        VARCHAR     CHECK (note IS NULL OR length(note) <= 500),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX fast_started_at_idx ON fast (started_at);
