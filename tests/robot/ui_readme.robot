*** Settings ***
Documentation       The pictures the README shows, generated rather than taken by hand.
...
...                 A screenshot pasted into a README is a promise about what the application
...                 looks like, and a promise nobody re-checks goes stale the first time a
...                 screen changes. These are produced from seeded demo data by this suite, so
...                 regenerating them is one command and a reviewer can see in the diff that
...                 the pictures moved with the code.
...
...                 The data is synthetic throughout: fixtures built in `tests/libraries`, with
...                 no GPS position, no device serial number and nobody's real training in
...                 them. Nothing from a real watch may ever reach a committed image.
...
...                 Writes into `docs/images/`, which **is** committed, unlike the review
...                 screenshots under `build/`. Needs a browser: `uv run rfbrowser init`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiSeed
Library             OgiRecovery
Library             OgiNutrition
Library             OgiWeight
Library             OgiFitFiles
Library             OgiDatabase
Library             OperatingSystem

Resource            interface.resource

Force Tags          ui    screenshots    readme

Suite Setup         New Browser    ${BROWSER}    headless=${True}
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
...                     AND    Stop Every Model Endpoint


*** Variables ***
${IMAGES}           ${CURDIR}/../../docs/images
${WIDTH}            1280
${HEIGHT}           880


*** Keywords ***
Start The Application Over Demo Data In
    [Documentation]    Sleep, variability and the all-day figures are written into the database
    ...    file before the application opens it, because the process owns that file once it is
    ...    running. Activities go in afterwards through the upload endpoint, which is the same
    ...    road a real file travels.
    ...
    ...    One database per language, and that is the point rather than an inefficiency. Meal
    ...    slot names and product names are the user's own data, seeded in the language the
    ...    database was created in and never translated afterwards. Switching the browser to
    ...    Polish over an English database produced a picture of a screen no installation can
    ...    show: Polish labels around a meal called "Breakfast" holding a product called "Oats".
    [Arguments]    ${language}
    ${dir}=    Join Path    ${TEMPDIR}    ogi-readme-${language}
    Remove Directory    ${dir}    recursive=${True}
    Create Directory    ${dir}
    # The database is created here, before any seeder touches it, because **whoever creates it
    # chooses the meal slot names** -- `seed_meal_slots` writes the defaults for its language and
    # then returns early for ever after. The seeders below each create one in English if it is
    # missing, so leaving this to them produced a Polish screen with a meal called "Breakfast".
    ${file}=    Join Path    ${dir}    open-garmin-insights.duckdb
    Open File Database    ${file}    ${language}
    # The activity's route is drawn round a middle the privacy key moves (ADR 0030), so the key
    # is fixed here too, or the picture would change on every run.
    Use A Fixed Privacy Key
    Close Database
    Seed Recovery Into    ${dir}    40
    # Forty days of weights from a scale, plus one typed by hand on the newest day: the day that
    # holds two figures is the thing the Body weight screen exists to show, and a picture of
    # forty identical synced rows would not show it.
    Seed Weights Into    ${dir}    40    kg=${82.0}    per_day_kg=${-0.05}    typed_kg=${81.6}
    ${diary}=    Seed A Diary Into    ${dir}    ${language}
    Set Suite Variable    ${DIARY}    ${diary}
    Start A Tile Server
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    # Pinned, so these pictures are a function of the interface and nothing else. Without it the
    # dates come from a counter shared across the whole run, and every new test that seeds an
    # activity silently redraws the README.
    ${report}=    Seed Sports    ${BASE}    kayaking=3    hiking=2    starting_at=0
    Should Be Equal As Integers    ${report}[imported]    5
    ...    msg=the demo data did not import, so every picture below would show an empty screen
    # Runs with real samples, so the newest one has a session type to explain: six even runs,
    # then a set of repeats. The three-record runs above are too short to be typed at all.
    ${season}=    Seed A Season Of Runs    ${BASE}    starting_at=20
    Set Suite Variable    ${INTERVALS}    ${season}[intervals]

Nothing Real Is In The Database For
    [Documentation]    Reads one language's demo database and asserts it holds only the
    ...    fixtures' own data.
    [Arguments]    ${language}
    ${dir}=    Join Path    ${TEMPDIR}    ogi-readme-${language}
    Should Contain    ${dir}    ${TEMPDIR}
    ...    msg=the demo data did not live in a throwaway directory: ${dir}
    # Read a copy, not the file itself. Several libraries in this one Python process open that
    # database while seeding, and a handle left behind by any of them makes DuckDB refuse a
    # second connection -- which is a lock, not a finding, and would fail this test for a
    # reason that has nothing to do with privacy. A copy answers the same question.
    ${copy}=    Join Path    ${TEMPDIR}    ogi-readme-check-${language}.duckdb
    Remove File    ${copy}
    ${file}=    Join Path    ${dir}    open-garmin-insights.duckdb
    Copy File    ${file}    ${copy}
    # The write-ahead log as well. The application writes the activities through its own
    # connection, and what it wrote last sits in the log until a checkpoint folds it in: copying
    # the database alone reported an empty table and the activities were never missing at all.
    ${wal}=    Set Variable    ${file}.wal
    ${has_wal}=    Run Keyword And Return Status    File Should Exist    ${wal}
    IF    ${has_wal}    Copy File    ${wal}    ${copy}.wal
    Open File Database    ${copy}
    TRY
        # One line on purpose: a `...` row in Robot is another *argument*, not a longer string,
        # so SQL wrapped over three rows reaches the keyword as three parameters.
        ${rows}=    Run Query    SELECT count(*) AS n FROM activity_record WHERE latitude IS NOT NULL AND (abs(latitude - 23.5) > 0.05 OR abs(longitude - 12.25) > 0.05)
        Should Be Equal As Integers    ${rows}[0][n]    0
        ...    msg=a position that is not the fixtures' reached the ${language} database these pictures are made from
        ${count}=    Run Query    SELECT count(*) AS n FROM activity
        # Five from Seed Sports and seven from the season of runs.
        Should Be Equal As Integers    ${count}[0][n]    12
        ...    msg=the ${language} database holds activities the suite did not seed, so something real got in
    FINALLY
        Close Database
        Remove File    ${copy}
        Remove File    ${copy}.wal
    END

Open At
    [Arguments]    ${path}    ${language}=en    ${theme}=light
    New Context    viewport={'width': ${WIDTH}, 'height': ${HEIGHT}}    timezoneId=UTC
    New Page    ${BASE}${path}
    Wait For Elements State    nav[data-testid="main-nav"]    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    ${current}=    Get Attribute    html    data-theme
    IF    "${current}" != "${theme}"
        Click    button[data-testid="theme-toggle"]
    END
    Sleep    300ms

Capture
    [Documentation]    The viewport only, never the whole page: a README shows a window, and a
    ...    full-page capture of a long screen is a strip nobody can read at the width GitHub
    ...    gives it.
    [Arguments]    ${name}
    Take Screenshot    ${IMAGES}/${name}    fullPage=${False}


*** Test Cases ***
The README Pictures Are Produced
    [Documentation]    One pass per language over the five screens that work today. The dark
    ...    theme appears once in each language, because a README that only ever shows one theme
    ...    says nothing about the other existing.
    FOR    ${language}    IN    en    pl
        Start The Application Over Demo Data In    ${language}

        Open At    /activities    ${language}
        Wait For Elements State    table tbody tr >> nth=0    visible
        Capture    activities-${language}

        # The interval session, by its id: its session type is the one worth explaining.
        Open At    /activities/${INTERVALS}    ${language}
        Wait For Elements State    [data-testid="session-type-why"]    visible
        Sleep    500ms
        Capture    activity-${language}

        Open At    /nutrition    ${language}
        Wait For Elements State    [data-testid="meal-${DIARY}[breakfast_slot]"]    visible
        Capture    nutrition-${language}

        # The panel that adds an entry, which is where a barcode is looked up. Opened and
        # captured, never pressed: pressing the button would reach Open Food Facts, and no
        # test in this repository is allowed to touch the network.
        Click    [data-testid="add-to-${DIARY}[breakfast_slot]"]
        Wait For Elements State    [data-testid="barcode-row"]    visible
        Sleep    300ms
        Capture    nutrition-add-${language}

        Open At    /recovery    ${language}    dark
        Wait For Elements State    h2 >> nth=0    visible
        Sleep    500ms
        Capture    recovery-${language}

        Open At    /weight    ${language}
        Wait For Elements State    [data-testid="weight-log"]    visible
        Sleep    500ms
        Capture    weight-${language}

        Stop The Application Process
    END

Every Picture The README Shows Was Just Written
    [Documentation]    The test above can pass having written nothing if a selector stops
    ...    matching and the capture lands somewhere else, so the files are checked by name.
    FOR    ${language}    IN    en    pl
        FOR    ${screen}    IN    activities    activity    nutrition    nutrition-add    recovery    weight
            ${path}=    Join Path    ${IMAGES}    ${screen}-${language}.png
            File Should Exist    ${path}    msg=${screen}-${language}.png was not produced
            ${size}=    Get File Size    ${path}
            Should Be True    ${size} > 10000
            ...    msg=${screen}-${language}.png is too small to be a screenshot: ${size} bytes
        END
    END

Nothing Real Could Have Reached These Pictures
    [Documentation]    The owner's own watch files sit in this working tree, ignored by git but
    ...    one wrong path away from a committed image, and a route drawn on a map starts and
    ...    ends at somebody's front door. So this is checked rather than trusted.
    ...
    ...    Two things are asserted. The data directory is a throwaway under the test temporary
    ...    directory, so the suite cannot be pointed at a real one; and every position stored in
    ...    it is the fixtures' own -- within 0.05 degrees, about five kilometres, of 23.5N 12.25E,
    ...    empty desert, chosen so that no reader could mistake a fixture for a real route. The
    ...    demo runs go once round a loop as long as the run, which reaches about 2.5 km from
    ...    that point; the box is the loop's reach with a margin, not a tolerance for anything
    ...    real. A real activity in this database would fail here
    ...    before anybody looked at the pictures.
    ...
    ...    Blurring is the weaker answer and is deliberately not what this does: a blur can be
    ...    forgotten, applied to the wrong region, or undone by whoever regenerates the images.
    ...    A picture made from data that was never real has nothing to hide.
    [Tags]    privacy
    Stop The Application Process
    # Both of them. One database per language means one chance per language for something real
    # to get in, and a check that reads only the first would say nothing about the second.
    FOR    ${language}    IN    en    pl
        Nothing Real Is In The Database For    ${language}
    END
