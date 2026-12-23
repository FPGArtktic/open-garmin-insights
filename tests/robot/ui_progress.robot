*** Settings ***
Documentation       Progress inside one session type, in a real browser against uploaded runs.
...
...                 Twelve runs four days apart at 140 bpm, each 0.02 m/s faster than the one
...                 before, uploaded as FIT files the way a user puts them in, plus a second run
...                 six hours after the twelfth and an interval session two days later. The
...                 first five have no history to be typed against, so eight easy runs carry the
...                 line, two of them on one day. Their efficiency runs from 2.70 x 60 / 140 =
...                 1.157 to 2.82 x 60 / 140 = 1.209 metres per beat; those figures are worked
...                 out from the seed, not read off the screen, and the backend suite checks the
...                 slope itself (progress.robot).
...
...                 One application serves the suite. The first test runs before anything is
...                 uploaded, on purpose: it owns the empty state, and reordering the suite will
...                 break it loudly. Every later test seeds through the same keyword, which
...                 uploads once.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiSeed
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    progress

Suite Setup         Start The Application
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images
${SEEDED}           ${False}


*** Test Cases ***
With No Typed Session The Screen Says Why
    [Documentation]    Before any upload there is nothing to compare, and the screen says what
    ...    gives a session its type rather than drawing an empty chart.
    [Tags]    smoke
    Open The Progress Screen
    Wait For Elements State    [data-testid="progress-empty"]    visible
    Get Element Count    canvas    ==    0
    Get Text    [data-testid="progress-empty"]    contains    earlier sessions of the same sport

Eight Easy Runs Draw A Line, And The Basis Is Written Out
    [Documentation]    The busiest type is chosen first, and the type's first measure. The basis
    ...    names the type, the sport and the dates; the series names what it held constant and
    ...    how many sessions it has; the sentence under the chart gives the line's two ends.
    [Tags]    smoke
    The Improving Runs Are Seeded
    Open The Progress Screen
    The Series Is Drawn
    Get Selected Options    select[data-testid="progress-sport"]    value    ==    running
    Get Selected Options    select[data-testid="progress-type"]    value    ==    easy
    Get Selected Options    select[data-testid="progress-metric"]    value    ==    efficiency
    Get Text    [data-testid="progress-basis"]    contains    Type: Easy. Running sessions from
    Get Text    [data-testid="progress-series-0"] h3    ==    Outdoors
    Get Text    [data-testid="progress-series-0"]    contains    8 sessions
    Get Text    [data-testid="progress-series-0"]    contains    Higher is better
    ${change}=    Get Text    [data-testid="progress-change-0"]
    Should Match Regexp    ${change}
    ...    ^Along the line: from 1\\.1[5-7] m/beat to 1\\.2[0-2] m/beat over 24 days\\.$
    ${rows}=    Get Element Count    [data-testid="progress-series-0"] tbody tr
    Should Be Equal As Integers    ${rows}    8
    # Outdoor runs carry grade-adjusted pace beside their pace, said where it comes from. These
    # are on level ground, so the adjustment changes nothing and the two columns agree.
    # The heading's own text, not as styled: the table sets its headings in capitals.
    ${heads}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelector('[data-testid="progress-series-0"] thead').textContent
    Should Contain    ${heads}    Grade-adjusted pace
    Get Text    [data-testid="progress-grade-note-0"]    contains    Minetti
    ${cells}=    Evaluate JavaScript    ${None}
    ...    () => Array.from(document.querySelectorAll('[data-testid="progress-series-0"] tbody tr')[0].children).map((c) => c.textContent.trim())
    Should Match Regexp    ${cells}[3]    ^\\d+:\\d\\d /km$
    Should Be Equal    ${cells}[4]    ${cells}[3]
    ...    msg=level ground was adjusted: pace ${cells}[3], grade-adjusted ${cells}[4]
    ...    msg=every session must be listed, not only the line drawn through them
    Get Text    [data-testid="progress-series-0"] tbody tr >> nth=0    contains    Second run
    Get Text    [data-testid="progress-series-0"] tbody tr >> nth=1    contains    Steady 12
    Get Element Count    [data-testid="progress-excluded"]    ==    0

The Same Answer In Polish And Imperial
    [Documentation]    A distance per heartbeat is yards in imperial, never a fraction of a mile,
    ...    and Polish writes a decimal comma and its own plural. 1.157 / 0.9144 = 1.265 and
    ...    1.209 / 0.9144 = 1.322.
    The Improving Runs Are Seeded
    ${response}=    Put The Settings    ${BASE}    language=pl    units=imperial
    Should Be Equal As Integers    ${response}[status]    200
    Open The Progress Screen
    The Series Is Drawn
    Get Text    [data-testid="progress-basis"]
    ...    contains    Rodzaj: Spokojny. Uwzględnione są treningi (Bieganie)
    Get Text    [data-testid="progress-series-0"] h3    ==    Na zewnątrz
    Get Text    [data-testid="progress-series-0"]    contains    8 treningów
    ${change}=    Get Text    [data-testid="progress-change-0"]
    Should Match Regexp    ${change}
    ...    ^Wzdłuż linii: z 1,2[5-7] yd/uderzenie na 1,3[1-3] yd/uderzenie w ciągu 24 dni\\.$

Choosing Another Measure Asks Once, And Says Which Way Is Better
    [Documentation]    Decoupling is a percentage, and lower is better. The selects set the
    ...    choice in their handlers rather than through effects that reset one another, so one
    ...    change is one request -- counted, not reasoned about.
    The Improving Runs Are Seeded
    Open The Progress Screen
    The Series Is Drawn
    Count The Progress Requests From Here
    Select Options By    select[data-testid="progress-metric"]    value    decoupling
    Wait For Elements State    [data-testid="progress-series-0"] >> text=Lower is better    visible
    Get Text    [data-testid="progress-series-0"] .unit    ==    %
    Sleep    600ms    # a second request would have gone out by now
    ${seen}=    The Progress Requests Seen
    Length Should Be    ${seen}    1    msg=one change of measure made these requests: ${seen}
    Should Contain    ${seen}[0]    metric=decoupling

A Type The Athlete Set Is Measured, Said, And Below The Minimum Has No Line
    [Documentation]    One run set to "long" by hand is the only long run: it is plotted, the
    ...    table says the athlete set its type, and the sentence says how many are needed and
    ...    how many there are. The type is handed back to the rules afterwards, so the easy
    ...    series the other tests read keeps its eight sessions.
    [Teardown]    Hand A Run Back To The Rules    11
    ${seeded}=    The Improving Runs Are Seeded
    Set The Type By Hand    ${seeded}[activity_ids][11]    long
    Open The Progress Screen
    The Series Is Drawn
    Select Options By    select[data-testid="progress-type"]    value    long
    Wait For Elements State    [data-testid="progress-withheld-0"]    visible
    Get Text    [data-testid="progress-withheld-0"]    ==
    ...    A trend line needs 7 comparable sessions; there are 1. Each one is shown on its own.
    Get Text    [data-testid="progress-series-0"] tbody tr >> nth=0    contains    you
    Get Element Count    [data-testid="progress-change-0"]    ==    0

Intervals Are Their Own Series, Named By The Rep Length, On A Pace Axis
    [Documentation]    Six repeats of 2:00 at 4.2 m/s cover about 504 m each, so the series is
    ...    the 500 m rung. Their planted pace is 1000 / 4.2 = 238 s, 3:58 /km; the segments are
    ...    found in smoothed speed, so each carries a few seconds of its own ramp and reads a
    ...    little slower (4:02, the figure the session-type panel shows for the same plan). The
    ...    range is the planted pace within 3%. One session is one point and no line.
    The Improving Runs Are Seeded
    Open The Progress Screen
    The Series Is Drawn
    Select Options By    select[data-testid="progress-type"]    value    intervals
    Wait For Elements State    [data-testid="progress-series-0"] h3 >> text=Reps of about    visible
    Get Selected Options    select[data-testid="progress-metric"]    value    ==    work_rate
    Get Text    [data-testid="progress-series-0"] h3    ==    Reps of about 500 m · Outdoors
    Get Text    [data-testid="progress-series-0"] .unit    ==    /km
    Get Text    [data-testid="progress-series-0"]    contains    Faster is better
    ${value}=    Get Text    [data-testid="progress-series-0"] tbody tr >> nth=0 >> td >> nth=2
    Should Match Regexp    ${value}    ^(3:5[2-9]|4:0[0-5]) /km$
    Get Text    [data-testid="progress-withheld-0"]    contains    there are 1
    Select Options By    select[data-testid="progress-metric"]    value    hr_recovery
    Wait For Elements State    [data-testid="progress-series-0"] >> text=Higher is better    visible
    Get Text    [data-testid="progress-series-0"] .unit    ==    bpm

A Session That Cannot Be Measured Is Listed With Its Reason
    [Documentation]    The oldest run has no earlier sessions, so it has no level of the
    ...    athlete's own. Set to tempo by hand, it is a tempo session with nothing to measure a
    ...    block against: no series, and a row saying why rather than a missing session.
    [Teardown]    Hand A Run Back To The Rules    0
    ${seeded}=    The Improving Runs Are Seeded
    Set The Type By Hand    ${seeded}[activity_ids][0]    tempo
    Open The Progress Screen
    The Series Is Drawn
    Select Options By    select[data-testid="progress-type"]    value    tempo
    Wait For Elements State    [data-testid="progress-excluded"]    visible
    Get Element Count    [data-testid="progress-series-0"]    ==    0
    Get Text    [data-testid="progress-no-series"]    contains    could be measured
    Get Text    [data-testid="progress-excluded"] h3    ==    1 session not measured
    Get Text    [data-testid="progress-excluded"] tbody tr >> nth=0    contains    Steady 01
    Get Text    [data-testid="progress-excluded"] tbody tr >> nth=0
    ...    contains    No level of your own to compare with

The List Leads To Progress, And Back Returns To It
    The Improving Runs Are Seeded
    Open The Application    /activities
    Wait For Elements State    table tbody tr >> nth=0    visible
    Click    [data-testid="open-progress"]
    The Series Is Drawn
    Click    button >> text=Back to the list
    Wait For Elements State    [data-testid="open-progress"]    visible
    ${path}=    Evaluate JavaScript    ${None}    () => location.pathname
    Should Be Equal    ${path}    /activities

Screenshots Of The Progress Screen
    [Documentation]    Light and dark, both languages, 1366 and 768 wide, and 1366x768 -- the
    ...    laptops this is aimed at. The guide's images are the English and Polish light ones.
    [Tags]    screenshot
    The Improving Runs Are Seeded
    FOR    ${language}    IN    en    pl
        ${response}=    Put The Settings    ${BASE}    language=${language}    units=metric
        Should Be Equal As Integers    ${response}[status]    200
        FOR    ${width}    ${height}    IN    1366    1000    768    1000    1366    768
            Open The Progress Screen    ${width}    ${height}
            The Series Is Drawn
            Take Screenshot    ${SHOTS}/progress-light-${language}-${width}x${height}
            ...    fullPage=${True}
            IF    ${width} == 1366 and ${height} == 1000
                Take Screenshot    filename=${IMAGES}/progress-${language}.png    fullPage=${True}
            END
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s    reason=the canvas is redrawn from the tokens
            Take Screenshot    ${SHOTS}/progress-dark-${language}-${width}x${height}
            ...    fullPage=${True}
            ${overflow}=    Evaluate JavaScript    ${None}
            ...    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
            Should Be Equal As Integers    ${overflow}    0
            ...    msg=the page scrolls sideways at ${width} px in ${language}
        END
    END


*** Keywords ***
Start The Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-progress
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

The Improving Runs Are Seeded
    [Documentation]    Uploads the twelve runs the first time it is called, and only then.
    IF    not ${SEEDED}
        ${report}=    Seed Improving Runs    ${BASE}    count=12    every_days=4
        ...    double_last=${True}    then_intervals=${True}
        Set Suite Variable    ${SEEDED}    ${True}
        Set Suite Variable    ${RUNS}    ${report}
    END
    RETURN    ${RUNS}

Open The Application
    [Arguments]    ${path}    ${width}=1366    ${height}=1000
    New Context    viewport={'width': ${width}, 'height': ${height}}    timezoneId=UTC
    New Page    ${BASE}${path}
    Wait For Elements State    nav[data-testid="main-nav"]    visible

Open The Progress Screen
    [Arguments]    ${width}=1366    ${height}=1000
    Open The Application    /activities/progress    ${width}    ${height}
    Wait For Elements State    [data-testid="progress"]    visible

The Series Is Drawn
    Wait For Elements State    [data-testid="progress-series-0"] canvas    visible

Count The Progress Requests From Here
    Evaluate JavaScript    ${None}
    ...    () => {
    ...        window.__seen = []
    ...        const real = window.fetch
    ...        window.fetch = (...args) => {
    ...            window.__seen.push(typeof args[0] === 'string' ? args[0] : args[0].url)
    ...            return real.apply(window, args)
    ...        }
    ...    }

The Progress Requests Seen
    ${seen}=    Evaluate JavaScript    ${None}
    ...    () => (window.__seen || []).filter((u) => u.includes('/api/progress?'))
    RETURN    ${seen}

Set The Type By Hand
    [Arguments]    ${activity_id}    ${type}
    Open The Application    /activities/${activity_id}
    Wait For Elements State    [data-testid="session-type-choose"]    visible
    Select Options By    [data-testid="session-type-choose"]    value    ${type}
    Wait For Elements State    [data-testid="session-type-yours"]    visible

Hand A Run Back To The Rules
    [Arguments]    ${index}
    Open The Application    /activities/${RUNS}[activity_ids][${index}]
    Wait For Elements State    [data-testid="session-type-choose"]    visible
    Select Options By    [data-testid="session-type-choose"]    value    ${EMPTY}
    Wait For Elements State    [data-testid="session-type-yours"]    detached
