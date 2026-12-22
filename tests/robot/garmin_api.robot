*** Settings ***
Documentation       The Garmin endpoints and the sync schedule, through the real application.
...
...                 The account is scripted (``fake_garmin``) and handed to the application through
...                 ``app.state.garmin_factory``; nothing reaches the network. Each test has a data
...                 directory of its own, so no token file outlives it. See
...                 docs/adr/0020-garmin-connect-sync.md.

Library             OgiGarminApi
Library             Collections
Library             OperatingSystem

Force Tags          garmin    api

Test Teardown       Close The Garmin Application


*** Variables ***
${EMAIL}            athlete@example.org
${PASSWORD}         correct horse battery staple


*** Test Cases ***
Before Any Login The Account Is Not Connected And Has Never Synced
    [Tags]    smoke
    Open The Garmin Application
    ${answer}=    Get Garmin
    Should Be Equal As Integers    ${answer}[status]    200
    Should Not Be True    ${answer}[body][connected]
    Should Be Equal    ${answer}[body][state]    never
    Should Be Equal    ${answer}[body][next_due]    ${None}
    Should Be Equal    ${answer}[body][job]    ${None}
    Length Should Be    ${answer}[body][streams]    4

Signing In Starts The First Sync At Once, And "Sync Now" Runs Another
    [Documentation]    The first sync is started by the sign-in request itself, so the status
    ...    read after it already shows the sync running: left to the schedule, a panel reading
    ...    a moment too early offered "Sync now" for a sync about to start.
    [Tags]    smoke
    Open The Garmin Application
    The Account Has Data For The Last    3
    ${signed}=    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Should Be Equal As Integers    ${signed}[status]    200
    Should Not Be True    ${signed}[body][second_factor]
    ${status}=    Get Garmin
    Should Not Be Equal    ${status}[body][job]    ${None}
    ${first}=    Wait For The Sync To End
    Should Be Equal    ${first}[state]    finished
    ${started}=    Post Garmin    /sync
    Should Be Equal As Integers    ${started}[status]    202
    Should Be Equal    ${started}[body][kind]    garmin_sync
    ${job}=    Wait For The Sync To End
    Should Be Equal    ${job}[state]    finished
    ${answer}=    Get Garmin
    Should Be True    ${answer}[body][connected]
    Should Be Equal    ${answer}[body][state]    ok
    Should Be Equal    ${answer}[body][job][state]    finished
    Should Not Be Equal    ${answer}[body][next_due]    ${None}

A Second Factor Is Asked For, A Wrong Code Ends The Sign-In, And A New One Succeeds
    Open The Garmin Application
    The Account Asks For A Second Factor    424242
    ${first}=    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Should Be True    ${first}[body][second_factor]
    ${waiting}=    Get Garmin
    Should Be True    ${waiting}[body][waiting_for_code]
    Should Not Be True    ${waiting}[body][connected]
    ${wrong}=    Send The Code Through The Api    ${first}[body][login]    000000
    Should Be Equal As Integers    ${wrong}[status]    401
    Should Be Equal    ${wrong}[body][code]    garmin_mfa_rejected
    ${late}=    Send The Code Through The Api    ${first}[body][login]    424242
    Should Be Equal As Integers    ${late}[status]    410
    Should Be Equal    ${late}[body][code]    garmin_mfa_expired
    ${again}=    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    ${right}=    Send The Code Through The Api    ${again}[body][login]    424242
    Should Be Equal As Integers    ${right}[status]    200
    ${answer}=    Get Garmin
    Should Be True    ${answer}[body][connected]
    Should Not Be True    ${answer}[body][waiting_for_code]

A Wrong Password Is Refused With A Code, And Says Nothing Else
    Open The Garmin Application
    ${answer}=    Sign In Through The Api    ${EMAIL}    not the password
    Should Be Equal As Integers    ${answer}[status]    401
    Should Be Equal    ${answer}[body]    ${{ {'code': 'garmin_auth_rejected'} }}

The Password Reaches No Answer, No Log Line And No File
    [Documentation]    Every log record of the run is collected, at DEBUG, the library's own
    ...    included. A missing field in the body is tried too: a validation error carries the
    ...    whole body as its ``input``, which is how a backup password once reached the log.
    [Tags]    smoke
    Open The Garmin Application
    The Account Asks For A Second Factor    424242
    ${first}=    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Should Not Contain    ${first}[text]    ${PASSWORD}
    ${right}=    Send The Code Through The Api    ${first}[body][login]    424242
    Should Not Contain    ${right}[text]    ${PASSWORD}
    ${invalid}=    Post Garmin    /login    ${{ {'password': $PASSWORD} }}
    Should Be Equal As Integers    ${invalid}[status]    422
    Should Not Contain    ${invalid}[text]    ${PASSWORD}
    ${status}=    Get Garmin
    Should Not Contain    ${status}[text]    ${PASSWORD}
    ${lines}=    Log Lines Holding    ${PASSWORD}
    Should Be Empty    ${lines}
    ${data}=    Get Environment Variable    OGI_DATA_DIR
    ${files}=    Files Holding    ${PASSWORD}    ${data}
    Should Be Empty    ${files}

The Tokens Are In Neither A Backup Nor The Plain Export
    Open The Garmin Application
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Wait For The Sync To End
    ${exists}=    The Token File Exists
    Should Be True    ${exists}
    ${archives}=    Write A Backup And An Export
    FOR    ${archive}    IN    @{archives}
        ${members}=    Archive Members Holding    ${archive}    garmin_tokens    fake-access
        Should Be Empty    ${members}    msg=${archive}
    END

Offline, Every Endpoint That Would Reach Garmin Refuses Before Anything Is Built
    [Tags]    smoke    offline
    Open The Garmin Application    offline=${True}
    ${signed}=    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Should Be Equal As Integers    ${signed}[status]    409
    Should Be Equal    ${signed}[body][code]    garmin_offline
    ${code}=    Send The Code Through The Api    anything    424242
    Should Be Equal As Integers    ${code}[status]    410
    ${sync}=    Post Garmin    /sync
    Should Be Equal As Integers    ${sync}[status]    409
    Should Be Equal    ${sync}[body][code]    garmin_offline
    ${calls}=    Every Call
    Should Be Empty    ${calls}
    ${answer}=    Get Garmin
    Should Be True    ${answer}[body][offline]
    Should Be Equal    ${answer}[body][next_due]    ${None}

Without A Login, "Sync Now" Is Refused As Not Connected
    Open The Garmin Application
    ${sync}=    Post Garmin    /sync
    Should Be Equal As Integers    ${sync}[status]    409
    Should Be Equal    ${sync}[body][code]    garmin_not_connected

A Sync Already Running Refuses A Second, And Cancelling It Says So
    Open The Garmin Application    hold=${True}
    The Account Has Data For The Last    10
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    ${held}=    Wait Until The Sync Is Held
    Should Be True    ${held}
    ${second}=    Post Garmin    /sync
    Should Be Equal As Integers    ${second}[status]    409
    Should Be Equal    ${second}[body][code]    job_running
    ${cancel}=    Post Garmin    /sync/cancel
    Should Be Equal As Integers    ${cancel}[status]    200
    Let The Sync Go
    ${job}=    Wait For The Sync To End
    Should Be Equal    ${job}[state]    cancelled
    Should Be Equal    ${job}[code]    garmin_sync_cancelled
    ${none}=    Post Garmin    /sync/cancel
    Should Be Equal As Integers    ${none}[status]    409
    Should Be Equal    ${none}[body][code]    no_sync_running

Switching Offline In Settings Stops A Running Sync At Its Next Request
    [Tags]    offline
    Open The Garmin Application    hold=${True}
    The Account Has Data For The Last    10
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Wait Until The Sync Is Held
    ${requests}=    Data Requests
    ${settings}=    Switch Offline Mode    ${True}
    Should Be Equal As Integers    ${settings}[status]    200
    Let The Sync Go
    ${job}=    Wait For The Sync To End
    Should Be Equal    ${job}[state]    failed
    Should Be Equal    ${job}[code]    garmin_offline
    ${after}=    Data Requests
    Should Be Equal    ${after}    ${requests}

A Refused Login Stops The Schedule, And Signing In Again Starts It
    Open The Garmin Application
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Wait For The Sync To End
    The Account Rejects Its Tokens
    Post Garmin    /sync
    ${job}=    Wait For The Sync To End
    Should Be Equal    ${job}[code]    garmin_auth_rejected
    ${refused}=    Get Garmin
    Should Be Equal    ${refused}[body][state]    auth_rejected
    Should Be Equal    ${refused}[body][next_due]    ${None}
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    ${again}=    Wait For The Sync To End
    Should Be Equal    ${again}[state]    finished
    ${status}=    Get Garmin
    Should Be Equal    ${status}[body][state]    ok
    Should Not Be Equal    ${status}[body][next_due]    ${None}

Logging Out Forgets The Tokens And Keeps Everything Imported
    Open The Garmin Application
    The Account Has Data For The Last    3
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    Wait For The Sync To End
    ${before}=    Rows In    daily_summary
    ${answer}=    Post Garmin    /logout
    Should Be Equal As Integers    ${answer}[status]    200
    Should Not Be True    ${answer}[body][connected]
    ${exists}=    The Token File Exists
    Should Not Be True    ${exists}
    ${after}=    Rows In    daily_summary
    Should Be Equal    ${after}    ${before}
    Should Be True    ${after} > 0

The Schedule Runs A Sync By Itself After Start-Up
    [Documentation]    Signed in by an earlier session: the tokens are on disk before the
    ...    application starts, and nobody clicks anything. The first wait is cut to a moment
    ...    here; the application waits twenty seconds after start-up, so a sync never stands
    ...    between the user and the first screen.
    Open The Garmin Application    first_delay_s=0.05    signed_in=${True}    days=3
    ${job}=    Wait For The Sync To End
    Should Not Be Equal    ${job}    ${None}
    Should Be Equal    ${job}[state]    finished
    ${answer}=    Get Garmin
    Should Be Equal    ${answer}[body][state]    ok

A Sign-In With The Schedule Free To Run Starts Exactly One Sync
    [Documentation]    Every other sign-in here holds the schedule off for an hour. A real one
    ...    happens long after the twenty-second floor, so the sign-in's own sync and the woken
    ...    schedule meet: the schedule must find the job running or the day just done, and run
    ...    nothing of its own. One listing of activities is one sync.
    Open The Garmin Application    first_delay_s=0.05
    The Account Has Data For The Last    3
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    ${job}=    Wait For The Sync To End
    Should Be Equal    ${job}[state]    finished
    Sleep    1s    reason=time for a woken schedule to start a second sync, if it were going to
    ${requests}=    Data Requests
    ${listings}=    Evaluate    $requests.count("get_activities_by_date")
    Should Be Equal As Integers    ${listings}    1    msg=${requests}

A Finished Sync Fills The Recovery Screen
    [Documentation]    What the sync writes is what the Recovery read side reads. Both were
    ...    built and tested on their own, the read side on rows seeded to its own liking, so
    ...    this is the test that says the milestone works. The HRV status arrives upper-case
    ...    from the account and must reach the screen as the code its labels are keyed on.
    Open The Garmin Application
    The Account Has Data For The Last    3
    Sign In Through The Api    ${EMAIL}    ${PASSWORD}
    ${job}=    Wait For The Sync To End
    Should Be Equal    ${job}[state]    finished
    ${recovery}=    Get Path    /api/recovery
    Should Be Equal As Integers    ${recovery}[status]    200
    Should Not Be Equal    ${recovery}[body][sleep]    ${None}
    Should Be True    ${recovery}[body][sleep][duration_s] > 0
    Should Be Equal    ${recovery}[body][hrv][status]    balanced
    Should Be True    ${recovery}[body][hrv][last_night_avg_ms] > 0
    Should Be True    ${recovery}[body][daily][resting_hr_bpm] > 0
    Should Be True    ${recovery}[body][daily][steps] > 0
