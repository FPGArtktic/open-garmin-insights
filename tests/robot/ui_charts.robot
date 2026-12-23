*** Settings ***
Documentation       The Charts and Overview screens, in a real browser, over a seeded season.
...
...                 Twelve weeks of activities, sixty days of recovery and weight, and three weeks
...                 of diary, all synthetic and ending on the real today. Under test: a layout is
...                 built, saved and opened again; it can be rearranged from the keyboard; a
...                 stored layout this version cannot draw is shown as such rather than breaking
...                 the screen; and the Overview shows each screen's own figures, or on a new
...                 installation says where they would come from.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiCharts
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    charts

Suite Setup         Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images


*** Test Cases ***
The Overview Shows Each Screen's Own Figures
    [Documentation]    Composed from the endpoints the other screens use, so nothing here is a
    ...    figure of its own: the eaten total is the diary's, the estimate is said apart from it.
    [Tags]    smoke
    Open A Screen    /
    Wait For Elements State    [data-testid="overview-weeks"] canvas    visible
    Get Element Count    [data-testid="overview-activity"]    ==    5
    Wait For Elements State    [data-testid="overview-today"] >> text=kcal >> nth=0    visible
    ${ready}=    Evaluate JavaScript    ${None}    () => Math.round(performance.now())
    Log    The Overview had every panel filled ${ready} ms after navigation started.    console=${True}
    ${today}=    Get Text    [data-testid="overview-today"]
    Should Contain    ${today}    1,600
    Should Contain    ${today}    250 kcal
    ...    msg=the estimated part of today's energy was not said apart from the total
    Should Contain    ${today}    78.0
    ...    msg=the body weight shown is not the newest day's: ${today}
    ${recovery}=    Get Text    [data-testid="overview-recovery"]
    Should Contain    ${recovery}    52
    Click    [data-testid="overview-activity"] >> nth=0
    Wait For Elements State    button >> text=Back to the list    visible    10s

A Layout Is Built, Saved And Opened Again
    [Documentation]    The layout holds identifiers only, so opening it again fetches today's
    ...    figures. The screen opens on the layout saved last, not the first by name: the seed
    ...    already holds "Season", saved earlier.
    [Tags]    smoke
    Open A Screen    /charts
    Select Options By    select[data-testid="charts-layout"]    value    new
    Fill Text    input[data-testid="charts-name"]    Week
    Add A Chart    weekly_distance_m    12    running
    Add A Chart    resting_hr_bpm    90
    Add A Chart    intake_kcal    30
    Wait For Elements State    [data-testid="chart-card"] >> nth=2 >> canvas    visible
    Click    button[data-testid="charts-save"]
    Wait For Elements State    [data-testid="charts-saved"]    visible
    Reload
    Wait For Elements State    [data-testid="chart-card"] >> nth=2 >> canvas    visible
    ${name}=    Get Property    input[data-testid="charts-name"]    value
    Should Be Equal    ${name}    Week
    ${metrics}=    The Charts On Screen
    Should Be Equal    ${metrics}    ${{['weekly_distance_m', 'resting_hr_bpm', 'intake_kcal']}}
    Get Text    [data-testid="chart-estimated"]    contains    1 day
    ...    message=a day holding an estimate was not said to

A Chart Is Moved And Removed From The Keyboard
    [Documentation]    Arranging a layout must not need a mouse.
    Open A Screen    /charts
    Select Options By    select[data-testid="charts-layout"]    label    Season
    Wait For Elements State    [data-testid="chart-card"] >> nth=2    visible
    ${before}=    The Charts On Screen
    Focus    [data-testid="chart-card"] >> nth=0 >> [data-testid="chart-later"]
    Keyboard Key    press    Enter
    ${after}=    The Charts On Screen
    Should Be Equal    ${after}[0]    ${before}[1]
    Should Be Equal    ${after}[1]    ${before}[0]
    Get Text    [data-testid="charts-unsaved"]    contains    Not saved
    Focus    [data-testid="chart-card"] >> nth=0 >> [data-testid="chart-remove"]
    Keyboard Key    press    Enter
    ${left}=    The Charts On Screen
    Length Should Be    ${left}    2

A Stored Layout This Version Cannot Draw Never Breaks The Screen
    [Documentation]    Tolerant on read: a whole layout from elsewhere says it cannot be read,
    ...    and a single chart that cannot be drawn keeps its place and blocks saving until the
    ...    person removes it, rather than being dropped behind their back.
    Open A Screen    /charts
    Select Options By    select[data-testid="charts-layout"]    label    Old layout
    Wait For Elements State    [data-testid="charts-layout-problem"]    visible
    Wait For Elements State    button[data-testid="charts-save"]    disabled
    ...    message=a layout this version cannot read could be saved over
    Select Options By    select[data-testid="charts-layout"]    label    Partly readable
    Wait For Elements State    [data-testid="chart-problem"]    visible
    Wait For Elements State    [data-testid="chart-card"] >> nth=1 >> canvas    visible
    Wait For Elements State    button[data-testid="charts-save"]    disabled
    Get Text    [data-testid="charts-unsaveable"]    contains    Remove
    Click    [data-testid="chart-card"] >> nth=0 >> [data-testid="chart-remove"]
    Wait For Elements State    button[data-testid="charts-save"]    enabled

Two Layouts Cannot Share A Name, And The Screen Says So
    Open A Screen    /charts
    Select Options By    select[data-testid="charts-layout"]    value    new
    Fill Text    input[data-testid="charts-name"]    Season
    Add A Chart    weekly_duration_s    8
    Click    button[data-testid="charts-save"]
    Get Text    [data-testid="charts-save-error"]    contains    already has this name

Screenshots Of Charts And Overview
    [Documentation]    Light and dark, both languages, 1366 and 768 wide, and 1366x768 -- the
    ...    laptops this is aimed at. The guide's images are the English and Polish light ones.
    [Tags]    screenshot
    FOR    ${language}    IN    en    pl
        FOR    ${width}    ${height}    IN    1366    1000    768    1000    1366    768
            Open A Screen    /charts    ${language}    ${width}    ${height}
            Select Options By    select[data-testid="charts-layout"]    label    Season
            Wait For Elements State    [data-testid="chart-card"] >> nth=2 >> canvas    visible
            Take Screenshot    ${SHOTS}/charts-light-${language}-${width}x${height}    fullPage=${True}
            IF    ${width} == 1366 and ${height} == 1000
                Take Screenshot    filename=${IMAGES}/charts-${language}.png    fullPage=${True}
            END
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s    reason=the canvas is redrawn from the tokens
            Take Screenshot    ${SHOTS}/charts-dark-${language}-${width}x${height}    fullPage=${True}
            Click    button[data-testid="theme-toggle"]
            Go To    ${BASE}/
            Wait For Elements State    [data-testid="overview-weeks"] canvas    visible
            Wait For Load State    networkidle
            Take Screenshot    ${SHOTS}/overview-light-${language}-${width}x${height}    fullPage=${True}
            IF    ${width} == 1366 and ${height} == 1000
                Take Screenshot    filename=${IMAGES}/overview-${language}.png    fullPage=${True}
            END
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s
            Take Screenshot    ${SHOTS}/overview-dark-${language}-${width}x${height}    fullPage=${True}
        END
    END

A New Installation's Overview Says Where The Figures Come From
    [Documentation]    Its own process, over an empty database. The one empty state for the whole
    ...    screen leads to the Data screen, where files are uploaded and Garmin is connected.
    [Tags]    smoke
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-charts-empty
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Seed A Season Into    ${dir}    empty=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    Open A Screen    /
    Wait For Elements State    [data-testid="overview-empty"]    visible
    Get Element Count    [data-testid="overview-weeks"]    ==    0
    Take Screenshot    ${SHOTS}/overview-empty-light-en-1366    fullPage=${True}
    Click    [data-testid="overview-data-link"]
    Wait For Elements State    [data-testid="drop-zone"]    visible    10s
    Open A Screen    /charts
    Wait For Elements State    [data-testid="charts-empty"]    visible


*** Keywords ***
Start The Seeded Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-charts
    Remove Directory    ${dir}    recursive=${True}
    ${seeded}=    Seed A Season Into    ${dir}
    Should Be True    ${seeded}[activities] > 40
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open A Screen
    [Arguments]    ${path}    ${language}=en    ${width}=1366    ${height}=1000
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}${path}
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Load State    networkidle

Add A Chart
    [Arguments]    ${metric}    ${range}    ${sport}=${EMPTY}
    Select Options By    select[data-testid="charts-add-metric"]    value    ${metric}
    Select Options By    select[data-testid="charts-add-range"]    value    ${range}
    IF    '${sport}'
        Select Options By    select[data-testid="charts-add-sport"]    value    ${sport}
    END
    Click    button[data-testid="charts-add"]

The Charts On Screen
    ${cards}=    Get Elements    [data-testid="chart-card"]
    ${metrics}=    Create List
    FOR    ${card}    IN    @{cards}
        ${metric}=    Get Attribute    ${card}    data-metric
        Append To List    ${metrics}    ${metric}
    END
    RETURN    ${metrics}
