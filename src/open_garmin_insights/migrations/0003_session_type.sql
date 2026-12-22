-- 0003_session_type.sql - what kind of session an activity was, and why.
--
-- See docs/adr/0024-session-types.md.
--
-- One row per activity of a sport the rules know (running, cycling, paddling), keyed on the
-- activity and, like every table here, without a foreign key (ADR 0003). Two things live in it
-- and they are written by different hands:
--
--   * The rules' answer: `session_type`, the `rule` that fired, the `features` it read and the
--     `thresholds` it compared them with, and the window of the athlete's own earlier sessions
--     those thresholds came from. Rewritten whenever the rules run again; stored rather than
--     recomputed on every read so that an answer stays explainable after the athlete gets fitter
--     and the percentiles move.
--   * The athlete's answer: `override_type`. Written only by the athlete, never by the rules, and
--     it wins for ever. The classifier's upsert names the rule columns alone, so running the
--     rules again cannot touch it -- which is why this is one table and not a column the
--     activity upsert would have to be careful about.
--
-- `session_type` is NULL only for a row that holds an override and has not been classified yet.

CREATE TABLE activity_session_type (
    activity_id         VARCHAR PRIMARY KEY,
    sport               VARCHAR     NOT NULL,
    session_type        VARCHAR     CHECK (session_type IN (
                            'recovery', 'easy', 'long', 'tempo', 'threshold',
                            'intervals', 'sprint', 'race', 'unclassified')),
    rule                VARCHAR,
    features            JSON,
    thresholds          JSON,
    window_first_day    DATE,
    window_last_day     DATE,
    window_sessions     INTEGER,
    classifier_version  INTEGER,
    classified_at       TIMESTAMPTZ,
    override_type       VARCHAR     CHECK (override_type IN (
                            'recovery', 'easy', 'long', 'tempo', 'threshold',
                            'intervals', 'sprint', 'race', 'unclassified')),
    overridden_at       TIMESTAMPTZ
);
