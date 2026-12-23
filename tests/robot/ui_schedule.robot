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

Resource            interface.resource

Force Tags          ui    data    schedule

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          Run Keywords    Forget Every Test Secret
...                     AND    The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
# The panel sits below the fold on the Data screen, so a screenshot of the viewport is a
# picture of the export panel at the top of the page. Every shot here names the panel instead.
${PANEL}            section:has([data-testid="schedule-every"])
${PASSWORD}         a-long-enough-password
${ACCOUNT}          open-garmin-insights/backup-password


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-schedule
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    Set Suite Variable    ${DATA}    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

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

The Settings On Disk
    [Documentation]    Read from the file rather than through `Read Stored Settings`: `OgiProcess`
    ...    has TEST scope, so the instance a test holds is not the one the suite setup started the
    ...    application with, and it knows no data directory.
    ${raw}=    Get File    ${DATA}${/}settings.json
    ${parsed}=    Evaluate    json.loads($raw)    json
    RETURN    ${parsed}

Type The Password Twice
    Fill Text    input[data-testid="schedule-password"]    ${PASSWORD}
    Fill Text    input[data-testid="schedule-password-again"]    ${PASSWORD}

Show The Panel Dark, In Polish And Narrow
    [Documentation]    The combination the design review asks for and the one most likely to go
    ...    wrong: Polish is the longer language, 768 is the narrow width, and dark is the theme
    ...    where a forced colour can disappear. Switched in place rather than in a new context,
    ...    because the states worth photographing here are transient.
    Select Options By    select[data-testid="language-select"]    value    pl
    Click    button[data-testid="theme-toggle"]
    Set Viewport Size    768    900

Show The Panel Light, In English And Wide
    Select Options By    select[data-testid="language-select"]    value    en
    Click    button[data-testid="theme-toggle"]
    Set Viewport Size    1366    900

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
    ...    selector=${PANEL}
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
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    hidden
    Show The Panel Dark, In Polish And Narrow
    Click    button[data-testid="schedule-reminder"]
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    visible
    Take Screenshot    filename=${SHOTS}/schedule-reminder-dark-pl-768.png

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

Cancel Is Reachable Before A Password Has Been Typed
    [Documentation]    Found by review, and it was real: "the confirm button is not ready yet"
    ...    was passed to the dialog as `busy`, and `ConfirmDialog` disables **both** buttons when
    ...    it is busy. So the only way out of the dialog was Escape, which every other test here
    ...    happens to use -- a keyboard user was fine and a mouse user was trapped.
    [Tags]    smoke    a11y
    Open The Data Screen
    Open The Consent Dialog
    Wait For Elements State
    ...    dialog[data-testid="schedule-password-dialog"] >> text=Cancel    enabled    2s
    ...    message=Cancel was disabled until a password had been typed, so there was no way out
    Click    dialog[data-testid="schedule-password-dialog"] >> text=Cancel
    Wait For Elements State    dialog[data-testid="schedule-password-dialog"]    hidden
    ${secrets}=    Secrets The Test Keyring Holds
    Should Be Empty    ${secrets}

A Typed Password Does Not Survive The Dialog Being Closed
    [Documentation]    Closing it stores nothing, which is asserted above. This is the other
    ...    half: what was typed is not still sitting in the field when it is opened again, where
    ...    the next person at the keyboard would find it.
    [Tags]    smoke    privacy
    Open The Data Screen
    Open The Consent Dialog
    Type The Password Twice
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="schedule-password-dialog"]    hidden
    Open The Consent Dialog
    ${left}=    Get Text    input[data-testid="schedule-password"]
    Should Be Empty    ${left}
    ...    msg=the password typed into the cancelled dialog was still in the field

Turning The Schedule On Is Saved, And The Screen Says What It Is Doing
    [Documentation]    The half of this panel that nothing exercised until review pointed it out:
    ...    every other test here leaves the schedule on "never", so the status block, the select's
    ...    change handler and the saving of it had never once run.
    ...
    ...    `The Settings On Disk` is the check that matters. A select that only looked right
    ...    would pass an assertion against the select.
    [Tags]    smoke
    Open The Data Screen
    Select Options By    select[data-testid="schedule-every"]    value    daily
    Wait For Elements State    [data-testid="schedule-state"]    visible
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[backup_schedule]    daily
    ...    msg=the choice was shown as made but never reached the server
    ${state}=    Get Text    [data-testid="schedule-state"]
    Should Not Be Empty    ${state}
    Take Screenshot    filename=${SHOTS}/schedule-on-light-en-1366.png
    ...    selector=${PANEL}

    # And it is still daily after a reload, rather than snapping back to "never" because the
    # screen read the schedule loop's copy instead of what was saved.
    Open The Data Screen
    ${chosen}=    Get Selected Options    select[data-testid="schedule-every"]    value
    Should Contain    ${chosen}    daily
    ...    msg=the saved schedule did not survive a reload of the screen
    [Teardown]    Run Keywords
    ...    Select Options By    select[data-testid="schedule-every"]    value    off
    ...    AND    Sleep    0.5s

Printing An Ordinary Screen Still Prints The Screen
    [Documentation]    The regression this guards against was mine, and it affected every screen
    ...    in the application: the print rules hid `body` unconditionally, so Ctrl+P anywhere -- on
    ...    Activities, on Data with nothing open -- produced a blank page. They are now scoped to
    ...    the reminder being open.
    ...
    ...    `Emulate Media` switches the page to print media for real, so this asserts against the
    ...    rules the browser will actually apply rather than against a copy of them.
    [Tags]    smoke
    Open The Data Screen
    Emulate Media    media=print
    Wait For Elements State    [data-testid="schedule-every"]    visible    5s
    ...    message=print rules blanked an ordinary screen, so printing any page gives an empty sheet
    Emulate Media    media=screen

Printing With The Reminder Open Prints The Reminder And Nothing Else
    [Documentation]    The other half, and the reason the rules exist. What should reach paper is
    ...    the reminder; what should not is the Data screen behind it, folder paths included, and
    ...    the dialog's own buttons, which are how you print it rather than part of what you
    ...    printed.
    [Tags]    smoke    privacy
    Store The Password Through The Screen
    Click    button[data-testid="schedule-reminder"]
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    visible
    Emulate Media    media=print
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    visible    5s
    ...    message=the reminder itself was hidden under print media, so the page prints blank
    Wait For Elements State    [data-testid="schedule-every"]    hidden    5s
    ...    message=the Data screen behind the reminder would be printed with it
    # The button by its own name. `text=Print` also matches the heading "Printable reminder",
    # which is supposed to be visible, so the first version of this failed on the wrong element.
    Wait For Elements State
    ...    button[data-testid="schedule-reminder-dialog-confirm"]    hidden    5s
    ...    message=the dialog's own buttons would be printed as part of the reminder

    # And what comes out of the printer, which the checks above cannot see. The first version
    # of these rules passed every one of them and still produced three sheets: the reminder,
    # then two blank ones, because `visibility: hidden` leaves the Data screen's layout behind
    # and the printer paginates the layout. A screenshot could not show it either -- the one
    # taken here was a blank image, which is why this is a PDF.
    #
    # Saved before the media is put back, because a PDF is rendered in whatever media the page
    # is pinned to: asking for it after `media=screen` produced a two-sheet printout of the
    # Data screen and a failure that looked like the rules were broken.
    #
    # Playwright saves a PDF in Chromium only (measured in Firefox on 2026-12-23: "PDF generation
    # is only supported for Headless Chromium"). Elsewhere the rest of the test still runs and
    # the test ends as skipped, so a pass is never claimed for a sheet nobody printed.
    IF    '${BROWSER}' == 'chromium'
        ${pdf}=    Set Variable    ${OUTPUT DIR}${/}schedule-reminder.pdf
        Save Page As Pdf    ${pdf}    preferCSSPageSize=${True}
        ${sheets}=    Pages In The Pdf    ${pdf}
        Should Be Equal As Integers    ${sheets}    1
        ...    msg=printing the reminder put ${sheets} sheets through the printer instead of one
    END
    Emulate Media    media=screen

    # And the same sheet from the dark theme, which is where this went wrong: the text is forced
    # to black, `--bg` sits on `html` and `body`, and a print dialog with "background graphics"
    # turned on put the two together. Measured from a PDF: a near-black page with black text on
    # it. Paper is white in both themes, so the background is asserted rather than the words.
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    hidden
    Click    button[data-testid="theme-toggle"]
    Click    button[data-testid="schedule-reminder"]
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    visible
    Emulate Media    media=print
    Get Style    body    background-color    ==    rgb(255, 255, 255)
    ...    message=the dark theme's background would be printed, with black text on top of it
    Emulate Media    media=screen
    Skip If    '${BROWSER}' != 'chromium'
    ...    everything else passed; the printed sheet is checked only in Chromium, where Playwright saves a PDF

Leaving The Screen And Coming Back Leaves One Reminder Behind, Not Two
    [Documentation]    `ConfirmDialog` moves a printable dialog out to `<body>` so that printing
    ...    can remove everything else, and until this test nothing had ever unmounted one: every
    ...    other test here opens the Data screen in a fresh page, so the effect's teardown -- the
    ...    part that puts the dialog back where it came from -- had never run once.
    ...
    ...    What it would look like if it were wrong: a dialog left behind on every visit, so the
    ...    second print finds two of them; or a teardown that removes the wrong node and takes
    ...    part of the screen with it. Hence both assertions, and the navigation twice.
    [Tags]    smoke
    Open The Data Screen
    FOR    ${round}    IN RANGE    2
        # By the navigation's own mark rather than by a heading: this suite's database is
        # empty, so the Activities screen shows its empty state and has no table to wait for.
        Click    nav >> a >> text="Activities"
        Wait For Elements State    nav a[aria-current="page"][href="/activities"]    attached    10s
        Click    nav >> a >> text="Data"
        Wait For Elements State    [data-testid="schedule-every"]    visible    10s
    END
    ${left}=    Get Element Count    dialog.printable
    Should Be Equal As Integers    ${left}    1
    ...    msg=leaving the Data screen left ${left} printable dialogs in the page
    Wait For Elements State    nav    visible
    ...    message=the dialog's teardown took part of the screen with it

    # And the one that is there is still the real thing: it opens, its own button closes it,
    # and it still prints as a single sheet after the move has happened twice.
    Store The Password Through The Screen
    Click    button[data-testid="schedule-reminder"]
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    visible
    ${text}=    Get Text    dialog[data-testid="schedule-reminder-dialog"]
    Should Not Be Empty    ${text}
    ...    msg=the reminder opened empty after being moved out of the screen
    # A click on a button inside the moved dialog: its handler is delegated from the application
    # root, which the dialog is no longer inside.
    Click    dialog[data-testid="schedule-reminder-dialog"] >> button >> text="Cancel"
    Wait For Elements State    dialog[data-testid="schedule-reminder-dialog"]    hidden
    ...    message=a button inside the moved dialog did nothing, so its handler no longer reaches it

A Mirrored Folder With No Password Says So, And Stops Saying So Once One Is Stored
    [Documentation]    The reason this whole panel exists, and the one path nothing covered until
    ...    review pointed it out: every other test here leaves the schedule off, so the screen
    ...    never reached `needs_password` at all.
    ...
    ...    Slow by nature, not by choice. The schedule only discovers a missing password when it
    ...    first tries to run, and that is `GRACE` -- twenty seconds -- after it is turned on.
    ...    Measured against the running application rather than assumed; a first measurement that
    ...    waited seven seconds concluded the wake was broken.
    ...
    ...    Its own process, because the folder has to look mirrored, and that is decided by the
    ...    environment the application starts with.
    [Tags]    slow    privacy
    [Teardown]    Stop The Application Process
    ${root}=    Join Path    ${TEMPDIR}    ogi-ui-schedule-synced
    Remove Directory    ${root}    recursive=${True}
    Start The Application With A Synchronised Documents Folder    ${root}
    ${url}=    Get Base Url
    New Context    viewport={'width': 1366, 'height': 900}
    New Page    ${url}/data
    Wait For Elements State    [data-testid="schedule-every"]    visible
    Select Options By    select[data-testid="schedule-every"]    value    daily

    # The panel re-reads when the schedule's own next attempt falls due, so this is waiting for
    # the application, not for a poll. Generous, because a loaded machine runs the grace late.
    Wait For Elements State    [data-testid="schedule-problem"]    visible    60s
    ...    message=the schedule could not run and the screen never found out: nothing brings it up to date
    ${said}=    Get Text    [data-testid="schedule-state"]
    Should Not Be Empty    ${said}
    ...    msg=the schedule could not run and the screen said nothing about why

    # The badge, not only the sentence. It is what is read at a glance, and until this was
    # added nothing checked its colour: a schedule that could not run showed the same green
    # badge as one that was running perfectly well, and every test still passed.
    Wait For Elements State    [data-testid="schedule-state"] .badge.warning    visible    5s
    ...    message=a schedule that cannot run was badged as though nothing were wrong
    Take Screenshot    filename=${SHOTS}/schedule-needs-password-light-en-1366.png
    ...    selector=${PANEL}
    Show The Panel Dark, In Polish And Narrow
    Take Screenshot    filename=${SHOTS}/schedule-needs-password-dark-pl-768.png
    ...    selector=${PANEL}
    Show The Panel Light, In English And Wide

    # Now give it one, the way a user does.
    Click    button[data-testid="schedule-remember"]
    Wait For Elements State    dialog[data-testid="schedule-password-dialog"]    visible
    Fill Text    input[data-testid="schedule-password"]    ${PASSWORD}
    Fill Text    input[data-testid="schedule-password-again"]    ${PASSWORD}
    Click    button[data-testid="schedule-password-dialog-confirm"]
    Wait For Elements State    [data-testid="schedule-password-stored"]    visible

    # The schedule has not looked yet, and the screen must not report a problem it no longer has
    # beside a password it has just been given. It says it is catching up instead.
    Wait For Elements State    [data-testid="schedule-catching-up"]    visible    10s
    Wait For Elements State    [data-testid="schedule-state"] .badge.info    visible    5s
    ...    message=catching up was badged as a problem, or as though it had already happened
    ${secrets}=    Secrets The Test Keyring Holds
    Should Contain    ${secrets}    ${ACCOUNT}
    Take Screenshot    filename=${SHOTS}/schedule-catching-up-light-en-1366.png
    ...    selector=${PANEL}
    Show The Panel Dark, In Polish And Narrow
    Take Screenshot    filename=${SHOTS}/schedule-catching-up-dark-pl-768.png
    ...    selector=${PANEL}
    Show The Panel Light, In English And Wide

    # And it really does catch up: the stale problem goes away on its own, without a reload.
    Wait For Elements State    [data-testid="schedule-catching-up"]    detached    90s
    Wait For Elements State    [data-testid="schedule-problem"]    detached    5s
    Wait For Elements State    [data-testid="schedule-state"] .badge.success    visible    5s
    ...    message=the schedule caught up but the badge still said something was wrong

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
    [Teardown]    Stop The Application Process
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
    ...    selector=${PANEL}
