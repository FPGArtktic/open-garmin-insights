-- 0001_init.sql - initial schema.
--
-- Conventions (see docs/dev/database.md):
--   * DATE for calendar days, TIMESTAMPTZ (stored UTC) for instants.
--   * Units are part of the column name: _s, _m, _kg, _kcal, _bpm, _ml, _g.
--   * Every table a writer touches repeatedly has a PRIMARY KEY or UNIQUE index so that
--     INSERT ... ON CONFLICT DO UPDATE makes the write idempotent.
--   * Applied migrations are never edited. A change means a new numbered file.
--   * No FOREIGN KEY constraints. DuckDB 2.0.1 rewrites an UPDATE of a referenced parent row as
--     delete-then-insert and then refuses it, so a single foreign key makes every
--     INSERT ... ON CONFLICT DO UPDATE on that table fail, and re-syncing an activity that has
--     laps, renaming a product that appears in the diary, or reordering meal slots all become
--     impossible. Referential integrity is therefore enforced in the business-logic layer.
--     See docs/adr/0003-no-foreign-keys-in-duckdb.md.

-- ---------------------------------------------------------------------------
-- Training
-- ---------------------------------------------------------------------------

CREATE TABLE activity (
    activity_id         VARCHAR PRIMARY KEY,
    source              VARCHAR     NOT NULL CHECK (source IN ('garmin', 'fit', 'manual')),
    sport               VARCHAR     NOT NULL,
    sub_sport           VARCHAR,
    name                VARCHAR,
    start_time          TIMESTAMPTZ NOT NULL,
    local_date          DATE        NOT NULL,
    duration_s          DOUBLE,
    moving_duration_s   DOUBLE,
    distance_m          DOUBLE,
    elevation_gain_m    DOUBLE,
    elevation_loss_m    DOUBLE,
    avg_hr_bpm          INTEGER,
    max_hr_bpm          INTEGER,
    avg_speed_mps       DOUBLE,
    max_speed_mps       DOUBLE,
    avg_power_w         INTEGER,
    max_power_w         INTEGER,
    normalized_power_w  INTEGER,
    avg_cadence_rpm     DOUBLE,
    kcal                INTEGER,
    training_load       DOUBLE,
    aerobic_te          DOUBLE,
    anaerobic_te        DOUBLE,
    avg_temperature_c   DOUBLE,
    -- FIT file id when known, otherwise start time + sport + duration. Drives deduplication.
    dedupe_key          VARCHAR     NOT NULL,
    fit_file_id         VARCHAR,
    has_records         BOOLEAN     NOT NULL DEFAULT false,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX activity_dedupe_key_idx ON activity (dedupe_key);
CREATE INDEX activity_local_date_idx ON activity (local_date);
CREATE INDEX activity_sport_idx ON activity (sport);

CREATE TABLE activity_lap (
    activity_id       VARCHAR NOT NULL,
    lap_index         INTEGER NOT NULL,
    start_time        TIMESTAMPTZ,
    duration_s        DOUBLE,
    distance_m        DOUBLE,
    avg_hr_bpm        INTEGER,
    max_hr_bpm        INTEGER,
    avg_speed_mps     DOUBLE,
    avg_power_w       INTEGER,
    avg_cadence_rpm   DOUBLE,
    elevation_gain_m  DOUBLE,
    kcal              INTEGER,
    PRIMARY KEY (activity_id, lap_index)
);

CREATE TABLE activity_hr_zone (
    activity_id  VARCHAR NOT NULL,
    zone_index   INTEGER NOT NULL,
    lower_bpm    INTEGER,
    upper_bpm    INTEGER,
    duration_s   DOUBLE,
    PRIMARY KEY (activity_id, zone_index)
);

-- Optional per-second time series. Large; written only when the source has it.
CREATE TABLE activity_record (
    activity_id    VARCHAR NOT NULL,
    elapsed_s      DOUBLE  NOT NULL,
    recorded_at    TIMESTAMPTZ,
    hr_bpm         SMALLINT,
    cadence_rpm    SMALLINT,
    speed_mps      DOUBLE,
    power_w        INTEGER,
    altitude_m     DOUBLE,
    distance_m     DOUBLE,
    temperature_c  DOUBLE,
    latitude       DOUBLE,
    longitude      DOUBLE,
    PRIMARY KEY (activity_id, elapsed_s)
);

-- ---------------------------------------------------------------------------
-- Daily health
-- ---------------------------------------------------------------------------

CREATE TABLE daily_summary (
    day                         DATE PRIMARY KEY,
    steps                       INTEGER,
    distance_m                  DOUBLE,
    floors_climbed              INTEGER,
    active_kcal                 INTEGER,
    bmr_kcal                    INTEGER,
    total_kcal                  INTEGER,
    resting_hr_bpm              INTEGER,
    min_hr_bpm                  INTEGER,
    max_hr_bpm                  INTEGER,
    avg_stress                  INTEGER,
    max_stress                  INTEGER,
    body_battery_min            INTEGER,
    body_battery_max            INTEGER,
    intensity_minutes_moderate  INTEGER,
    intensity_minutes_vigorous  INTEGER,
    spo2_avg_pct                DOUBLE,
    respiration_avg_brpm        DOUBLE,
    source                      VARCHAR     NOT NULL CHECK (source IN ('garmin', 'fit', 'manual')),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per night, credited to the calendar day the user wakes up on.
CREATE TABLE sleep (
    day                   DATE PRIMARY KEY,
    start_time            TIMESTAMPTZ,
    end_time              TIMESTAMPTZ,
    duration_s            DOUBLE,
    deep_s                DOUBLE,
    light_s               DOUBLE,
    rem_s                 DOUBLE,
    awake_s               DOUBLE,
    sleep_score           INTEGER,
    avg_hr_bpm            INTEGER,
    avg_spo2_pct          DOUBLE,
    avg_respiration_brpm  DOUBLE,
    avg_hrv_ms            DOUBLE,
    restless_count        INTEGER,
    source                VARCHAR     NOT NULL CHECK (source IN ('garmin', 'fit', 'manual')),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE hrv (
    day                      DATE PRIMARY KEY,
    last_night_avg_ms        DOUBLE,
    last_night_5min_high_ms  DOUBLE,
    weekly_avg_ms            DOUBLE,
    baseline_low_ms          DOUBLE,
    baseline_high_ms         DOUBLE,
    status                   VARCHAR,
    source                   VARCHAR     NOT NULL CHECK (source IN ('garmin', 'fit', 'manual')),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- A day can hold one reading per source (scale sync plus a manual correction).
CREATE TABLE weight (
    day             DATE    NOT NULL,
    source          VARCHAR NOT NULL CHECK (source IN ('garmin', 'manual', 'fit')),
    kg              DOUBLE  NOT NULL CHECK (kg > 0 AND kg < 500),
    body_fat_pct    DOUBLE  CHECK (body_fat_pct IS NULL OR (body_fat_pct >= 0 AND body_fat_pct <= 100)),
    muscle_mass_kg  DOUBLE,
    bone_mass_kg    DOUBLE,
    body_water_pct  DOUBLE,
    bmi             DOUBLE,
    measured_at     TIMESTAMPTZ,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (day, source)
);

-- ---------------------------------------------------------------------------
-- Nutrition
-- ---------------------------------------------------------------------------

CREATE SEQUENCE food_item_id_seq START 1;

CREATE TABLE food_item (
    food_item_id        BIGINT PRIMARY KEY DEFAULT nextval('food_item_id_seq'),
    ean                 VARCHAR,
    name                VARCHAR     NOT NULL,
    brand               VARCHAR,
    kcal_100g           DOUBLE      NOT NULL CHECK (kcal_100g >= 0),
    protein_100g        DOUBLE      NOT NULL DEFAULT 0 CHECK (protein_100g >= 0),
    carbs_100g          DOUBLE      NOT NULL DEFAULT 0 CHECK (carbs_100g >= 0),
    fat_100g            DOUBLE      NOT NULL DEFAULT 0 CHECK (fat_100g >= 0),
    sugars_100g         DOUBLE,
    saturated_fat_100g  DOUBLE,
    fiber_100g          DOUBLE,
    salt_100g           DOUBLE,
    serving_g           DOUBLE,
    source              VARCHAR     NOT NULL CHECK (source IN ('off', 'manual')),
    off_updated_at      TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- DuckDB has no partial indexes; a plain UNIQUE index still permits many NULL eans.
CREATE UNIQUE INDEX food_item_ean_idx ON food_item (ean);
CREATE INDEX food_item_name_idx ON food_item (name);

CREATE SEQUENCE recipe_id_seq START 1;

CREATE TABLE recipe (
    recipe_id       BIGINT PRIMARY KEY DEFAULT nextval('recipe_id_seq'),
    name            VARCHAR     NOT NULL,
    total_weight_g  DOUBLE      CHECK (total_weight_g IS NULL OR total_weight_g > 0),
    portions        DOUBLE      NOT NULL DEFAULT 1 CHECK (portions > 0),
    note            VARCHAR,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE recipe_ingredient (
    recipe_id     BIGINT  NOT NULL,
    position      INTEGER NOT NULL,
    food_item_id  BIGINT  NOT NULL,
    grams         DOUBLE  NOT NULL CHECK (grams > 0),
    PRIMARY KEY (recipe_id, position)
);

CREATE SEQUENCE meal_slot_id_seq START 1;

-- Seeded per UI language on first start (see db.seed_meal_slots); fully user-editable.
CREATE TABLE meal_slot (
    meal_slot_id  BIGINT PRIMARY KEY DEFAULT nextval('meal_slot_id_seq'),
    name          VARCHAR     NOT NULL,
    position      INTEGER     NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX meal_slot_position_idx ON meal_slot (position);

CREATE SEQUENCE food_log_id_seq START 1;

-- Energy and macros are computed at write time from food_item/recipe and stored here, so a later
-- product edit never rewrites history. `name` is a snapshot for the same reason.
CREATE TABLE food_log (
    food_log_id     BIGINT PRIMARY KEY DEFAULT nextval('food_log_id_seq'),
    day             DATE    NOT NULL,
    meal_slot_id    BIGINT  NOT NULL,
    food_item_id    BIGINT,
    recipe_id       BIGINT,
    name            VARCHAR NOT NULL,
    grams           DOUBLE  NOT NULL CHECK (grams > 0),
    kcal            DOUBLE  NOT NULL CHECK (kcal >= 0),
    protein_g       DOUBLE  NOT NULL DEFAULT 0 CHECK (protein_g >= 0),
    carbs_g         DOUBLE  NOT NULL DEFAULT 0 CHECK (carbs_g >= 0),
    fat_g           DOUBLE  NOT NULL DEFAULT 0 CHECK (fat_g >= 0),
    estimated       BOOLEAN NOT NULL DEFAULT false,
    estimate_basis  VARCHAR,
    confirmed       BOOLEAN NOT NULL DEFAULT true,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- An entry points at a product or a recipe, never both.
    CHECK (food_item_id IS NULL OR recipe_id IS NULL),
    -- Hard constraint: values that did not come from the database must be flagged as an estimate
    -- and must carry a written basis. A non-estimate must reference a stored product or recipe.
    CHECK (estimated OR food_item_id IS NOT NULL OR recipe_id IS NOT NULL),
    CHECK (NOT estimated OR estimate_basis IS NOT NULL)
);

CREATE INDEX food_log_day_idx ON food_log (day);

CREATE SEQUENCE water_log_id_seq START 1;

CREATE TABLE water_log (
    water_log_id  BIGINT PRIMARY KEY DEFAULT nextval('water_log_id_seq'),
    day           DATE    NOT NULL,
    ml            INTEGER NOT NULL CHECK (ml > 0),
    logged_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX water_log_day_idx ON water_log (day);

-- weekday -1 is the default target; 0 = Monday .. 6 = Sunday override it.
CREATE TABLE nutrition_target (
    weekday     SMALLINT PRIMARY KEY CHECK (weekday BETWEEN -1 AND 6),
    kcal        DOUBLE   NOT NULL CHECK (kcal > 0),
    protein_g   DOUBLE   CHECK (protein_g IS NULL OR protein_g >= 0),
    carbs_g     DOUBLE   CHECK (carbs_g IS NULL OR carbs_g >= 0),
    fat_g       DOUBLE   CHECK (fat_g IS NULL OR fat_g >= 0),
    water_ml    INTEGER  CHECK (water_ml IS NULL OR water_ml > 0),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Application state
-- ---------------------------------------------------------------------------

CREATE SEQUENCE chart_layout_id_seq START 1;

CREATE TABLE chart_layout (
    chart_layout_id  BIGINT PRIMARY KEY DEFAULT nextval('chart_layout_id_seq'),
    name             VARCHAR     NOT NULL,
    layout           JSON        NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX chart_layout_name_idx ON chart_layout (name);

CREATE TABLE sync_state (
    stream               VARCHAR PRIMARY KEY,
    last_synced_through  DATE,
    last_run_at          TIMESTAMPTZ,
    last_status          VARCHAR,
    last_error_code      VARCHAR,
    cursor               VARCHAR
);

CREATE SEQUENCE import_log_id_seq START 1;

CREATE TABLE import_log (
    import_log_id  BIGINT PRIMARY KEY DEFAULT nextval('import_log_id_seq'),
    kind           VARCHAR     NOT NULL,
    filename       VARCHAR,
    result         VARCHAR     NOT NULL CHECK (result IN ('imported', 'duplicate', 'unsupported', 'error')),
    detail         VARCHAR,
    activity_id    VARCHAR,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at    TIMESTAMPTZ
);

CREATE INDEX import_log_started_at_idx ON import_log (started_at);
