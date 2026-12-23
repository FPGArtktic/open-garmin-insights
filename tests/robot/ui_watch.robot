*** Settings ***
Documentation       Importing from a mounted watch folder, clicked through in a real browser.
...
...                 The module and the endpoint are covered by `watch.robot`. What neither can
...                 show is the two things this panel exists to get right.
...
...                 **A folder that was refused has to read as a sentence**, in the active
...                 language, and not as the code the endpoint answered with. A user who picked
...                 the wrong folder is the ordinary case here, not the exception: the watch
...                 speaks MTP, so there is no device list to pick from and typing a path is the
...                 interface.
...
...                 **"Nothing was found" must not be read as "no watch is connected."** This
...                 process cannot see a watch a desktop file manager is holding, and on Windows
...                 an MTP device has no path at all, so the panel says where to look instead of
...                 making a claim it cannot support.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiWatch
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    data    watch

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Test Cases ***
The Panel Offers A Folder And Says The Watch Is Not Written To
    [Documentation]    The promise that makes this feature safe is the server's, and it is
    ...    stated where the person about to press the button can read it.
    [Tags]    smoke
    Open The Data Screen
    Wait For Elements State    [data-testid="watch-panel"]    visible
    ${hint}=    Get Text    [data-testid="watch-panel"]
    Should Contain    ${hint}    never moved or deleted
    ...    msg=the panel does not say the watch is only read from

A Folder Of Activities Is Imported And Each File Is Listed
    [Tags]    smoke
    ${root}=    A Watch Folder    ui-import    3
    Open The Data Screen
    Import The Folder    ${root}
    ${tally}=    Get Text    [data-testid="watch-tally"]
    Should Contain    ${tally}    Imported: 3
    ${rows}=    Get Element Count    [data-testid="watch-results"] li
    Should Be Equal As Integers    ${rows}    3
    ...    msg=the per-file list did not show one row per file

The Second Import Of The Same Folder Reports Duplicates
    [Documentation]    Plugging the watch in again is the normal case, and it must read as
    ...    "already here" rather than as a failure.
    ${root}=    A Watch Folder    ui-twice    2
    Open The Data Screen
    Import The Folder    ${root}
    Import The Folder    ${root}
    ${tally}=    Get Text    [data-testid="watch-tally"]
    Should Contain    ${tally}    Already here: 2
    Should Contain    ${tally}    Imported: 0
    ...    msg=a second import of the same folder imported the activities again

A Folder That Is Not A Watch Reads As A Sentence, Not A Code
    [Documentation]    `not_a_watch_folder` on screen would be the application talking to
    ...    itself. The sentence also has to say what to pick instead.
    [Tags]    smoke
    ${root}=    An Empty Folder    ui-not-a-watch
    Open The Data Screen
    Type The Folder    ${root}
    Click    button[data-testid="watch-import"]
    Wait For Elements State    [data-testid="watch-failure"]    visible
    ${said}=    Get Text    [data-testid="watch-failure"]
    Should Contain    ${said}    GARMIN/Activity
    Should Not Contain    ${said}    not_a_watch_folder
    ...    msg=the raw error code reached the screen instead of a sentence

Nothing Found Does Not Claim No Watch Is Connected
    [Documentation]    The honest sentence. A watch a file manager is holding is invisible here,
    ...    so the panel must say where to look rather than that there is nothing to find.
    Open The Data Screen
    ${said}=    Get Text    [data-testid="watch-nothing-found"]
    Should Contain    ${said}    does not mean the watch is not
    Should Contain    ${said}    file manager

The Folder Is Remembered After A Reload
    [Documentation]    The watch turns up at the same path next time, so typing it once is
    ...    enough. It is remembered on the server, not in the browser, because it is the same
    ...    computer the cable is plugged into.
    ${root}=    A Watch Folder    ui-remembered    1
    Open The Data Screen
    Import The Folder    ${root}
    Open The Data Screen
    ${value}=    Get Property    input[data-testid="watch-folder"]    value
    Should Be Equal    ${value}    ${root}
    ...    msg=the folder was not filled in again after a reload

Polish Says All Of It In Polish
    [Documentation]    Both the refusal and the read-only promise, because a half-translated
    ...    panel is where a user stops trusting the translation.
    ${root}=    An Empty Folder    ui-polish
    Open The Data Screen    pl
    Type The Folder    ${root}
    Click    button[data-testid="watch-import"]
    Wait For Elements State    [data-testid="watch-failure"]    visible
    ${said}=    Get Text    [data-testid="watch-failure"]
    Should Contain    ${said}    GARMIN/Activity
    Should Contain    ${said}    Wskaż
    ${panel}=    Get Text    [data-testid="watch-panel"]
    Should Contain    ${panel}    nigdy przenoszone

Screenshots Of The Panel
    [Documentation]    Light and dark, both languages, both widths, with a folder imported so
    ...    the pictures show the state the panel exists for rather than an empty field.
    ...
    ...    The width of every image is checked against the viewport it was taken at. A full-page
    ...    screenshot is as wide as the page, so a page that scrolls sideways produces a wider
    ...    image that looks correct -- which is exactly how a layout defect survived review on
    ...    the Body weight screen.
    [Tags]    screenshot
    ${root}=    A Watch Folder    ui-shots    2
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            Open The Data Screen    ${language}    ${width}
            Import The Folder    ${root}
            Take Screenshot    ${SHOTS}/watch-light-${language}-${width}    fullPage=${True}
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s    reason=the theme swap repaints from the tokens
            Take Screenshot    ${SHOTS}/watch-dark-${language}-${width}    fullPage=${True}
            ${page}=    Evaluate JavaScript    body    () => document.documentElement.scrollWidth
            Should Be Equal As Integers    ${page}    ${width}
            ...    msg=the Data screen scrolls sideways at ${width} px in ${language}: ${page} px
        END
    END


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-watch
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/data
    Wait For Elements State    [data-testid="watch-panel"]    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="watch-panel"]    visible

A Watch Folder
    [Documentation]    A folder on disk shaped like a mounted watch. It has to be a real folder
    ...    because the server reads it; the browser only names it.
    [Arguments]    ${name}    ${activities}
    ${path}=    Join Path    ${TEMPDIR}    ogi-ui-watch-folders    ${name}
    Remove Directory    ${path}    recursive=${True}
    Create Directory    ${path}
    Build A Watch Folder    ${path}    ${activities}    monitor_files=0
    RETURN    ${path}

An Empty Folder
    [Arguments]    ${name}
    ${path}=    Join Path    ${TEMPDIR}    ogi-ui-watch-folders    ${name}
    Remove Directory    ${path}    recursive=${True}
    Create Directory    ${path}
    RETURN    ${path}

Type The Folder
    [Arguments]    ${path}
    Fill Text    input[data-testid="watch-folder"]    ${path}

Import The Folder
    [Arguments]    ${path}
    Type The Folder    ${path}
    Click    button[data-testid="watch-import"]
    Wait For Elements State    [data-testid="watch-tally"]    visible    timeout=20s
