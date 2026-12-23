*** Settings ***
Documentation       The Recovery screen, clicked through in a real browser against real rows.
...
...                 Nothing in the application writes sleep, heart-rate variability or the
...                 all-day figures yet: there is no Garmin sync, and an activity file carries
...                 none of them. So the rows go in before the application starts, which is the
...                 only way in -- one process owns the DuckDB file.
...
...                 That makes the empty states as much a feature as the figures, and they are
...                 what a user sees today. Both are asserted here, and the two sentences differ
...                 by mode: offline mode must not point at a synchronisation it forbids.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.
...
...                 **The last two tests own their own application process** and are last on
...                 purpose: one starts an empty application and one an offline application, and
...                 neither can share the seeded one. Reordering the suite breaks them loudly.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiRecovery
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    recovery

Suite Setup         Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${SEEDED_DAYS}      40


*** Keywords ***
Start The Seeded Application
    [Documentation]    Forty days of all three streams, written into the database file and then
    ...    closed, before the application is started over it. Forty so that a 30-day window is
    ...    genuinely narrower than the default and the difference can be asserted.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-recovery
    Remove Directory    ${dir}    recursive=${True}
    ${seeded}=    Seed Recovery Into    ${dir}    ${SEEDED_DAYS}
    Set Suite Variable    ${SEEDED}    ${seeded}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Recovery Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=900    ${base}=${BASE}
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${base}/recovery
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="recovery-trends"]    visible

Requests So Far
    [Documentation]    How many times this page has asked the server for recovery figures,
    ...    counted from the browser's own resource timings.
    ${count}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource')
    ...        .filter((entry) => entry.name.includes('/api/recovery')).length
    RETURN    ${count}

Coloured Columns Of
    [Documentation]    How many columns of a trend's canvas carry a pixel of the series colour,
    ...    and how many columns there are.
    ...
    ...    This is the only way to see, from a test, whether the samples were joined by a line.
    ...    uPlot draws into a canvas with its legend off, so a line and a scatter of dots leave
    ...    no difference anywhere in the document -- which is exactly how a line drawn through
    ...    five days survived a whole suite that claimed none was drawn.
    ...
    ...    Grid lines and axes are grey, so a pixel counts only when its channels are far enough
    ...    apart to be one of the saturated metric colours.
    [Arguments]    ${metric}
    ${counts}=    Evaluate JavaScript    ${None}
    ...    (metric) => {
    ...        const section = document.querySelector(`[data-testid="recovery-trend-${metric}"]`)
    ...        const canvas = section && section.querySelector('canvas')
    ...        if (!canvas) return { coloured: -1, total: -1 }
    ...        const { width, height } = canvas
    ...        const pixels = canvas.getContext('2d').getImageData(0, 0, width, height).data
    ...        let coloured = 0
    ...        for (let x = 0; x < width; x++) {
    ...            for (let y = 0; y < height; y++) {
    ...                const i = (y * width + x) * 4
    ...                if (pixels[i + 3] < 200) continue
    ...                const [r, g, b] = [pixels[i], pixels[i + 1], pixels[i + 2]]
    ...                const spread = Math.max(Math.abs(r - g), Math.abs(g - b), Math.abs(r - b))
    ...                if (spread > 40) { coloured++; break }
    ...            }
    ...        }
    ...        return { coloured, total: width }
    ...    }
    ...    arg=${metric}
    Should Be True    ${counts}[total] > 0
    ...    msg=no canvas was found for ${metric}
    RETURN    ${counts}

*** Test Cases ***
The Screen Shows The Newest Day Of Each Stream
    [Documentation]    Three panels, each carrying the date of its own newest row. The seeded
    ...    days end today, so each panel names today -- and names it, rather than leaving the
    ...    reader to assume which day the figures belong to.
    [Tags]    smoke
    Open The Recovery Screen
    Wait For Elements State    [data-testid="recovery-sleep"]    visible
    Wait For Elements State    [data-testid="recovery-hrv"]    visible
    Wait For Elements State    [data-testid="recovery-day"]    visible
    ${sleep}=    Get Text    [data-testid="recovery-sleep"]
    Should Not Contain    ${sleep}    recovery.
    ...    msg=an untranslated key reached the screen: ${sleep}
    Get Element Count    [data-testid="recovery-no-sleep"]    ==    0
    ...    message=the sleep panel showed its empty state over forty seeded nights

A Night Is Drawn As One Bar Of Its Stages
    [Documentation]    Four stages, each taking the share of the night it occupied. The bar is
    ...    the panel's one piece of drawing, and it carries a text label as well, because a
    ...    colour on its own is not a measurement.
    Open The Recovery Screen
    Wait For Elements State    [data-testid="recovery-stages"]    visible
    ${label}=    Get Attribute    [data-testid="recovery-stages"]    aria-label
    Should Contain    ${label}    Deep
    ...    msg=the stage bar does not name its stages for a reader who cannot see colour
    Should Contain    ${label}    REM
    ${segments}=    Get Element Count    [data-testid="recovery-stages"] > span
    Should Be Equal As Integers    ${segments}    4
    ...    msg=a night of four recorded stages drew ${segments} segments

A Trend Over Forty Days Draws A Line And States The Change
    [Documentation]    Above the minimum, so a line is earned. The figure beside it is the
    ...    change across the window in the metric's own unit, with a sign: that is what tells an
    ...    athlete whether the pulse fell or rose, and it is read rather than inferred.
    [Tags]    smoke
    Open The Recovery Screen
    Wait For Elements State    [data-testid="recovery-trend-resting_hr_bpm"]    visible
    Wait For Elements State    [data-testid="recovery-change-resting_hr_bpm"]    visible
    ${change}=    Get Text    [data-testid="recovery-change-resting_hr_bpm"]
    Should Contain    ${change}    −
    ...    msg=the seeded pulse drifts downwards; the screen reported "${change}"
    Should Contain    ${change}    bpm
    ...    msg=a figure without its unit is not a measurement: "${change}"
    Get Element Count    [data-testid="recovery-needmore-resting_hr_bpm"]    ==    0
    ...    message=forty days is above the minimum and still asked for more
    # And the line is really on the canvas. The sentence beside the chart is not the line: the
    # figure was computed and shown for weeks while the chart drew a polyline through every
    # sample and no fit at all, and every assertion on this screen passed.
    ${drawn}=    Coloured Columns Of    resting_hr_bpm
    Should Be True    ${drawn}[coloured] > ${drawn}[total] / 2
    ...    msg=a fit across forty days must cross most of the chart; it coloured ${drawn}[coloured] of ${drawn}[total] columns

Every Metric Says How Many Days It Measured
    [Documentation]    The count is the honest answer to "is this worth reading". It is shown
    ...    for every metric, including the ones a line was drawn for.
    Open The Recovery Screen
    FOR    ${metric}    IN    @{{ ["sleep_duration_s", "sleep_score", "hrv_last_night_ms", "resting_hr_bpm", "avg_stress"] }}
        Wait For Elements State    [data-testid="recovery-days-${metric}"]    visible
        ${count}=    Get Text    [data-testid="recovery-days-${metric}"]
        Should Match Regexp    ${count}    \\d+
        ...    msg=${metric} reported "${count}" rather than a number of days
    END

Narrowing The Window Narrows The Data
    [Documentation]    Forty days seeded, so a 30-day window must report thirty and the default
    ...    ninety must report forty. A selector that changed the label and not the figures would
    ...    pass every other test on this screen.
    [Tags]    smoke
    Open The Recovery Screen
    ${before}=    Get Text    [data-testid="recovery-days-resting_hr_bpm"]
    Should Contain    ${before}    40
    ...    msg=the default window over forty seeded days reported "${before}"
    # Mark the selector's own DOM node, so the refetch can be asked whether it kept it.
    Evaluate JavaScript    ${None}
    ...    () => { document.querySelector('[data-testid="recovery-window"]').dataset.probe = 'kept' }
    Select Options By    select[data-testid="recovery-window"]    value    30
    # A retrying assertion, not a sleep. A fixed wait is either longer than the request needs or
    # shorter than it takes on a loaded runner, and the second kind fails for no reason.
    Get Text    [data-testid="recovery-days-resting_hr_bpm"]    *=    30
    ...    message=a 30-day window over forty seeded days did not report thirty
    # The same node, not a replacement. Blanking the screen while the new window loads unmounts
    # the select the reader has just used, which takes the focus with it: on a keyboard that is
    # the difference between changing a window and losing your place on the screen.
    ${kept}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const node = document.querySelector('[data-testid="recovery-window"]')
    ...        return node ? node.dataset.probe || 'replaced' : 'gone'
    ...    }
    Should Be Equal    ${kept}    kept
    ...    msg=the window selector was ${kept} across the refetch instead of staying put

The Screen Asks Once, Then Once More Per Window
    [Documentation]    The budget says no polling and near-zero idle cost for the tab and the
    ...    server, and this screen broke that in a way nothing on it showed.
    ...
    ...    Keeping the old figures on screen while a new window loads meant reading whether any
    ...    had been drawn; read inside the effect, that made the figures a dependency of the
    ...    effect that writes them, so every reply started another request. Measured at the time:
    ...    **118 requests in two seconds**. Every assertion on this screen passed throughout,
    ...    because the figures were always correct and nothing ever flickered.
    ...
    ...    Counted from the browser's own resource timings, which no amount of reading the
    ...    document could have replaced.
    [Tags]    smoke
    Open The Recovery Screen
    ${after_load}=    Requests So Far
    Sleep    1.5s    reason=a loop would run during this; a settled screen does nothing
    ${idle}=    Requests So Far
    Should Be Equal As Integers    ${idle}    ${after_load}
    ...    msg=the screen kept asking while idle: ${after_load} then ${idle}
    Should Be True    ${after_load} <= 2
    ...    msg=one load must not cost ${after_load} requests
    Select Options By    select[data-testid="recovery-window"]    value    30
    Get Text    [data-testid="recovery-days-resting_hr_bpm"]    *=    30
    ...    message=the narrower window did not arrive
    Sleep    1.5s    reason=again, a loop would show here
    ${after_change}=    Requests So Far
    Should Be Equal As Integers    ${after_change}    ${{ ${idle} + 1 }}
    ...    msg=changing the window cost ${{ ${after_change} - ${idle} }} requests, not one

Polish Writes A Decimal Comma And The Right Plural
    [Documentation]    Half this application's readers read Polish, where "40 zmierzony dzień" is
    ...    wrong in a way a number beside a noun cannot fix. The count is a plural group in both
    ...    languages and the many form is the one forty takes.
    [Tags]    i18n
    Open The Recovery Screen    pl
    ${count}=    Get Text    [data-testid="recovery-days-resting_hr_bpm"]
    Should Contain    ${count}    zmierzonych dni
    ...    msg=Polish reported "${count}", which is not the form forty takes
    ${change}=    Get Text    [data-testid="recovery-change-resting_hr_bpm"]
    Should Contain    ${change}    ,
    ...    msg=Polish writes a decimal comma; the change read "${change}"
    ${heading}=    Get Text    [data-testid="recovery-sleep"] h2
    Should Be Equal    ${heading}    Ostatnia noc

Screenshots Of The Screen With Data
    [Documentation]    Light and dark, both languages, both widths. Reviewed by eye against the
    ...    visual design rules; the test only makes sure the files exist and the screen was
    ...    rendered rather than caught mid-load.
    [Tags]    screenshot
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            Open The Recovery Screen    ${language}    ${width}
            Wait For Elements State    [data-testid="recovery-change-resting_hr_bpm"]    visible
            Take Screenshot    ${SHOTS}/recovery-light-${language}-${width}    fullPage=${True}
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s    reason=the theme swap repaints the charts from the tokens
            Take Screenshot    ${SHOTS}/recovery-dark-${language}-${width}    fullPage=${True}
        END
    END

Below The Minimum The Days Are Drawn And No Line Is
    [Documentation]    Five days, below the seven a fit needs. The screen says how many more it
    ...    wants, states no change, and -- the part that matters -- draws the five measurements
    ...    as points with nothing joining them.
    ...
    ...    A line through five days is a claim about a trend that the analytics refused to make,
    ...    and it is indistinguishable, to a reader, from one it did make. The guide chapters and
    ...    the changelog say no line is drawn below the minimum, so this is where that is true or
    ...    the documents are wrong.
    ...
    ...    Its own process: a different number of seeded days from the suite's.
    [Tags]    smoke
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-recovery-five
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Seed Recovery Into    ${dir}    5    outlier_on_day=${-1}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Open The Recovery Screen    en    1366    900    ${url}
    Wait For Elements State    [data-testid="recovery-needmore-resting_hr_bpm"]    visible
    ${asked}=    Get Text    [data-testid="recovery-needmore-resting_hr_bpm"]
    Should Match Regexp    ${asked}    \\d+
    ...    msg=the screen must say how many more days it needs, not merely that it needs more: "${asked}"
    Get Element Count    [data-testid="recovery-change-resting_hr_bpm"]    ==    0
    ...    message=a change was stated for five days, below the minimum a fit needs
    ${days}=    Get Text    [data-testid="recovery-days-resting_hr_bpm"]
    Should Contain    ${days}    5
    ...    msg=the five measured days must still be reported: "${days}"
    ${drawn}=    Coloured Columns Of    resting_hr_bpm
    Should Be True    ${drawn}[coloured] > 0
    ...    msg=the five measurements were not drawn at all
    Should Be True    ${drawn}[coloured] < ${drawn}[total] / 3
    ...    msg=five points were joined into a line: ${drawn}[coloured] of ${drawn}[total] columns carry the series colour
    Take Screenshot    ${SHOTS}/recovery-five-light-en-1366    fullPage=${True}

An Empty Application Says Where The Figures Would Come From
    [Documentation]    What a user sees today: no sync, and an activity file carries none of
    ...    these. Three empty states, each naming its own stream, and the sentence that explains
    ...    all of them said once for the screen.
    ...
    ...    Once, and the count is asserted. Eight copies of a 23-word sentence -- three panels
    ...    and five trend sections -- read as a malfunction rather than as an explanation, and
    ...    no assertion noticed, because each copy was correct.
    ...
    ...    Its own process, with an untouched database. Last but one on purpose.
    [Tags]    smoke
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-recovery-empty
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Open The Recovery Screen    en    1366    900    ${url}
    Wait For Elements State    [data-testid="recovery-no-sleep"]    visible
    Wait For Elements State    [data-testid="recovery-no-hrv"]    visible
    Wait For Elements State    [data-testid="recovery-no-day"]    visible
    Get Element Count    [data-testid="recovery-wherefrom"]    ==    1
    ...    message=the sentence explaining where the figures come from must appear exactly once
    ${text}=    Get Text    [data-testid="recovery-wherefrom"]
    Should Contain    ${text}    Garmin Connect
    ...    msg=the screen does not say where the figures would come from: "${text}"
    Should Contain    ${text}    activity file
    ...    msg=the screen must say an activity upload does not carry these
    ${panel}=    Get Text    [data-testid="recovery-no-sleep"]
    Should Not Contain    ${panel}    Garmin Connect
    ...    msg=the panel repeats the screen's sentence instead of naming its own stream: "${panel}"
    Take Screenshot    ${SHOTS}/recovery-empty-light-en-1366    fullPage=${True}

Offline Mode Does Not Point At A Synchronisation It Forbids
    [Documentation]    Offline mode means zero outbound connections, so telling somebody in it to
    ...    wait for a Garmin synchronisation is advice the application will refuse to take. The
    ...    sentence is a different one, and that difference is the test.
    ...
    ...    Its own process, started with --offline. Last on purpose.
    [Tags]    offline
    [Teardown]    Stop The Application Process
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-recovery-offline
    Remove Directory    ${dir}    recursive=${True}
    Stop The Application Process
    Start The Application As A Process    ${dir}    offline=${True}
    ${url}=    Get Base Url
    Open The Recovery Screen    en    1366    900    ${url}
    Wait For Elements State    [data-testid="recovery-wherefrom"]    visible
    ${text}=    Get Text    [data-testid="recovery-wherefrom"]
    Should Contain    ${text}    offline mode
    ...    msg=offline mode showed the online sentence: "${text}"
    Should Contain    ${text}    nothing is fetched
    ...    msg=the offline sentence must say that nothing is fetched, not that sync is pending
    Take Screenshot    ${SHOTS}/recovery-offline-light-en-1366    fullPage=${True}
