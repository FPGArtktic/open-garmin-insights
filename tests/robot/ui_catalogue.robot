*** Settings ***
Documentation       The product catalogue, clicked through in a real browser: imported on the Data
...                 screen from a file in Downloads, then used on the diary with offline mode on.
...
...                 The dump is the same synthetic one the importer's own suite reads, 40 rows with
...                 a case each, so the tally on screen can be compared with what the rule decides.
...                 Nothing here reaches the network: the catalogue is a file on this computer, and
...                 that is the whole point of it.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiNutrition
Library             OgiOffImport
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    data    nutrition    catalogue

Suite Setup         Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process


*** Variables ***
${OATS}             5900000000017
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images


*** Test Cases ***
The Browser Itself Gives Up On A Stream Answered With 204
    [Documentation]    ADR 0019 relies on this: with nothing running, the job stream answers 204,
    ...    and the HTML standard says an `EventSource` then fails for good instead of
    ...    reconnecting. Measured here rather than trusted, by **not** calling `close()` and
    ...    reading the state after the reconnection delay has passed. `CONNECTING` (0) would mean
    ...    the browser is about to ask again, which is polling; `CLOSED` (2) means it has stopped.
    [Tags]    smoke
    Open The Data Screen
    ${state}=    Evaluate JavaScript    ${None}
    ...    async () => {
    ...        const source = new EventSource('/api/jobs/events');
    ...        await new Promise((resolve) => { source.onerror = resolve; });
    ...        await new Promise((resolve) => setTimeout(resolve, 4000));
    ...        return source.readyState;
    ...    }
    Should Be Equal As Integers    ${state}    2

The Panel Offers The Dump In Downloads And Says It Is Not In A Backup
    [Documentation]    Typing an absolute path is the hardest part of this for the person the
    ...    application is written for, so a `.parquet` file in Downloads is offered and put in
    ...    the field. The panel says, where the import is started, that a backup will not carry
    ...    the catalogue: finding that out after a restore would be finding it out too late.
    [Tags]    smoke
    ${dump}=    Put The Dump In Downloads
    Open The Data Screen
    Wait For Elements State    [data-testid="catalogue-suggestions"]    visible
    ${offered}=    Get Text    [data-testid="catalogue-suggestions"]
    Should Contain    ${offered}    food.parquet
    ${typed}=    Get Property    input[data-testid="catalogue-path"]    value
    Should Be Equal    ${typed}    ${dump}
    ${panel}=    Get Text    [data-testid="catalogue-panel"]
    Should Contain    ${panel}    not part of a backup
    Should Contain    ${panel}    Open Database License
    Wait For Elements State    [data-testid="catalogue-remove"]    detached

Checking And Importing The File Reports What Was Kept, What Was Skipped And Why
    [Documentation]    The tally on screen is the job's own result, read back from the status
    ...    endpoint once the stream has ended. Every stream the page opened must be closed by
    ...    then: one left open would be reconnected to for as long as the tab stays open.
    ...
    ...    What this does **not** prove: 40 rows import in milliseconds, so the stream usually
    ...    opens after the job has ended and is answered 204, which the browser closes by itself
    ...    (the first test). Closing on `idle` after a stream that did catch the job running is
    ...    `frontend/src/lib/jobs.test.ts`, which can hand the module a stream that does.
    [Tags]    smoke
    Open The Data Screen
    Record Every Event Source
    Click    button[data-testid="catalogue-check"]
    Wait For Elements State    [data-testid="catalogue-checked"]    visible
    ${cases}=    The Case Names
    ${rows}=    Evaluate    str(len($cases))
    ${checked}=    Get Text    [data-testid="catalogue-checked"]
    Should Contain    ${checked}    ${rows}
    Click    button[data-testid="catalogue-import"]
    Wait For Elements State    [data-testid="catalogue-result"]    visible    timeout=30s
    ${tally}=    Get Text    [data-testid="catalogue-result"]
    Should Contain    ${tally}    Products imported
    Should Contain    ${tally}    Barcode repeated in the file
    Should Contain    ${tally}    Skipped
    Wait For Elements State    [data-testid="catalogue-refused"]    visible
    ${reasons}=    Get Text    [data-testid="catalogue-refused"]
    Should Contain    ${reasons}    A figure that cannot be true
    ${status}=    Get Text    [data-testid="catalogue-status"]
    Should Not Contain    ${status}    –
    Wait For Elements State    [data-testid="catalogue-remove"]    visible
    Every Recorded Event Source Is Closed

Screenshots For Design Review
    [Documentation]    The panel after an import, with its tally and the reasons rows were
    ...    skipped: light and dark, English and Polish, at the reference laptop's 1366 px and at
    ...    768, where the path field and the two buttons have to wrap.
    [Tags]    screenshots
    FOR    ${width}    IN    1366    768
        FOR    ${language}    IN    en    pl
            FOR    ${theme}    IN    light    dark
                Open The Data Screen    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Wait For Elements State    [data-testid="catalogue-result"]    visible
                Sleep    200ms
                Take Screenshot
                ...    filename=${SHOTS}/catalogue-${theme}-${language}-${width}
                ...    selector=[data-testid="catalogue-panel"]
            END
        END
    END
    # The user guide's picture of the panel, which is committed: light, at the reference width.
    FOR    ${language}    IN    en    pl
        Open The Data Screen    ${language}    1366
        ${current}=    Get Attribute    html    data-theme
        IF    "${current}" != "light"
            Click    button[data-testid="theme-toggle"]
        END
        Wait For Elements State    [data-testid="catalogue-result"]    visible
        Sleep    200ms
        Take Screenshot
        ...    filename=${IMAGES}/catalogue-${language}.png
        ...    selector=[data-testid="catalogue-panel"]
    END

A Large Import Shows Its Progress, And Cancelling It Leaves The Catalogue As It Was
    [Documentation]    The one state the 40-row file cannot show: an import still running when
    ...    the page opens its stream. Four million synthetic rows take a couple of seconds, long
    ...    enough to see the bar and press Cancel, and the stream then ends on a real `idle`,
    ...    which the page must close -- an `EventSource` left open after a stream that ended is
    ...    reconnected to. If the bar is never seen this fails rather than passing on nothing.
    [Tags]    slow
    [Teardown]    Remove File    ${DIR}/downloads/large.parquet
    ${large}=    Join Path    ${DIR}    downloads    large.parquet
    A Large Dump At    ${large}    4000000
    Open The Data Screen    pl    768
    Record Every Event Source
    ${before}=    Get Text    [data-testid="catalogue-status"]
    Fill Text    input[data-testid="catalogue-path"]    ${large}
    Click    button[data-testid="catalogue-import"]
    Wait For Elements State    [data-testid="catalogue-progress"]    visible
    Take Screenshot
    ...    filename=${SHOTS}/catalogue-running-pl-768
    ...    selector=[data-testid="catalogue-panel"]
    Click    button[data-testid="catalogue-cancel"]
    Wait For Elements State    [data-testid="catalogue-ended"]    visible    timeout=30s
    ${ended}=    Get Text    [data-testid="catalogue-ended"]
    Should Contain    ${ended}    Import został anulowany
    Wait For Elements State    [data-testid="catalogue-progress"]    detached
    ${after}=    Get Text    [data-testid="catalogue-status"]
    Should Be Equal    ${after}    ${before}
    Every Recorded Event Source Is Closed

Offline, The Diary Finds A Product In The Catalogue By Name And By Barcode
    [Documentation]    What the catalogue is for. With offline mode on and products in the
    ...    catalogue, the barcode box is back, a name search lists the catalogue's candidates
    ...    beside the user's own products, and choosing one says that nothing was sent anywhere.
    ...    The service's own search stays hidden: it is the one thing here that would leave the
    ...    computer. The licence's attribution is shown wherever the data is.
    [Tags]    smoke
    [Teardown]    Turn Offline Mode Off
    Turn Offline Mode On
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Wait For Elements State    [data-testid="barcode-row"]    visible
    Wait For Elements State    [data-testid="off-search"]    detached
    ${note}=    Get Text    [data-testid="add-panel"]
    Should Contain    ${note}    product catalogue imported on this computer
    Fill Text    [data-testid="food-search"]    Owsianka
    Click    [data-testid="search-run"]
    Wait For Elements State    [data-testid="catalogue-pick-${OATS}"]    visible
    Wait For Elements State    [data-testid="off-attribution"]    visible
    Take Screenshot    filename=${SHOTS}/catalogue-diary-results-en-1366
    ...    selector=[data-testid="add-panel"]
    Click    [data-testid="catalogue-pick-${OATS}"]
    Wait For Elements State    [data-testid="catalogue-found"]    visible
    Wait For Elements State    [data-testid="add-grams"]    visible
    ${chosen}=    Get Text    [data-testid="add-panel"]
    Should Contain    ${chosen}    Owsianka
    Should Contain    ${chosen}    Nothing was sent anywhere
    Take Screenshot    filename=${SHOTS}/catalogue-diary-chosen-en-1366
    ...    selector=[data-testid="add-panel"]
    # Polish at the narrow width, where the longer search label has to fit.
    Open The Diary    pl    768
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Fill Text    [data-testid="food-search"]    Owsianka
    Click    [data-testid="search-run"]
    Wait For Elements State    [data-testid="search-results"]    visible
    Take Screenshot    filename=${SHOTS}/catalogue-diary-results-pl-768
    ...    selector=[data-testid="add-panel"]
    # Chosen once, it is one of the user's own products and is listed there, not twice.
    Wait For Elements State    [data-testid="catalogue-pick-${OATS}"]    detached

Offline With An Empty Catalogue, The Barcode Box Stays Hidden And The Screen Says Where To Get One
    [Documentation]    Run last: it removes the catalogue through the panel, which is the
    ...    removal path worth clicking, and then checks the diary is back to the plain offline
    ...    rule. A barcode box with nothing behind it would be a control whose only answer is
    ...    "not in this mode".
    [Tags]    smoke
    [Teardown]    Turn Offline Mode Off
    Open The Data Screen
    Click    button[data-testid="catalogue-remove"]
    Click    [data-testid="catalogue-remove-dialog-confirm"]
    Wait For Elements State    [data-testid="catalogue-remove"]    detached
    Wait For Elements State    [data-testid="catalogue-result"]    detached
    # No import date is the dash, which only an empty catalogue shows.
    ${status}=    Get Text    [data-testid="catalogue-status"]
    Should Contain    ${status}    –
    Turn Offline Mode On
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Wait For Elements State    [data-testid="barcode-row"]    detached
    ${note}=    Get Text    [data-testid="add-panel"]
    Should Contain    ${note}    import the product catalogue on the Data screen


*** Keywords ***
Start The Seeded Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-catalogue
    Remove Directory    ${dir}    recursive=${True}
    ${seeded}=    Seed A Diary Into    ${dir}
    Set Suite Variable    ${SEEDED}    ${seeded}
    Set Suite Variable    ${DIR}    ${dir}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Put The Dump In Downloads
    [Documentation]    The process was started with its Downloads folder inside its data folder,
    ...    so this is the folder the panel lists, and never the developer's own.
    ${written}=    A Dump Of Every Case
    ${downloads}=    Join Path    ${DIR}    downloads
    Create Directory    ${downloads}
    ${dump}=    Join Path    ${downloads}    food.parquet
    Copy File    ${written}    ${dump}
    RETURN    ${dump}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/data
    Wait For Elements State    nav    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="catalogue-status"]    visible

Open The Diary
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/nutrition
    Wait For Elements State    nav    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="diary-totals"]    visible

Record Every Event Source
    [Documentation]    Wraps the page's `EventSource` so every stream it opens can be read back.
    ...    `lib/jobs.ts` looks the constructor up when it opens a stream, so wrapping it after the
    ...    page has loaded is enough.
    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const Original = window.EventSource;
    ...        window.__sources = [];
    ...        window.EventSource = function (url, init) {
    ...            const source = new Original(url, init);
    ...            window.__sources.push(source);
    ...            return source;
    ...        };
    ...        window.EventSource.prototype = Original.prototype;
    ...    }

Every Recorded Event Source Is Closed
    ${states}=    Evaluate JavaScript    ${None}
    ...    () => window.__sources.map((source) => source.readyState)
    Should Not Be Empty    ${states}
    FOR    ${state}    IN    @{states}
        Should Be Equal As Integers    ${state}    2
    END

Set Offline Mode To
    [Documentation]    Through the Settings screen, as `ui_nutrition.robot` does and for the same
    ...    reason: the mode takes effect without a restart, and that is the path that has to work.
    [Arguments]    ${wanted}
    New Context    viewport={'width': 1366, 'height': 1000}
    New Page    ${BASE}/settings
    Wait For Elements State    input[role="switch"]    visible
    ${switches}=    Get Element Count    input[role="switch"]
    Should Be Equal As Integers    ${switches}    1
    ${state}=    Get Checkbox State    input[role="switch"]
    IF    ${state} != ${wanted}
        Click    input[role="switch"]
        Wait Until Keyword Succeeds    5x    0.4s    The Application Reports Offline As    ${wanted}
    END

The Application Reports Offline As
    [Arguments]    ${wanted}
    ${meta}=    Evaluate
    ...    __import__('json').loads(__import__('urllib.request', fromlist=['x']).urlopen('${BASE}/api/meta').read())
    Should Be Equal    ${meta}[offline]    ${wanted}

Turn Offline Mode On
    Set Offline Mode To    ${True}

Turn Offline Mode Off
    Set Offline Mode To    ${False}
