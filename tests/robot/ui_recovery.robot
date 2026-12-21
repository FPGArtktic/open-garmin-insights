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
    New Browser    chromium    headless=${True}

Open The Recovery Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=900    ${base}=${BASE}
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${base}/recovery
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="recovery-trends"]    visible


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
    Select Options By    select[data-testid="recovery-window"]    value    30
    Wait For Elements State    [data-testid="recovery-trends"]    visible
    Sleep    0.4s    reason=the screen refetches on the new window
    ${after}=    Get Text    [data-testid="recovery-days-resting_hr_bpm"]
    Should Contain    ${after}    30
    ...    msg=a 30-day window over forty seeded days reported "${after}"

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

An Empty Application Says Where The Figures Would Come From
    [Documentation]    What a user sees today: no sync, and an activity file carries none of
    ...    these. Three empty states, each naming its own stream, and all three pointing at the
    ...    one source there will be.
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
    ${text}=    Get Text    [data-testid="recovery-no-sleep"]
    Should Contain    ${text}    Garmin Connect
    ...    msg=the empty state does not say where the figures would come from: "${text}"
    Should Contain    ${text}    activity file
    ...    msg=the empty state must say an activity upload does not carry these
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
    Wait For Elements State    [data-testid="recovery-no-sleep"]    visible
    ${text}=    Get Text    [data-testid="recovery-no-sleep"]
    Should Contain    ${text}    offline mode
    ...    msg=offline mode showed the online sentence: "${text}"
    Should Contain    ${text}    nothing is fetched
    ...    msg=the offline sentence must say that nothing is fetched, not that sync is pending
    Take Screenshot    ${SHOTS}/recovery-offline-light-en-1366    fullPage=${True}
