*** Settings ***
Documentation       The Body weight screen, clicked through in a real browser against real rows.
...
...                 Two things are only true in a browser and are the point of this suite.
...
...                 **A day can hold two figures**, and the screen has to show the one the server
...                 chose *and* what the other sources recorded. A row seeded as `garmin` cannot
...                 be written through the application -- there is no sync yet -- so it goes into
...                 the database before the application starts, which is the only way in: one
...                 process owns the DuckDB file.
...
...                 **A weight typed in pounds has to come back as the same pounds.** The round
...                 trip crosses the field, the exact conversion, the API, DuckDB and back, and
...                 no unit test covers all five. 165 lb is 74.84274 kg; anything that rounds on
...                 the way loses a tenth of a pound on every save.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.
...
...                 **The last two tests own their own application process** and are last on
...                 purpose: one seeds five days and one seeds none, and neither can share the
...                 seeded application. Reordering the suite breaks them, and the screenshots
...                 before them, loudly.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiWeight
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    weight

Suite Setup         Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric
Test Teardown       Forget Anything This Suite Typed


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${SEEDED_DAYS}      40


*** Keywords ***
Start The Seeded Application
    [Documentation]    Forty days of weights, written into the database file and then closed,
    ...    before the application is started over it. Forty so that a 30-day window is genuinely
    ...    narrower than the default and the difference can be asserted.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-weight
    Remove Directory    ${dir}    recursive=${True}
    ${seeded}=    Seed Weights Into    ${dir}    ${SEEDED_DAYS}    kg=${82.0}    per_day_kg=${-0.05}
    Set Suite Variable    ${SEEDED}    ${seeded}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Weight Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=900    ${base}=${BASE}
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${base}/weight
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="weight-trend"]    visible

Type A Weight
    [Documentation]    Fill the figure and press Save, then wait for the screen to say it landed.
    [Arguments]    ${value}
    Fill Text    input[data-testid="weight-value"]    ${value}
    Click    button[data-testid="weight-save"]
    Wait For Elements State    [data-testid="weight-saved"]    visible

The Newest Row Reads
    [Documentation]    The first data row of the log, cell by cell -- the figure in each cell and
    ...    not the muted second line under it.
    ...
    ...    `Get Text` on the cell returns both, run together: the weight column carries "also
    ...    recorded" under it on every day that holds two sources, which is the case this screen
    ...    exists for, so reading the cell whole compared "79.0" with "79.0Also recorded: Garmin
    ...    80.1 kg" and every figure assertion failed on a screen that was right.
    # Not every cell: the last one holds the row's control, not a figure, and has no span to read.
    ${cells}=    Get Elements    [data-testid="weight-log"] tbody tr:first-child td:not(.actions)
    ${out}=    Create List
    FOR    ${cell}    IN    @{cells}
        ${text}=    Get Text    ${cell} >> css=span:not(.sub) >> nth=0
        Append To List    ${out}    ${text}
    END
    RETURN    ${out}

The Second Line Of The Newest Row Reads
    [Documentation]    What the day's other sources recorded, as printed under the figure.
    ${count}=    Get Element Count    [data-testid="weight-log"] tbody tr:first-child span.sub
    IF    ${count} == 0    RETURN    ${EMPTY}
    ${text}=    Get Text    [data-testid="weight-log"] tbody tr:first-child span.sub
    RETURN    ${text}

Forget Anything This Suite Typed
    [Documentation]    One application serves every test here, so a figure one test typed is
    ...    still in the log for the next one. Removing it keeps each test independent of the
    ...    order the suite happens to run in.
    ${today}=    Today Over Http
    Forget The Typed Weight At    ${BASE}    ${today}

Requests So Far
    [Documentation]    How many times this page has asked the server for weights, counted from
    ...    the browser's own resource timings.
    ${count}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource')
    ...        .filter((entry) => entry.name.includes('/api/weight')).length
    RETURN    ${count}


*** Test Cases ***
The Screen Shows The Log, The Trend And A Field To Add To It
    [Documentation]    Three panels. The log over forty seeded days is not an empty state, and
    ...    no untranslated key reaches the screen.
    [Tags]    smoke
    Open The Weight Screen
    Wait For Elements State    [data-testid="weight-form"]    visible
    Wait For Elements State    [data-testid="weight-log"]    visible
    Get Element Count    [data-testid="weight-empty"]    ==    0
    ...    message=the log showed its empty state over forty seeded days
    ${text}=    Get Text    [data-testid="weight-log"]
    Should Not Contain    ${text}    weight.
    ...    msg=an untranslated key reached the screen: ${text}

The Day Defaults To The Server's Today And Will Not Step Past It
    [Documentation]    The browser's clock is the computer's, which is a different date from the
    ...    athlete's for anyone whose machine sits in another zone, so the day comes from the
    ...    server. Forward is unavailable on today, because a weight for tomorrow would save and
    ...    then be invisible -- which reads as the save having failed.
    [Tags]    smoke
    Open The Weight Screen
    ${today}=    Today Over Http
    ${shown}=    Get Attribute    [data-testid="weight-day"]    data-day
    Should Be Equal    ${shown}    ${today}
    ...    msg=the form opened on ${shown} rather than on the athlete's today, ${today}
    Get Element States    button[data-testid="weight-day-forward"]    contains    disabled
    ...    message=the day could be stepped into the future
    Click    button[data-testid="weight-day-back"]
    ${back}=    Get Attribute    [data-testid="weight-day"]    data-day
    Should Not Be Equal    ${back}    ${today}
    ...    msg=stepping back did not move the day off today
    Get Element States    button[data-testid="weight-day-forward"]    contains    enabled
    ...    message=forward stayed unavailable on a day that is not today

A Weight Typed In Pounds Comes Back As The Same Pounds
    [Documentation]    The one round trip no unit test covers: the field, the exact conversion,
    ...    the API, DuckDB and back. 165 lb is 74.84274 kg, and a figure rounded anywhere on that
    ...    path reads back as 164.9 -- so an athlete who reads pounds would watch their own
    ...    weight drift a tenth of a pound every time they saved it.
    [Tags]    smoke    units
    Open The Weight Screen
    Select Options By    select#unit-select    value    imperial
    ${suffix}=    Get Text    input[data-testid="weight-value"] >> xpath=following-sibling::span
    Should Be Equal    ${suffix}    lb
    ...    msg=the field says it is read in "${suffix}" rather than in pounds
    Type A Weight    165
    ${row}=    The Newest Row Reads
    Should Be Equal    ${row}[1]    165.0
    ...    msg=165 lb came back as ${row}[1] lb
    # And in kilograms it is the figure the API actually stored, not a rounded one.
    Select Options By    select#unit-select    value    metric
    ${row}=    The Newest Row Reads
    Should Be Equal    ${row}[1]    74.8
    ...    msg=165 lb stored as ${row}[1] kg; 74.84274 rounds to 74.8 for display only

Changing The Unit Changes The Display And Nothing Else
    [Documentation]    The unit system is a display setting. The same stored row reads 82.0 kg
    ...    and 180.8 lb, and the chart's axis follows, but nothing is written.
    [Tags]    units
    Open The Weight Screen
    ${metric}=    The Newest Row Reads
    Select Options By    select#unit-select    value    imperial
    ${imperial}=    The Newest Row Reads
    Should Not Be Equal    ${metric}[1]    ${imperial}[1]
    ...    msg=the figure did not change with the unit system: ${metric}[1] in both
    ${in_kg}=    Convert To Number    ${metric}[1]
    ${in_lb}=    Convert To Number    ${imperial}[1]
    # Both figures are printed to one decimal, so their ratio is not the factor -- it is the
    # factor plus up to a twentieth of a kilogram of rounding at each end. What can be asserted
    # is that the printed pounds are the printed kilograms converted, to within that rounding.
    ${expected}=    Evaluate    ${in_kg} / 0.45359237
    ${off}=    Evaluate    abs(${in_lb} - ${expected})
    Should Be True    ${off} < 0.2
    ...    msg=${in_kg} kg printed as ${in_lb} lb; the exact conversion is ${expected}

The Athlete's Own Figure Wins A Day The Scale Also Wrote, And Says So
    [Documentation]    The whole reason the backend has a module for this, seen the way a reader
    ...    sees it: the typed figure is the one in the column, and what the scale recorded is
    ...    printed under it rather than dropped.
    [Tags]    smoke
    Open The Weight Screen
    ${before}=    The Newest Row Reads
    Type A Weight    79
    ${row}=    The Newest Row Reads
    Should Be Equal    ${row}[1]    79.0
    ...    msg=the typed figure is not the one shown: ${row}[1]
    ${also}=    The Second Line Of The Newest Row Reads
    Should Contain    ${also}    ${before}[1]
    ...    msg=the seeded figure ${before}[1] was dropped instead of being reported beside ${row}[1]
    Should Contain    ${also}    Garmin
    ...    msg=the second line does not say which source the set-aside figure came from: "${also}"
    Should Contain    ${row}[5]    Typed in
    ...    msg=the row does not say where its figure came from: ${row}[5]
    Wait For Elements State    [data-testid="weight-wins"]    visible

A Typed Figure Can Be Removed, And The Scale's Reappears
    [Documentation]    Nothing is lost by choosing. The dialog names the consequence before it
    ...    happens -- that the synced figure stays and will be shown again -- and then it is.
    [Tags]    smoke
    Open The Weight Screen
    ${seeded}=    The Newest Row Reads
    Type A Weight    79
    ${today}=    Today Over Http
    Click    button[data-testid="weight-remove-${today}"]
    Wait For Elements State    [data-testid="weight-remove-dialog"]    visible
    ${said}=    Get Text    [data-testid="weight-remove-dialog"]
    Should Contain    ${said}    sync
    ...    msg=the dialog does not say what happens to the synced figure: ${said}
    Click    button[data-testid="weight-remove-dialog-confirm"]
    Wait For Elements State    [data-testid="weight-remove-dialog"]    hidden
    ${after}=    The Newest Row Reads
    Should Be Equal    ${after}[1]    ${seeded}[1]
    ...    msg=removing the typed figure left ${after}[1] rather than revealing the seeded ${seeded}[1]

A Synced Row Is Not Offered For Removal, And Neither Is The Column
    [Documentation]    A synced figure would come back on the next sync, so the control is
    ...    absent rather than present and failing. And when no row has one, the column goes too:
    ...    forty rows of a dash under a heading that says "Delete" reads as a control that is
    ...    broken rather than as one that does not apply.
    Open The Weight Screen
    ${buttons}=    Get Element Count    [data-testid="weight-log"] button
    Should Be Equal As Integers    ${buttons}    0
    ...    msg=${buttons} synced rows offered a control that would be undone by the next sync
    ${headers}=    Get Element Count    [data-testid="weight-log"] th.actions
    Should Be Equal As Integers    ${headers}    0
    ...    msg=a column of dashes was headed with an action no row on this screen can take

A Trend Over Forty Days Draws A Line And States The Change
    [Documentation]    Above the minimum, so a line is earned, and the figure beside it carries
    ...    a sign and a unit. The seeded weight drifts down, so the sign is a minus.
    [Tags]    smoke
    Open The Weight Screen
    Wait For Elements State    [data-testid="weight-change"]    visible
    ${change}=    Get Text    [data-testid="weight-change"]
    Should Contain    ${change}    −
    ...    msg=the seeded weight drifts downwards; the screen reported "${change}"
    Should Contain    ${change}    kg
    ...    msg=a figure without its unit is not a measurement: "${change}"
    Get Element Count    [data-testid="weight-needmore"]    ==    0
    ...    message=forty days is above the minimum and still asked for more

The Screen Says Neither Direction Is Better
    [Documentation]    Every other trend in this application names a good direction, so the
    ...    absence has to be stated rather than left as a gap the reader fills in. The same
    ...    half-kilogram is a win to one person and a loss to another.
    [Tags]    smoke
    Open The Weight Screen
    Wait For Elements State    [data-testid="weight-no-direction"]    visible
    ${said}=    Get Text    [data-testid="weight-no-direction"]
    Should Not Be Empty    ${said}
    Get Element Count    [data-testid="weight-trend"] >> text="Lower is better"    ==    0
    ...    message=the screen told the athlete which way their weight should go

Narrowing The Window Narrows The Data
    [Documentation]    Forty days seeded, so a 30-day window must report thirty. A selector that
    ...    changed the label and not the figures would pass every other test here.
    [Tags]    smoke
    Open The Weight Screen
    Get Text    [data-testid="weight-days"]    *=    40
    ...    message=the default window over forty seeded days did not report forty
    # The selector's own DOM node is marked, so the refetch can be asked whether it kept it:
    # blanking the screen while the new window loads unmounts the select the reader has just
    # used, which on a keyboard is the difference between changing a window and losing your place.
    Evaluate JavaScript    ${None}
    ...    () => { document.querySelector('[data-testid="weight-window"]').dataset.probe = 'kept' }
    Select Options By    select[data-testid="weight-window"]    value    30
    Get Text    [data-testid="weight-days"]    *=    30
    ...    message=a 30-day window over forty seeded days did not report thirty
    ${kept}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const node = document.querySelector('[data-testid="weight-window"]')
    ...        return node ? node.dataset.probe || 'replaced' : 'gone'
    ...    }
    Should Be Equal    ${kept}    kept
    ...    msg=the window selector was ${kept} across the refetch instead of staying put

The Screen Asks Once, Then Once More Per Window
    [Documentation]    The budget says no polling and near-zero idle cost. The Recovery screen
    ...    broke this in a way nothing on it showed -- a tracked read inside the effect that
    ...    writes, measured at 118 requests in two seconds -- and this screen is built the same
    ...    way, so it is checked the same way.
    [Tags]    smoke
    Open The Weight Screen
    ${after_load}=    Requests So Far
    Sleep    1.5s    reason=a loop would run during this; a settled screen does nothing
    ${idle}=    Requests So Far
    Should Be Equal As Integers    ${idle}    ${after_load}
    ...    msg=the screen kept asking while idle: ${after_load} then ${idle}
    Should Be True    ${after_load} <= 2
    ...    msg=one load must not cost ${after_load} requests

Polish Writes A Decimal Comma And The Right Plural
    [Documentation]    Half this application's readers read Polish, where "40 zmierzony dzień" is
    ...    wrong in a way a number beside a noun cannot fix.
    [Tags]    i18n
    Open The Weight Screen    pl
    ${count}=    Get Text    [data-testid="weight-days"]
    Should Contain    ${count}    zmierzonych dni
    ...    msg=Polish reported "${count}", which is not the form forty takes
    ${change}=    Get Text    [data-testid="weight-change"]
    Should Contain    ${change}    ,
    ...    msg=Polish writes a decimal comma; the change read "${change}"
    ${row}=    The Newest Row Reads
    Should Contain    ${row}[1]    ,
    ...    msg=the table printed "${row}[1]" rather than a Polish decimal comma

A Weight Typed With A Comma Is Read, In Both Languages
    [Documentation]    `Intl` prints "81,5" in Polish, so a field that refused to read one back
    ...    would contradict the number printed beside it. The same parse serves both languages,
    ...    because somebody typing on a Polish keyboard writes a comma whatever the interface is.
    [Tags]    i18n
    Open The Weight Screen    pl
    Fill Text    input[data-testid="weight-value"]    81,5
    Click    button[data-testid="weight-save"]
    Wait For Elements State    [data-testid="weight-saved"]    visible
    ${row}=    The Newest Row Reads
    Should Be Equal    ${row}[1]    81,5
    ...    msg=a comma-typed 81,5 was stored and shown as ${row}[1]

Save Is Unavailable Until There Is Something To Save
    [Documentation]    An empty field is not a weight of nothing, and a figure the column would
    ...    refuse is not worth a round trip. The button is simply unavailable, rather than
    ...    producing an error message for a field nobody has typed in yet.
    Open The Weight Screen
    Get Element States    button[data-testid="weight-save"]    contains    disabled
    ...    message=Save was available with an empty field
    Fill Text    input[data-testid="weight-value"]    0
    Get Element States    button[data-testid="weight-save"]    contains    disabled
    ...    message=Save was available for a weight of zero
    Fill Text    input[data-testid="weight-value"]    600
    Get Element States    button[data-testid="weight-save"]    contains    disabled
    ...    message=Save was available for a weight outside the column's range
    Fill Text    input[data-testid="weight-value"]    81.5
    Get Element States    button[data-testid="weight-save"]    contains    enabled
    ...    message=Save stayed unavailable for a weight the database would store

The Screen Fits A 768 Px Window In Both Languages
    [Documentation]    The page must never scroll sideways. A table too wide for the column
    ...    scrolls inside its own wrapper; it does not widen the page.
    ...
    ...    This failed when it was written, and nothing else caught it. The review screenshots
    ...    were 821 px wide in English and 942 in Polish at a 768 px viewport -- the picture is as
    ...    wide as the content, so an overflowing page simply produces a wider image and looks
    ...    correct. svelte-check, eslint, the unit tests and every other test in this suite passed.
    ...
    ...    Measured cause: `.screen` was a grid, and a grid item's automatic minimum size is its
    ...    min-content, so the log panel -- whose min-content is 805 px in English and 926 in
    ...    Polish once a row carries a second line and a removal control -- stretched the column
    ...    instead of letting `DataTable` scroll. The figures differ by language because the
    ...    second line is a sentence.
    ...
    ...    A figure is typed first, because that second line and that control are what makes the
    ...    table wide; without them the screen fits even when it is wrong.
    FOR    ${language}    IN    en    pl
        Open The Weight Screen    ${language}    768
        Wait For Elements State    [data-testid="weight-change"]    visible
        Type A Weight    79
        ${page}=    Evaluate JavaScript    body    () => document.documentElement.scrollWidth
        Should Be Equal As Integers    ${page}    768
        ...    msg=the page scrolls sideways at a 768 px viewport in ${language}: ${page} px wide
        ${stepper}=    Evaluate JavaScript    div.pick
        ...    (el) => el.scrollWidth - el.clientWidth
        Should Be True    ${stepper} <= 1
        ...    msg=the day stepper overflows its own box in ${language} by ${stepper} px
        Forget Anything This Suite Typed
    END

Screenshots Of The Screen With Data
    [Documentation]    Light and dark, both languages, both widths. Reviewed by eye against the
    ...    visual design rules; the test only makes sure the files exist and the screen was
    ...    rendered rather than caught mid-load.
    ...
    ...    **A figure is typed first**, and the teardown that clears it runs after the whole
    ...    test, so every picture here shows the state this screen exists for: a day holding two
    ...    sources, with the second line under the figure and a removal control on that one row.
    ...    Without it the review images were forty identical synced rows and no control at all,
    ...    which is the one layout nobody needed to look at.
    [Tags]    screenshot
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            Open The Weight Screen    ${language}    ${width}
            Wait For Elements State    [data-testid="weight-change"]    visible
            Type A Weight    79
            Take Screenshot    ${SHOTS}/weight-light-${language}-${width}    fullPage=${True}
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s    reason=the theme swap repaints the chart from the tokens
            Take Screenshot    ${SHOTS}/weight-dark-${language}-${width}    fullPage=${True}
        END
    END

A Window Longer Than The Table Shows Says How Many It Holds
    [Documentation]    The performance budget virtualises a table above two hundred rows, and a
    ...    365-day window over a daily weigh-in is 366 of them. The log shows the newest two
    ...    hundred and says so, and the chart above still draws every day -- so what is left out
    ...    of the list is not left out of the trend.
    ...
    ...    Its own process: 210 seeded days, more than the suite's forty.
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-weight-long
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Seed Weights Into    ${dir}    210
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Open The Weight Screen    en    1366    900    ${url}
    Select Options By    select[data-testid="weight-window"]    value    365
    Get Text    [data-testid="weight-days"]    *=    210
    ...    message=a 365-day window over 210 seeded days did not report them all
    Wait For Elements State    [data-testid="weight-capped"]    visible
    ${said}=    Get Text    [data-testid="weight-capped"]
    Should Contain    ${said}    210
    ...    msg=the screen does not say how many days the window holds: "${said}"
    ${drawn}=    Get Element Count    [data-testid="weight-log"] tbody tr
    Should Be Equal As Integers    ${drawn}    200
    ...    msg=the table drew ${drawn} rows, past the two hundred the budget virtualises above

Below The Minimum The Days Are Drawn And No Line Is
    [Documentation]    Five days, below the seven a fit needs. The screen says how many more it
    ...    wants and states no change, while the five measurements are still reported -- a line
    ...    through five days is a claim the analytics refused to make, and to a reader it is
    ...    indistinguishable from one it did make.
    ...
    ...    Its own process: a different number of seeded days from the suite's.
    [Tags]    smoke
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-weight-five
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Seed Weights Into    ${dir}    5
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Open The Weight Screen    en    1366    900    ${url}
    Wait For Elements State    [data-testid="weight-needmore"]    visible
    ${asked}=    Get Text    [data-testid="weight-needmore"]
    Should Match Regexp    ${asked}    \\d+
    ...    msg=the screen must say how many days a line needs, not merely that it needs more: "${asked}"
    Get Element Count    [data-testid="weight-change"]    ==    0
    ...    message=a change was stated for five days, below the minimum a fit needs
    ${days}=    Get Text    [data-testid="weight-days"]
    Should Contain    ${days}    5
    ...    msg=the five measured days must still be reported: "${days}"
    Take Screenshot    ${SHOTS}/weight-five-light-en-1366    fullPage=${True}

An Empty Application Offers The Field And Says Where Figures Come From
    [Documentation]    What a user sees on a new installation: no sync, and an activity file
    ...    carries no body weight. The log is empty, the trend says how many days a line needs,
    ...    and the field still works -- a weight typed by hand is the whole point of the screen
    ...    before any sync exists.
    ...
    ...    Its own process: an empty database, which cannot share the seeded one.
    [Tags]    smoke
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-weight-empty
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Seed Weights Into    ${dir}    0
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Open The Weight Screen    en    1366    900    ${url}
    Wait For Elements State    [data-testid="weight-empty"]    visible
    Wait For Elements State    [data-testid="weight-no-days"]    visible
    ${days}=    Get Text    [data-testid="weight-days"]
    Should Contain    ${days}    0
    ...    msg=an empty log must report nought days measured, not "${days}"
    Take Screenshot    ${SHOTS}/weight-empty-light-en-1366    fullPage=${True}
    # The field is the one thing that must work on a new installation.
    Fill Text    input[data-testid="weight-value"]    80
    Click    button[data-testid="weight-save"]
    Wait For Elements State    [data-testid="weight-saved"]    visible
    Get Element Count    [data-testid="weight-empty"]    ==    0
    ...    message=the log stayed empty after a weight was typed into it
