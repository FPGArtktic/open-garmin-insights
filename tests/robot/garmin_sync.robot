*** Settings ***
Documentation       Signing in to Garmin Connect and syncing from it, against a scripted account.
...
...                 Nothing here reaches the network: ``fake_garmin`` stands where
...                 ``garminconnect.Garmin`` would, raising the library's own exception classes,
...                 and the application builds it through the same factory it would build the
...                 real one with. The answers are shaped from the library's pydantic models,
...                 not recorded from Garmin. See docs/adr/0020-garmin-connect-sync.md.

Library             OgiGarmin
Library             Collections
Library             OperatingSystem

Force Tags          garmin

Test Setup          Start A Garmin Test
Test Teardown       End The Garmin Test


*** Variables ***
${TODAY}            2026-06-30
${YESTERDAY}        2026-06-29
${FIRST}            2026-04-02
${EMAIL}            athlete@example.org
${PASSWORD}         correct horse battery staple


*** Test Cases ***
A First Sync Goes Back The Whole Backfill, One Request Per Day
    [Documentation]    Ninety days, counting today, of each daily stream. Each stream's progress
    ...    stops at yesterday, because today's summary is still changing.
    [Tags]    smoke
    Signed In
    The Account Has Data From    ${FIRST}    ${TODAY}
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    ${None}
    Should Be Equal As Integers    ${run}[result][days][daily_summary]    90
    FOR    ${table}    IN    daily_summary    sleep    hrv
        ${rows}=    Rows In    ${table}
        Should Be Equal As Integers    ${rows}    90
    END
    ${asked}=    Days Asked For    get_user_summary
    Length Should Be    ${asked}    90
    Should Be Equal    ${asked}[0]    ${FIRST}
    Should Be Equal    ${asked}[-1]    ${TODAY}
    ${state}=    Sync State
    FOR    ${stream}    IN    activities    daily_summary    sleep    hrv
        Should Be Equal    ${state}[${stream}][through]    ${YESTERDAY}
    END
    Should Be Equal    ${state}[account][status]    ok

A Second Sync On The Same Day Asks Only For The Last Days, And Stores Nothing Twice
    [Documentation]    The three stored days before the newest are fetched again, and today:
    ...    last night's sleep and a watch that reached Garmin late both change them.
    Signed In
    The Account Has Data From    ${FIRST}    ${TODAY}
    Sync On    ${TODAY}
    ${before}=    Days Asked For    get_user_summary
    ${again}=    Sync On    ${TODAY}
    Should Be Equal    ${again}[code]    ${None}
    ${all}=    Days Asked For    get_user_summary
    ${second}=    Get Slice From List    ${all}    ${{ len($before) }}
    Should Be Equal    ${second}    ${{ ['2026-06-27', '2026-06-28', '2026-06-29', '2026-06-30'] }}
    ${rows}=    Rows In    daily_summary
    Should Be Equal As Integers    ${rows}    90
    ${state}=    Sync State
    Should Be Equal    ${state}[daily_summary][through]    ${YESTERDAY}

The Next Day Moves Every Stream On By One Day
    Signed In
    The Account Has Data From    ${FIRST}    2026-07-01
    Sync On    ${TODAY}
    Sync On    2026-07-01
    ${rows}=    Rows In    sleep
    Should Be Equal As Integers    ${rows}    91
    ${state}=    Sync State
    Should Be Equal    ${state}[sleep][through]    ${TODAY}

A Value Garmin Sends Is Stored As Sent, And One It Does Not Send Stays Empty
    [Documentation]    SpO2 and respiration are columns of ``daily_summary`` that the library's
    ...    ``DailyStats`` does not model, so they are never filled from a guess. The HRV status
    ...    is a code and is the one value changed on the way in: stored lower-case, which is
    ...    what the Recovery screen's labels are keyed on.
    Signed In
    The Account Has Data From    ${TODAY}    ${TODAY}
    Sync On    ${TODAY}    backfill_days=1
    ${row}=    Row For    daily_summary    ${TODAY}
    Should Be Equal As Integers    ${row}[steps]    8000
    Should Be Equal As Integers    ${row}[total_kcal]    2300
    Should Be Equal As Integers    ${row}[active_kcal]    600
    Should Be Equal As Integers    ${row}[resting_hr_bpm]    48
    Should Be Equal    ${row}[spo2_avg_pct]    ${None}
    Should Be Equal    ${row}[respiration_avg_brpm]    ${None}
    Should Be Equal    ${row}[source]    garmin
    ${hrv}=    Row For    hrv    ${TODAY}
    Should Be Equal As Numbers    ${hrv}[baseline_low_ms]    45.0
    Should Be Equal    ${hrv}[status]    balanced

A Night Is Placed By Its GMT Timestamps, Not The Local Ones
    [Documentation]    The library warns that the local timestamps can be offset twice; the
    ...    fake makes them two hours wrong, so reading them would show here.
    Signed In
    The Account Has Data From    ${TODAY}    ${TODAY}
    Sync On    ${TODAY}    backfill_days=1
    ${night}=    Night In Utc    ${TODAY}
    Should Be Equal    ${night}[start_time]    2026-06-29T23:00:00+00:00
    Should Be Equal    ${night}[end_time]    2026-06-30T06:00:00+00:00

A Day Without A Reading Writes No Row, And Is Not A Failure
    Signed In
    The Account Has Data From    ${FIRST}    ${TODAY}
    The Account Has No Hrv On    2026-06-15
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    ${None}
    ${rows}=    Rows In    hrv
    Should Be Equal As Integers    ${rows}    89
    ${row}=    Row For    hrv    2026-06-15
    Should Be Empty    ${row}

An Answer About Another Day Is Not Filed Under The Day Asked For
    Signed In
    The Account Has Data From    ${TODAY}    ${TODAY}
    The Answer For A Day Is About Another    ${TODAY}    2026-01-01
    Sync On    ${TODAY}    backfill_days=1
    ${row}=    Row For    daily_summary    ${TODAY}
    Should Be Empty    ${row}

Every Field Sync Reads Is One The Installed Library Models
    [Documentation]    The shapes are the library's, not measured. This holds the code to that:
    ...    a field name typed from memory would be missing from ``garminconnect.typed``.
    [Tags]    smoke
    ${missing}=    Fields Read That The Library Does Not Model
    Should Be Empty    ${missing}

Every Field A Mapper Reads Is Declared, So The Check Above Covers Them All
    ${undeclared}=    Fields The Mappers Read That Sync Does Not Declare
    Should Be Empty    ${undeclared}

A Synced Activity Goes Through The Upload Path, Marked As Garmin's
    [Tags]    smoke
    Signed In
    The Account Has An Activity    1001    ${YESTERDAY}    zip
    The Account Has An Activity    1002    ${TODAY}    fit
    ${run}=    Sync On    ${TODAY}    backfill_days=3
    Should Be Equal As Integers    ${run}[result][activities][imported]    2
    ${sources}=    Activity Sources
    Should Be Equal    ${sources}    ${{ ['garmin', 'garmin'] }}
    ${log}=    Garmin Log
    Should Be Equal    ${log}[0][filename]    garmin-1001.fit
    Should Be Equal    ${log}[0][result]    imported

An Activity Already Uploaded By Hand Is A Duplicate, Not A Second Copy
    Signed In
    The Account Has An Activity    1001    ${YESTERDAY}    zip
    ${file}=    The Fit File Of An Activity On    ${YESTERDAY}    1001
    ${by_hand}=    Upload By Hand    ${file}
    Should Be Equal    ${by_hand}    imported
    ${run}=    Sync On    ${TODAY}    backfill_days=3
    Should Be Equal As Integers    ${run}[result][activities][duplicate]    1
    ${rows}=    Rows In    activity
    Should Be Equal As Integers    ${rows}    1

An Activity Fetched Once Is Not Downloaded Again
    Signed In
    The Account Has An Activity    1001    ${TODAY}    zip
    Sync On    ${TODAY}    backfill_days=3
    ${again}=    Sync On    ${TODAY}    backfill_days=3
    Should Be Equal As Integers    ${again}[result][activities][skipped]    1
    ${downloads}=    Days Asked For    download_activity
    Length Should Be    ${downloads}    1

An Activity With No Original File Is One Unsupported Row, And The Run Goes On
    [Documentation]    One typed in on the website has no file to download. That is the
    ...    activity's outcome, not a failed run.
    Signed In
    The Account Has An Activity    1001    ${TODAY}    none
    The Account Has An Activity    1002    ${TODAY}    zip
    The Account Has Data From    ${TODAY}    ${TODAY}
    ${run}=    Sync On    ${TODAY}    backfill_days=1
    Should Be Equal    ${run}[code]    ${None}
    Should Be Equal As Integers    ${run}[result][activities][unsupported]    1
    Should Be Equal As Integers    ${run}[result][activities][imported]    1
    ${log}=    Garmin Log
    Should Be Equal    ${log}[0][detail]    garmin_no_original_file

A Rate Limit Part-Way Keeps Every Stored Day, And The Next Run Resumes From There
    [Documentation]    Committed per day: request 41 is the summary of day 40.
    Signed In
    The Account Has Data From    ${FIRST}    ${TODAY}
    Request Fails    41    rate
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    garmin_rate_limited
    ${stored}=    Rows In    daily_summary
    Should Be Equal As Integers    ${stored}    39
    ${state}=    Sync State
    Should Be Equal    ${state}[account][status]    rate_limited
    Should Be Equal    ${state}[account][cursor]    1
    ${before}=    Days Asked For    get_user_summary
    ${resumed}=    Sync On    ${TODAY}
    Should Be Equal    ${resumed}[code]    ${None}
    ${all}=    Days Asked For    get_user_summary
    ${second}=    Get Slice From List    ${all}    ${{ len($before) }}
    # Three stored days again, then onwards: never back to the start of the backfill.
    Should Be Equal    ${second}[0]    2026-05-08
    ${rows}=    Rows In    daily_summary
    Should Be Equal As Integers    ${rows}    90

Rate Limits Back Off, Doubling Each Time, Up To A Day
    Signed In
    FOR    ${times}    ${hours}    IN    1    1    2    2    3    4    4    8    5    16    6    24    7    24
        Request Fails    ${{ ${times} }}    rate
        ${run}=    Sync On    ${TODAY}
        Should Be Equal    ${run}[code]    garmin_rate_limited
        ${wait}=    Hours Until The Next Sync
        Should Be Equal As Numbers    ${wait}    ${hours}    msg=after ${times} rate limits
    END

A Refused Login Stops The Schedule Until The User Signs In Again
    [Documentation]    Retrying a token Garmin refused is how an account gets locked.
    Signed In
    The Account Rejects Its Tokens
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    garmin_auth_rejected
    ${due}=    Next Sync Due
    Should Be Equal    ${due}    ${None}
    ${requests}=    Data Requests
    Should Be Empty    ${requests}

A Connection Failure Waits For The Normal Interval
    Signed In
    Request Fails    1    network
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    garmin_unreachable
    ${state}=    Sync State
    Should Be Equal    ${state}[account][status]    unreachable
    ${wait}=    Hours Until The Next Sync    6
    Should Be Equal As Numbers    ${wait}    6

Without A Login Nothing Is Built And Nothing Is Asked
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    garmin_not_connected
    ${calls}=    Every Call
    Should Be Empty    ${calls}
    ${due}=    Next Sync Due    connected=${False}
    Should Be Equal    ${due}    ${None}

Signing In Without A Second Factor Stores The Tokens, Privately, And Keeps No Password
    [Tags]    smoke
    ${answer}=    Sign In    ${EMAIL}    ${PASSWORD}
    Should Be Equal    ${answer}[code]    ${None}
    Should Not Be True    ${answer}[second_factor]
    ${exists}=    The Token File Exists
    Should Be True    ${exists}
    ${private}=    The Token File Is Private
    Should Be True    ${private}
    ${held}=    Passwords Still Held
    Should Be Equal As Integers    ${held}    0

A Second Factor Is Asked For, And No Client Keeps The Password While It Waits
    [Documentation]    The library clears its copy only on its success path, so on this path
    ...    the application must. Measured against the fake, which keeps it as the library does.
    The Account Asks For A Second Factor    424242
    ${answer}=    Sign In    ${EMAIL}    ${PASSWORD}
    Should Be True    ${answer}[second_factor]
    ${held}=    Passwords Still Held
    Should Be Equal As Integers    ${held}    0
    ${exists}=    The Token File Exists
    Should Not Be True    ${exists}
    ${code}=    Send The Second Factor    424242
    Should Be Equal    ${code}    ${None}
    ${exists}=    The Token File Exists
    Should Be True    ${exists}

A Wrong Second Factor Ends The Sign-In
    The Account Asks For A Second Factor    424242
    Sign In    ${EMAIL}    ${PASSWORD}
    ${wrong}=    Send The Second Factor    000000
    Should Be Equal    ${wrong}    garmin_mfa_rejected
    ${late}=    Send The Second Factor    424242
    Should Be Equal    ${late}    garmin_mfa_expired
    ${exists}=    The Token File Exists
    Should Not Be True    ${exists}

A Second Factor Sent Too Late Is Refused
    The Account Asks For A Second Factor    424242
    Sign In    ${EMAIL}    ${PASSWORD}
    The Second Factor Has Expired
    ${code}=    Send The Second Factor    424242
    Should Be Equal    ${code}    garmin_mfa_expired

A Mistyped Password Leaves The Previous Login In Place
    Sign In    ${EMAIL}    ${PASSWORD}
    ${answer}=    Sign In    ${EMAIL}    not the password
    Should Be Equal    ${answer}[code]    garmin_auth_rejected
    ${exists}=    The Token File Exists
    Should Be True    ${exists}

The Password Is Written Nowhere
    [Tags]    smoke
    ${data}=    Get Environment Variable    OGI_DATA_DIR
    The Account Asks For A Second Factor    424242
    Sign In    ${EMAIL}    ${PASSWORD}
    Send The Second Factor    424242
    The Account Has Data From    ${TODAY}    ${TODAY}
    Sync On    ${TODAY}    backfill_days=1
    ${files}=    Files Holding    ${PASSWORD}    ${data}
    Should Be Empty    ${files}
    ${in_database}=    The Database Holds    ${PASSWORD}
    Should Not Be True    ${in_database}

Offline, Signing In Refuses Before Anything Is Built
    [Tags]    smoke    offline
    Offline Mode Is    ${True}
    ${answer}=    Sign In    ${EMAIL}    ${PASSWORD}
    Should Be Equal    ${answer}[code]    garmin_offline
    ${calls}=    Every Call
    Should Be Empty    ${calls}

Offline, A Waiting Second Factor Is Refused Before Anything Is Built
    [Tags]    offline
    The Account Asks For A Second Factor    424242
    Sign In    ${EMAIL}    ${PASSWORD}
    ${before}=    Every Call
    Offline Mode Is    ${True}
    ${code}=    Send The Second Factor    424242
    Should Be Equal    ${code}    garmin_offline
    ${after}=    Every Call
    Should Be Equal    ${after}    ${before}

Offline, A Sync Refuses Before Anything Is Built, And The Schedule Does Not Run
    [Tags]    smoke    offline
    Signed In
    ${before}=    Every Call
    Offline Mode Is    ${True}
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    garmin_offline
    ${after}=    Every Call
    Should Be Equal    ${after}    ${before}
    ${due}=    Next Sync Due    offline=${True}
    Should Be Equal    ${due}    ${None}

Switching Offline During A Sync Stops It Before The Next Request
    [Tags]    offline
    Signed In
    The Account Has Data From    ${FIRST}    ${TODAY}
    Offline Mode Switches On During Request    5
    ${run}=    Sync On    ${TODAY}
    Should Be Equal    ${run}[code]    garmin_offline
    # The listing and four days were asked for; the fifth request had already left.
    ${requests}=    Data Requests
    Length Should Be    ${requests}    5
    ${stored}=    Rows In    daily_summary
    Should Be Equal As Integers    ${stored}    4
    ${state}=    Sync State
    Dictionary Should Not Contain Key    ${state}    account

Cancelling A Sync Keeps What Was Stored And Says So
    Signed In
    The Account Has Data From    ${FIRST}    ${TODAY}
    ${job}=    Sync As A Job And Cancel After    ${TODAY}    5
    Should Be Equal    ${job}[state]    cancelled
    Should Be Equal    ${job}[code]    garmin_sync_cancelled
    ${stored}=    Rows In    daily_summary
    Should Be Equal As Integers    ${stored}    5
    ${state}=    Sync State
    Should Be Equal    ${state}[account][status]    cancelled

Logging Out Removes The Token File
    Signed In
    Log Out
    ${exists}=    The Token File Exists
    Should Not Be True    ${exists}


Offline Mode Refuses Before The Library Is Even Imported
    [Documentation]    The library talks through ``curl_cffi``, not ``http.py``, so the only
    ...    gate is not reaching it at all. Asked in a fresh interpreter, because this one has
    ...    imported the library long since.
    [Tags]    offline
    ${loaded}=    Modules Loaded By An Offline Build
    Should Be Equal    ${loaded}[code]    garmin_offline    msg=${loaded}
    Should Not Be True    ${loaded}[garminconnect]
    Should Not Be True    ${loaded}[curl_cffi]

The Probe Script Lists Field Names And Never A Value
    [Documentation]    ``scripts/probe_garmin.py`` is for checking the mappers against a real
    ...    account, so its output is meant to be pasted into an issue. It must hold the names
    ...    the sync reads and none of the account's numbers or times.
    ...    The weather of an activity is asked for too, because nothing describes it: its names
    ...    and types are listed, and its values are not.
    The Account Has Data From    2026-06-28    2026-06-30
    The Account Has An Activity    7001    2026-06-28
    The Activity Has Weather    7001
    Sign In    ${EMAIL}    ${PASSWORD}
    ${report}=    Run The Probe For    2026-06-29
    Should Contain    ${report}    DailyStats: 16 of 16 read names present
    Should Contain    ${report}    sleepStartTimestampGMT: int (epoch ms?)
    Should Contain    ${report}    HrvBaseline: 2 of 2 read names present
    Should Contain    ${report}    ActivityWeather (not read by the sync): 5 names
    Should Contain    ${report}    weatherTypeDTO: dict
    Should Contain    ${report}    windSpeed: float
    ${values}=    Values Of The Day In    ${report}    2026-06-29
    Should Be Empty    ${values}


*** Keywords ***
Signed In
    ${answer}=    Sign In    ${EMAIL}    ${PASSWORD}
    Should Be Equal    ${answer}[code]    ${None}
