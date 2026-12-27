*** Settings ***
Documentation       Selecting a range on an activity's charts, in a real browser: a drag on one
...                 chart selects the same stretch on all of them, the panel under them reports
...                 the figures the server computed over the records, the laps the stretch shares
...                 time with are marked, the sliders do the same without a mouse, and one button
...                 clears it.
...
...                 The activity is planted so every figure is known before the browser opens:
...                 600 seconds sampled every second, the first 300 at 3 m/s and 130 bpm, the last
...                 300 at 2 m/s and 160 bpm, in two laps of 300 seconds. Over the whole of it
...                 that is 1.50 km at 6:40 /km and, weighted by time, 145 bpm.
...                 See src/open_garmin_insights/analytics/selection.py and
...                 docs/adr/0031-selecting-a-range-on-a-chart.md.

Library             Browser    timeout=20s
Library             Collections
Library             OgiProcess
Library             OgiSeed
Library             OperatingSystem

Resource            interface.resource

Force Tags          ui    selection    charts

Suite Setup         Start The Application With A Planted Activity
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images
${CHARTS}           4


*** Test Cases ***
Dragging Across One Chart Selects The Same Stretch On Every Chart
    [Tags]    smoke
    Open The Activity
    Drag Across The Heart Rate Chart    0.1    0.4
    Wait For Elements State    [data-testid="selection-used"]    visible
    ${widths}=    Selection Widths
    Length Should Be    ${widths}    ${CHARTS}
    FOR    ${width}    IN    @{widths}
        Should Be True    ${width} > 50    msg=a chart did not draw the selection: ${widths}
    END
    ${spread}=    Evaluate    max($widths) - min($widths)
    Should Be True    ${spread} <= 2    msg=the charts drew different stretches: ${widths}
    # The first half only, at 3 m/s and 130 bpm.
    Get Text    [data-testid="selection-stats"]    contains    130
    Get Text    [data-testid="selection-stats"]    contains    5:33
    Get Text    [data-testid="selection-announcement"]    contains    Selection from

The Laps The Stretch Shares Time With Are Marked
    Open The Activity
    Drag Across The Heart Rate Chart    0.1    0.4
    Wait For Elements State    tr[data-marked="true"] >> nth=0    visible
    Get Element Count    tr[data-marked="true"]    ==    1
    Drag Across The Heart Rate Chart    0.3    0.7
    Wait Until Keyword Succeeds    5s    200ms    Get Element Count    tr[data-marked="true"]    ==    2

The Sliders Select Without A Mouse, And The End Reaches The Last Record
    [Documentation]    One step left from the end selects 0:00 to 9:59, which leaves the last
    ...    second out; End takes the slider back to the last record, and the figures are then
    ...    the whole activity's.
    Open The Activity
    Focus    [data-testid="selection-end"]
    Keyboard Key    press    ArrowLeft
    Wait For Elements State    [data-testid="selection-used"]    visible
    Get Text    [data-testid="selection-used"]    contains    9:59
    Get Text    [data-testid="selection-used"]    contains    600 records
    Keyboard Key    press    End
    Wait Until Keyword Succeeds    5s    200ms
    ...    Get Text    [data-testid="selection-used"]    contains    601 records
    Get Text    [data-testid="selection-used"]    contains    10:00
    Get Text    [data-testid="selection-stats"]    contains    1.50
    Get Text    [data-testid="selection-stats"]    contains    6:40
    Get Text    [data-testid="selection-stats"]    contains    145
    ${widths}=    Selection Widths
    FOR    ${width}    IN    @{widths}
        Should Be True    ${width} > 50    msg=the sliders' stretch was not drawn: ${widths}
    END

Clearing Takes The Selection Off Every Chart
    Open The Activity
    Drag Across The Heart Rate Chart    0.2    0.5
    Wait For Elements State    [data-testid="selection-used"]    visible
    Click    [data-testid="range-selection"] >> button >> text=Clear selection
    Wait For Elements State    [data-testid="selection-used"]    detached
    ${widths}=    Selection Widths
    FOR    ${width}    IN    @{widths}
        Should Be True    ${width} < 1    msg=a chart kept the cleared selection: ${widths}
    END
    Get Element Count    tr[data-marked="true"]    ==    0
    Get Text    [data-testid="range-selection"]    contains    Drag across any chart

A Click Without A Drag Leaves The Selection Alone
    Open The Activity
    Drag Across The Heart Rate Chart    0.2    0.5
    Wait For Elements State    [data-testid="selection-used"]    visible
    ${before}=    Selection Widths
    ${box}=    Get BoundingBox    ${HEART_RATE}
    ${x}=    Evaluate    ${box}[x] + ${box}[width] * 0.8
    ${y}=    Evaluate    ${box}[y] + ${box}[height] / 2
    Mouse Button    click    ${x}    ${y}
    Sleep    300ms
    ${after}=    Selection Widths
    Should Be Equal    ${before}    ${after}

The Stretch Stays Drawn Through A Rebuild, A Resize And A Double Click
    [Documentation]    A theme or a language change rebuilds every chart, a narrower window
    ...    resizes them, and uPlot's own double click hides its rectangle. After each, every
    ...    chart must still show the one shared stretch, at the same width as the others.
    Open The Activity
    Drag Across The Heart Rate Chart    0.2    0.6
    Wait For Elements State    [data-testid="selection-used"]    visible
    Every Chart Shows The Stretch
    Click    button[data-testid="theme-toggle"]
    Sleep    300ms
    Every Chart Shows The Stretch
    Select Options By    select[data-testid="language-select"]    value    pl
    Sleep    300ms
    Every Chart Shows The Stretch
    Set Viewport Size    900    1000
    Sleep    500ms
    Every Chart Shows The Stretch
    # Not `Mouse Button` with a click count of two: measured, that reaches the page as one
    # click carrying a count and fires no `dblclick` at all, so the test could not fail.
    ${box}=    Get BoundingBox    ${HEART_RATE}
    ${x}=    Evaluate    int($box['width'] * 0.8)
    ${y}=    Evaluate    int($box['height'] / 2)
    Click With Options    ${HEART_RATE}    left    clickCount=2    position_x=${x}    position_y=${y}
    Sleep    300ms
    Every Chart Shows The Stretch
    Get Element States    [data-testid="selection-used"]    contains    visible

The Panel In Both Languages And Both Themes
    [Documentation]    For review against the visual design rules, and for the user guide. The
    ...    drawing must not push the page sideways at either width.
    [Tags]    screenshots
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
                Open The Activity    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Drag Across The Heart Rate Chart    0.25    0.6
                Wait For Elements State    [data-testid="selection-used"]    visible
                Sleep    200ms
                Take Screenshot    filename=${SHOTS}/selection-${theme}-${language}-${width}
                ...    selector=[data-testid="range-selection"]
                ${overflow}=    Evaluate JavaScript    ${None}
                ...    body=document.documentElement.scrollWidth - document.documentElement.clientWidth
                Should Be True    ${overflow} <= 1
                ...    msg=the selection overflows sideways at ${width} px in ${language}: ${overflow} px
                IF    ${width} == 1366 and '${theme}' == 'light'
                    Scroll To Element    [data-testid="range-selection"]
                    Take Screenshot    filename=${IMAGES}/selection-${language}
                END
            END
        END
    END


*** Keywords ***
Start The Application With A Planted Activity
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-selection
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    ${values}=    Evaluate    [(3.0, 130)] * 301 + [(2.0, 160)] * 300
    ${id}=    Seed One Activity    ${BASE}    filename=selection.fit    serial=${880000001}
    ...    name=Two halves    records=601    record_interval_s=1    duration_s=600
    ...    distance_m=1500    avg_speed_mps=2.5    avg_hr=145    total_ascent=${None}
    ...    laps=2    record_values=${values}    with_position=${False}
    Set Suite Variable    ${ACTIVITY}    ${id}
    # The first uPlot plot on the screen is the heart rate's, which the screen draws first.
    Set Suite Variable    ${HEART_RATE}    css=.u-over >> nth=0
    New Browser    ${BROWSER}    headless=${True}

Open The Activity
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/activities/${ACTIVITY}
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="range-selection"]    visible
    Wait For Elements State    ${HEART_RATE}    visible

Drag Across The Heart Rate Chart
    [Arguments]    ${from}    ${to}
    [Documentation]    Press at *from* of the plot's width, move to *to* and let go: the way a
    ...    hand selects, not a value written into the page.
    Scroll To Element    ${HEART_RATE}
    ${box}=    Get BoundingBox    ${HEART_RATE}
    ${y}=    Evaluate    ${box}[y] + ${box}[height] / 2
    ${x0}=    Evaluate    ${box}[x] + ${box}[width] * ${from}
    ${x1}=    Evaluate    ${box}[x] + ${box}[width] * ${to}
    Mouse Move    ${x0}    ${y}
    Mouse Button    down
    Mouse Move    ${x1}    ${y}    steps=8
    Mouse Button    up

Every Chart Shows The Stretch
    ${widths}=    Selection Widths
    Length Should Be    ${widths}    ${CHARTS}
    FOR    ${width}    IN    @{widths}
        Should Be True    ${width} > 50    msg=a chart lost the selection: ${widths}
    END
    ${spread}=    Evaluate    max($widths) - min($widths)
    Should Be True    ${spread} <= 2    msg=the charts drew different stretches: ${widths}

Selection Widths
    [Documentation]    The drawn width of every chart's selection rectangle, in pixels.
    ${widths}=    Evaluate JavaScript    ${None}
    ...    body=[...document.querySelectorAll('.u-select')].map(e => Math.round(e.getBoundingClientRect().width))
    RETURN    ${widths}
