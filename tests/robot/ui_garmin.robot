*** Settings ***
Documentation       The Garmin panel on the Data screen, clicked through in a real browser.
...
...                 The application runs as its own process, as everywhere in the interface suites,
...                 but through ``garmin_fake_launcher.py``: the same ``main()``, with a scripted
...                 account in place of the library. Nothing reaches the network. The account asks
...                 for a second factor, holds five days of data and one activity.
...
...                 The tests run in order against one application, so each leaves it in the state
...                 the next one starts from; the order is the story a user goes through.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    data    garmin

Suite Setup         Start The Application With A Garmin Account
Suite Teardown      Run Keywords    Release Garmin Requests    ${DIR}    AND    Close Browser    ALL
...                 AND    Stop The Application Process


*** Variables ***
${EMAIL}            athlete@example.org
${PASSWORD}         correct horse battery staple
${CODE}             424242
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images


*** Test Cases ***
In Offline Mode The Panel Says So And Offers Nothing That Would Reach Garmin
    [Documentation]    Hidden, not left to fail: no sign-in form, no Sync button.
    [Tags]    smoke    offline
    ${response}=    Put The Settings    ${BASE}    offline=${True}
    Should Be Equal As Integers    ${response}[status]    200
    Open The Data Screen
    Wait For Elements State    [data-testid="garmin-offline"]    visible
    Get Element Count    [data-testid="garmin-sign-in"]    ==    0
    Get Element Count    [data-testid="garmin-sync"]    ==    0
    ${response}=    Put The Settings    ${BASE}    offline=${False}
    Should Be Equal As Integers    ${response}[status]    200

Signing In Asks For The Code, Leaves No Trace Of The Password, And Starts The First Sync
    [Documentation]    The password field is emptied the moment the server has answered, and a
    ...    wrong code ends the sign-in, so the form starts again rather than waiting on a code
    ...    Garmin has already refused. The right code starts the first sync with no click: the
    ...    guide promises that, and the panel must show it running rather than offer a "Sync
    ...    now" that would be refused. Every request to the account waits while the hold is in
    ...    force, so the sync is caught running rather than raced, and cancelled.
    [Tags]    smoke
    Open The Data Screen
    Wait For Elements State    [data-testid="garmin-sign-in"]    visible
    Get Element States    [data-testid="garmin-sign-in-button"]    contains    disabled
    Take Screenshot    filename=${SHOTS}/garmin-sign-in-en-1366
    ...    selector=[data-testid="garmin-panel"]
    Fill Text    input[data-testid="garmin-email"]    ${EMAIL}
    Fill Text    input[data-testid="garmin-password"]    ${PASSWORD}
    Click    [data-testid="garmin-sign-in-button"]
    Wait For Elements State    [data-testid="garmin-code"]    visible
    Get Element Count    [data-testid="garmin-sign-in"]    ==    0
    Take Screenshot    filename=${SHOTS}/garmin-code-en-1366
    ...    selector=[data-testid="garmin-panel"]
    The Page Holds No Trace Of The Password
    Fill Text    input[data-testid="garmin-code-field"]    000000
    Click    [data-testid="garmin-code-button"]
    Wait For Elements State    [data-testid="garmin-failure"]    visible
    Get Text    [data-testid="garmin-failure"]    contains    did not accept that code
    Wait For Elements State    [data-testid="garmin-sign-in"]    visible
    Hold Garmin Requests    ${DIR}
    Sign In With The Code
    Wait For Elements State    [data-testid="garmin-progress"]    visible
    Get Element Count    [data-testid="garmin-sync"]    ==    0
    Get Element Count    [data-testid="garmin-sign-out"]    ==    0
    The Page Holds No Trace Of The Password
    Take Screenshot    filename=${SHOTS}/garmin-running-en-1366
    ...    selector=[data-testid="garmin-panel"]
    Click    [data-testid="garmin-cancel"]
    Release Garmin Requests    ${DIR}
    Wait For Elements State    [data-testid="garmin-ended"]    visible
    Get Text    [data-testid="garmin-ended"]    contains    cancelled
    Get Text    [data-testid="garmin-status"]    contains    Cancelled
    Wait For Elements State    [data-testid="garmin-sync"]    visible

A Finished Sync Reports What It Stored, And Every Stream Moves On
    [Documentation]    The first sync was cancelled before its first download, so the activity
    ...    and all five days are this sync's: five days of three kinds of reading.
    Open The Data Screen
    Click    [data-testid="garmin-sync"]
    Wait For Elements State    [data-testid="garmin-result"]    visible
    Get Text    [data-testid="garmin-result"]    contains    1 activity imported
    Get Text    [data-testid="garmin-result"]    contains    15 daily readings stored
    Get Text    [data-testid="garmin-status"]    contains    Completed
    ${streams}=    Get Text    [data-testid="garmin-streams"]
    Should Not Contain    ${streams}    Not yet
    # What the sync stored is what the Recovery screen shows, and its "where from" note,
    # which explains an empty screen, is gone.
    Go To    ${BASE}/recovery
    Wait For Elements State    [data-testid="recovery-hrv"]    visible
    Get Text    [data-testid="recovery-hrv"]    contains    Balanced
    Get Element Count    [data-testid="recovery-no-sleep"]    ==    0
    Get Element Count    [data-testid="recovery-wherefrom"]    ==    0

Screenshots For Design Review
    [Documentation]    The panel after a sync, light and dark, English and Polish, at the
    ...    reference laptop's 1366 px and at 768. Then the user guide's two pictures.
    [Tags]    screenshots
    FOR    ${width}    IN    1366    768
        FOR    ${language}    IN    en    pl
            FOR    ${theme}    IN    light    dark
                Open The Data Screen    ${language}    ${width}
                Use The Theme    ${theme}
                Wait For Elements State    [data-testid="garmin-status"]    visible
                Sleep    200ms
                Take Screenshot
                ...    filename=${SHOTS}/garmin-${theme}-${language}-${width}
                ...    selector=[data-testid="garmin-panel"]
            END
        END
    END
    FOR    ${language}    IN    en    pl
        Open The Data Screen    ${language}    1366
        Use The Theme    light
        Wait For Elements State    [data-testid="garmin-status"]    visible
        Sleep    200ms
        Take Screenshot
        ...    filename=${IMAGES}/garmin-${language}.png
        ...    selector=[data-testid="garmin-panel"]
    END

The Interval Is Chosen In Settings, And The Schedule Hears Of It
    [Documentation]    Hidden in offline mode, where nothing syncs.
    New Context    viewport={'width': 1366, 'height': 1000}
    New Page    ${BASE}/settings
    Wait For Elements State    select[data-testid="settings-sync-interval"]    visible
    Get Selected Options    select[data-testid="settings-sync-interval"]    value    ==    6
    Select Options By    select[data-testid="settings-sync-interval"]    value    12
    ${status}=    Evaluate JavaScript    ${None}
    ...    async () => {
    ...        for (let i = 0; i < 50; i++) {
    ...            const answer = await (await fetch('/api/garmin')).json();
    ...            if (answer.interval_hours === 12) return answer;
    ...            await new Promise((resolve) => setTimeout(resolve, 100));
    ...        }
    ...        return await (await fetch('/api/garmin')).json();
    ...    }
    Should Be Equal As Integers    ${status}[interval_hours]    12
    ${gap}=    Evaluate
    ...    (datetime.datetime.fromisoformat($status['next_due']) - datetime.datetime.fromisoformat($status['last_run_at'])).total_seconds() / 3600
    ...    modules=datetime
    Should Be Equal As Numbers    ${gap}    12    precision=2
    ${response}=    Put The Settings    ${BASE}    offline=${True}
    Reload
    Wait For Elements State    [data-testid="settings-offline-note"]    visible
    Get Element Count    select[data-testid="settings-sync-interval"]    ==    0
    ${response}=    Put The Settings    ${BASE}    offline=${False}    sync_interval_hours=${6}
    Should Be Equal As Integers    ${response}[status]    200

Logging Out Asks First, Says What Happens, And Keeps The Data
    Open The Data Screen
    Click    [data-testid="garmin-sign-out"]
    Wait For Elements State    [data-testid="garmin-sign-out-dialog"]    visible
    Get Text    [data-testid="garmin-sign-out-dialog"]    contains    Everything already downloaded stays
    Click    [data-testid="garmin-sign-out-dialog"] >> button >> text="Log out"
    Wait For Elements State    [data-testid="garmin-sign-in"]    visible
    ${rows}=    Evaluate JavaScript    ${None}
    ...    async () => Object.fromEntries(
    ...        (await (await fetch('/api/export')).json()).tables.map((t) => [t.table, t.rows]))
    Should Be True    ${rows}[daily_summary] > 0
    Should Be True    ${rows}[activity] == 1


*** Keywords ***
Start The Application With A Garmin Account
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-garmin
    Remove Directory    ${dir}    recursive=${True}
    Set Suite Variable    ${DIR}    ${dir}
    Start The Application With A Fake Garmin    ${dir}    mfa_code=${CODE}    days=5    activities=1
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/data
    Wait For Elements State    nav    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="garmin-panel"]    visible

Use The Theme
    [Arguments]    ${theme}
    ${current}=    Get Attribute    html    data-theme
    IF    "${current}" != "${theme}"
        Click    button[data-testid="theme-toggle"]
    END

Sign In With The Code
    Fill Text    input[data-testid="garmin-email"]    ${EMAIL}
    Fill Text    input[data-testid="garmin-password"]    ${PASSWORD}
    Click    [data-testid="garmin-sign-in-button"]
    Wait For Elements State    [data-testid="garmin-code"]    visible
    Fill Text    input[data-testid="garmin-code-field"]    ${CODE}
    Click    [data-testid="garmin-code-button"]

The Page Holds No Trace Of The Password
    [Documentation]    Neither in the markup nor in the value of any field, hidden ones included.
    ${found}=    Evaluate JavaScript    ${None}
    ...    (password) => document.documentElement.outerHTML.includes(password)
    ...        || [...document.querySelectorAll('input')].some((input) => input.value.includes(password))
    ...    arg=${PASSWORD}
    Should Not Be True    ${found}
