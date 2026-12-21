*** Settings ***
Documentation       The FIT importer: what it reads out of a file, what it refuses, and what it
...                 must never store.
...
...                 Every fixture here is built in memory by `fit_fixtures`, with the Garmin
...                 SDK's own encoder. No FIT file is committed: the only real ones available
...                 carry the author's GPS positions and the watch's serial number, so the
...                 repository refuses them and a test that needed one could not be run by
...                 anybody else.

Library             OgiFitImport
Library             Collections
Library             String

Force Tags          fit

Test Setup          Open Importer Database
Test Teardown       Close Importer Database


*** Variables ***
# The fixture's own constants, repeated here so a test reads as a statement about a value rather
# than as a reference into Python.
${SERIAL}           987654321
${LATITUDE}         23.5
${LONGITUDE}        12.25


*** Test Cases ***
# --------------------------------------------------------------------------
# What a file turns into
# --------------------------------------------------------------------------

An Activity File Becomes One Activity With Its Laps Zones And Records
    [Documentation]    The whole path in one test, so a break anywhere shows up even if the
    ...    narrower tests below are skipped.
    [Tags]    smoke
    Build Activity File    run.fit    records=5    laps=3
    ${outcome}=    Import File    run.fit    time_zone=Europe/Warsaw
    Should Be Equal    ${outcome}[result]    imported
    Should Not Be Equal    ${outcome}[activity_id]    ${None}
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    1
    Should Be Equal As Integers    ${counts}[activity_lap]    3
    Should Be Equal As Integers    ${counts}[activity_record]    5
    Should Be Equal As Integers    ${counts}[activity_hr_zone]    7

The Session Fields Land In The Columns That Name Them
    [Documentation]    Units are in the column names, so a field in the wrong column is a wrong
    ...    number rather than a visible fault.
    Build Activity File    run.fit
    ${parsed}=    Parse Activity File    run.fit    time_zone=Europe/Warsaw
    ${activity}=    Set Variable    ${parsed}[activity]
    Should Be Equal    ${activity}[sport]    running
    Should Be Equal    ${activity}[sub_sport]    generic
    Should Be Equal    ${activity}[name]    Bieg
    Should Be Equal As Numbers    ${activity}[distance_m]    8987.17
    Should Be Equal As Numbers    ${activity}[duration_s]    3723.854
    Should Be Equal As Integers    ${activity}[avg_hr_bpm]    141
    Should Be Equal As Integers    ${activity}[max_hr_bpm]    155
    Should Be Equal As Integers    ${activity}[kcal]    982
    Should Be Equal As Numbers    ${activity}[elevation_gain_m]    38
    Should Be Equal    ${activity}[source]    fit
    Should Be True    ${activity}[has_records]

A Session Without A Sport Is Called Unknown Rather Than Left Empty
    Build Activity File    run.fit    sport=${None}
    ${parsed}=    Parse Activity File    run.fit
    Should Be Equal    ${parsed}[activity][sport]    unknown

An Activity With No Records Says So
    [Documentation]    has_records drives whether the interface offers a chart at all, so it
    ...    must be false when there is nothing to draw.
    Build Activity File    bare.fit    records=0
    ${parsed}=    Parse Activity File    bare.fit
    Should Not Be True    ${parsed}[activity][has_records]
    Should Be Empty    ${parsed}[records]

# --------------------------------------------------------------------------
# FIT spells the same thing twice
# --------------------------------------------------------------------------

A Speed Beyond The Plain Field's Ceiling Survives
    [Documentation]    FIT's plain speed field is a scaled 16-bit integer and saturates at
    ...    65.535 m/s; enhanced_avg_speed exists for exactly that reason. Reading the plain
    ...    field first would cap a fast descent, or a GPS glitch, at a wrong but plausible
    ...    number. 70 m/s is above the ceiling, so only the enhanced field can carry it.
    Build Activity File    fast.fit    avg_speed_mps=70.0    use_enhanced_speed=${True}
    ${parsed}=    Parse Activity File    fast.fit
    Should Be Equal As Numbers    ${parsed}[activity][avg_speed_mps]    70.0

The Plain Speed Field Is Used When There Is No Enhanced One
    [Documentation]    An older file writes only the plain field; preferring the enhanced one
    ...    must not mean losing the value when it is absent. The SDK currently expands the plain
    ...    field into the enhanced one as it decodes, so today this passes through either path -
    ...    which is why the importer's own fallback has to stay, and why this test is here to
    ...    notice if the expansion ever stops.
    Build Activity File    old.fit    avg_speed_mps=3.2    use_enhanced_speed=${False}
    ${parsed}=    Parse Activity File    old.fit
    Should Be Equal As Numbers    ${parsed}[activity][avg_speed_mps]    3.2

Cadence Is The Whole Part Plus The Fraction FIT Stores Separately
    [Documentation]    FIT splits cadence in two. Reading only the whole part loses up to half a
    ...    step per minute, which is invisible and wrong.
    Build Activity File    run.fit    avg_cadence=83    avg_fractional_cadence=0.5
    ${parsed}=    Parse Activity File    run.fit
    Should Be Equal As Numbers    ${parsed}[activity][avg_cadence_rpm]    83.5

A Position Is Converted From Semicircles To Degrees
    [Documentation]    FIT stores a position as a 32-bit integer. Storing it unconverted would
    ...    put every activity at a latitude of several hundred million.
    Build Activity File    run.fit    records=1
    ${parsed}=    Parse Activity File    run.fit
    ${record}=    Set Variable    ${parsed}[records][0]
    Should Be Equal As Numbers    ${record}[latitude]    ${LATITUDE}    precision=4
    Should Be Equal As Numbers    ${record}[longitude]    ${LONGITUDE}    precision=4

An Activity Without GPS Has No Position Rather Than A Position Of Nought
    [Documentation]    A pool swim records no position. Nought is a real place in the Atlantic.
    Build Activity File    pool.fit    records=2    with_position=${False}
    ${parsed}=    Parse Activity File    pool.fit
    Should Be Equal    ${parsed}[records][0][latitude]    ${None}
    Should Be Equal    ${parsed}[records][0][longitude]    ${None}

# --------------------------------------------------------------------------
# The day an activity belongs to
# --------------------------------------------------------------------------

The Local Date Comes From The Device Offset Not From The UTC Clock
    [Documentation]    A late evening run in summer starts on the next day in UTC. Taking the
    ...    date from the UTC timestamp would file it under tomorrow.
    ...    22:30 local on 10 May at +2 h is 20:30 UTC, and a short run keeps it on the 10th.
    Build Activity File    evening.fit    start=${{ __import__('datetime').datetime(2026, 5, 10, 20, 30, tzinfo=__import__('datetime').UTC) }}
    ...    duration_s=1800    local_offset_h=2
    ${parsed}=    Parse Activity File    evening.fit    time_zone=UTC
    Should Be Equal    ${parsed}[activity][local_date]    2026-05-10
    Should Start With    ${parsed}[activity][start_time]    2026-05-10T20:30

An Activity Just Before Local Midnight Keeps The Day It Was Run On
    [Documentation]    23:30 local on 10 May at +2 h is 21:30 UTC on the 10th; the next test is
    ...    its mirror. Both are the case a naive implementation gets wrong.
    Build Activity File    late.fit    start=${{ __import__('datetime').datetime(2026, 5, 10, 21, 30, tzinfo=__import__('datetime').UTC) }}
    ...    duration_s=600    local_offset_h=2
    ${parsed}=    Parse Activity File    late.fit    time_zone=UTC
    Should Be Equal    ${parsed}[activity][local_date]    2026-05-10

An Activity Started After UTC Midnight Is Filed On The Previous Local Day
    [Documentation]    00:30 UTC on 11 May at an offset of -3 h is 21:30 local on the 10th.
    Build Activity File    west.fit    start=${{ __import__('datetime').datetime(2026, 5, 11, 0, 30, tzinfo=__import__('datetime').UTC) }}
    ...    duration_s=600    local_offset_h=-3
    ${parsed}=    Parse Activity File    west.fit    time_zone=UTC
    Should Be Equal    ${parsed}[activity][local_date]    2026-05-10

Without A Device Offset The Configured Time Zone Decides The Day
    [Documentation]    An external export may carry no activity message at all.
    Build Activity File    noactivity.fit    start=${{ __import__('datetime').datetime(2026, 5, 10, 22, 30, tzinfo=__import__('datetime').UTC) }}
    ...    duration_s=600    with_activity_message=${False}
    ${warsaw}=    Parse Activity File    noactivity.fit    time_zone=Europe/Warsaw
    Should Be Equal    ${warsaw}[activity][local_date]    2026-05-11
    ${utc}=    Parse Activity File    noactivity.fit    time_zone=UTC
    Should Be Equal    ${utc}[activity][local_date]    2026-05-10

An Unknown Time Zone Falls Back To UTC Instead Of Failing
    [Documentation]    A settings file can hold any string. An import must not die of one.
    Build Activity File    run.fit    with_activity_message=${False}
    ${parsed}=    Parse Activity File    run.fit    time_zone=Mars/Olympus_Mons
    Should Be Equal    ${parsed}[activity][local_date]    2026-05-10

An Impossible Device Offset Is Ignored Rather Than Believed
    [Documentation]    No place on earth is twenty hours from UTC, so such a value is a misread
    ...    field. Believing it would move the activity by most of a day.
    Build Activity File    absurd.fit    with_activity_message=${True}    local_offset_h=20
    ${parsed}=    Parse Activity File    absurd.fit    time_zone=UTC
    Should Be Equal    ${parsed}[activity][local_date]    2026-05-10

# --------------------------------------------------------------------------
# The recorded series
# --------------------------------------------------------------------------

Records Are Keyed By Seconds From The Start And Come Back In Order
    Build Activity File    run.fit    record_offsets_s=${{ [4.0, 0.0, 2.0, 1.0] }}
    ${parsed}=    Parse Activity File    run.fit
    ${elapsed}=    Evaluate    [r["elapsed_s"] for r in $parsed["records"]]
    Should Be Equal    ${elapsed}    ${{ [0.0, 1.0, 2.0, 4.0] }}

A Record Stamped Before The Session Start Is Dropped
    [Documentation]    A negative elapsed time would sort before everything and draw a chart
    ...    that starts in the past.
    Build Activity File    run.fit    record_offsets_s=${{ [-5.0, 0.0, 1.0] }}
    ${parsed}=    Parse Activity File    run.fit
    Length Should Be    ${parsed}[records]    2
    Should Be Equal As Numbers    ${parsed}[records][0][elapsed_s]    0

Two Records In The Same Second Collapse To One
    [Documentation]    activity_record is keyed on (activity_id, elapsed_s), so a duplicate
    ...    second would fail the insert rather than merge.
    Build Activity File    run.fit    record_offsets_s=${{ [0.0, 1.0, 1.0, 2.0] }}
    ${outcome}=    Import File    run.fit
    Should Be Equal    ${outcome}[result]    imported
    ${records}=    Get Records    ${outcome}[activity_id]
    Length Should Be    ${records}    3
    # The fixture counts the heart rate up per record, so which row survived is readable: the
    # third record written is the second one stamped at 1 s, and 122 is its heart rate.
    Should Be Equal As Integers    ${records}[1][hr_bpm]    122

# --------------------------------------------------------------------------
# Heart-rate zones
# --------------------------------------------------------------------------

The Zones Come From The Session Row Not From A Lap
    [Documentation]    A real file carries one time_in_zone per lap as well as one for the
    ...    session. Taking whichever came first would report a single lap's zones as the whole
    ...    activity's, and the numbers would look plausible.
    Build Activity File    run.fit    laps=3
    ...    zone_times=${{ [11.0, 10.0, 137.0, 3492.8, 73.0, 0.0, 0.0] }}
    ...    lap_zone_times=${{ [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0] }}
    ${parsed}=    Parse Activity File    run.fit
    Length Should Be    ${parsed}[hr_zones]    7
    Should Be Equal As Numbers    ${parsed}[hr_zones][3][duration_s]    3492.8

Each Zone Takes Its Lower Bound From The One Below And The Top Zone Stays Open
    [Documentation]    The boundary list holds the highs. An off-by-one here shifts every zone.
    Build Activity File    run.fit
    ...    zone_times=${{ [5.0, 6.0, 7.0] }}    zone_boundaries=${{ [94, 113] }}
    ${parsed}=    Parse Activity File    run.fit
    ${zones}=    Set Variable    ${parsed}[hr_zones]
    Length Should Be    ${zones}    3
    Should Be Equal As Integers    ${zones}[0][lower_bpm]    0
    Should Be Equal As Integers    ${zones}[0][upper_bpm]    94
    Should Be Equal As Integers    ${zones}[1][lower_bpm]    94
    Should Be Equal As Integers    ${zones}[1][upper_bpm]    113
    Should Be Equal As Integers    ${zones}[2][lower_bpm]    113
    Should Be Equal    ${zones}[2][upper_bpm]    ${None}

An Activity With No Zone Message Has No Zones And Still Imports
    Build Activity File    nozones.fit    with_zones=${False}
    ${outcome}=    Import File    nozones.fit
    Should Be Equal    ${outcome}[result]    imported
    ${zones}=    Get Hr Zones    ${outcome}[activity_id]
    Should Be Empty    ${zones}

# --------------------------------------------------------------------------
# Laps
# --------------------------------------------------------------------------

Laps Keep The Order The File Gives Them
    Build Activity File    run.fit    laps=4
    ${outcome}=    Import File    run.fit
    ${laps}=    Get Laps    ${outcome}[activity_id]
    Length Should Be    ${laps}    4
    ${indexes}=    Evaluate    [row["lap_index"] for row in $laps]
    Should Be Equal    ${indexes}    ${{ [0, 1, 2, 3] }}

A Lap Without A Message Index Is Numbered By Its Position
    [Documentation]    message_index is optional. Without the fallback every lap would be
    ...    numbered None and the primary key would reject the second one.
    Build Activity File    run.fit    laps=3    lap_message_index=${False}
    ${outcome}=    Import File    run.fit
    ${laps}=    Get Laps    ${outcome}[activity_id]
    Length Should Be    ${laps}    3
    ${indexes}=    Evaluate    [row["lap_index"] for row in $laps]
    Should Be Equal    ${indexes}    ${{ [0, 1, 2] }}

A Lap Without A Start Time Is Still Imported
    Build Activity File    run.fit    laps=2    lap_start_time=${False}
    ${outcome}=    Import File    run.fit
    Should Be Equal    ${outcome}[result]    imported
    ${laps}=    Get Laps    ${outcome}[activity_id]
    Length Should Be    ${laps}    2
    Should Be Equal    ${laps}[0][start_time]    ${None}

# --------------------------------------------------------------------------
# Identity: the same recording must not arrive twice
# --------------------------------------------------------------------------

Importing The Same File Twice Imports It Once
    [Tags]    smoke
    Build Activity File    run.fit
    ${first}=    Import File    run.fit
    ${second}=    Import File    run.fit
    Should Be Equal    ${first}[result]    imported
    Should Be Equal    ${second}[result]    duplicate
    Should Be Equal    ${second}[activity_id]    ${first}[activity_id]
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    1

The Same Recording Under Another Name Is Still The Same Recording
    [Documentation]    People rename files. Identity comes from the FIT file id, not the name.
    Build Activity File    2026-05-10.fit
    Build Activity File    my-best-run.fit
    ${outcomes}=    Import Files    2026-05-10.fit    my-best-run.fit
    Should Be Equal    ${outcomes}[0][result]    imported
    Should Be Equal    ${outcomes}[1][result]    duplicate
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    1

Two Different Recordings Do Not Collide
    Build Activity File    one.fit    serial=111111111
    Build Activity File    two.fit    serial=222222222
    ${outcomes}=    Import Files    one.fit    two.fit
    Should Be Equal    ${outcomes}[0][result]    imported
    Should Be Equal    ${outcomes}[1][result]    imported
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    2

Without A File Id The Identity Falls Back To Start Time Sport And Duration
    [Documentation]    An export written by another tool may carry no serial. The activity must
    ...    still deduplicate, on what is left.
    Build Activity File    export.fit    serial=${None}
    ${parsed}=    Parse Activity File    export.fit
    Should Start With    ${parsed}[activity][dedupe_key]    start:
    Should Be Equal    ${parsed}[activity][fit_file_id]    ${None}
    ${first}=    Import File    export.fit
    ${second}=    Import File    export.fit
    Should Be Equal    ${first}[result]    imported
    Should Be Equal    ${second}[result]    duplicate

A File Id Without A Creation Time Also Falls Back
    [Documentation]    Both halves are needed; a serial alone does not identify a recording.
    Build Activity File    partial.fit    time_created=${None}
    ${parsed}=    Parse Activity File    partial.fit
    Should Start With    ${parsed}[activity][dedupe_key]    start:

Two Different Activities From The Same Watch Are Told Apart By The Fallback
    [Documentation]    Without a file id, only start time, sport and duration separate them.
    Build Activity File    morning.fit    serial=${None}
    ...    start=${{ __import__('datetime').datetime(2026, 5, 10, 6, 0, tzinfo=__import__('datetime').UTC) }}
    Build Activity File    evening.fit    serial=${None}
    ...    start=${{ __import__('datetime').datetime(2026, 5, 10, 18, 0, tzinfo=__import__('datetime').UTC) }}
    ${outcomes}=    Import Files    morning.fit    evening.fit
    Should Be Equal    ${outcomes}[0][result]    imported
    Should Be Equal    ${outcomes}[1][result]    imported

# --------------------------------------------------------------------------
# What must never reach the database
# --------------------------------------------------------------------------

The Watch Serial Number Is Stored Nowhere
    [Documentation]    The FIT file id contains the device serial, and the importer hashes it on
    ...    purpose. This searches every column of every table rather than the ones someone
    ...    thought of, so a new column cannot leak it unnoticed.
    [Tags]    smoke
    Build Activity File    run.fit    serial=${SERIAL}
    ${outcome}=    Import File    run.fit
    Should Be Equal    ${outcome}[result]    imported
    ${hits}=    Find Text In Database    ${SERIAL}
    Should Be Empty    ${hits}

The Stored File Id Is A Hash Rather Than The Id Itself
    Build Activity File    run.fit    serial=${SERIAL}
    ${parsed}=    Parse Activity File    run.fit
    Should Start With    ${parsed}[activity][fit_file_id]    fit:
    Should Not Contain    ${parsed}[activity][fit_file_id]    ${SERIAL}
    ${suffix}=    Remove String    ${parsed}[activity][fit_file_id]    fit:
    Length Should Be    ${suffix}    16

# --------------------------------------------------------------------------
# A re-import is the whole truth about an activity
# --------------------------------------------------------------------------

Re-Storing An Activity With Fewer Laps Leaves No Lap Behind
    [Documentation]    The children are deleted and written again rather than merged, so a lap
    ...    that has gone from the file must go from the database. A stale lap would be counted
    ...    in every total for ever. store() is called directly, because import_fit would see the
    ...    second write as a duplicate and never reach it.
    Build Activity File    long.fit    laps=5    records=6    with_zones=${True}
    ${first}=    Store Activity File    long.fit
    ${before}=    Get Row Counts
    Should Be Equal As Integers    ${before}[activity_lap]    5
    Should Be Equal As Integers    ${before}[activity_record]    6
    Build Activity File    long.fit    laps=2    records=3    with_zones=${False}
    ${second}=    Store Activity File    long.fit
    Should Be Equal    ${second}[activity_id]    ${first}[activity_id]
    ${after}=    Get Row Counts
    Should Be Equal As Integers    ${after}[activity]    1
    Should Be Equal As Integers    ${after}[activity_lap]    2
    Should Be Equal As Integers    ${after}[activity_record]    3
    Should Be Equal As Integers    ${after}[activity_hr_zone]    0

# --------------------------------------------------------------------------
# Files that are not activities
# --------------------------------------------------------------------------

A FIT File With No Session Is Unsupported Rather Than An Error
    [Documentation]    device.fit and the monitoring files sit beside the activities on the
    ...    watch. Finding one is normal, not a fault, and the batch must say so plainly.
    [Tags]    smoke
    Build Monitoring File    device.fit
    ${outcome}=    Import File    device.fit
    Should Be Equal    ${outcome}[result]    unsupported
    Should Be Equal    ${outcome}[detail]    not_an_activity_file
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    0

Something That Is Not A FIT File At All Is Unsupported
    Build Non Fit File    photo.fit
    ${outcome}=    Import File    photo.fit
    Should Be Equal    ${outcome}[result]    unsupported
    Should Be Equal    ${outcome}[detail]    not_a_fit_file

An Empty File Is Unsupported
    Build Empty File    empty.fit
    ${outcome}=    Import File    empty.fit
    Should Be Equal    ${outcome}[result]    unsupported

A Damaged File Is Reported Without Raising
    [Documentation]    Whether a half-written file decodes to nothing or throws inside the SDK,
    ...    the importer must come back with a result rather than an exception.
    Build Truncated File    cut.fit    keep=0.4
    ${outcome}=    Import File    cut.fit
    Should Be True    $outcome["result"] in ("unsupported", "error")
    ...    msg=a damaged file must be reported, not raised: got ${outcome}[result]
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    0

# --------------------------------------------------------------------------
# A batch
# --------------------------------------------------------------------------

One Bad File Does Not Cost The Rest Of The Batch
    [Documentation]    This is the point of the whole design: a folder off a watch holds
    ...    activities, a device file and whatever else, and the import must survive all of it.
    [Tags]    smoke
    Build Activity File    good-one.fit    serial=111111111
    Build Non Fit File    rubbish.fit
    Build Activity File    good-two.fit    serial=222222222
    Build Monitoring File    device.fit
    ${outcomes}=    Import Files    good-one.fit    rubbish.fit    good-two.fit    device.fit
    ${results}=    Evaluate    [o["result"] for o in $outcomes]
    Should Be Equal    ${results}    ${{ ["imported", "unsupported", "imported", "unsupported"] }}
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    2

Every File In A Batch Is Written To The Import Log
    [Documentation]    The Data screen shows this history, so a file that was quietly skipped
    ...    would be invisible to the user.
    Build Activity File    good.fit
    Build Non Fit File    bad.fit
    Import Files    good.fit    bad.fit
    ${log}=    Get Import Log
    Length Should Be    ${log}    2
    ${names}=    Evaluate    [row["filename"] for row in $log]
    Should Be Equal    ${names}    ${{ ["good.fit", "bad.fit"] }}
    ${results}=    Evaluate    [row["result"] for row in $log]
    Should Be Equal    ${results}    ${{ ["imported", "unsupported"] }}

# --------------------------------------------------------------------------
# Archives
# --------------------------------------------------------------------------

A Zip Of Activities Imports Every One Of Them
    [Tags]    smoke
    Build Activity File    a.fit    serial=111111111
    Build Activity File    b.fit    serial=222222222
    Build Zip File    export.zip    ${{ ["a.fit", "b.fit"] }}
    ${outcomes}=    Import Files    export.zip
    Length Should Be    ${outcomes}    2
    ${results}=    Evaluate    sorted(o["result"] for o in $outcomes)
    Should Be Equal    ${results}    ${{ ["imported", "imported"] }}

A Garmin Account Export Is Read Past Its Folders And Its JSON
    [Documentation]    The export holds directory entries and a pile of .json files beside the
    ...    activities. They are skipped silently; only a genuine non-FIT file is reported.
    Build Activity File    run.fit
    Build Text Entry    profile.json    {"user": "someone"}
    Build Text Entry    notes.txt    whatever
    Build Zip File    export.zip
    ...    ${{ ["DI_CONNECT/Activities/run.fit=run.fit", "DI_CONNECT/profile.json=profile.json", "DI_CONNECT/notes.txt=notes.txt"] }}
    ...    directories=${{ ["DI_CONNECT/", "DI_CONNECT/Activities/"] }}
    ${outcomes}=    Import Files    export.zip
    Length Should Be    ${outcomes}    1
    Should Be Equal    ${outcomes}[0][result]    imported
    Should Contain    ${outcomes}[0][filename]    DI_CONNECT/Activities/run.fit

A Zip Holding No FIT File Says So Instead Of Succeeding Silently
    Build Text Entry    readme.txt    nothing here
    Build Zip File    empty.zip    ${{ ["readme.txt"] }}
    ${outcomes}=    Import Files    empty.zip
    Length Should Be    ${outcomes}    1
    Should Be Equal    ${outcomes}[0][result]    unsupported

Something That Is Not An Archive Is An Error On That File Alone
    Build Broken Zip    broken.zip
    Build Activity File    good.fit
    ${outcomes}=    Import Files    broken.zip    good.fit
    Should Be Equal    ${outcomes}[0][result]    error
    Should Be Equal    ${outcomes}[1][result]    imported

An Archive Named In Capitals Is Still An Archive
    [Documentation]    Windows hands over a .ZIP. Matching only lower case would try to parse the
    ...    archive as a FIT file and report a useless error.
    Build Activity File    run.fit
    Build Zip File    EXPORT.ZIP    ${{ ["run.fit"] }}
    ${outcomes}=    Import Files    EXPORT.ZIP
    Length Should Be    ${outcomes}    1
    Should Be Equal    ${outcomes}[0][result]    imported

A Bad File Inside An Archive Does Not Cost The Good Ones
    Build Activity File    good.fit
    Build Non Fit File    bad.fit
    Build Zip File    mixed.zip    ${{ ["good.fit", "bad.fit"] }}
    ${outcomes}=    Import Files    mixed.zip
    Length Should Be    ${outcomes}    2
    ${results}=    Evaluate    sorted(o["result"] for o in $outcomes)
    Should Be Equal    ${results}    ${{ ["imported", "unsupported"] }}

# --------------------------------------------------------------------------
# A file the database itself refuses
# --------------------------------------------------------------------------

A Lap Keeps Its Own Number Even When That Number Is Zero
    [Documentation]    lap_index is half the primary key of activity_lap, and it comes from the
    ...    lap's own message_index. A file whose lap messages are not in index order is unusual
    ...    but legal, and treating a legitimate index of 0 as a missing one gives two laps the
    ...    same number.
    Build Activity File    run.fit    lap_message_indexes=${{ [1, 0] }}
    ${outcome}=    Import File    run.fit
    Should Be Equal    ${outcome}[result]    imported
    ${laps}=    Get Laps    ${outcome}[activity_id]
    ${indexes}=    Evaluate    sorted(lap["lap_index"] for lap in $laps)
    Should Be Equal    ${indexes}    ${{ [0, 1] }}

A File Whose Laps Collide Is Reported As An Error Rather Than Raising
    [Documentation]    import_fit promises never to raise: the result is the report. A file the
    ...    database refuses must therefore come back as an error row, not as an exception, or a
    ...    single odd file takes the whole upload with it.
    [Tags]    smoke
    Build Activity File    broken.fit    lap_message_indexes=${{ [1, 1] }}
    ${outcome}=    Import File    broken.fit
    Should Be Equal    ${outcome}[result]    error
    Should Be Equal    ${outcome}[activity_id]    ${None}
    Should Contain    ${outcome}[detail]    ConstraintException

An Unstorable File Does Not Cost The Rest Of The Batch
    [Documentation]    The file that cannot be stored sits first on purpose: everything after it
    ...    in the batch has to be imported anyway.
    [Tags]    smoke
    Build Activity File    broken.fit    lap_message_indexes=${{ [1, 1] }}    serial=111111111
    Build Activity File    good.fit    serial=222222222
    ${outcomes}=    Import Files    broken.fit    good.fit
    ${results}=    Evaluate    [o["result"] for o in $outcomes]
    Should Be Equal    ${results}    ${{ ["error", "imported"] }}
    Should Be Equal As Integers    ${{ len($outcomes) }}    2
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    1

A File The Database Refuses Is Still Written To The Import History
    [Documentation]    The Data screen's history is the only place a user can see why a file
    ...    produced nothing, so the grade that never reaches it is the one they most need.
    Build Activity File    broken.fit    lap_message_indexes=${{ [1, 1] }}
    Import File    broken.fit
    ${log}=    Get Import Log
    Length Should Be    ${log}    1
    Should Be Equal    ${log}[0][result]    error
    Should Be Equal    ${log}[0][filename]    broken.fit

A File The Database Refuses Leaves Nothing Of Itself Behind
    [Documentation]    store() writes the summary row first and the children after, all in one
    ...    transaction. If the children fail, the half-written activity must go with them, or the
    ...    activities list would show a session with no laps and no series and no way to fix it.
    Build Activity File    broken.fit    lap_message_indexes=${{ [1, 1] }}
    ${outcome}=    Import File    broken.fit
    Should Be Equal    ${outcome}[result]    error
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    0
    Should Be Equal As Integers    ${counts}[activity_lap]    0
    Should Be Equal As Integers    ${counts}[activity_record]    0
    Should Be Equal As Integers    ${counts}[activity_hr_zone]    0

A Good File Imported After A Refused One Keeps All Of Its Own Children
    [Documentation]    The rollback must undo the refused activity and nothing else.
    Build Activity File    broken.fit    lap_message_indexes=${{ [1, 1] }}    serial=111111111
    Build Activity File    good.fit    serial=222222222    records=4    laps=2
    ${outcomes}=    Import Files    broken.fit    good.fit
    Should Be Equal    ${outcomes}[1][result]    imported
    ${laps}=    Get Laps    ${outcomes}[1][activity_id]
    Length Should Be    ${laps}    2
    ${records}=    Get Records    ${outcomes}[1][activity_id]
    Length Should Be    ${records}    4
    ${zones}=    Get Hr Zones    ${outcomes}[1][activity_id]
    Length Should Be    ${zones}    7

Every Outcome An Archive Reports Reaches The Import History
    [Documentation]    A member that is not a FIT file is reported to the browser but was not
    ...    logged, so an export of mixed formats produced a result list the history could not
    ...    account for.
    Build Activity File    ride.fit
    Build Text Entry    route.gpx
    Build Zip File    export.zip    ${{ ["ride.fit", "route.gpx"] }}
    ${outcomes}=    Import Files    export.zip
    ${results}=    Evaluate    sorted(o["result"] for o in $outcomes)
    Should Be Equal    ${results}    ${{ ["imported", "unsupported"] }}
    ${log}=    Get Import Log
    Length Should Be    ${log}    2
    ${logged}=    Evaluate    sorted(row["result"] for row in $log)
    Should Be Equal    ${logged}    ${{ ["imported", "unsupported"] }}

# --------------------------------------------------------------------------
# Elapsed time and moving time are two different numbers
# --------------------------------------------------------------------------

Elapsed Time And Moving Time Land In Their Own Columns
    [Documentation]    The two are read one line apart with deliberately different fallbacks, and
    ...    every efficiency and pace figure divides by moving time, so a swap would move all of
    ...    them while both columns still looked plausible.
    Build Activity File    run.fit    duration_s=${3600.0}
    ...    extra_session=${{ {"total_timer_time": 3300.0} }}
    ${parsed}=    Parse Activity File    run.fit
    Should Be Equal As Numbers    ${parsed}[activity][duration_s]    3600.0
    Should Be Equal As Numbers    ${parsed}[activity][moving_duration_s]    3300.0

An Activity Without A Moving Time Reports None Rather Than Guessing One
    [Documentation]    Only elapsed time falls back. A null moving time is how the database says
    ...    "not recorded", and a fallback would report an hour's walk with twenty minutes of
    ...    pauses as an hour of movement.
    Build Activity File    run.fit    duration_s=${3600.0}
    ...    extra_session=${{ {"total_timer_time": None} }}
    ${parsed}=    Parse Activity File    run.fit
    Should Be Equal As Numbers    ${parsed}[activity][duration_s]    3600.0
    Should Be Equal    ${parsed}[activity][moving_duration_s]    ${None}

# --------------------------------------------------------------------------
# Identity, continued: what the fallback key is made of
# --------------------------------------------------------------------------

The Fallback Identity Is Built From Moving Time Not From Elapsed Time
    [Documentation]    Two recordings of the same stretch, one paused and one not, are not the
    ...    same recording. The fallback reads timer time first, so the elapsed figures may differ.
    Build Activity File    one.fit    serial=${None}    duration_s=${3600.0}
    ...    extra_session=${{ {"total_timer_time": 3300.0} }}
    Build Activity File    two.fit    serial=${None}    duration_s=${4000.0}
    ...    extra_session=${{ {"total_timer_time": 3300.0} }}
    ${outcomes}=    Import Files    one.fit    two.fit
    ${results}=    Evaluate    [o["result"] for o in $outcomes]
    Should Be Equal    ${results}    ${{ ["imported", "duplicate"] }}

The Fallback Identity Rounds The Duration To Whole Seconds
    [Documentation]    A re-encoded copy of one recording can differ in the last decimal. A whole
    ...    second apart is a different recording; four tenths is the same one.
    Build Activity File    exact.fit    serial=${None}
    ...    extra_session=${{ {"total_timer_time": 3600.0} }}
    Build Activity File    near.fit    serial=${None}
    ...    extra_session=${{ {"total_timer_time": 3600.4} }}
    Build Activity File    later.fit    serial=${None}
    ...    extra_session=${{ {"total_timer_time": 3601.0} }}
    ${outcomes}=    Import Files    exact.fit    near.fit    later.fit
    ${results}=    Evaluate    [o["result"] for o in $outcomes]
    Should Be Equal    ${results}    ${{ ["imported", "duplicate", "imported"] }}

Two Sports Starting At The Same Instant Are Two Activities
    [Documentation]    A brick session writes two files that start together. Sport is part of the
    ...    fallback key, so they must not collapse into one.
    Build Activity File    run.fit    serial=${None}    sport=running
    Build Activity File    paddle.fit    serial=${None}    sport=kayaking
    ${outcomes}=    Import Files    run.fit    paddle.fit
    ${results}=    Evaluate    [o["result"] for o in $outcomes]
    Should Be Equal    ${results}    ${{ ["imported", "imported"] }}

The Same Recording Twice In One Archive Is Imported Once
    [Documentation]    A Garmin export can hold the same activity under two paths. Deduplication
    ...    has to work inside one archive, not only against what is already in the database.
    Build Activity File    ride.fit
    Build Zip File    export.zip    ${{ ["Activity/ride.fit=ride.fit", "backup/ride.fit=ride.fit"] }}
    ${outcomes}=    Import Files    export.zip
    ${results}=    Evaluate    [o["result"] for o in $outcomes]
    Should Be Equal    ${results}    ${{ ["imported", "duplicate"] }}
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    1

The Time Zone Changes The Day An Activity Is Filed Under But Never Its Identity
    [Documentation]    Identity is the recording; the local day is a reading of it. Changing the
    ...    setting must not make an activity arrive a second time.
    Build Activity File    run.fit    with_activity_message=${False}
    ...    start=${{ __import__("datetime").datetime(2026, 5, 10, 23, 30, tzinfo=__import__("datetime").UTC) }}
    ${first}=    Import File    run.fit    time_zone=UTC
    Should Be Equal    ${first}[result]    imported
    ${second}=    Import File    run.fit    time_zone=Pacific/Auckland
    Should Be Equal    ${second}[result]    duplicate
    Should Be Equal    ${second}[activity_id]    ${first}[activity_id]

# --------------------------------------------------------------------------
# Time, continued
# --------------------------------------------------------------------------

A Device Offset That Is Not A Whole Hour Keeps Its Minutes
    [Documentation]    Nepal is +5:45 and India +5:30. Rounding the offset to the hour would
    ...    move an evening activity in Kathmandu onto the wrong day.
    Build Activity File    run.fit    local_offset_h=${5.75}
    ...    start=${{ __import__("datetime").datetime(2026, 5, 10, 18, 20, tzinfo=__import__("datetime").UTC) }}
    ...    duration_s=${600.0}
    ${parsed}=    Parse Activity File    run.fit
    Should Be Equal    ${parsed}[activity][local_date]    2026-05-11

The Configured Time Zone Follows Daylight Saving
    [Documentation]    Without the device's own offset the setting decides, and the setting is a
    ...    zone, not a fixed number of hours: Warsaw is +1 in winter and +2 in summer.
    Build Activity File    summer.fit    with_activity_message=${False}
    ...    start=${{ __import__("datetime").datetime(2026, 7, 10, 22, 30, tzinfo=__import__("datetime").UTC) }}
    Build Activity File    winter.fit    with_activity_message=${False}    serial=222222222
    ...    start=${{ __import__("datetime").datetime(2026, 1, 10, 22, 30, tzinfo=__import__("datetime").UTC) }}
    ${summer}=    Parse Activity File    summer.fit    time_zone=Europe/Warsaw
    ${winter}=    Parse Activity File    winter.fit    time_zone=Europe/Warsaw
    Should Be Equal    ${summer}[activity][local_date]    2026-07-11
    Should Be Equal    ${winter}[activity][local_date]    2026-01-10

Elapsed Seconds Count From The Session Start Even When The First Record Is Later
    [Documentation]    A watch can start recording after the session begins. The series is keyed
    ...    on the distance from the session start, not from the first sample.
    Build Activity File    run.fit    record_offsets_s=${{ [10.0, 11.0, 12.0] }}
    ${outcome}=    Import File    run.fit
    ${records}=    Get Records    ${outcome}[activity_id]
    ${elapsed}=    Evaluate    [record["elapsed_s"] for record in $records]
    Should Be Equal    ${elapsed}    ${{ [10.0, 11.0, 12.0] }}

# --------------------------------------------------------------------------
# Zones, continued
# --------------------------------------------------------------------------

Zone Bounds Never Go Backwards When The File Gives Too Few Boundaries
    [Documentation]    The ramp the interface paints and the classifier that reads "the highest
    ...    zone held" both assume the ladder only climbs. A file with more zone durations than
    ...    boundaries must not drop a zone's lower bound back to nought.
    Build Activity File    run.fit    zone_boundaries=${{ [94, 113, 132, 153] }}
    ${outcome}=    Import File    run.fit
    ${zones}=    Get Hr Zones    ${outcome}[activity_id]
    Length Should Be    ${zones}    7
    ${lowers}=    Evaluate    [zone["lower_bpm"] for zone in $zones]
    Should Be Equal    ${lowers}    ${{ sorted($lowers) }}
    Should Be Equal As Integers    ${zones}[4][lower_bpm]    153
    Should Be Equal As Integers    ${zones}[6][lower_bpm]    153

A Ride With Power Zones But No Heart-Rate Zones Imports Without Zones
    [Documentation]    A power meter and no heart-rate strap is an ordinary cycling file. It has
    ...    a time_in_zone message, just not the one this table is about.
    Build Activity File    ride.fit    sport=cycling    zone_field=time_in_power_zone
    ${outcome}=    Import File    ride.fit
    Should Be Equal    ${outcome}[result]    imported
    ${zones}=    Get Hr Zones    ${outcome}[activity_id]
    Should Be Empty    ${zones}

Re-Storing An Activity Replaces Its Zones And Its Records As Well As Its Laps
    [Documentation]    A re-import is the whole truth about an activity. The laps are covered
    ...    above; zones and records hang off the same delete.
    Build Activity File    full.fit    records=5    laps=3
    ${stored}=    Store Activity File    full.fit
    ${zones}=    Get Hr Zones    ${stored}[activity_id]
    Length Should Be    ${zones}    7
    Build Activity File    thin.fit    records=2    laps=1    with_zones=${False}
    Store Activity File    thin.fit
    ${zones}=    Get Hr Zones    ${stored}[activity_id]
    Should Be Empty    ${zones}
    ${records}=    Get Records    ${stored}[activity_id]
    Length Should Be    ${records}    2
    ${counts}=    Get Row Counts
    Should Be Equal As Integers    ${counts}[activity]    1
    Should Be Equal As Integers    ${counts}[activity_hr_zone]    0
