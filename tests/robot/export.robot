*** Settings ***
Documentation       The plain export: CSV and JSON that any program can open.
...
...                 It is not a backup and it is not a restore path, so what is checked here is
...                 that a stranger's tool can read the file and that it says, in the archive
...                 itself, what it is and is not. Every archive is read back through `zipfile`,
...                 `csv` and `json` rather than through the writer's own helpers: a round trip
...                 through one module proves nothing about whether anything else can open it.

Library             OgiExport
Library             OgiSecrets
Library             Collections
Library             String
Library             OperatingSystem

Suite Setup         Load Developer Secrets
Test Setup          Open A Database With A Little Of Everything
Test Teardown       Close The Database


*** Variables ***
# Fixing the clock lets a test name the file it is about to write. The export stamps to the
# minute, so without this a test that runs across a minute boundary would look for the wrong one.
${AT}=                              2026-12-20T09:30:00+00:00

# A value no real row would hold, planted so that the scan for a secret can be seen working
# before it is trusted when it finds nothing.
${CANARY}=                          OGI-CANARY-6f2a1c-DO-NOT-SHIP

# Every numeric column in the schema that declares no unit, because it has none: identifiers,
# ordering positions, counts, and the scores the watch reports on a scale of its own. A column
# added by a later migration that *does* carry a unit will fail this test until it is either
# named with its unit or listed here on purpose. That is the point of enumerating them.
@{DELIBERATELY_UNITLESS}=
...                                 activity.training_load
...                                 activity.aerobic_te
...                                 activity.anaerobic_te
...                                 activity.num_lengths
...                                 activity.total_reps
...                                 activity_hr_zone.zone_index
...                                 activity_lap.lap_index
...                                 activity_length.length_index
...                                 activity_length.strokes
...                                 activity_length.swolf
...                                 activity_session_type.window_sessions
...                                 activity_session_type.classifier_version
...                                 activity_set.set_index
...                                 activity_set.repetitions
...                                 chart_layout.chart_layout_id
...                                 daily_summary.avg_stress
...                                 daily_summary.max_stress
...                                 daily_summary.body_battery_min
...                                 daily_summary.body_battery_max
...                                 fast.fast_id
...                                 food_item.food_item_id
...                                 food_log.food_log_id
...                                 food_log.meal_slot_id
...                                 food_log.food_item_id
...                                 food_log.recipe_id
...                                 import_log.import_log_id
...                                 meal_slot.meal_slot_id
...                                 meal_slot.position
...                                 nutrition_target.weekday
...                                 recipe.recipe_id
...                                 recipe.portions
...                                 recipe_ingredient.recipe_id
...                                 recipe_ingredient.position
...                                 recipe_ingredient.food_item_id
...                                 sleep.sleep_score
...                                 sleep.restless_count
...                                 water_log.water_log_id


*** Test Cases ***
Every Table In The Database Gets A File, And Nothing Else Does
    [Documentation]    One file per table plus README.txt, and no table left out or invented.
    [Tags]    smoke    export
    ${tables}=    Tables The Export Offers
    ${result}=    Export Everything As    csv
    ${names}=    Names In The Archive    ${result}[path]
    ${expected}=    Create List    README.txt
    FOR    ${table}    IN    @{tables}
        Append To List    ${expected}    ${table}.csv
    END
    Sort List    ${expected}
    Lists Should Be Equal    ${names}    ${expected}

The Migration Ledger Is Never Exported
    [Documentation]    schema_migration is the application's own bookkeeping, not the user's data.
    [Tags]    export
    ${tables}=    Tables The Export Offers
    Should Not Contain    ${tables}    schema_migration
    ${code}=    Exporting As Fails With    csv    schema_migration
    Should Be Equal    ${code}    no_such_table

The Open Food Facts Catalogue Is Never Exported
    [Documentation]    ADR 0018: 341 MB of somebody else's product catalogue is not the user's
    ...    data, and it would dwarf everything that is. The sample database holds a catalogue
    ...    row, so the table really has something in it to leave out.
    [Tags]    export    catalogue
    ${in_catalogue}=    Rows In Table    off_product
    Should Be Equal As Integers    ${in_catalogue}    1
    ${tables}=    Tables The Export Offers
    Should Not Contain    ${tables}    off_product
    ${code}=    Exporting As Fails With    csv    off_product
    Should Be Equal    ${code}    no_such_table
    ${result}=    Export Everything As    json
    ${names}=    Names In The Archive    ${result}[path]
    Should Not Contain    ${names}    off_product.json
    Should Not Contain    ${names}    off_product.jsonl

Each File Holds Exactly The Rows The Database Holds
    [Documentation]    Counted three ways: the database, the rows parsed out of the file, and the
    ...    figure README.txt prints. All three must agree, or the archive misreports itself.
    [Tags]    smoke    export
    ${result}=    Export Everything As    csv
    ${readme}=    Text Of    ${result}[path]    README.txt
    ${checked}=    Set Variable    ${0}
    FOR    ${table}    ${claimed}    IN    &{result}[tables]
        ${in_database}=    Rows In Table    ${table}
        Should Be Equal As Integers    ${claimed}    ${in_database}
        ...    msg=${table}: the export claims ${claimed} rows, the database holds ${in_database}
        ${parsed}=    Csv Rows Of    ${result}[path]    ${table}.csv
        ${length}=    Get Length    ${parsed}
        Should Be Equal As Integers    ${length}    ${in_database}
        ...    msg=${table}.csv holds ${length} rows, the database holds ${in_database}
        ${plural}=    Set Variable If    ${in_database} == 1    row    rows
        ${claim}=    Catenate    SEPARATOR=    ${table}.csv    ${SPACE * 2}—${SPACE * 2}
        ...    ${in_database}    ${SPACE}    ${plural}
        Should Contain    ${readme}    ${claim}
        ${checked}=    Evaluate    ${checked} + 1
    END
    Should Be True    ${checked} >= 18    only ${checked} tables were compared

Csv Headers Are The Schema's Columns, In The Schema's Order
    [Documentation]    Read with utf-8-sig, as README.txt tells a script to, so the mark is gone.
    [Tags]    smoke    export
    ${result}=    Export Everything As    csv
    ${checked}=    Set Variable    ${0}
    FOR    ${table}    ${_}    IN    &{result}[tables]
        ${declared}=    Columns Of Table    ${table}
        ${written}=    Csv Headers Of    ${result}[path]    ${table}.csv
        Lists Should Be Equal    ${written}    ${declared}    msg=${table}.csv
        ${checked}=    Evaluate    ${checked} + 1
    END
    Should Be True    ${checked} >= 18    only ${checked} tables were compared

Json Keys Are The Schema's Columns, For Every Table
    [Documentation]    A table with no rows exports as an empty array and has no keys at all, so
    ...    this can only be checked where there are rows. The seed therefore fills every table,
    ...    and the count below is asserted so the test cannot quietly compare nothing.
    [Tags]    export
    ${result}=    Export Everything As    json
    ${checked}=    Set Variable    ${0}
    FOR    ${table}    ${_}    IN    &{result}[tables]
        ${declared}=    Columns Of Table    ${table}
        ${rows}=    Json Rows Of    ${result}[path]    ${table}
        Should Not Be Empty    ${rows}    ${table}: the seed left it empty, so nothing was checked
        ${keys}=    Get Dictionary Keys    ${rows}[0]    sort_keys=${False}
        Lists Should Be Equal    ${keys}    ${declared}    msg=${table}
        ${checked}=    Evaluate    ${checked} + 1
    END
    Should Be True    ${checked} >= 18    only ${checked} tables were compared

A Byte Order Mark Begins Every Csv And No Json
    [Documentation]    Excel on Windows needs the mark to read Polish characters; a strict JSON
    ...    parser, json.load among them, refuses a document that starts with one.
    [Tags]    smoke    export
    ${csv}=    Export Everything As    csv
    FOR    ${name}    IN    @{csv}[files]
        ${marked}=    Member Starts With A Byte Order Mark    ${csv}[path]    ${name}
        Should Be True    ${marked}    ${name} has no byte-order mark
    END
    ${prose}=    Member Starts With A Byte Order Mark    ${csv}[path]    README.txt
    Should Not Be True    ${prose}    README.txt is prose; a mark would show up as stray characters
    ${json}=    Export Everything As    json
    FOR    ${name}    IN    @{json}[files]
        ${marked}=    Member Starts With A Byte Order Mark    ${json}[path]    ${name}
        Should Not Be True    ${marked}    ${name} begins with a mark, which breaks json.load
    END

Reading A Csv Without Utf 8 Sig Renames Its First Column
    [Documentation]    What the mark costs a careless script, pinned here because README.txt
    ...    promises this exact consequence and the promise has to stay true.
    [Tags]    export
    ${result}=    Export Everything As    csv    food_item
    ${mark}=    The Byte Order Mark
    ${naive}=    Csv Headers Read Naively    ${result}[path]    food_item.csv
    Should Be Equal    ${naive}[0]    ${mark}food_item_id
    ${careful}=    Csv Headers Of    ${result}[path]    food_item.csv
    Should Be Equal    ${careful}[0]    food_item_id

Every Json File Parses, And The Long Series Is Written A Line At A Time
    [Documentation]    A 200 000-element array has to be parsed whole before anything can be read
    ...    from it, so the time series is newline-delimited instead.
    [Tags]    smoke    export
    ${result}=    Export Everything As    json
    ${broken}=    Every Member Parses As Json    ${result}[path]
    Should Be Empty    ${broken}
    List Should Contain Value    ${result}[files]    activity_record.jsonl
    Should Not Contain Match    ${result}[files]    activity_record.json
    ${lines}=    Json Lines Of    ${result}[path]    activity_record.jsonl
    ${rows}=    Rows In Table    activity_record
    ${count}=    Get Length    ${lines}
    Should Be Equal As Integers    ${count}    ${rows}

Polish Text, A Quote And A Comma Survive The Round Trip
    [Documentation]    The encoding and the quoting, read back by the standard library.
    [Tags]    smoke    export
    ${csv}=    Export Everything As    csv    food_item
    ${rows}=    Csv Rows Of    ${csv}[path]    food_item.csv
    Should Be Equal    ${rows}[0][name]    Śniadanie "mistrzów", duże
    ${json}=    Export Everything As    json    food_item
    ${parsed}=    Json Rows Of    ${json}[path]    food_item
    Should Be Equal    ${parsed}[0][name]    Śniadanie "mistrzów", duże

A Missing Value Is An Empty Field In Csv And Null In Json
    [Documentation]    CSV cannot tell an empty string from a missing value; JSON can. Both are
    ...    stated in README.txt, and this is why neither format is a restore path.
    [Tags]    export
    ${csv}=    Export Everything As    csv    food_item
    ${rows}=    Csv Rows Of    ${csv}[path]    food_item.csv
    Should Be Equal    ${rows}[0][brand]    ${EMPTY}
    ${raw}=    Raw Bytes Of    ${csv}[path]    food_item.csv
    ${text}=    Decode Bytes    ${raw}    utf-8
    Should Contain    ${text}    ,,    an unquoted empty field is how a NULL is written
    ${json}=    Export Everything As    json    food_item
    ${parsed}=    Json Rows Of    ${json}[path]    food_item
    Should Be Equal    ${parsed}[0][brand]    ${None}

Readme Says The File Is Not Encrypted, Is Not A Backup, And Names The Gps
    [Documentation]    The warning travels with the file, in the archive, not only in a dialog
    ...    the user clicked through once.
    [Tags]    smoke    export
    ${result}=    Export Everything As    csv
    ${readme}=    Text Of    ${result}[path]    README.txt
    Should Contain    ${readme}    NOT ENCRYPTED
    Should Contain    ${readme}    NOT A BACKUP
    Should Contain    ${readme}    GPS
    Should Contain    ${readme}    front door
    Should Contain    ${readme}    .ogibackup
    Should Contain    ${readme}    utf-8-sig

Readme Declares A Unit For Every Numeric Column That Has One
    [Documentation]    Enumerated from information_schema, not spot-checked: the only columns
    ...    allowed to reach the file without a unit are the ones listed as having none.
    [Tags]    smoke    export
    ${unitless}=    Numeric Columns Without A Unit
    Lists Should Be Equal    ${unitless}    ${DELIBERATELY_UNITLESS}
    ...    msg=a numeric column changed: give it a unit in its name, or list it as unitless
    ${result}=    Export Everything As    csv
    ${readme}=    Text Of    ${result}[path]    README.txt
    Should Contain    ${readme}    kcal_100g: kilocalories per 100 grams
    Should Contain    ${readme}    latitude: degrees
    Should Contain    ${readme}    intensity_minutes_moderate: minutes
    Should Contain    ${readme}    kg: kilograms

A Planted Canary Is Found, So The Scan Is Known To Work
    [Documentation]    Nothing in the schema is a token, a key or a password, so a scan for a
    ...    secret would pass on an empty archive. It is shown finding something first.
    [Tags]    smoke    export    secrets
    Plant A Canary In The Database    ${CANARY}
    ${result}=    Export Everything As    csv    food_item
    ${found}=    Archive Contains Text    ${result}[path]    ${CANARY}
    Should Be True    ${found}    the scan cannot see a value that is certainly in the archive

No Developer Secret Reaches The Archive
    [Documentation]    The API key in the git-ignored .env must not appear in an exported file.
    ...    Skipped rather than passed when there is no key to look for.
    [Tags]    export    secrets
    ${configured}=    Secret Is Configured    OGI_GARMIN_API_KEY
    Skip If    not ${configured}    no OGI_GARMIN_API_KEY in .env, so there is nothing to look for
    ${result}=    Export Everything As    csv
    ${text}=    All Archive Text    ${result}[path]
    ${leaked}=    Secret Appears In Text    OGI_GARMIN_API_KEY    ${text}
    Should Not Be True    ${leaked}

The Schema Holds No Column That Could Carry A Secret
    [Documentation]    The export reads information_schema, so a migration adding a token column
    ...    would put it in the archive without anyone writing a line of export code.
    [Tags]    smoke    export    secrets
    ${suspect}=    Columns That Look Like A Secret
    Should Be Empty    ${suspect}
    ...    msg=exclude these from the export, or store them in the keyring instead

An Unknown Format, An Unknown Table And No Table At All Are All Refused
    [Documentation]    Codes, not sentences: the backend returns codes and the frontend owns the
    ...    wording, and an operating-system message differs between Linux and Windows.
    [Tags]    smoke    export
    ${code}=    Exporting As Fails With    parquet
    Should Be Equal    ${code}    unknown_format
    ${code}=    Exporting As Fails With    csv    no_such_table
    Should Be Equal    ${code}    no_such_table
    ${code}=    Exporting No Table At All Fails With    csv
    Should Be Equal    ${code}    no_tables_chosen

A Table Name That Is Not An Identifier Is Refused Before Any Sql Is Built
    [Documentation]    Names come from information_schema, never from a request, but SQL cannot
    ...    take an identifier as a parameter, so the name is checked before interpolation.
    [Tags]    smoke    export    security
    ${code}=    Exporting As Fails With    csv    activity"; DROP TABLE activity; --
    Should Be Equal    ${code}    no_such_table
    ${tables}=    Tables The Export Offers
    List Should Contain Value    ${tables}    activity

Two Exports In One Minute Do Not Overwrite Each Other
    [Documentation]    The stamp is to the minute. Without a counter the second export would
    ...    silently replace the first, and a one-table export would replace a whole archive.
    [Tags]    smoke    export
    ${first}=    Export Everything As    csv    at=${AT}
    ${second}=    Export Everything As    csv    at=${AT}
    Should Not Be Equal    ${first}[name]    ${second}[name]
    ${files}=    Files Beside The Export
    List Should Contain Value    ${files}    ${first}[name]
    List Should Contain Value    ${files}    ${second}[name]

A Single Table Names Itself In The File Name
    [Documentation]    The Data screen can export one table, and that file must not look like,
    ...    or overwrite, a full export made in the same minute.
    [Tags]    export
    ${whole}=    Export Everything As    csv    at=${AT}
    ${one}=    Export Everything As    csv    food_item    at=${AT}
    Should Contain    ${one}[name]    food_item
    Should Not Be Equal    ${whole}[name]    ${one}[name]
    ${names}=    Names In The Archive    ${one}[path]
    ${expected}=    Create List    README.txt    food_item.csv
    Lists Should Be Equal    ${names}    ${expected}

A Failed Export Says Why, And Its Own Cleanup Never Becomes The Failure
    [Documentation]    The archive is written to a temporary name and renamed into place, so a
    ...    reader — or a sync client watching the folder — never sees a half-written file.
    ...
    ...    What is driven here is a write that cannot start: a directory is planted where the
    ...    temporary file wants to go. That path matters because the error handler then tries to
    ...    remove a partial that is not a file, and before this was fixed the removal raised and
    ...    replaced the real reason with a raw IsADirectoryError. On Windows the same happens
    ...    whenever a sync client or an antivirus scanner still holds the file.
    ...
    ...    A rename that fails after a complete partial has been written cannot be driven here:
    ...    the export never reuses a name that is taken, so the target cannot be blocked in
    ...    advance, and a disk filling up mid-write is not something a suite can arrange. That
    ...    case rests on write-then-rename itself, not on a test.
    [Tags]    smoke    export
    ${good}=    Export Everything As    json    at=${AT}
    ${doomed}=    The Name The Next Export Will Take    csv    at=${AT}
    Block The Name    ${doomed}.partial
    ${code}=    Exporting As Fails With    csv    at=${AT}
    Should Be Equal    ${code}    write_failed
    ...    msg=a failed export must report write_failed, not leak the operating system's error
    ${after}=    Files Beside The Export
    FOR    ${name}    IN    @{after}
        Should Not End With    ${name}    .partial
    END
    List Should Contain Value    ${after}    ${good}[name]
    ...    msg=an archive written earlier was lost when a later export failed
    Should Not Contain Match    ${after}    ${doomed}

An Unwritable Destination Is Reported As Such
    [Documentation]    A file where the folder should be. Separate from a failed write: nothing
    ...    was attempted, so the message must not suggest a half-finished export.
    [Tags]    export
    ${code}=    Exporting Into A File Fails With    csv
    Should Be Equal    ${code}    destination_unwritable
