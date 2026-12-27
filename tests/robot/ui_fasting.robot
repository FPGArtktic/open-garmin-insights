*** Settings ***
Documentation       The Fasting screen, clicked through in a real browser.
...
...                 Three things are only true in a browser. **The counter counts**: the server
...                 stores a span and never ticks, so the seconds on screen are the browser's own
...                 arithmetic on `started_at`. **It stops when nobody can see it**, and is exactly
...                 right again when the tab comes back, because each second is computed from the
...                 instants rather than added up. **And the application never picks a goal**: on
...                 a first fast nothing is selected and Start stays unavailable.
...
...                 One application serves the suite, with three ended fasts planted at fixed
...                 instants so the list reads the same on every run. Every test clears whatever
...                 else it made. The pictures freeze the page's clock, so the counter in them
...                 reads the same on every run too.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.
...
...                 **The last test owns its own application process**, because it needs one
...                 that has never seen a fast.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiFasting
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    fasting

Suite Setup         Start The Application With Past Fasts
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric
Test Teardown       Forget Every Fast This Suite Did Not Plant


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images
${ZONE}             Europe/Warsaw
# The instant the pictures freeze the page's clock at, and the running fast they show. 14 h
# 12 min 34 s into a 16-hour goal: far enough to fill most of the ring, short of the goal.
${FROZEN_AT}        2026-12-27T08:12:34Z
${PICTURE_START}    2026-12-26T18:00:00Z


*** Keywords ***
Start The Application With Past Fasts
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-fasting
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    ${a}=    Plant A Fast At    ${BASE}    2026-12-20T19:30:00Z    2026-12-21T11:45:00Z
    ...    goal_hours=${16}
    ${b}=    Plant A Fast At    ${BASE}    2026-12-22T20:00:00Z    2026-12-23T14:10:00Z
    ...    goal_hours=${18}
    ${c}=    Plant A Fast At    ${BASE}    2026-12-24T18:15:00Z    2026-12-25T10:05:00Z
    ...    goal_hours=${16}
    @{planted}=    Create List    ${a}    ${b}    ${c}
    Set Suite Variable    @{PLANTED}    @{planted}
    New Browser    ${BROWSER}    headless=${True}

Forget Every Fast This Suite Did Not Plant
    Forget Fasts Except    ${BASE}    @{PLANTED}

Open The Fasting Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=900    ${base}=${BASE}
    New Context    viewport={'width': ${width}, 'height': ${height}}    timezoneId=${ZONE}
    New Page    ${base}/fasting
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="fasting-history"]    visible

The Stat Reads
    [Documentation]    The value beside one label in the running fast's stats.
    [Arguments]    ${label}
    ${value}=    Get Text
    ...    xpath=//*[@data-testid="fasting-stats"]//dt[normalize-space()="${label}"]/following-sibling::dd[1]
    RETURN    ${value}

As Seconds
    [Documentation]    h:mm:ss or m:ss as a number of seconds.
    [Arguments]    ${clock}
    ${parts}=    Split String    ${clock.strip()}    :
    ${seconds}=    Evaluate    sum(int(p) * 60 ** i for i, p in enumerate(reversed($parts)))
    RETURN    ${seconds}

Freeze The Page Clock At
    [Documentation]    Every later `Date.now()` in the page returns one instant, so the counter
    ...    shows the same seconds on every run. The next tick picks it up.
    ...
    ...    `window.Date`, not `Date`: an expression that names no page global was measured to
    ...    change nothing on the page. `Date` exists in Node as well, so the library could run
    ...    such an expression on its own side; naming `window` sends it to the page.
    [Arguments]    ${instant}
    Evaluate JavaScript    ${None}
    ...    (() => { const t = window.Date.parse('${instant}'); window.Date.now = () => t })()
    Sleep    1.3s    reason=the counter ticks once a second

Hide The Tab
    Evaluate JavaScript    ${None}
    ...    (() => { Object.defineProperty(document, 'visibilityState', { value: 'hidden', configurable: true }); document.dispatchEvent(new Event('visibilitychange')) })()

Show The Tab
    Evaluate JavaScript    ${None}
    ...    (() => { Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true }); document.dispatchEvent(new Event('visibilitychange')) })()


*** Test Cases ***
The Last Goal Is Offered Again, And A Fast Starts And Ends With One Press Each
    [Documentation]    The person's own last goal is preselected -- their choice repeated, not
    ...    one the application made -- so starting is one press.
    [Tags]    smoke
    Open The Fasting Screen
    Get Attribute    button[data-testid="fasting-goal-16"]    aria-pressed    ==    true
    Get Element States    button[data-testid="fasting-start-button"]    contains    enabled
    Click    button[data-testid="fasting-start-button"]
    Wait For Elements State    [data-testid="fasting-ring"]    visible
    Get Text    [data-testid="fasting-announcement"]    ==    Fast started.
    Get Text    [data-testid="fasting-goal-text"]    ==    16 hours
    Click    button[data-testid="fasting-end"]
    Wait For Elements State    [data-testid="fasting-start"]    visible
    Get Text    [data-testid="fasting-announcement"]    matches    ^Fast ended after
    ${rows}=    Get Element Count    [data-testid="fasting-history"] tbody tr
    Should Be Equal As Integers    ${rows}    4

The Counter Counts In Seconds, And Its Ring Fills Toward The Goal
    [Documentation]    Started eight hours back through the start field, as a person who began
    ...    the counter after their last meal would, against a 16-hour goal: half a ring.
    Open The Fasting Screen
    Click    button[data-testid="fasting-goal-16"]
    Click    button[data-testid="fasting-start-earlier"]
    ${eight_ago}=    Local Input Hours Ago    8    zone=${ZONE}
    Fill Text    input[data-testid="fasting-start-at"]    ${eight_ago}
    Click    button[data-testid="fasting-start-button"]
    Wait For Elements State    [data-testid="fasting-ring"]    visible
    ${fraction}=    Get Attribute    [data-testid="fasting-ring"]    data-fraction
    Should Be True    0.49 <= ${fraction} <= 0.51
    ...    msg=eight hours of sixteen filled ${fraction} of the ring
    ${remaining}=    The Stat Reads    Remaining
    ${left}=    As Seconds    ${remaining}
    Should Be True    7 * 3600 <= ${left} <= 8 * 3600
    ${first}=    The Stat Reads    Elapsed
    Sleep    2.2s    reason=two ticks of the counter
    ${second}=    The Stat Reads    Elapsed
    ${a}=    As Seconds    ${first}
    ${b}=    As Seconds    ${second}
    Should Be True    2 <= ${b} - ${a} <= 3
    ...    msg=the counter moved from ${first} to ${second} in 2.2 seconds

Past The Goal The Ring Stays Full And The Time Beyond It Counts Up
    ${start}=    Hours Ago    18
    Plant A Fast At    ${BASE}    ${start}    goal_hours=${16}
    Open The Fasting Screen
    Get Attribute    [data-testid="fasting-ring"]    data-fraction    ==    1.000
    ${beyond}=    The Stat Reads    Beyond the goal
    ${over}=    As Seconds    ${beyond}
    Should Be True    2 * 3600 - 5 <= ${over} <= 2 * 3600 + 60
    Get Element Count    xpath=//*[@data-testid="fasting-stats"]//dt[normalize-space()="Remaining"]
    ...    ==    0

A Fast With No Goal Counts Up On An Empty Ring
    ${start}=    Hours Ago    3
    Plant A Fast At    ${BASE}    ${start}
    Open The Fasting Screen
    Get Attribute    [data-testid="fasting-ring"]    data-fraction    ==    0.000
    Get Text    [data-testid="fasting-goal-text"]    ==    No goal
    Get Element Count    xpath=//*[@data-testid="fasting-stats"]//dt[normalize-space()="Remaining"]
    ...    ==    0

A Hidden Tab Stops Counting, And Is Exactly Right When It Comes Back
    [Documentation]    Nothing ticks while the tab is hidden, and the first second after it is
    ...    shown is computed from the instants, so the sleep costs nothing and loses nothing.
    ${start}=    Hours Ago    2
    Plant A Fast At    ${BASE}    ${start}    goal_hours=${16}
    Open The Fasting Screen
    Wait For Elements State    [data-testid="fasting-ring"]    visible
    Hide The Tab
    ${hidden}=    The Stat Reads    Elapsed
    Sleep    3s    reason=three seconds with nobody looking
    ${still}=    The Stat Reads    Elapsed
    Should Be Equal    ${still}    ${hidden}    msg=the counter kept ticking in a hidden tab
    Show The Tab
    ${shown}=    The Stat Reads    Elapsed
    ${a}=    As Seconds    ${hidden}
    ${b}=    As Seconds    ${shown}
    Should Be True    3 <= ${b} - ${a} <= 5
    ...    msg=after three hidden seconds the counter went from ${hidden} to ${shown}

A Correction That Breaks A Rule Is Refused With The Rule's Own Words
    Open The Fasting Screen
    Click    button[data-testid="fasting-edit-${PLANTED}[1]"]
    Wait For Elements State    [data-testid="fasting-edit-dialog"]    visible
    ${start}=    Get Property    input[data-testid="fasting-edit-start"]    value
    Fill Text    input[data-testid="fasting-edit-end"]    ${start}
    Click    button[data-testid="fasting-edit-dialog-confirm"]
    Get Text    [data-testid="fasting-edit-failure"]    ==    A fast has to end after it started.

A Fast Is Corrected From Its Row, And The List Shows The New Length
    [Documentation]    Planted after the suite's last ended fast and before now: a fast is
    ...    started and then ended, and a start earlier than a fast already recorded would run
    ...    across it, which the log rightly refuses.
    ${made}=    Plant A Fast At    ${BASE}    2026-12-25T19:00:00Z    2026-12-26T11:00:00Z
    ...    goal_hours=${16}
    Open The Fasting Screen
    Get Text    [data-testid="fasting-history"] tbody tr >> nth=0    contains    16 hr
    Click    button[data-testid="fasting-edit-${made}"]
    ${end}=    Get Property    input[data-testid="fasting-edit-end"]    value
    ${later}=    Evaluate    $end[:11] + '13:30'
    Fill Text    input[data-testid="fasting-edit-end"]    ${later}
    Fill Text    input[data-testid="fasting-edit-goal"]    ${EMPTY}
    Click    button[data-testid="fasting-edit-dialog-confirm"]
    Wait For Elements State    [data-testid="fasting-edit-dialog"]    hidden
    Get Text    [data-testid="fasting-history"] tbody tr >> nth=0    contains    No goal
    Get Text    [data-testid="fasting-history"] tbody tr >> nth=0    contains    17 hr 30 min

Deleting Asks First, And The Row Is Gone
    ${made}=    Plant A Fast At    ${BASE}    2026-12-25T19:00:00Z    2026-12-26T11:00:00Z
    Open The Fasting Screen
    Click    button[data-testid="fasting-remove-${made}"]
    Wait For Elements State    [data-testid="fasting-remove-dialog"]    visible
    Get Text    [data-testid="fasting-remove-dialog"]    contains    This cannot be undone.
    Click    button[data-testid="fasting-remove-dialog-confirm"]
    Wait For Elements State    button[data-testid="fasting-remove-${made}"]    detached
    ${rows}=    Get Element Count    [data-testid="fasting-history"] tbody tr
    Should Be Equal As Integers    ${rows}    3

Everything Is Reachable From The Keyboard
    [Documentation]    A goal chosen, a fast started and ended, with no mouse.
    Open The Fasting Screen
    Focus    button[data-testid="fasting-goal-18"]
    Keyboard Key    press    Enter
    Get Attribute    button[data-testid="fasting-goal-18"]    aria-pressed    ==    true
    FOR    ${step}    IN RANGE    12
        ${focused}=    Evaluate JavaScript    ${None}    document.activeElement.dataset.testid
        IF    '${focused}' == 'fasting-start-button'    BREAK
        Keyboard Key    press    Tab
    END
    Should Be Equal    ${focused}    fasting-start-button
    ...    msg=Tab never reached Start from the goal buttons
    Keyboard Key    press    Enter
    Wait For Elements State    [data-testid="fasting-ring"]    visible
    Focus    button[data-testid="fasting-end"]
    Keyboard Key    press    Enter
    Wait For Elements State    [data-testid="fasting-start"]    visible

The Counter Is Not A Live Region, And The Screen Says Why It Draws No Stages
    [Documentation]    A screen reader announcing every second is unusable, so the ring is a
    ...    picture with a label, and only a start, an end and a goal reached are announced.
    ${start}=    Hours Ago    1
    Plant A Fast At    ${BASE}    ${start}    goal_hours=${16}
    Open The Fasting Screen
    Get Attribute    [data-testid="fasting-ring"]    role    ==    img
    Get Attribute    [data-testid="fasting-ring"]    aria-label    matches    elapsed of a goal of 16 hours$
    Get Element Count    [data-testid="fasting-current"] [aria-live]    ==    0
    Get Text    [data-testid="fasting-no-stages"]    contains    does not say what a fast does

Screenshots, And The Guide's Pictures
    [Documentation]    Light and dark, both languages, both widths, with the page's clock frozen
    ...    so the counter reads the same in every run. The 1366 px light pictures are the
    ...    guide's.
    [Tags]    screenshots
    Plant A Fast At    ${BASE}    ${PICTURE_START}    goal_hours=${16}
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
                Open The Fasting Screen    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Freeze The Page Clock At    ${FROZEN_AT}
                Get Property    [data-testid="fasting-ring"]    textContent    contains    14:12:34
                Take Screenshot    filename=${SHOTS}/fasting-${theme}-${language}-${width}
                ...    fullPage=${True}
                ${overflow}=    Evaluate JavaScript    ${None}
                ...    document.documentElement.scrollWidth - document.documentElement.clientWidth
                Should Be True    ${overflow} <= 1
                ...    msg=the Fasting screen overflows sideways at ${width} px in ${language}: ${overflow} px
                IF    ${width} == 1366 and '${theme}' == 'light'
                    Take Screenshot    filename=${IMAGES}/fasting-${language}    fullPage=${True}
                END
            END
        END
    END

The Edit Dialog And The Start Panel Fit A Narrow Polish Window
    [Documentation]    The two states the picture loop does not reach: the edit dialog over a
    ...    running fast, and the start panel with its time field open, both in Polish at 768
    ...    px, where the longer words wrap first.
    [Tags]    screenshots
    ${start}=    Hours Ago    5
    Plant A Fast At    ${BASE}    ${start}    goal_hours=${16}
    Open The Fasting Screen    pl    768
    Click    button[data-testid="fasting-edit-running"]
    Wait For Elements State    [data-testid="fasting-edit-dialog"]    visible
    Take Screenshot    filename=${SHOTS}/fasting-edit-light-pl-768    fullPage=${True}
    ${overflow}=    Evaluate JavaScript    ${None}
    ...    document.documentElement.scrollWidth - document.documentElement.clientWidth
    Should Be True    ${overflow} <= 1    msg=the edit dialog overflows sideways: ${overflow} px
    Keyboard Key    press    Escape
    Forget Fasts Except    ${BASE}    @{PLANTED}
    Open The Fasting Screen    pl    768
    Click    button[data-testid="fasting-goal-23"]
    Get Text    button[data-testid="fasting-goal-23"]    ==    23 godziny
    Click    button[data-testid="fasting-start-earlier"]
    Wait For Elements State    input[data-testid="fasting-start-at"]    visible
    Take Screenshot    filename=${SHOTS}/fasting-start-light-pl-768    fullPage=${True}
    ${overflow}=    Evaluate JavaScript    ${None}
    ...    document.documentElement.scrollWidth - document.documentElement.clientWidth
    Should Be True    ${overflow} <= 1    msg=the start panel overflows sideways: ${overflow} px

A First Fast Cannot Start Until A Goal Is Chosen
    [Documentation]    The application never chooses a goal. With no fast before, nothing is
    ...    selected and Start says why it is unavailable. Its own process: one that has never
    ...    seen a fast.
    [Setup]    No Operation
    [Teardown]    Stop The Application Process
    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-fasting-first
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${fresh}=    Get Base Url
    ${response}=    Put The Settings    ${fresh}    language=en    units=metric
    Should Be Equal As Integers    ${response}[status]    200
    Open The Fasting Screen    base=${fresh}
    Get Element States    button[data-testid="fasting-start-button"]    contains    disabled
    Wait For Elements State    [data-testid="fasting-choose-goal"]    visible
    Wait For Elements State    [data-testid="fasting-history-empty"]    visible
    FOR    ${hours}    IN    16    18    20    23
        Get Attribute    button[data-testid="fasting-goal-${hours}"]    aria-pressed    ==    false
    END
    Click    button[data-testid="fasting-goal-none"]
    Get Element States    button[data-testid="fasting-start-button"]    contains    enabled
    Click    button[data-testid="fasting-goal-other"]
    Get Element States    button[data-testid="fasting-start-button"]    contains    disabled
    Fill Text    input[data-testid="fasting-goal-hours"]    36,5
    Get Element States    button[data-testid="fasting-start-button"]    contains    enabled
    Click    button[data-testid="fasting-start-earlier"]
    Wait For Elements State    input[data-testid="fasting-start-at"]    visible
    Take Screenshot    filename=${SHOTS}/fasting-start-light-en-1366    fullPage=${True}
    Fill Text    input[data-testid="fasting-goal-hours"]    200
    Get Element States    button[data-testid="fasting-start-button"]    contains    disabled
