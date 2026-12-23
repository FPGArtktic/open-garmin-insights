*** Settings ***
Documentation       A gym session's sets and a pool swim's lengths, seen in a real browser.
...
...                 The importer, the analytics and the endpoints are covered by
...                 `sets_and_lengths.robot`. What they cannot show is what a person is told.
...                 The database here holds a gym and a pool session imported before sets and
...                 lengths were kept, which is how every such session imported earlier looks,
...                 and bringing the same file in again fills them in. A duplicate otherwise
...                 reads "Already here" and changes nothing, so the line under the label is the
...                 only place the athlete learns that this one did.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiSetsAndLengths
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    sets-and-lengths

Suite Setup         Start On Sessions That Lost Their Sets
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${FILLED_IN}        Its sets or pool lengths were missing, and have been added


*** Test Cases ***
Uploading A Gym Session Again Fills In Its Sets And Says So
    [Tags]    smoke    import
    Open The Data Screen
    Upload    ${SEEDED}[gym]
    ${labels}=    Outcomes On Screen    import-results
    Lists Should Be Equal    ${labels}    ${{ ["Already here"] }}
    ${details}=    Details On Screen    import-results
    Lists Should Be Equal    ${details}    ${{ [$FILLED_IN] }}
    ...    msg=the upload filled in the sets and did not say so
    ${history}=    Get Text    [data-testid="history-table"]
    Should Contain    ${history}    ${FILLED_IN}
    ...    msg=the import history does not record that the sets were filled in
    Upload    ${SEEDED}[gym]
    ${again}=    Details On Screen    import-results
    Should Be Empty    ${again}
    ...    msg=a further upload that added nothing still claims to have added something

Reading A Pool Swim From The Watch Folder Fills In Its Lengths And Says So
    [Tags]    import    watch
    Open The Data Screen
    Import The Folder    ${SEEDED}[pool_folder]
    ${labels}=    Outcomes On Screen    watch-results
    Lists Should Be Equal    ${labels}    ${{ ["Already here"] }}
    ${details}=    Details On Screen    watch-results
    Lists Should Be Equal    ${details}    ${{ [$FILLED_IN] }}
    ...    msg=the watch import filled in the lengths and did not say so
    Import The Folder    ${SEEDED}[pool_folder]
    ${again}=    Details On Screen    watch-results
    Should Be Empty    ${again}
    ...    msg=a further import that added nothing still claims to have added something


*** Keywords ***
Start On Sessions That Lost Their Sets
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-sets
    Remove Directory    ${dir}    recursive=${True}
    ${files}=    Join Path    ${TEMPDIR}    ogi-ui-sets-files
    Remove Directory    ${files}    recursive=${True}
    ${seeded}=    A Data Folder Whose Sessions Lost Their Sets    ${dir}    ${files}
    Set Suite Variable    ${SEEDED}    ${seeded}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    chromium    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/data
    Wait For Elements State    [data-testid="drop-zone"]    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="drop-zone"]    visible

Upload
    [Arguments]    @{paths}
    Upload File By Selector    [data-testid="file-input"]    @{paths}
    Wait For Elements State    [data-testid="import-tally"]    visible    timeout=20s

Import The Folder
    [Arguments]    ${path}
    Fill Text    input[data-testid="watch-folder"]    ${path}
    Click    button[data-testid="watch-import"]
    Wait For Elements State    [data-testid="watch-tally"]    visible    timeout=20s

Outcomes On Screen
    [Arguments]    ${list}
    ${labels}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="${list}"] li .badge')]
    ...        .map((badge) => badge.textContent.trim())
    RETURN    ${labels}

Details On Screen
    [Documentation]    The line under each outcome, which is the importer's own reason for it.
    [Arguments]    ${list}
    ${details}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="${list}"] li .detail')]
    ...        .map((line) => line.textContent.trim())
    RETURN    ${details}
