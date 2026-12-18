*** Settings ***
Documentation       The DuckDB schema, its migrations and the constraints that protect the data.

Library             OgiDatabase
Library             Collections

Test Teardown       Close Database


*** Variables ***
@{EXPECTED_TABLES}=
...                 activity
...                 activity_hr_zone
...                 activity_lap
...                 activity_record
...                 chart_layout
...                 daily_summary
...                 food_item
...                 food_log
...                 hrv
...                 import_log
...                 meal_slot
...                 nutrition_target
...                 recipe
...                 recipe_ingredient
...                 schema_migration
...                 sleep
...                 sync_state
...                 water_log
...                 weight


*** Test Cases ***
Migrations Build The Whole Schema From Scratch
    [Documentation]    A fresh database must end up with every table the application expects.
    [Tags]    smoke    migrations
    Open In Memory Database
    ${tables}=    List Tables
    Lists Should Be Equal    ${tables}    ${EXPECTED_TABLES}
    ...    msg=The applied schema does not match the tables the application expects

Migrating An Already Current Database Changes Nothing
    [Documentation]    Start-up runs migrate() every time, so a second run must be a no-op.
    [Tags]    smoke    migrations
    Open In Memory Database
    ${applied}=    Apply Migrations
    Should Be Empty    ${applied}    msg=A current database re-applied a migration

Recorded Schema Version Matches The Version This Build Declares
    [Tags]    smoke    migrations
    Open In Memory Database
    ${recorded}=    Get Schema Version
    ${declared}=    Get Expected Schema Version
    Should Be Equal As Integers    ${recorded}    ${declared}
    ...    msg=SCHEMA_VERSION was not bumped together with the migration files

An Empty Database Reports Version Zero Until It Is Migrated
    [Tags]    migrations
    Open Empty Database
    ${before}=    Get Schema Version
    Should Be Equal As Integers    ${before}    0
    ${applied}=    Apply Migrations
    ${versions}=    Get Available Migration Versions
    Lists Should Be Equal    ${applied}    ${versions}
    ...    msg=Migrating an empty database did not apply every available migration

Timestamps Are UTC Even On A Thread That Has Not Used The Database Before
    [Documentation]    A DuckDB cursor does not inherit the connection's time zone. Each
    ...    per-thread cursor must pin UTC itself, or a machine in another zone
    ...    writes local-looking timestamps.
    [Tags]    smoke    timezone
    Open In Memory Database
    ${main}=    Get Now Timezone
    Should Be Equal    ${main}    UTC
    ${other}=    Get Timezone From New Thread
    Should Be Equal    ${other}    UTC    msg=A new thread's cursor was not pinned to UTC

Meal Slots Are Seeded Once In The Chosen Language
    [Tags]    smoke    nutrition
    Open In Memory Database    pl
    ${rows}=    Run Query    SELECT name FROM meal_slot ORDER BY position
    ${names}=    Evaluate    [r["name"] for r in $rows]
    ${expected}=    Get Default Meal Slot Names    pl
    Lists Should Be Equal    ${names}    ${expected}
    ${again}=    Seed Meal Slots    pl
    Should Be Equal As Integers    ${again}    0    msg=Seeding ran a second time

Writes Are Idempotent
    [Documentation]    Sync re-reads the same days, so a repeated write must update, not duplicate.
    [Tags]    smoke    idempotency
    Open In Memory Database
    Run Statement
    ...    INSERT INTO daily_summary (day, steps, source) VALUES (DATE '2026-12-18', 1000, 'garmin')
    # One continuation line per argument: the whole statement has to stay on a single line.
    Run Statement    INSERT INTO daily_summary (day, steps, source) VALUES (DATE '2026-12-18', 2500, 'garmin') ON CONFLICT (day) DO UPDATE SET steps = excluded.steps
    ${count}=    Count Rows    daily_summary
    Should Be Equal As Integers    ${count}    1    msg=A repeated write inserted a second row
    ${rows}=    Run Query    SELECT steps FROM daily_summary WHERE day = DATE '2026-12-18'
    Should Be Equal As Integers    ${rows}[0][steps]    2500

A Food Entry Without A Stored Product Is Refused Unless It Is An Estimate
    [Documentation]    Hard constraint: the model never invents nutrition values. The database,
    ...    not only the prompt, refuses an entry whose energy came from nowhere.
    [Tags]    smoke    nutrition    constraints
    Open In Memory Database
    ${slot}=    Get First Meal Slot Id
    ${result}=    Statement Should Be Rejected
    ...    INSERT INTO food_log (day, meal_slot_id, name, grams, kcal) VALUES (DATE '2026-12-18', ${slot}, 'Pierogi', 250, 600)
    Should Be Equal    ${result}[rejected]    yes
    ...    msg=An entry with no product and no estimate flag was accepted

An Estimated Entry Must Carry A Written Basis
    [Tags]    smoke    nutrition    constraints
    Open In Memory Database
    ${slot}=    Get First Meal Slot Id
    ${result}=    Statement Should Be Rejected
    ...    INSERT INTO food_log (day, meal_slot_id, name, grams, kcal, estimated) VALUES (DATE '2026-12-18', ${slot}, 'Pierogi', 250, 600, true)
    Should Be Equal    ${result}[rejected]    yes
    ...    msg=An estimate was stored without saying what it was based on

An Estimate With A Basis Is Accepted And Stays Unconfirmed
    [Tags]    nutrition    constraints
    Open In Memory Database
    ${slot}=    Get First Meal Slot Id
    Run Statement
    ...    INSERT INTO food_log (day, meal_slot_id, name, grams, kcal, estimated, estimate_basis, confirmed) VALUES (DATE '2026-12-18', ${slot}, 'Pierogi ruskie', 250, 600, true, 'described as a large plate, about 10 pieces', false)
    ${rows}=    Run Query
    ...    SELECT estimated, confirmed, estimate_basis FROM food_log WHERE day = DATE '2026-12-18'
    Should Be True    ${rows}[0][estimated]
    Should Not Be True    ${rows}[0][confirmed]    msg=An estimate was stored as already confirmed
    Should Not Be Empty    ${rows}[0][estimate_basis]

An Entry Cannot Reference A Product And A Recipe At The Same Time
    [Tags]    nutrition    constraints
    Open In Memory Database
    ${slot}=    Get First Meal Slot Id
    ${food}=    Insert Minimal Food Item    Oats    370
    Run Statement    INSERT INTO recipe (name, portions) VALUES ('Porridge', 2)
    ${recipes}=    Run Query    SELECT recipe_id FROM recipe
    ${result}=    Statement Should Be Rejected
    ...    INSERT INTO food_log (day, meal_slot_id, food_item_id, recipe_id, name, grams, kcal) VALUES (DATE '2026-12-18', ${slot}, ${food}, ${recipes}[0][recipe_id], 'Both', 100, 370)
    Should Be Equal    ${result}[rejected]    yes
    ...    msg=An entry pointing at both a product and a recipe was accepted

Impossible Measurements Are Refused
    [Documentation]    A typo in a manual entry must not become a data point.
    [Tags]    constraints
    Open In Memory Database
    ${negative}=    Statement Should Be Rejected
    ...    INSERT INTO weight (day, source, kg) VALUES (DATE '2026-12-18', 'manual', -5)
    Should Be Equal    ${negative}[rejected]    yes
    ${unknown_source}=    Statement Should Be Rejected
    ...    INSERT INTO weight (day, source, kg) VALUES (DATE '2026-12-18', 'guess', 80)
    Should Be Equal    ${unknown_source}[rejected]    yes
    ${zero_grams}=    Statement Should Be Rejected
    ...    INSERT INTO water_log (day, ml) VALUES (DATE '2026-12-18', 0)
    Should Be Equal    ${zero_grams}[rejected]    yes

A Day Holds One Weight Reading Per Source
    [Tags]    idempotency
    Open In Memory Database
    Run Statement    INSERT INTO weight (day, source, kg) VALUES (DATE '2026-12-18', 'garmin', 80.2)
    Run Statement    INSERT INTO weight (day, source, kg) VALUES (DATE '2026-12-18', 'manual', 80.4)
    ${count}=    Count Rows    weight
    Should Be Equal As Integers    ${count}    2
    ${conflict}=    Statement Should Be Rejected
    ...    INSERT INTO weight (day, source, kg) VALUES (DATE '2026-12-18', 'garmin', 81.0)
    Should Be Equal    ${conflict}[rejected]    yes
    ...    msg=Two readings from the same source landed on the same day
