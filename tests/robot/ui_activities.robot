*** Settings ***
Documentation       The Activities screens, clicked through in a real browser against real data.
...
...                 The other interface suite drives an empty application, so it can only prove a
...                 screen loads. This one seeds activities first and then asserts what the table
...                 and the detail screen actually show, which is the only place a mistake in the
...                 formatting, the units, the filter or the charts can be caught.
...
...                 The application owns the DuckDB file - one process owns the database - so the
...                 rows are put in the way a user puts them in: FIT files built in memory and
...                 uploaded to `/api/activities/import`. If that fails the suite fails here,
...                 rather than showing an empty screen and calling it an empty state.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.
...
...                 One application serves the whole suite, so the rows a test adds are still
...                 there for the next one. Every test therefore either filters to a sport from
...                 the seeded set - running 3, kayaking 2, hiking 1 - or addresses an activity by
...                 its own id. A test that needs an activity of its own gives it a sport outside
...                 that set, so the three counts above never move. The one exception is the
...                 first test, which owns the untouched table; it is first on purpose, and
...                 reordering the suite will break it loudly rather than quietly.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiSeed
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    activities

Suite Setup         Start The Application And Seed It
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
...                     AND    Stop Every Model Endpoint
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}                ${CURDIR}/../../build/robot/screenshots

# The fixture's defaults, repeated as the figures they produce on screen. Each one is worked out
# from the fixture rather than read off the running application, so a test states what the
# interface ought to say and not merely what it happens to say.
#
#   distance 8987.17 m -> 8.99 km, and 8987.17 / 1609.344 = 5.58 mi
#   moving time 3723.854 s -> rounded to 3724 -> 1:02:04
#   average speed 2.413 m/s -> 1000 / 2.413 = 414.4 s/km -> 6:54 /km
#                           -> 1609.344 / 2.413 = 666.9 s/mi -> 11:07 /mi
#   elevation gain 38 m -> 38 / 0.3048 = 124.7 ft -> 125 ft
#   average heart rate 141 bpm, 7 heart-rate zones, 2 laps
${KM}                   8.99
${MILES}                5.58
${MOVING_TIME}          1:02:04
${PACE_PER_KM}          6:54
${PACE_PER_MILE}        11:07
${ASCENT_FEET}          125
${ASCENT_METRES}        38
${ZONES}                7


*** Keywords ***
Start The Application And Seed It
    [Documentation]    One application for the whole suite, on a throwaway data directory, with a
    ...    set of activities whose number per sport is spelled out so a count on screen can be
    ...    read against the line that put it there.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-activities
    Remove Directory    ${dir}    recursive=${True}
    Start A Tile Server
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    ${report}=    Seed Sports    ${BASE}    running=3    kayaking=2    hiking=1
    Should Be Equal As Integers    ${report}[status]    200
    ...    msg=Seeding the application failed; every assertion below would be meaningless
    Should Be Equal As Integers    ${report}[imported]    6
    Should Be Equal As Integers    ${report}[errors]    0
    New Browser    ${BROWSER}    headless=${True}

Open The Application
    [Arguments]    ${path}=/    ${width}=1280    ${height}=900    ${timezone}=UTC
    # The time zone is explicit because a date-only string is parsed as UTC midnight: a browser
    # west of Greenwich prints the day before unless the code says otherwise. A CI runner is UTC,
    # so without naming a zone the date tests cannot fail and prove nothing.
    New Context    viewport={'width': ${width}, 'height': ${height}}    timezoneId=${timezone}
    New Page    ${BASE}${path}
    # By a hook rather than by its tag: once a library needs paging there are two navigations on
    # the page, and a bare `nav` stops matching one thing. Not by its label, which is translated
    # -- `Main` in English and `Menu główne` in Polish. That only started to matter once the
    # language reached the server: this keyword opens a fresh context, which used to discard the
    # Polish chosen by the iteration before it, and now reads it back from `/api/meta`.
    Wait For Elements State    nav[data-testid="main-nav"]    visible

Open The Activities List
    [Arguments]    ${width}=1280    ${height}=900
    [Documentation]    Open the list and wait for the table to hold rows, so no assertion below
    ...    races the fetch and passes against a loading state.
    Open The Application    /activities    ${width}    ${height}
    Wait For Elements State    table tbody tr >> nth=0    visible
    RETURN    ${None}

Open An Activity
    [Arguments]    ${activity_id}    ${width}=1280    ${height}=900    ${timezone}=UTC
    [Documentation]    A cold load straight to one activity, the way a bookmark opens it. The zone
    ...    is passed on because this opens a context of its own: a date assertion made here without
    ...    it would silently run in UTC and could never fail.
    Open The Application    /activities/${activity_id}    ${width}    ${height}    ${timezone}
    Wait For Elements State    h2 >> nth=0    visible

Choose The Sport
    [Arguments]    ${label}
    [Documentation]    The filter is a plain labelled select, chosen by its visible option text.
    Select Options By    .filter select    label    ${label}
    Sleep    300ms

Filter By Sport
    [Arguments]    ${sport}
    [Documentation]    Selects by the option's value, which is the bare sport key, rather than by
    ...    its label, which carries a count. A test that names the count breaks the moment another
    ...    test in this suite seeds the same sport, and the suite shares one database.
    Select Options By    .filter select    value    ${sport}
    Sleep    300ms

Choose The Units
    [Arguments]    ${system}
    Select Options By    select#unit-select    value    ${system}
    Sleep    200ms

Choose The Language
    [Arguments]    ${language}
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Sleep    200ms

Cells In Column
    [Arguments]    ${header}
    [Documentation]    Every cell of the column under *header*, found by the header's position
    ...    rather than by a fixed index, so reordering the columns does not silently move an
    ...    assertion onto the wrong one. Fails when there is no such column, because an
    ...    assertion against an empty list of cells would pass for the wrong reason.
    ${cells}=    Evaluate JavaScript    ${None}
    ...    (header) => {
    ...        const table = document.querySelector('table')
    ...        if (!table) return []
    ...        const heads = [...table.querySelectorAll('thead th')].map(th => th.textContent.trim())
    ...        const column = heads.indexOf(header)
    ...        if (column < 0) return {missing: heads}
    ...        return {cells: [...table.querySelectorAll('tbody tr')]
    ...            .map(row => row.children[column]?.textContent.trim() ?? '')}
    ...    }
    ...    arg=${header}
    Should Not Contain    ${cells}    missing
    ...    msg=There is no column headed "${header}"; the table has ${cells}
    RETURN    ${cells}[cells]

Wait For The Column
    [Arguments]    ${header}
    [Documentation]    Give the interface a moment to re-render after a language change before a
    ...    column is read by its heading.
    Wait Until Keyword Succeeds    15x    200ms    Cells In Column    ${header}

Stat Named
    [Arguments]    ${label}
    [Documentation]    One figure from the detail screen's stat row, as "value unit".
    ...    StatRow puts the number and the unit in separate elements, and the label is uppercased
    ...    by the stylesheet, so reading the text of the whole block gives neither.
    ${value}=    Evaluate JavaScript    ${None}
    ...    (label) => {
    ...        const wanted = label.toLowerCase()
    ...        for (const stat of document.querySelectorAll('.stats .stat')) {
    ...            const term = stat.querySelector('dt')?.textContent.trim().toLowerCase()
    ...            if (term !== wanted) continue
    ...            const number = stat.querySelector('.num')?.textContent.trim() ?? ''
    ...            const unit = stat.querySelector('.unit')?.textContent.trim() ?? ''
    ...            return unit ? number + ' ' + unit : number
    ...        }
    ...        return ''
    ...    }
    ...    arg=${label}
    RETURN    ${value}

Painted Canvases
    [Documentation]    Every canvas on the page with its size and a count of the pixels it has
    ...    actually painted. Pixels are sampled rather than all read: the point is to tell a drawn
    ...    chart from a blank one, not to measure it.
    ${charts}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('canvas')].map(canvas => {
    ...        const context = canvas.getContext('2d')
    ...        let painted = 0
    ...        if (context && canvas.width && canvas.height) {
    ...            const pixels = context.getImageData(0, 0, canvas.width, canvas.height).data
    ...            for (let at = 3; at < pixels.length; at += 160) {
    ...                if (pixels[at] > 0) painted += 1
    ...            }
    ...        }
    ...        return {width: canvas.width, height: canvas.height, painted}
    ...    })
    RETURN    ${charts}

Chart Captions
    [Documentation]    Each chart's caption as "metric unit", which is what the axis claims to
    ...    be showing.
    ${captions}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('figure figcaption')].map(caption => {
    ...        const label = caption.querySelector('.label')?.textContent.trim() ?? ''
    ...        const unit = caption.querySelector('.unit')?.textContent.trim() ?? ''
    ...        return (label + ' ' + unit).trim()
    ...    })
    RETURN    ${captions}

Fill Colour Of The Last Zone
    [Documentation]    The painted colour of the hardest zone's bar, resolved by the browser, so
    ...    the assertion compares what was drawn rather than which token was named.
    ${colour}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const bars = [...document.querySelectorAll('[role="progressbar"] .fill')]
    ...        const last = bars[bars.length - 1]
    ...        return last ? getComputedStyle(last).backgroundColor : ''
    ...    }
    RETURN    ${colour}

Focused Control
    [Documentation]    What the keyboard is on: its tag, its href if it has one, and whether the
    ...    browser is drawing a focus ring around it.
    ${focused}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const element = document.activeElement
    ...        return {
    ...            tag: element.tagName,
    ...            href: element.getAttribute('href') ?? '',
    ...            outline: getComputedStyle(element).outlineStyle,
    ...        }
    ...    }
    RETURN    ${focused}

Script Bytes Fetched
    [Documentation]    How much JavaScript the page has fetched so far, so a lazily loaded chunk
    ...    can be told from one that was there all along.
    ${bytes}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource')
    ...        .filter(entry => entry.name.endsWith('.js'))
    ...        .reduce((total, entry) => total + (entry.transferSize || entry.encodedBodySize || 0), 0)
    RETURN    ${bytes}

Script Chunks Fetched
    [Documentation]    The file name of every script the page has fetched so far, without its
    ...    path, so a chunk can be named rather than weighed.
    ${names}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource')
    ...        .filter(entry => entry.name.endsWith('.js'))
    ...        .map(entry => entry.name.split('/').pop())
    RETURN    ${names}

Console Errors On The Page
    ${log}=    Get Console Log    full=${True}
    ${errors}=    Evaluate    [e.get("text", "") for e in $log if e.get("type") == "error"]
    RETURN    ${errors}


*** Test Cases ***
# --------------------------------------------------------------------------
# The table shows what was uploaded
# --------------------------------------------------------------------------

The Activities Table Shows The Activities That Were Uploaded
    [Documentation]    The whole path in one test: a FIT file uploaded through the real endpoint
    ...    reaches the table with its figures formatted. Six were seeded, newest first, and the
    ...    newest is the hiking one.
    [Tags]    smoke
    Open The Activities List
    ${rows}=    Get Element Count    table tbody tr
    Should Be Equal As Integers    ${rows}    6
    ${sports}=    Cells In Column    Sport
    Should Be Equal    ${sports}
    ...    ${{ ["Hiking", "Kayaking", "Kayaking", "Running", "Running", "Running"] }}
    ...    msg=The table is not in newest-first order, or a sport is not being translated

The Count Badge Follows The Filter
    [Documentation]    The badge reads the total the API reports for the current filter, not the
    ...    number of rows drawn, so it has to stay right once there is more than one page and it
    ...    has to narrow with the filter.
    Open The Activities List
    Get Text    h2 >> nth=0    contains    Activities
    Choose The Sport    Kayaking (2)
    Get Element States    text="2 activities"    contains    visible
    Choose The Sport    Hiking (1)
    Get Element States    text="1 activity"    contains    visible

Each Figure Is Formatted With Its Unit
    [Documentation]    Every number in the table goes through the formatters, so one wrong unit
    ...    or one wrong rounding shows here and nowhere else. Metric is the default, including on
    ...    an English interface.
    [Tags]    smoke    units
    Open The Activities List
    ${distance}=    Cells In Column    Distance
    Should Be Equal    ${distance}[0]    ${KM} km
    ${duration}=    Cells In Column    Moving time
    Should Be Equal    ${duration}[0]    ${MOVING_TIME}
    ${ascent}=    Cells In Column    Elevation gain
    Should Be Equal    ${ascent}[0]    ${ASCENT_METRES} m
    ${hr}=    Cells In Column    Average heart rate
    Should Be Equal    ${hr}[0]    141 bpm

A Pace Sport Shows A Pace And A Paddle Shows A Speed
    [Documentation]    The same average speed is shown as minutes per kilometre for a run and as
    ...    kilometres per hour for a kayak, because that is how each is read.
    [Tags]    units
    Open The Activities List
    ${rate}=    Cells In Column    Pace / speed
    ${sports}=    Cells In Column    Sport
    ${paddle}=    Evaluate    $rate[$sports.index("Kayaking")]
    ${run}=    Evaluate    $rate[$sports.index("Running")]
    Should Be Equal    ${run}    ${PACE_PER_KM} /km
    Should Be Equal    ${paddle}    8.7 km/h

The Sport Filter Narrows The Table And Counts Each Sport
    [Documentation]    The options carry the number of activities per sport, straight from the
    ...    database, so a filter that showed the wrong rows would also show the wrong count.
    [Tags]    smoke
    Open The Activities List
    Get Element States    .filter select >> option >> text="Running (3)"    contains    attached
    Get Element States    .filter select >> option >> text="Kayaking (2)"    contains    attached
    Choose The Sport    Running (3)
    ${sports}=    Cells In Column    Sport
    Should Be Equal    ${sports}    ${{ ["Running", "Running", "Running"] }}
    Choose The Sport    Hiking (1)
    ${sports}=    Cells In Column    Sport
    Should Be Equal    ${sports}    ${{ ["Hiking"] }}
    Choose The Sport    All sports
    ${rows}=    Get Element Count    table tbody tr
    Should Be Equal As Integers    ${rows}    6

# --------------------------------------------------------------------------
# From the table to one activity and back
# --------------------------------------------------------------------------

Clicking An Activity Opens It And The Heading Stays On Activities
    [Documentation]    A detail path is still the Activities screen, so the heading and the
    ...    highlighted navigation item must not fall back to Overview.
    [Tags]    smoke    navigation
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    button >> text=Back to the list    visible
    Get Text    h1    ==    Activities
    Get Text    nav >> a[aria-current="page"]    ==    Activities
    ${url}=    Get Url
    Should Match Regexp    ${url}    /activities/fit-[0-9a-f]+$

The Back Button Returns To The List
    [Tags]    navigation
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    button >> text=Back to the list    visible
    Click    button >> text=Back to the list
    Wait For Elements State    table tbody tr >> nth=0    visible
    ${rows}=    Get Element Count    table tbody tr
    Should Be Equal As Integers    ${rows}    6

A Bookmarked Activity Opens On A Cold Load
    [Documentation]    The server answers any page path with the shell, so a deep link to one
    ...    activity has to be resolved by the router and then fetched, not only reached by
    ...    clicking.
    [Tags]    smoke    navigation
    ${id}=    Seed One Activity    ${BASE}    filename=deep-link.fit    serial=${770000001}
    ...    sport=swimming    name=Deep link
    Open An Activity    ${id}
    Get Element States    text="Deep link"    contains    visible
    Get Text    h1    ==    Activities

An Activity That Does Not Exist Says So Instead Of Hanging
    [Documentation]    A stale bookmark must reach the error state with a way back, not a
    ...    permanent loading skeleton.
    [Tags]    navigation
    Open The Application    /activities/fit-0000000000000000
    Wait For Elements State    text="Could not load this"    visible
    Get Element States    button >> text=Back to the list    contains    visible

# --------------------------------------------------------------------------
# Units are a display choice, and they change the screen, not the data
# --------------------------------------------------------------------------

The Interface Starts In Metric Even In English
    [Documentation]    Metric is the default everywhere, including on an English interface: the
    ...    watch records metric and the database stores metric.
    [Tags]    smoke    units
    Open The Activities List
    ${chosen}=    Get Selected Options    select#unit-select    value
    Should Be Equal    ${chosen}    ${{ ["metric"] }}

Choosing Imperial Changes Every Figure In The Table At Once
    [Documentation]    Nothing is refetched: the same metres are shown differently, so the whole
    ...    row has to move together or the interface ends up half in one system.
    [Tags]    smoke    units
    Open The Activities List
    Choose The Units    imperial
    ${distance}=    Cells In Column    Distance
    Should Be Equal    ${distance}[0]    ${MILES} mi
    ${ascent}=    Cells In Column    Elevation gain
    Should Be Equal    ${ascent}[0]    ${ASCENT_FEET} ft
    ${hr}=    Cells In Column    Average heart rate
    Should Be Equal    ${hr}[0]    141 bpm    msg=Heart rate is not a unit the setting converts
    ${sports}=    Cells In Column    Sport
    ${rate}=    Cells In Column    Pace / speed
    ${run}=    Evaluate    $rate[$sports.index("Running")]
    ${paddle}=    Evaluate    $rate[$sports.index("Kayaking")]
    Should Be Equal    ${run}    ${PACE_PER_MILE} /mi
    Should Be Equal    ${paddle}    5.4 mph

Below A Mile Imperial Counts In Yards As Metric Counts In Metres
    [Documentation]    A 400 m rep is 437 yd, not 0.25 of anything. Metric drops to metres below
    ...    a kilometre, and imperial has to mirror it rather than print a fraction.
    [Tags]    units
    ${id}=    Seed One Activity    ${BASE}    filename=short.fit    serial=${770000002}
    ...    sport=swimming    name=Four hundred    distance_m=${400.0}    laps=1
    Open An Activity    ${id}
    ${metric}=    Stat Named    Distance
    Should Be Equal    ${metric}    400 m
    Choose The Units    imperial
    ${imperial}=    Stat Named    Distance
    Should Be Equal    ${imperial}    437 yd

The Unit Choice Is Remembered Across A Reload
    [Tags]    units
    Open The Activities List
    Choose The Units    imperial
    Reload
    Wait For Elements State    table tbody tr >> nth=0    visible
    ${chosen}=    Get Selected Options    select#unit-select    value
    Should Be Equal    ${chosen}    ${{ ["imperial"] }}
    # Filtered to the seeded runs, as the suite's own rule asks. Unfiltered, the first row was
    # whichever activity an earlier test seeded last -- a 400 m swim when this suite ran alone --
    # and the check only passed in a full run because other suites had moved the seeded dates.
    Filter By Sport    running
    ${distance}=    Cells In Column    Distance
    Should Be Equal    ${distance}[0]    ${MILES} mi

# --------------------------------------------------------------------------
# Polish, on these screens
# --------------------------------------------------------------------------

Polish Writes A Decimal Comma And Leaves The Unit Symbols Alone
    [Documentation]    Intl formats the number for the active locale, and the unit system only
    ...    chooses which unit it is. `km` and `mi` read the same in both languages, so a
    ...    translated symbol would be a mistake, not a nicety.
    [Tags]    smoke    i18n    units
    Open The Activities List
    Choose The Language    pl
    Choose The Sport    Wędrówka (1)
    ${distance}=    Cells In Column    Dystans
    Should Be Equal    ${distance}    ${{ ["8,99 km"] }}
    Choose The Units    imperial
    ${distance}=    Cells In Column    Dystans
    Should Be Equal    ${distance}    ${{ ["5,58 mi"] }}

Polish Translates The Sports And The Column Headings
    [Tags]    i18n
    Open The Activities List
    Choose The Language    pl
    Get Text    h2 >> nth=0    contains    Aktywności
    Choose The Sport    Bieganie (3)
    ${sports}=    Cells In Column    Sport
    Should Be Equal    ${sports}    ${{ ["Bieganie", "Bieganie", "Bieganie"] }}
    Get Element States    text="3 aktywności"    contains    visible
    Choose The Sport    Kajak (2)
    ${sports}=    Cells In Column    Sport
    Should Be Equal    ${sports}    ${{ ["Kajak", "Kajak"] }}

A Sport The Translations Do Not Know Keeps Its Own Name
    [Documentation]    A watch can report a sport this application has never heard of. Showing
    ...    the raw identifier is honest; showing a missing-key marker or an empty cell is not.
    [Tags]    i18n
    ${id}=    Seed One Activity    ${BASE}    filename=sup.fit    serial=${770000003}
    ...    sport=stand_up_paddleboarding    name=${None}
    Open An Activity    ${id}
    Get Text    h2 >> nth=0    contains    stand up paddleboarding
    Choose The Language    pl
    Get Text    h2 >> nth=0    contains    stand up paddleboarding

# --------------------------------------------------------------------------
# The states that are not the happy one
# --------------------------------------------------------------------------

An Activity With No Recorded Series Shows No Chart Panel
    [Documentation]    An activity entered without a series is ordinary, and the screen must drop
    ...    the chart rather than draw an empty one.
    [Tags]    states
    ${id}=    Seed One Activity    ${BASE}    filename=bare.fit    serial=${770000010}
    ...    sport=swimming    name=No series    records=0    laps=1
    Open An Activity    ${id}
    Get Element States    text="No series"    contains    visible
    Get Element Count    canvas    ==    0
    Get Element States    h2 >> text="Measurements over time"    contains    detached

An Activity Without Heart-Rate Zones Shows No Zone Panel
    [Documentation]    A session recorded without a heart-rate strap has no zone breakdown. The
    ...    panel is hidden, not left empty, and the rest of the screen still works.
    [Tags]    states
    ${id}=    Seed One Activity    ${BASE}    filename=nozones.fit    serial=${770000011}
    ...    sport=swimming    name=No zones    with_zones=${False}
    Open An Activity    ${id}
    Get Element States    text="No zones"    contains    visible
    Get Element States    h2 >> text="Heart rate zones"    contains    detached
    Get Element Count    [role="progressbar"]    ==    0

A Single-Lap Activity Shows No Laps Table
    [Documentation]    One lap is the whole activity, so a laps table of one row says nothing.
    [Tags]    states
    ${id}=    Seed One Activity    ${BASE}    filename=onelap.fit    serial=${770000012}
    ...    sport=swimming    name=One lap    laps=1
    Open An Activity    ${id}
    Get Element States    text="One lap"    contains    visible
    Get Element States    h2 >> text="Laps"    contains    detached

An Activity Without GPS Is Not Claimed To Have A Route
    [Documentation]    An indoor session has no positions. The badge is the screen's one claim
    ...    about GPS, and claiming a route that is not there would be a lie about the data.
    [Tags]    states    privacy
    ${indoor}=    Seed One Activity    ${BASE}    filename=indoor.fit    serial=${770000013}
    ...    sport=swimming    name=Indoors    with_position=${False}
    Open An Activity    ${indoor}
    Get Element States    text="Indoors"    contains    visible
    Get Element States    text="GPS route recorded"    contains    detached
    ${outdoor}=    Seed One Activity    ${BASE}    filename=outdoor.fit    serial=${770000014}
    ...    sport=swimming    name=Outdoors
    Open An Activity    ${outdoor}
    Get Element States    text="GPS route recorded"    contains    visible

A Pool Swim With No Speed Shows A Dash Rather Than A Nought
    [Documentation]    A missing figure is not a zero. The table prints an en dash so the row
    ...    stays readable, and nothing invents a pace from an absent speed.
    [Tags]    states
    ${id}=    Seed One Activity    ${BASE}    filename=pool.fit    serial=${770000015}
    ...    sport=swimming    name=Pool    avg_speed_mps=${None}    distance_m=${None}    laps=1
    Open An Activity    ${id}
    ${distance}=    Stat Named    Distance
    Should Be Equal    ${distance}    –
    # The dash keeps its unit here and not under Distance, because the two figures are built by
    # different helpers. It is defensible either way - the unit names what is missing - so the
    # test pins the choice rather than quietly asserting around it.
    ${pace}=    Stat Named    Average pace
    Should Be Equal    ${pace}    – /100 m
    ...    msg=A swim with no speed must still be labelled and united as a swim

# --------------------------------------------------------------------------
# The charts and the heart-rate zones
# --------------------------------------------------------------------------

The Charts Are Drawn, Not Merely Present
    [Documentation]    A canvas that renders nothing looks exactly like one that renders
    ...    correctly. So this reads the pixels: every chart must have a size and must have
    ...    painted something into it.
    [Tags]    smoke    charts
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    canvas >> nth=0    visible
    Get Element States    h2 >> text="Measurements over time"    contains    visible
    ${charts}=    Painted Canvases
    Should Be True    len($charts) >= 3
    ...    msg=Expected a chart for heart rate, pace and altitude; found ${charts}
    FOR    ${chart}    IN    @{charts}
        Should Be True    ${chart}[width] > 0 and ${chart}[height] > 0
        ...    msg=A chart has no size: ${chart}
        Should Be True    ${chart}[painted] > 0
        ...    msg=A chart painted nothing: ${chart}
    END
    ${errors}=    Console Errors On The Page
    Should Be Empty    ${errors}    msg=Drawing the charts logged a console error

Each Chart Is Labelled With Its Metric And Its Unit
    [Documentation]    An axis without a unit is a number without a meaning, and the project
    ...    requires the unit to be shown on every chart.
    [Tags]    charts    units
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    canvas >> nth=0    visible
    ${captions}=    Chart Captions
    Should Contain    ${captions}    Heart rate bpm
    Should Contain    ${captions}    Altitude m
    Choose The Units    imperial
    ${captions}=    Chart Captions
    Should Contain    ${captions}    Altitude ft
    ...    msg=The altitude axis kept its metric unit after the switch to imperial

Switching The Theme Redraws The Charts Instead Of Adding More
    [Documentation]    A canvas cannot be restyled once painted, so the chart is rebuilt when the
    ...    theme changes. Rebuilding has to replace the old one: a leak would show as a growing
    ...    pile of canvases and a screen that slowly fills up.
    [Tags]    charts    theme
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    canvas >> nth=0    visible
    ${before}=    Get Element Count    canvas
    Click    button[data-testid="theme-toggle"]
    Sleep    400ms
    ${after}=    Get Element Count    canvas
    Should Be Equal As Integers    ${before}    ${after}
    ...    msg=The theme change left ${after} canvases where there were ${before}
    ${charts}=    Painted Canvases
    FOR    ${chart}    IN    @{charts}
        Should Be True    ${chart}[painted] > 0    msg=A chart was blank after the theme change
    END

A Zone Bar Is Drawn For Every Zone The File Reports
    [Documentation]    The bars come one per zone in the file, and the label carries the
    ...    athlete's own boundaries, read from that activity rather than from a setting.
    [Tags]    smoke    charts
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    [role="progressbar"] >> nth=0    visible
    Get Element Count    [role="progressbar"]    ==    ${ZONES}
    Get Element States    [role="progressbar"][aria-label="Zone 0 · 0–94 bpm"]    contains    visible
    Get Element States    [role="progressbar"][aria-label="Zone 3 · 132–153 bpm"]
    ...    contains    visible
    # The open top zone must read 192+, never 192– or 192-null.
    Get Element States    [role="progressbar"][aria-label="Zone 6 · 192+ bpm"]    contains    visible

A Watch Set To Five Zones Still Reaches The Warmest Colour
    [Documentation]    Binding a colour to the zone index assumes seven zones, so a five-zone
    ...    watch would show its hardest zone in a moderate colour. The ramp is spread over
    ...    however many zones the file reports; this compares the top bar of a five-zone
    ...    activity against the top bar of a seven-zone one rather than naming a colour, because
    ...    the palette may legitimately change.
    [Tags]    charts
    ${seven}=    Seed One Activity    ${BASE}    filename=seven.fit    serial=${770000020}
    ...    sport=swimming    name=Seven zones
    Open An Activity    ${seven}
    Wait For Elements State    [role="progressbar"] >> nth=0    visible
    Get Element Count    [role="progressbar"]    ==    7
    ${warmest}=    Fill Colour Of The Last Zone
    ${five}=    Seed One Activity    ${BASE}    filename=five.fit    serial=${770000021}
    ...    sport=swimming    name=Five zones
    ...    zone_times=${{ [10.0, 20.0, 30.0, 40.0, 50.0] }}
    ...    zone_boundaries=${{ [100, 120, 140, 160] }}
    Open An Activity    ${five}
    Wait For Elements State    [role="progressbar"] >> nth=0    visible
    Get Element Count    [role="progressbar"]    ==    5
    Get Element States    [role="progressbar"][aria-label="Zone 4 · 160+ bpm"]    contains    visible
    ${top}=    Fill Colour Of The Last Zone
    Should Be Equal    ${top}    ${warmest}
    ...    msg=The hardest of five zones is ${top}, not the warmest colour ${warmest}

A Long Activity Is Downsampled And Says So
    [Documentation]    Charts never receive more than about two thousand points per series. The
    ...    badge is how the screen stays honest about having thinned the series, so it must
    ...    appear exactly when the series was thinned.
    [Tags]    charts    budget
    ${long}=    Seed One Activity    ${BASE}    filename=long.fit    serial=${770000022}
    ...    sport=swimming    name=Long one    records=2500    duration_s=${2500.0}
    Open An Activity    ${long}
    Wait For Elements State    canvas >> nth=0    visible
    # 2500 records over a cap of 2000 means a step of 2, so 1250 buckets come back. The figure
    # is worked out from the rule rather than read off the screen, or the badge could claim
    # anything and still pass.
    Get Element States    text="1250 points from 2500 records"    contains    visible
    ${short}=    Seed One Activity    ${BASE}    filename=short-series.fit    serial=${770000023}
    ...    sport=swimming    name=Short one    records=120    duration_s=${120.0}
    Open An Activity    ${short}
    Wait For Elements State    canvas >> nth=0    visible
    # A series that was not thinned must not claim it was.
    Get Element States    text=points from    contains    detached

# --------------------------------------------------------------------------
# Reaching it all without a mouse, and at the size of the laptop this is for
# --------------------------------------------------------------------------

The Table Is A Table, With Headings A Screen Reader Can Use
    [Documentation]    A grid of divs looks the same and reads as nothing. Every heading is a
    ...    `th` with a scope, the table carries a caption, and the numeric columns are aligned
    ...    right so a column of figures can be compared down the page.
    [Tags]    accessibility
    Open The Activities List
    ${shape}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const table = document.querySelector('table')
    ...        const heads = [...table.querySelectorAll('thead th')]
    ...        return {
    ...            headings: heads.length,
    ...            scoped: heads.filter(th => th.getAttribute('scope') === 'col').length,
    ...            caption: table.querySelector('caption')?.textContent.trim() ?? '',
    ...            rightAligned: [...table.querySelectorAll('tbody tr:first-child td')]
    ...                .filter(td => getComputedStyle(td).textAlign === 'right').length,
    ...        }
    ...    }
    Should Be True    ${shape}[headings] > 0
    Should Be Equal As Integers    ${shape}[headings]    ${shape}[scoped]
    ...    msg=A column heading has no scope
    Should Be Equal    ${shape}[caption]    Activities
    Should Be True    ${shape}[rightAligned] >= 4
    ...    msg=The numeric columns are not aligned right

Every Row Links To Its Activity With A Name, Not A Bare Arrow
    [Documentation]    An icon or an empty link is unusable with a screen reader, and the name
    ...    is what the link has to say.
    [Tags]    accessibility
    Open The Activities List
    Choose The Sport    Running (3)
    ${links}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('table tbody a')].map(a => ({
    ...        text: a.textContent.trim(), href: a.getAttribute('href') ?? ''
    ...    }))
    Should Be True    len($links) == 3
    FOR    ${link}    IN    @{links}
        Should Not Be Empty    ${link}[text]    msg=A row link has no accessible name
        Should Start With    ${link}[href]    /activities/
    END

The Filter, The Rows And The Controls Are All Reachable By Keyboard
    [Documentation]    Tab has to pass through the screen's own controls, and the focused one has
    ...    to be visible: full keyboard navigation with a visible focus ring is required.
    [Tags]    accessibility
    Open The Activities List
    Focus    .filter select
    ${focused}=    Focused Control
    Should Be Equal    ${focused}[tag]    SELECT
    Should Not Be Equal    ${focused}[outline]    none
    ...    msg=The focused filter showed no focus ring
    # Tab until a row link is reached, rather than assuming it is the very next stop: the number
    # of controls between the two is a layout decision, and this test is about reachability.
    ${reached}=    Set Variable    ${False}
    FOR    ${press}    IN RANGE    6
        Keyboard Key    press    Tab
        ${focused}=    Focused Control
        Should Not Be Equal    ${focused}[outline]    none
        ...    msg=A control on the tab path showed no focus ring: ${focused}
        IF    "${focused}[tag]" == "A" and "${focused}[href]".startswith("/activities/")
            ${reached}=    Set Variable    ${True}
            BREAK
        END
    END
    Should Be True    ${reached}
    ...    msg=Six presses of Tab from the filter never reached a row's link

The Screen Fits The Laptop This Is Aimed At
    [Documentation]    1366x768 is the resolution of the machines this application is for, so the
    ...    table must not need sideways scrolling of the page itself and the navigation must
    ...    still be there.
    [Tags]    accessibility    design
    Open The Activities List    1366    768
    ${overflow}=    Evaluate JavaScript    ${None}
    ...    () => ({
    ...        page: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    ...        nav: !!document.querySelector('nav a[aria-current="page"]'),
    ...        rows: document.querySelectorAll('table tbody tr').length,
    ...    })
    Should Be Equal As Integers    ${overflow}[page]    0
    ...    msg=The page scrolls sideways at 1366 px by ${overflow}[page] px
    Should Be True    ${overflow}[nav]
    Should Be True    ${overflow}[rows] > 0

The Table Fits Its Box In Polish At 1280 px
    [Documentation]    Polish headings are the longest, and the type column took the last of the
    ...    room: at 1280 px the table ran 11 px past its box and the last column was cut in the
    ...    README picture. The long numeric headings may break onto a second line instead.
    [Tags]    design    i18n
    Open The Activities List    1280    800
    Choose The Language    pl
    # The seeded runs, whose names are the sport's: other tests add names and sports of their own
    # chosen to be awkward, and the point here is the headings, not those.
    Filter By Sport    running
    ${over}=    Evaluate JavaScript    ${None}
    ...    () => { const wrap = document.querySelector('.wrap'); return wrap.scrollWidth - wrap.clientWidth }
    Should Be Equal As Integers    ${over}    0
    ...    msg=The activity table scrolls sideways by ${over} px in Polish at 1280 px
    Choose The Language    en

Neither Screen Logs A Console Error
    [Documentation]    A caught-and-logged failure is invisible in a screenshot and fatal in use.
    [Tags]    smoke    design
    Open The Activities List
    ${errors}=    Console Errors On The Page
    Should Be Empty    ${errors}    msg=The activities list logged a console error
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    canvas >> nth=0    visible
    ${errors}=    Console Errors On The Page
    Should Be Empty    ${errors}    msg=The activity detail screen logged a console error

# --------------------------------------------------------------------------
# What the page fetches, and what it does not
# --------------------------------------------------------------------------

Nothing On These Screens Is Fetched From The Internet
    [Documentation]    The hard constraint, checked where the charts are: uPlot and its stylesheet
    ...    are bundled, so the only host either screen may contact is the application itself.
    [Tags]    smoke    offline    privacy
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    canvas >> nth=0    visible
    ${hosts}=    Evaluate JavaScript    ${None}
    ...    () => [...new Set(performance.getEntriesByType('resource')
    ...        .map(entry => new URL(entry.name).host))]
    ${expected}=    Evaluate    "${BASE}".split("//")[1]
    FOR    ${host}    IN    @{hosts}
        Should Be Equal    ${host}    ${expected}
        ...    msg=The activity screens fetched something from ${host}
    END

The Chart Library Is Not Loaded Until A Chart Is Drawn
    [Documentation]    Every screen is a lazily loaded route, and opening one activity fetches no
    ...    chart code: it came with the screens that draw charts. The one chunk the detail may
    ...    fetch is the tile map (Leaflet, ADR 0007), lazily, on this screen only. It can arrive
    ...    before or after the chart is drawn -- on Windows 11 before, on Linux after
    ...    (2026-12-27) -- so it is told apart by its name, never by timing.
    [Tags]    budget
    Open The Application    /
    ${before}=    Script Bytes Fetched
    Click    nav >> a >> text="Activities"
    Wait For Elements State    table tbody tr >> nth=0    visible
    ${listed}=    Script Bytes Fetched
    Should Be True    ${listed} > ${before}
    ...    msg=Opening the Activities screen fetched no code at all, so it is not a lazy route
    ${on_list}=    Script Chunks Fetched
    Should Not Contain Match    ${on_list}    RouteTileMap-*
    ...    msg=The tile map was fetched for the list, which draws no map
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    canvas >> nth=0    visible
    ${on_detail}=    Script Chunks Fetched
    ${new}=    Evaluate    [name for name in $on_detail if name not in $on_list]
    ${unexpected}=    Evaluate    [name for name in $new if not name.startswith('RouteTileMap-')]
    Should Be Empty    ${unexpected}
    ...    msg=Opening one activity fetched more code than the tile map: ${unexpected}

The Screens Are Quiet When Nothing Is Happening
    [Documentation]    No polling: an idle tab must make no requests at all, so a laptop is not
    ...    kept awake by a screen nobody is looking at.
    [Tags]    budget
    Open The Activities List
    ${before}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource').length
    Sleep    3s
    ${after}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource').length
    Should Be Equal As Integers    ${before}    ${after}
    ...    msg=The idle screen made ${after} - ${before} further requests

# --------------------------------------------------------------------------
# Paging. Last in the file: it seeds more activities than everything above has
# together, and the contract in this suite's documentation depends on that.
# --------------------------------------------------------------------------

A Library Longer Than One Page Is Paged, Not Truncated
    [Documentation]    The API pages at fifty. Without a pager the fifty-first activity would
    ...    simply not exist as far as the interface is concerned, which is the worst kind of
    ...    missing data: silent.
    [Tags]    smoke    paging
    ${report}=    Seed Activities    ${BASE}    55    cycling
    Should Be Equal As Integers    ${report}[imported]    55
    Open The Activities List
    Choose The Sport    Cycling (55)
    Get Element Count    table tbody tr    ==    50
    Get Element States    text="1–50 of 55"    contains    visible
    Get Element States    nav[aria-label="Pages"]    contains    visible

The Pager Walks To The End And Stops There
    [Documentation]    Previous is dead on the first page and Next on the last, so a user cannot
    ...    page into an empty table.
    [Tags]    paging
    Open The Activities List
    Choose The Sport    Cycling (55)
    Get Element States    nav[aria-label="Pages"] >> button >> text=Previous    contains    disabled
    Click    nav[aria-label="Pages"] >> button >> text=Next
    Wait For Elements State    text="51–55 of 55"    visible
    Get Element Count    table tbody tr    ==    5
    Get Element States    nav[aria-label="Pages"] >> button >> text=Next    contains    disabled
    Get Element States    nav[aria-label="Pages"] >> button >> text=Previous    contains    enabled

Changing The Filter Starts Again At The First Page
    [Documentation]    Page three of everything is not page three of running. Keeping the offset
    ...    would show an empty table and look like a sport with no activities in it.
    [Tags]    paging
    Open The Activities List
    Choose The Sport    Cycling (55)
    Click    nav[aria-label="Pages"] >> button >> text=Next
    Wait For Elements State    text="51–55 of 55"    visible
    Choose The Sport    Running (3)
    ${sports}=    Cells In Column    Sport
    Should Be Equal    ${sports}    ${{ ["Running", "Running", "Running"] }}
    Get Element States    nav[aria-label="Pages"]    contains    detached
    # Three activities do not need a pager

The First Tab On A Screen Offers A Way Past The Navigation
    [Documentation]    Nine navigation items stand between the top of the document and the
    ...    content, and a keyboard user tabs through every one of them on arrival at every
    ...    screen. The first stop must be a way past them, hidden until it is focused so it costs
    ...    a mouse user nothing, and it must actually move focus into the content.
    [Tags]    accessibility
    Open The Activities List
    # From the very top of the document, as a keyboard user arrives.
    Evaluate JavaScript    ${None}    () => document.body.focus()
    Keyboard Key    press    Tab
    Sleep    250ms    # it slides into view; 120 ms by the stylesheet
    ${first}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const a = document.activeElement
    ...        if (!a || a === document.body) return 'nothing'
    ...        const box = a.getBoundingClientRect()
    ...        return a.tagName.toLowerCase() + '|' + (a.textContent || '').trim()
    ...            + '|' + (box.width > 0 && box.height > 0 && box.top >= 0)
    ...    }
    Should Contain    ${first}    Skip to content
    ...    msg=The first thing a keyboard user reaches is ${first}, not a way past the navigation
    Should End With    ${first}    |true
    ...    msg=The skip link is focused but not on screen: ${first}
    Keyboard Key    press    Enter
    Sleep    300ms
    # Named, not merely "somewhere inside main": the region contains itself, so a test that only
    # asks `contains` passes when focus is on the region - which is the target this interface
    # deliberately does not use, because a keyboard activation then outlines the whole content
    # area. A skip link is only ever activated by keyboard, so it is the worst place for it.
    ${landed}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const a = document.activeElement
    ...        if (!a || a === document.body) return 'body'
    ...        return a.tagName.toLowerCase()
    ...    }
    Should Be Equal    ${landed}    h2
    ...    msg=Following the skip link put focus on ${landed}, not on the heading of the content

Opening An Activity Moves Focus Into The New Screen
    [Documentation]    Clicking a row replaces the table the link lived in, so the element that
    ...    had focus stops existing and the browser drops focus to the document body. A keyboard
    ...    user is then back at the top of the page with no idea anything happened, and a screen
    ...    reader announces nothing. Focus has to land in the new screen instead.
    [Tags]    accessibility
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    h1, h2    visible
    Sleep    400ms
    ${where}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const active = document.activeElement
    ...        if (!active || active === document.body) return 'body'
    ...        return active.tagName.toLowerCase() + (active.id ? '#' + active.id : '')
    ...    }
    Should Not Be Equal    ${where}    body
    ...    msg=After opening an activity the focus was dropped on the document body
    ${inside}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelector('main')?.contains(document.activeElement) ?? false
    Should Be True    ${inside}
    ...    msg=Focus went to ${where}, which is outside the screen that was just opened
    # On the heading, not on the region. Measured: focusing the region makes a keyboard
    # navigation draw the one focus style around the whole content area, which reads as a
    # rendering fault; and a screen reader then announces the region rather than what was opened.
    Should Start With    ${where}    h2
    ...    msg=Focus landed on ${where} rather than on the heading of the activity

Going Back To The List Moves Focus Too
    [Documentation]    The same rule in the other direction: leaving an activity destroys the
    ...    button that was clicked, so focus must land in the list rather than on the body.
    [Tags]    accessibility
    Open The Activities List
    Click    table tbody tr >> nth=0 >> a
    # Wait for the detail screen itself, not for every table to be gone: the detail has a laps
    # table of its own, so "no table exists" is a moment between two mounts rather than a state
    # the screen ever settles in. It held locally and timed out on a slower CI runner, which is
    # what a race looks like from the outside.
    Wait For Elements State    button >> text=Back to the list    visible
    Click    button >> text=Back to the list
    Wait For Elements State    table tbody tr >> nth=0    visible
    Sleep    400ms
    ${inside}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const active = document.activeElement
    ...        if (!active || active === document.body) return false
    ...        return document.querySelector('main')?.contains(active) ?? false
    ...    }
    Should Be True    ${inside}
    ...    msg=Returning to the list left the focus outside the screen

A Field Taken The Moment A Screen Appears Keeps The Focus
    [Documentation]    The other side of moving focus to the heading: the shell waits a frame
    ...    or more for the heading to exist, and somebody quick has by then clicked into a field.
    ...    Taking focus to the heading at that point sends what they type nowhere. Found in
    ...    Firefox, where the assistant's question field and its heading appear in one frame and
    ...    a test's typing was lost one run in three; here the field is focused in the same task
    ...    that inserts it, so the race is decided the same way every time.
    [Tags]    accessibility
    Open The Activities List
    Evaluate JavaScript    ${None}
    ...    () => {
    ...        new MutationObserver((changes, observer) => {
    ...            // Only once the Settings screen is the one showing: a late re-render of the list
    ...            // this starts from must not be mistaken for the new screen's field.
    ...            if (location.pathname !== '/settings') return
    ...            const field = document.querySelector('main input:not([type=hidden]), main select, main textarea')
    ...            if (!field) return
    ...            field.dataset.takenEarly = '1'
    ...            field.focus()
    ...            observer.disconnect()
    ...        }).observe(document.body, { childList: true, subtree: true })
    ...    }
    Click    nav >> a >> text="Settings"
    Wait For Elements State    [data-taken-early="1"]    attached    10s
    ...    message=no field appeared on the Settings screen to focus
    # Longer than the shell's own bound of about thirty frames, so it has given up by now.
    Sleep    800ms
    ${kept}=    Evaluate JavaScript    ${None}
    ...    () => document.activeElement?.dataset?.takenEarly === '1'
    Should Be True    ${kept}
    ...    msg=the shell took focus out of a field the person had already clicked into

Changing The Filter From Page Two Fetches Once, Not Twice
    [Documentation]    Two effects react to the sport: one resets the offset, the other fetches.
    ...    Whether that is one request or two depends on the order the framework runs them in,
    ...    which reading the code does not settle - hence a test that counts. A second request
    ...    would fetch page two of the new sport and throw the answer away.
    [Tags]    paging    performance
    # Seeds its own two pages rather than borrowing the cycling ones another test uploads:
    # a test that only passes when its neighbours ran first is not a test of this screen.
    # Snowboarding is used by nothing else here, so no other test's count moves.
    ${report}=    Seed Activities    ${BASE}    55    snowboarding
    Should Be Equal As Integers    ${report}[imported]    55
    Open The Activities List
    # Both filters go by value: the labels carry counts, and this suite shares one database, so
    # a count is never this test's to know.
    Filter By Sport    snowboarding
    Wait For Elements State    nav[aria-label="Pages"]    visible
    Click    nav[aria-label="Pages"] >> button >> text=Next
    Wait For Elements State    nav[aria-label="Pages"] >> button >> text=Previous    enabled
    Sleep    400ms
    # Count from here, so the requests that brought us to page two are not counted.
    Evaluate JavaScript    ${None}
    ...    () => {
    ...        window.__seen = []
    ...        const real = window.fetch
    ...        window.fetch = (...args) => {
    ...            window.__seen.push(typeof args[0] === 'string' ? args[0] : args[0].url)
    ...            return real.apply(window, args)
    ...        }
    ...    }
    Filter By Sport    running
    ${sports}=    Cells In Column    Sport
    Should Not Be Empty    ${sports}    msg=The filter produced no rows at all
    Should Be True    all(s == "Running" for s in $sports)
    ...    msg=The filter let something other than running through: ${sports}
    Sleep    600ms    # a second request would have gone out by now
    ${seen}=    Evaluate JavaScript    ${None}
    ...    () => (window.__seen || []).filter((u) => u.includes('/api/activities?'))
    Length Should Be    ${seen}    1
    ...    msg=Changing the sport from page two made these requests: ${seen}
    Should Contain    ${seen}[0]    offset=0
    ...    msg=The one request must already be for the first page: ${seen}

Screenshots Of The Activities Screens For Design Review
    [Documentation]    Light and dark, English and Polish, at the 1366 px of the laptop this is
    ...    aimed at. Produced by a script rather than by hand so they can be regenerated after a
    ...    change to the screen.
    [Tags]    screenshots
    FOR    ${language}    IN    en    pl
        FOR    ${theme}    IN    light    dark
            Open The Activities List    1366    768
            Choose The Language    ${language}
            ${current}=    Get Attribute    html    data-theme
            IF    "${current}" != "${theme}"
                Click    button[data-testid="theme-toggle"]
            END
            Sleep    200ms
            Take Screenshot    ${SHOTS}/activities-list-${theme}-${language}-1366
            Click    table tbody tr >> nth=0 >> a
            Wait For Elements State    canvas >> nth=0    visible
            Sleep    400ms
            Take Screenshot
            ...    ${SHOTS}/activities-detail-${theme}-${language}-1366    fullPage=${True}
        END
    END

An Activity Keeps Its Own Date In A Browser Set West Of Greenwich
    [Documentation]    `local_date` is the day the importer already resolved from the file's own
    ...    UTC offset. The API sends it as a bare `2026-05-10`, which ECMAScript parses as UTC
    ...    midnight, so `Intl` in Denver would print the 9th and date every activity a day early for
    ...    half the world. The weekday has the same fault and is worse: it names the wrong day.
    [Tags]    ui    activities    units
    ${id}=    Seed One Activity    ${BASE}    timezone.fit    sport=rowing    serial=${770000731}
    FOR    ${zone}    IN    America/Denver    America/Los_Angeles    Pacific/Auckland    UTC
        Open The Application    /activities    timezone=${zone}
        Choose The Language    en
        # Lower case on purpose: rowing has no entry under `sport.`, so sportLabel falls back to
        # the identifier, and the option reads exactly as the data spells it.
        Choose The Sport    rowing (1)
        ${dates}=    Cells In Column    Date
        Should Contain    ${dates}    May 10, 2026
        ...    msg=In ${zone} the date column read something other than May 10, 2026
        Open An Activity    ${id}    timezone=${zone}
        # Read as text rather than matched as a selector: Badge forwards no attributes, so there
        # is no hook, and a selector that simply fails to match reports "detached" without saying
        # what the page actually showed.
        ${shown}=    Get Text    main
        Should Contain    ${shown}    May 10, 2026
        ...    msg=In ${zone} the detail screen dated this activity something other than May 10, 2026
        Should Not Contain    ${shown}    May 9, 2026
    END

# --------------------------------------------------------------------------
# A zero the device wrote, and the way out of an activity
# --------------------------------------------------------------------------

A Session That Covered No Ground Reads The Same On Both Screens
    [Documentation]    Every strength session the author's watch recorded stores `distance_m` and
    ...    `avg_speed_mps` as exactly 0.0, not as an empty field, so this is the ordinary shape of a
    ...    gym session and not an edge case. The table refused to call it nought from the start; the
    ...    activity's own screen called it "0 m" at "0.0 km/h". Both now say the figure is missing.
    [Tags]    ui    activities    states
    ${id}=    Seed One Activity    ${BASE}    filename=gym.fit    sport=training    name=Gym
    ...    distance_m=${0}    avg_speed_mps=${0}    total_ascent=${None}    serial=${770000831}
    Open The Application    /activities
    Choose The Language    en
    Choose The Sport    Training (1)
    ${distance}=    Cells In Column    Distance
    Should Be Equal    ${distance}[0]    –
    ...    msg=The table invented a distance for an activity that covered no ground
    ${rate}=    Cells In Column    Pace / speed
    Should Be Equal    ${rate}[0]    –
    Open An Activity    ${id}
    ${shown}=    Stat Named    Distance
    Should Be Equal    ${shown}    –
    ...    msg=The activity screen read a distance of nought as a measurement
    ${speed}=    Stat Named    Average speed
    Should Be Equal    ${speed}    – km/h
    ...    msg=The activity screen read a speed of nought as a measurement

A Session Type Is Explained, And The Athlete's Own Choice Is Kept And Marked
    [Documentation]    A paddle of its own, so the seeded counts never move: no other test uses
    ...    the sport, and cycling is paged past by the 55 rides of the paging test. Three seconds of samples
    ...    is too short to compare with anything, and the panel says so in words rather than
    ...    showing a bare label. Choosing a type saves it at once; it survives a reload, the
    ...    list marks it as the athlete's, and going back to the rules restores their answer.
    [Tags]    ui    activities    classify
    ${id}=    Seed One Activity    ${BASE}    filename=paddle.fit    sport=paddling    name=Typed paddle
    ...    serial=${770000901}
    Open An Activity    ${id}
    Choose The Language    en
    Get Text    [data-testid="session-type"]    ==    Unclassified
    Get Text    [data-testid="session-type-why"]    contains    too short to compare
    Select Options By    [data-testid="session-type-choose"]    value    race
    Wait For Elements State    [data-testid="session-type-yours"]    visible
    Get Text    [data-testid="session-type"]    ==    Race
    Get Text    [data-testid="session-type-yours"]    ==
    ...    You set this type. The rules said: unclassified.
    Open An Activity    ${id}
    Get Text    [data-testid="session-type"]    ==    Race
    Get Selected Options    [data-testid="session-type-choose"]    value    ==    race
    Open The Activities List
    Filter By Sport    paddling
    ${names}=    Cells In Column    Name
    ${types}=    Cells In Column    Type
    ${mine}=    Evaluate    $types[$names.index("Typed paddle")]
    Should Be Equal    ${mine}    Race (yours)
    Open An Activity    ${id}
    Select Options By    [data-testid="session-type-choose"]    value    ${EMPTY}
    Wait For Elements State    [data-testid="session-type-yours"]    detached
    Get Text    [data-testid="session-type"]    ==    Unclassified

A Session Type Reads In Polish
    [Tags]    ui    activities    classify    i18n
    ${id}=    Seed One Activity    ${BASE}    filename=paddle-pl.fit    sport=paddling    name=Paddle
    ...    serial=${770000902}
    Open An Activity    ${id}
    Choose The Language    pl
    Get Text    [data-testid="session-type"]    ==    Nieokreślony
    Get Text    [data-testid="session-type-why"]    contains    za krótko
    Choose The Language    en

A Sport Without Session Types Has No Panel And An Empty Cell
    [Documentation]    A hike is not typed at all, which is not the same as a run whose type is
    ...    "unclassified": the panel is absent rather than saying nothing fits.
    [Tags]    ui    activities    classify
    Open The Activities List
    Filter By Sport    hiking
    ${types}=    Cells In Column    Type
    Should Be Equal    ${types}[0]    ${EMPTY}
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    h2 >> nth=0    visible
    Get Element Count    [data-testid="session-type"]    ==    0

Leaving An Activity Does Not Leave It In The History
    [Documentation]    Both back controls used to navigate forward to the list, which left the
    ...    activity behind as [list, activity, list]. The browser's own Back then walked *forward*
    ...    into the activity the visitor had just closed. Stepping out through the history instead
    ...    means Back leads where they actually came from.
    [Tags]    ui    activities    accessibility
    Open The Application    /activities
    Choose The Language    en
    Choose The Sport    Hiking (1)
    Click    table tbody tr >> nth=0 >> a
    Wait For Elements State    button >> text=Back to the list    visible
    ${opened}=    Get Url
    Click    button >> text=Back to the list
    Wait For Elements State    table tbody tr >> nth=0    visible
    ${listed}=    Get Url
    Should End With    ${listed}    /activities
    # The assertion that matters: one step back from the list must not be the activity again.
    Go Back
    ${behind}=    Get Url
    Should Not Be Equal    ${behind}    ${opened}
    ...    msg=The browser's Back button walked forward into the activity that was just closed

An Activity Opened From A Bookmark Still Has A Way Back To The List
    [Documentation]    The other half of the same change. A deep link pushes nothing of ours, so
    ...    there is no entry of the application's to step back into, and stepping out would leave
    ...    the application altogether. That case replaces the entry with the list instead - which is
    ...    why this asserts the history too: reaching the list proves nothing on its own, because
    ...    navigating forward to it reached it as well.
    [Tags]    ui    activities    accessibility
    ${id}=    Seed One Activity    ${BASE}    filename=bookmark.fit    sport=rowing
    ...    serial=${770000832}
    Open An Activity    ${id}
    ${opened}=    Get Url
    Click    button >> text=Back to the list
    Wait For Elements State    table tbody tr >> nth=0    visible
    ${here}=    Get Url
    Should End With    ${here}    /activities
    # The discriminating half: the activity must not be sitting behind the list either. With a
    # deep link there is nothing of ours behind, so Back either leaves or stays put - never returns.
    Go Back
    ${behind}=    Get Url
    Should Not Be Equal    ${behind}    ${opened}
    ...    msg=A bookmarked activity was left behind the list, so Back returned into it

The Fastest Sample Is Never Called A Speed When It Is A Pace
    [Documentation]    The fastest sample goes through the same formatter as the average, so on a
    ...    pace sport it is rendered as a pace. The stat was labelled "Top speed" regardless, which
    ...    put a figure in minutes under the word speed on every run and every swim. A sport
    ...    genuinely measured in speed keeps the old label.
    [Tags]    ui    activities    units
    ${run}=    Seed One Activity    ${BASE}    filename=fastrun.fit    sport=running
    ...    name=Fast run    distance_m=${10000}    avg_speed_mps=${3.3}    max_speed_mps=${4.5}
    ...    serial=${770000861}
    Open An Activity    ${run}
    Choose The Language    en
    ${best}=    Stat Named    Best pace
    Should Be Equal    ${best}    3:42 /km
    ...    msg=A run's fastest sample is a pace and must be labelled one
    ${absent}=    Stat Named    Top speed
    Should Be Empty    ${absent}    msg=A run must not carry a stat called "Top speed"

    ${paddle}=    Seed One Activity    ${BASE}    filename=fastpaddle.fit    sport=kayaking
    ...    name=Fast paddle    distance_m=${8000}    avg_speed_mps=${2.5}    max_speed_mps=${4.0}
    ...    serial=${770000862}
    Open An Activity    ${paddle}
    Choose The Language    en
    ${top}=    Stat Named    Top speed
    Should Be Equal    ${top}    14.4 km/h
    ...    msg=A paddle is measured in speed, so the label must stay "Top speed"

A Pool Swim Is Read In Minutes Per Hundred Metres
    [Documentation]    Swimmers read min/100 m. The interface knew only pace sports and speed
    ...    sports, so a swim came out in km/h, which nobody in the sport uses. Both measured pool
    ...    sessions average under 0.5 m/s, which is also the floor `paceSecondsPerUnit` applies to
    ...    pace sports - so treating a swim as a pace sport would have dashed it out instead.
    [Tags]    ui    activities    units
    ${id}=    Seed One Activity    ${BASE}    filename=pool.fit    sport=swimming
    ...    sub_sport=lap_swimming    name=Pool    distance_m=${525}    avg_speed_mps=${0.409}
    ...    total_ascent=${None}    serial=${770000841}
    Open The Application    /activities
    Choose The Language    en
    Filter By Sport    swimming
    ${rate}=    Cells In Column    Pace / speed
    # By content, not by position: another test in this suite seeds a swim of its own, and the
    # table is ordered by date rather than by which test wrote the row.
    Should Contain    ${rate}    4:04 /100 m
    ...    msg=The table read a swim in something other than minutes per 100 m
    Open An Activity    ${id}
    ${shown}=    Stat Named    Average pace
    Should Be Equal    ${shown}    4:04 /100 m
    ...    msg=The activity screen read a swim in something other than minutes per 100 m

A Swim Keeps Its Unit Symbol In Polish And Changes It Under Imperial
    [Documentation]    `/100 m` is a unit symbol, so it is identical in both languages; only the
    ...    unit system changes it, and then it converts the distance rather than the time, because
    ...    100 yd is 91.44 m and not 100 of anything else.
    [Tags]    ui    activities    units
    Seed One Activity    ${BASE}    filename=pool-pl.fit    sport=swimming
    ...    sub_sport=lap_swimming    name=Basen    distance_m=${525}    avg_speed_mps=${0.409}
    ...    total_ascent=${None}    serial=${770000842}
    Open The Application    /activities
    Choose The Language    pl
    Filter By Sport    swimming
    ${rate}=    Cells In Column    Tempo / prędkość
    Should Contain    ${rate}    4:04 /100 m
    ...    msg=Polish translated a unit symbol that must read the same in both languages
    Choose The Units    imperial
    ${imperial}=    Cells In Column    Tempo / prędkość
    Should Contain    ${imperial}    3:44 /100 yd
    ...    msg=Imperial converted the time instead of the distance
