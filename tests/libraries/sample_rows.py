"""One row in every table, shared by the suites that need a database with contents.

Every table is filled on purpose. A table with no rows writes an empty file, which has no keys
and no columns, so a change that dropped or renamed a column there would pass unnoticed. The rows
are also chosen for what they do to a file: a Polish name for the encoding, a value holding a
quote and a comma for the quoting, a left-out field for the difference between an empty string
and a missing value, and a JSON column for a value that is itself a document.

Not a Robot library: a module the libraries import, like ``fit_fixtures``.
"""

from __future__ import annotations

from open_garmin_insights.db import Database, initialise

#: Insert statements, in an order that satisfies the foreign keys.
ONE_ROW_IN_EVERY_TABLE: tuple[str, ...] = (
    """
        INSERT INTO food_item (food_item_id, ean, name, brand, kcal_100g,
                               protein_100g, carbs_100g, fat_100g, source)
        VALUES (1, '5901234123457', 'Śniadanie "mistrzów", duże', NULL,
                250.5, 10.0, 30.0, 8.5, 'manual')
        """,
    """
        INSERT INTO weight (day, source, kg, body_fat_pct)
        VALUES (DATE '2026-12-20', 'manual', 78.4, 17.5)
        """,
    """
        INSERT INTO activity (activity_id, source, sport, sub_sport, name, start_time,
                              local_date, duration_s, moving_duration_s, distance_m,
                              avg_speed_mps, avg_hr_bpm, dedupe_key, has_records)
        VALUES ('a-1', 'fit', 'running', NULL, 'Poranny bieg',
                TIMESTAMPTZ '2026-12-20 06:25:00+00', DATE '2026-12-20',
                3600.0, 3540.0, 10000.0, 2.778, 146, 'k-1', true)
        """,
    """
        INSERT INTO activity_record
               (activity_id, elapsed_s, recorded_at, hr_bpm, latitude, longitude)
        VALUES ('a-1', 0.0, TIMESTAMPTZ '2026-12-20 06:25:00+00', 110, 52.2297, 21.0122),
               ('a-1', 1.0, TIMESTAMPTZ '2026-12-20 06:25:01+00', 112, 52.2298, 21.0123),
               ('a-1', 4.0, TIMESTAMPTZ '2026-12-20 06:25:04+00', NULL, NULL, NULL)
        """,
    """
        INSERT INTO activity_lap (activity_id, lap_index, start_time, duration_s, distance_m,
                                  avg_hr_bpm, avg_speed_mps)
        VALUES ('a-1', 0, TIMESTAMPTZ '2026-12-20 06:25:00+00', 1800.0, 5000.0, 142, 2.778)
        """,
    """
        INSERT INTO activity_hr_zone (activity_id, zone_index, lower_bpm, upper_bpm,
                                      duration_s)
        VALUES ('a-1', 3, 145, 160, 900.0)
        """,
    """
        INSERT INTO daily_summary (day, steps, distance_m, active_kcal, resting_hr_bpm,
                                   spo2_avg_pct, source)
        VALUES (DATE '2026-12-20', 11240, 8600.0, 520, 48, 96.5, 'garmin')
        """,
    """
        INSERT INTO sleep (day, start_time, end_time, duration_s, deep_s, light_s, rem_s,
                           awake_s, sleep_score, source)
        VALUES (DATE '2026-12-20', TIMESTAMPTZ '2026-12-19 22:10:00+00',
                TIMESTAMPTZ '2026-12-20 05:55:00+00', 27900.0, 5400.0, 16200.0, 5400.0,
                900.0, 78, 'garmin')
        """,
    """
        INSERT INTO hrv (day, last_night_avg_ms, weekly_avg_ms, status, source)
        VALUES (DATE '2026-12-20', 62.0, 58.5, 'balanced', 'garmin')
        """,
    """
        INSERT INTO recipe (recipe_id, name, total_weight_g, portions, note)
        VALUES (1, 'Owsianka, "na szybko"', 450.0, 2, NULL)
        """,
    """
        INSERT INTO recipe_ingredient (recipe_id, position, food_item_id, grams)
        VALUES (1, 0, 1, 80.0)
        """,
    """
        INSERT INTO food_log (day, meal_slot_id, food_item_id, name, grams, kcal,
                              protein_g, carbs_g, fat_g)
        SELECT DATE '2026-12-20', min(meal_slot_id), 1, 'Śniadanie', 80.0, 200.4,
               8.0, 24.0, 6.8
        FROM meal_slot
        """,
    """
        INSERT INTO water_log (day, ml) VALUES (DATE '2026-12-20', 500)
        """,
    """
        INSERT INTO nutrition_target (weekday, kcal, protein_g, carbs_g, fat_g, water_ml)
        VALUES (-1, 2600.0, 150.0, 300.0, 80.0, 2500)
        """,
    """
        INSERT INTO chart_layout (chart_layout_id, name, layout)
        VALUES (1, 'Tydzień', '{"charts": ["hr", "pace"]}')
        """,
    """
        INSERT INTO sync_state (stream, last_synced_through, last_status, cursor)
        VALUES ('activities', DATE '2026-12-19', 'ok', 'page-7')
        """,
    """
        INSERT INTO import_log (kind, filename, result, activity_id)
        VALUES ('fit', '2026-12-20-06-25-00.fit', 'imported', 'a-1')
        """,
)

#: The Open Food Facts catalogue, which arrived in schema version 2 and is never in a backup or
#: an export. It is filled like every other table so that the tests which expect it to be left
#: out are looking at a table with something in it to leave out.
ONE_ROW_IN_THE_CATALOGUE = """
        INSERT INTO off_product (barcode, code, name, brand, kcal_100g, protein_100g,
                                 carbs_100g, fat_100g, imported_at)
        VALUES ('05901234999990', '5901234999990', 'Katalogowa "czekolada", gorzka', 'Wawel',
                560.0, 7.5, 45.0, 38.0, TIMESTAMPTZ '2026-12-20 08:00:00+00')
        """


#: A session type, which arrived in schema version 3: the rules' answer with its explanation, and
#: the athlete's own override beside it, which is the one column nothing but the athlete writes.
ONE_SESSION_TYPE = """
        INSERT INTO activity_session_type (activity_id, sport, session_type, rule, features,
                                           thresholds, window_first_day, window_last_day,
                                           window_sessions, classifier_version, classified_at,
                                           override_type, overridden_at)
        VALUES ('a-1', 'running', 'easy', 'below_usual_effort',
                '{"intensity": "speed", "moving_s": 3540.0, "note": "\u017c\u00f3\u0142w"}',
                '{"fast": 3.1, "hr_fast": 152.0}', DATE '2026-09-22', DATE '2026-12-19', 14, 1,
                TIMESTAMPTZ '2026-12-20 07:30:00+00', 'long',
                TIMESTAMPTZ '2026-12-20 08:00:00+00')
        """


#: A set and a length, which arrived in schema version 4. The set's `watch_category` is a list
#: with a gap in it, the one column type no earlier table has, so a backup or an export that
#: mishandles a list or a NULL inside one is caught here; the athlete's own label and load sit
#: beside the watch's, as they do on a real set.
SETS_AND_LENGTHS = (
    """
        UPDATE activity SET pool_length_m = 22.86, pool_length_unit = 'statute',
                            num_lengths = 10, total_reps = 77
        WHERE activity_id = 'a-1'
        """,
    """
        INSERT INTO activity_set (activity_id, set_index, set_type, start_time, duration_s,
                                  repetitions, weight_kg, watch_category,
                                  watch_category_subtype, exercise_label, load_kg, excluded,
                                  edited_at)
        VALUES ('a-1', 0, 'active', TIMESTAMPTZ '2026-12-20 06:25:00+00', 35.0, 18, NULL,
                ['unknown', 'curl', NULL], [2, NULL, NULL], 'Przysiad "ze sztangą"', 40.0, false,
                TIMESTAMPTZ '2026-12-20 08:00:00+00')
        """,
    """
        INSERT INTO activity_length (activity_id, length_index, length_type, start_time,
                                     duration_s, strokes, swim_stroke, cadence_spm, swolf,
                                     excluded)
        VALUES ('a-1', 0, 'active', TIMESTAMPTZ '2026-12-20 06:25:00+00', 64.853, 33,
                'freestyle', 31.0, 97.853, false)
        """,
)


#: A privacy key that is the same in every run, in place of the one the database was made with,
#: so a route drawn from the sample is the same too.
ONE_PRIVACY_KEY = (
    "INSERT INTO privacy_key (id, key, created_at) "
    "VALUES (1, unhex(sha256('open-garmin-insights sample key')), "
    "TIMESTAMPTZ '2026-12-20 06:00:00+00') "
    "ON CONFLICT (id) DO UPDATE SET key = excluded.key, created_at = excluded.created_at"
)


#: A fast, which arrived in schema version 6: ended, across the night the clocks went back, so
#: its duration is an hour longer than the wall clock says, with a goal and a note that needs
#: quoting. Its key is given, so a restore has a sequence to move past it.
ONE_FAST = (
    "INSERT INTO fast (fast_id, started_at, ended_at, goal_hours, note) "
    "VALUES (1, TIMESTAMPTZ '2026-10-24 18:00:00+00', TIMESTAMPTZ '2026-10-25 11:00:00+00', "
    "16.0, 'Post \"do południa\", bez kawy')"
)


def seed_one_row_in_every_table(database: Database) -> int:
    """Fill every table of an already-migrated database. Returns the schema version.

    A database held at an older schema version lacks the tables that came later, so each of
    those is filled only when the schema has it; everything else is the same at every version.
    """
    for statement in ONE_ROW_IN_EVERY_TABLE:
        database.execute(statement)
    if database.schema_version() >= 2:
        database.execute(ONE_ROW_IN_THE_CATALOGUE)
    if database.schema_version() >= 3:
        database.execute(ONE_SESSION_TYPE)
    if database.schema_version() >= 4:
        for statement in SETS_AND_LENGTHS:
            database.execute(statement)
    if database.schema_version() >= 5:
        database.execute(ONE_PRIVACY_KEY)
    if database.schema_version() >= 6:
        database.execute(ONE_FAST)
    return database.schema_version()


def database_with_a_little_of_everything(language: str = "pl") -> Database:
    """An in-memory database, migrated and seeded."""
    database = initialise(None, language=language)  # type: ignore[arg-type]
    seed_one_row_in_every_table(database)
    return database
