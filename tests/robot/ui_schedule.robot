*** Settings ***
Documentation       The scheduled backup and its password, clicked through in a real browser.
...
...                 `backup.robot` proves the endpoints refuse a password stored without consent.
...                 What a contract cannot prove is that anybody was *shown* what they were
...                 consenting to, and this is the one place in the application where a secret is
...                 kept on purpose rather than used and dropped. So this suite asserts the two
...                 things the interface is responsible for: that the consequence is on screen
...                 before the password is stored, in both languages, and that cancelling stores
...                 nothing.
...
...                 **The keyring here is the suite's own.** `OgiProcess` points every application
...                 it launches at `ogi_test_keyring` through keyring's own environment variables,
...                 because this suite drives the application as a separate process and a click on
...                 "remember this password" would otherwise reach the real wallet of whoever ran
...                 the tests. `Secrets The Test Keyring Holds` reads that file; it never returns
...                 a secret, only the name it is stored under, because `log.html` is a CI
...                 artifact.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections
Library             String

Force Tags          ui    data    schedule

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          Forget Every Test Secret


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${PASSWORD}         a-long-enough-password
${ACCOUNT}          open-garmin-insights/backup-password


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-schedule
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    chromium    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=768
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}/data
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="schedule-every"]    visible

Open The Consent Dialog
    [Documentation]    Whichever button is on screen: "remember a password" when none is stored,
    ...    "change it" when one is. Both open the same dialog, because consent is per password.
    ${absent}=    Run Keyword And Return Status
    ...    Wait For Elements State    button[data-testid="schedule-remember"]    visible    2s
    IF    ${absent}
        Click    button[data-testid="schedule-remember"]
    ELSE
        Click    button[data-testid="schedule-change"]
    END
    Wait For Elements State    dialog[data-testid="schedule-password-dialog"]    visible

Type The Password Twice
    Fill Text    input[data-testid="schedule-password"]    ${PASSWORD}
    Fill Text    input[data-testid="schedule-password-again"]    ${PASSWORD}

Store The Password Through The Screen
    Open The Data Screen
    Open The Consent Dialog
    Type The Password Twice
    Click    button[data-testid="schedule-password-dialog-confirm"]
    Wait For Elements State    [data-testid="schedule-password-stored"]    visible


*** Test Cases ***
The Screen Says No Password Is Stored, And None Is
    [Documentation]    The starting point every other test here depends on. A suite that began
    ...    with a password already stored would prove nothing about storing one.
    [Tags]    smoke
    Open The Data Screen
    Wait For Elements State    [data-testid="schedule-password-absent"]    visible
    ${secrets}=    Secrets The Test Keyring Holds
    Should Be Empty    ${secrets}
    ...    msg=something was in the keyring before the screen was touched

The Consequence Is On Screen Before The Password Is Stored
    [Documentation]    Four statements, in the order someone needs them: where it goes, why it
    ...    has to stay there, that it can be withdrawn, and the one that cannot be undone -- that
    ...    a forgotten password leaves every encrypted backup unreadable.
    [Tags]    smoke    privacy
    Open The Data Screen
    Open The Consent Dialog
    ${text}=    Get Text    dialog[data-testid="schedule-password-dialog"]
    Should Contain    ${text}    keyring
    Should Contain    ${text}    nobody is at the keyboard
    Should Contain    ${text}    withdraws this consent
    Should Contain    ${text}    cannot be recovered
    Should Contain    ${text}    password manager
    Take Screenshot    filename=${SHOTS}/schedule-consent-light-en-1366.png

Cancelling The Consent Stores Nothing
    [Documentation]    The safeguard, from the other side. Opening the dialog must not be what
    ...    stores the password, and neither must typing one into it.
    [Tags]    smoke    privacy
    Open The Data Screen
    Open The Consent Dialog
    Type The Password Twice
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="schedule-password-dialog"]    hidden
    ${secrets}=    Secrets The Test Keyring Holds
    Should Be Empty    ${secrets}
    ...    msg=the password was stored although the consent was cancelled
    Wait For Elements State    [data-testid="schedule-password-absent"]    visible

Two Passwords That Disagree Cannot Be Confirmed
    [Documentation]    The same rule the manual backup uses, and now literally the same code:
    ...    `passwordProblem` is shared, so this also guards against the two drifting apart.
    [Tags]    smoke
    Open The Data Screen
    Open The Consent Dialog
    Fill Text    input[data-testid="schedule-password"]    ${PASSWORD}
    Fill Text    input[data-testid="schedule-password-again"]    something-else-entirely
    ${disabled}=    Get Attribute
    ...    button[data-testid="schedule-password-dialog-confirm"]    disabled
    Should Not Be Equal    ${disabled}    ${None}
    ...    msg=a mismatched pair could be confirmed, so one of the two typings is stored unseen
    ${secrets}=    Secrets The Test Keyring Holds
    Should Be Empty    ${secrets}

A Password Below Twelve Characters Cannot Be Confirmed Either
    [Tags]    smoke
    Open The Data Screen
    Open The Consent Dialog
    Fill Text    input[data-testid="schedule-password"]    short
    Fill Text    input[data-testid="schedule-password-again"]    short
    ${disabled}=    Get Attribute
    ...    button[data-testid="schedule-password-dialog-confirm"]    disabled
    Should Not Be Equal    ${disabled}    ${None}
    ...    msg=a password the file format would refuse could be stored for the schedule to use

Consenting Stores The Password, And It Is Still There After A Reload
    [Documentation]    The whole point of storing it: the schedule reads it when nobody is at the
    ...    keyboard, so it has to outlive the page that set it.
    [Tags]    smoke
    Store The Password Through The Screen
    ${secrets}=    Secrets The Test Keyring Holds
    Should Contain    ${secrets}    ${ACCOUNT}
    ...    msg=the consent was given but nothing was stored, so the schedule still cannot run
    Take Screenshot    filename=${SHOTS}/schedule-stored-light-en-1366.png
    Open The Data Screen
    Wait For Elements State    [data-testid="schedule-password-stored"]    visible
    ${again}=    Secrets The Test Keyring Holds
    Should Contain    ${again}    ${ACCOUNT}

The Password Is Never Written Back Into The Page
    [Documentation]    It goes in and the only thing that comes out is whether it is there. A
    ...    screen that rendered it back would put it in the page source, in a screenshot and in
    ...    anything that saves the page.
    [Tags]    smoke    privacy
    Store The Password Through The Screen
    ${source}=    Get Page Source
    Should Not Contain    ${source}    ${PASSWORD}
    ...    msg=the stored password was rendered back into the page
    ${shown}=    Get Text    [data-testid="schedule-password-stored"]
    Should Not Contain    ${shown}    ${PASSWORD}

Forgetting It Takes It Back Out
    [Documentation]    Consent withdrawn means the secret is gone, not merely unused. The dialog
    ...    promises exactly this, so a test has to hold it to it.
    [Tags]    smoke    privacy
    Store The Password Through The Screen
    Click    button[data-testid="schedule-forget"]
    Wait For Elements State    [data-testid="schedule-password-absent"]    visible
    ${secrets}=    Secrets The Test Keyring Holds
    Should Be Empty    ${secrets}
    ...    msg=the password was still in the keyring after the consent was withdrawn

The Printable Reminder Does Not Contain The Password
    [Documentation]    A reminder to keep the password somewhere, never a copy of it. The page it
    ...    prints from was never given the password: the field is cleared once it is stored and
    ...    the server never returns it.
    [Tags]    smoke    privacy
    Store The Password Through The Screen
    Click    button[data-testid="schedule-reminder"]
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    visible
    ${text}=    Get Text    dialog[data-testid="schedule-reminder-dialog"]
    Should Not Contain    ${text}    ${PASSWORD}
    ...    msg=the reminder printed the password it exists to avoid writing down for you
    Should Contain    ${text}    password manager
    Should Contain    ${text}    does not contain your password
    Take Screenshot    filename=${SHOTS}/schedule-reminder-light-en-1366.png

The Consequence Is On Screen In Polish Too
    [Documentation]    Half the users of this application read Polish, and a consent nobody can
    ...    read is not a consent. Asserted on the Polish words, not on the key, so a missing
    ...    translation fails here rather than showing `data.scheduleConsentLost` to a user.
    [Tags]    smoke    i18n    privacy
    Open The Data Screen    pl
    Open The Consent Dialog
    ${text}=    Get Text    dialog[data-testid="schedule-password-dialog"]
    Should Contain    ${text}    pęku kluczy
    Should Contain    ${text}    nikogo nie ma przy klawiaturze
    Should Contain    ${text}    cofa tę zgodę
    Should Contain    ${text}    nie da się odzyskać
    Should Contain    ${text}    menedżerze haseł
    Take Screenshot    filename=${SHOTS}/schedule-consent-light-pl-1366.png
    Keyboard Key    press    Escape
    ${secrets}=    Secrets The Test Keyring Holds
    Should Be Empty    ${secrets}

A Computer With No Keyring Says So Instead Of Offering A Button That Cannot Work
    [Documentation]    The one place a password may be kept is the operating system's keyring,
    ...    and a server install or a Linux desktop with no Secret Service running has none. That
    ...    is not a failure and must not be shown as one: there is simply nowhere to put a
    ...    password, so scheduled backups to a synchronised folder cannot run here and the screen
    ...    says that rather than offering to remember something it cannot keep.
    ...
    ...    Its own application process, because the keyring is chosen by the environment a process
    ...    starts with. Runs last: it replaces the process the rest of the suite shares.
    [Tags]    smoke    privacy
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-schedule-nokeyring
    Remove Directory    ${dir}    recursive=${True}
    Start The Application Without A Usable Keyring    ${dir}
    ${url}=    Get Base Url
    New Context    viewport={'width': 1366, 'height': 768}
    New Page    ${url}/data
    Wait For Elements State    [data-testid="schedule-every"]    visible
    Wait For Elements State    [data-testid="schedule-no-keyring"]    visible
    ${text}=    Get Text    [data-testid="schedule-no-keyring"]
    Should Not Be Empty    ${text}
    ...    msg=the screen said nothing about a keyring it cannot use
    Wait For Elements State    button[data-testid="schedule-remember"]    detached
    Take Screenshot    filename=${SHOTS}/schedule-no-keyring-light-en-1366.png
