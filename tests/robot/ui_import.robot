*** Settings ***
Documentation       Uploading activity files on the Data screen, clicked through in a real
...                 browser.
...
...                 The importer itself is covered by `fit_import.robot` and the endpoint by
...                 `api.robot`. What neither can show is that a person was told what happened
...                 to each file: a batch where one file is new, one was already here and one
...                 is not a FIT file at all has to read as three different outcomes on screen,
...                 in the right tone, and a duplicate must not be dressed as a failure -- it is
...                 how somebody recovers after copying the same folder twice.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiFitFiles
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    data    import

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-import
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    ${files}=    Join Path    ${TEMPDIR}    ogi-ui-import-files
    Remove Directory    ${files}    recursive=${True}
    Set Suite Variable    ${FILES}    ${files}
    New Browser    ${BROWSER}    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/data
    Wait For Elements State    [data-testid="drop-zone"]    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="drop-zone"]    visible

Upload    [Arguments]    @{paths}
    Upload File By Selector    [data-testid="file-input"]    @{paths}
    Wait For Elements State    [data-testid="import-tally"]    visible    timeout=20s

Outcomes On Screen
    [Documentation]    One label per uploaded file, in the order the report lists them.
    ${labels}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="import-results"] li .badge')]
    ...        .map((badge) => badge.textContent.trim())
    RETURN    ${labels}

Tones On Screen
    ${tones}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="import-results"] li .badge')]
    ...        .map((badge) => [...badge.classList].filter((c) => c !== 'badge')
    ...            .find((c) => !c.startsWith('svelte')) || 'neutral')
    RETURN    ${tones}

Drop
    [Documentation]    Drop a file on the zone the way a mouse would, by handing the page a
    ...    `DataTransfer` and dispatching the event the browser would dispatch.
    ...
    ...    Playwright cannot drag a file in from the desktop, so the file is read here and
    ...    rebuilt inside the page. Everything after `dispatchEvent` is the real thing: the real
    ...    handler, the real `event.dataTransfer.files`, the real upload.
    [Arguments]    ${path}    ${name}
    ${bytes}=    Get Binary File    ${path}
    ${encoded}=    Evaluate    base64.b64encode($bytes).decode()    modules=base64
    Evaluate JavaScript    [data-testid="drop-zone"]
    ...    (zone) => {
    ...        const binary = atob('${encoded}')
    ...        const bytes = new Uint8Array(binary.length)
    ...        for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i)
    ...        const transfer = new DataTransfer()
    ...        transfer.items.add(new File([bytes], '${name}', {type: 'application/octet-stream'}))
    ...        zone.dispatchEvent(
    ...            new DragEvent('drop', {dataTransfer: transfer, bubbles: true, cancelable: true})
    ...        )
    ...    }
    Wait For Elements State    [data-testid="import-tally"]    visible    timeout=20s

History Rows
    ${rows}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelectorAll('[data-testid="history-table"] tbody tr').length
    RETURN    ${rows}

History Headers
    [Documentation]    The column headings, which are built once per mount and so are the first
    ...    thing to go stale when the language changes under a component.
    ${headers}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="history-table"] thead th')]
    ...        .map((cell) => cell.textContent.trim())
    RETURN    ${headers}

Details On Screen
    [Documentation]    The last column of the history, which is where the importer's own reason
    ...    for an outcome is shown.
    ${details}=    Evaluate JavaScript    ${None}
    ...    () => [...document.querySelectorAll('[data-testid="history-table"] tbody tr')]
    ...        .map((row) => row.lastElementChild.textContent.trim()).filter(Boolean)
    RETURN    ${details}


*** Test Cases ***
The Screen Offers A Place To Drop Files And A Control To Choose Them
    [Documentation]    A drop target that is the only way in shuts out anybody working from the
    ...    keyboard, so the zone is a label for a real file control rather than a div listening
    ...    for a mouse.
    [Tags]    smoke
    Open The Data Screen
    Get Element States    [data-testid="drop-zone"]    contains    visible
    ${control}=    Get Element Count    [data-testid="drop-zone"] input[type="file"]
    Should Be Equal As Integers    ${control}    1
    ...    msg=the drop zone has no file control inside it, so it cannot be used without a mouse
    ${multiple}=    Get Attribute    [data-testid="file-input"]    multiple
    Should Not Be Equal    ${multiple}    ${None}
    ...    msg=only one file could be chosen at a time

An Uploaded File Is Reported As Imported
    [Tags]    smoke
    Open The Data Screen
    ${first}=    Write An Activity File    ${FILES}    run.fit    day=0
    Upload    ${first}
    ${labels}=    Outcomes On Screen
    Lists Should Be Equal    ${labels}    ${{ ["Imported"] }}
    ${tones}=    Tones On Screen
    Lists Should Be Equal    ${tones}    ${{ ["success"] }}

The Same File Again Reads As Already Here, Not As A Failure
    [Documentation]    Re-uploading is a no-op by design. Showing it in the colour of an error
    ...    would teach people to fear the one thing the importer handles perfectly.
    [Tags]    smoke
    Open The Data Screen
    # Uploaded twice here rather than relying on an earlier test having done it: a test that
    # needs the suite to have run in order passes or fails for reasons outside itself, and this
    # one failed in isolation while its real subject -- the tone -- was never reached.
    ${same}=    Write An Activity File    ${FILES}    again.fit    day=1
    Upload    ${same}
    ${first}=    Outcomes On Screen
    Lists Should Be Equal    ${first}    ${{ ["Imported"] }}
    ...    msg=the file this test needs to repeat was not new to begin with
    Upload    ${same}
    ${labels}=    Outcomes On Screen
    Lists Should Be Equal    ${labels}    ${{ ["Already here"] }}
    ${tones}=    Tones On Screen
    Lists Should Be Equal    ${tones}    ${{ ["info"] }}
    ...    msg=a duplicate was shown in the colour of a failure

A Batch Reports Each File On Its Own Terms
    [Documentation]    Three files, three different outcomes, three different tones. A single
    ...    verdict for the batch would hide the one file that failed among the ones that did not.
    [Tags]    smoke
    Open The Data Screen
    ${new}=    Write An Activity File    ${FILES}    fresh.fit    day=5
    ${old}=    Write An Activity File    ${FILES}    repeat.fit    day=0
    ${junk}=    Write A File That Is Not Fit    ${FILES}    photo.fit
    Upload    ${new}    ${old}    ${junk}
    ${labels}=    Outcomes On Screen
    Length Should Be    ${labels}    3
    ${distinct}=    Evaluate    sorted(set($labels))
    Length Should Be    ${distinct}    3
    ...    msg=three files with three different outcomes were reported as fewer: ${labels}
    ${tones}=    Tones On Screen
    Should Contain    ${tones}    success
    Should Contain    ${tones}    info
    Should Not Contain    ${tones}    neutral
    ...    msg=an outcome was drawn in no colour at all: ${tones}

An Archive Is Unpacked And Its Contents Reported
    Open The Data Screen
    ${zip}=    Write An Archive    ${FILES}    export.zip    day=9
    Upload    ${zip}
    ${labels}=    Outcomes On Screen
    Lists Should Be Equal    ${labels}    ${{ ["Imported"] }}

The History Remembers Every Upload, Including The Ones That Stored Nothing
    [Documentation]    A file that became an activity leaves a row in `activity`; a duplicate or
    ...    a failure leaves nothing but its line in the log, so the history is the only record
    ...    there is of it.
    [Tags]    smoke
    Open The Data Screen
    ${rows}=    History Rows
    Should Be True    ${rows} > 0    msg=the history is empty after several uploads
    ${text}=    Get Text    [data-testid="history-table"]
    Should Contain    ${text}    photo.fit
    ...    msg=the file that failed is in no record anywhere

A Dropped File Is Imported, Not Only A Chosen One
    [Documentation]    Every other test here reaches the importer through the file control,
    ...    which is the keyboard route. "Drop files here" is what the panel says first, and it
    ...    runs through a different handler: `ondrop` reads `event.dataTransfer`, where the
    ...    control reads its own `files`. Until this test existed the headline feature was the
    ...    one path nothing exercised.
    [Tags]    smoke
    Open The Data Screen
    ${dropped}=    Write An Activity File    ${FILES}    dropped.fit    day=30
    Drop    ${dropped}    dropped.fit
    ${labels}=    Outcomes On Screen
    Lists Should Be Equal    ${labels}    ${{ ["Imported"] }}
    ...    msg=a file dropped on the zone did not reach the importer
    ${text}=    Get Text    [data-testid="history-table"]
    Should Contain    ${text}    dropped.fit
    ...    msg=a dropped file was imported but left no line in the history

Polish Reads As Polish
    [Documentation]    Checking the two panel titles is not enough, and a screenshot proved it:
    ...    the titles are translated in the template and follow the language, while the table
    ...    headings were built once when the component mounted and the detail column carried
    ...    the importer's own English. Both are user-visible strings, so both are asserted here.
    [Tags]    smoke    i18n
    Open The Data Screen    pl
    # Uploaded here rather than relying on an earlier test: run alone this test found an empty
    # history and failed on the headings it could not see, never reaching its real subject.
    # A file that is not FIT is the shortest way to a row that carries a reason at all.
    ${junk}=    Write A File That Is Not Fit    ${FILES}    polish.fit
    Upload    ${junk}
    ${intro}=    Get Text    [data-testid="import"]
    Should Contain    ${intro}    Wyślij pliki aktywności
    Should Not Contain    ${intro}    data.import    ignore_case=${True}
    ...    msg=an untranslated key reached the screen
    ${history}=    Get Text    [data-testid="import-history"]
    Should Contain    ${history}    Historia importu
    ${headers}=    History Headers
    Lists Should Be Equal    ${headers}    ${{ ["Kiedy", "Plik", "Wynik", "Szczegóły"] }}
    ...    msg=the history headings did not follow the language: ${headers}
    ${details}=    Details On Screen
    Should Not Be Empty    ${details}
    ...    msg=no upload so far left a reason, so this test could not see whether it reads Polish
    FOR    ${detail}    IN    @{details}
        Should Not Contain    ${detail}    already imported
        ...    msg=the importer's own English reached a Polish screen: ${detail}
        Should Not Contain    ${detail}    not a FIT file
        ...    msg=the importer's own English reached a Polish screen: ${detail}
        Should Not Match Regexp    ${detail}    ^[a-z_]+$
        ...    msg=an untranslated code reached the screen instead of a sentence: ${detail}
    END

Screenshots For Design Review
    [Tags]    screenshots
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
                Open The Data Screen    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                ${name}=    Set Variable    shot-${language}-${theme}-${width}.fit
                ${file}=    Write An Activity File    ${FILES}    ${name}    day=20
                Upload    ${file}
                Sleep    200ms
                Take Screenshot    ${SHOTS}/import-${theme}-${language}-${width}    fullPage=${True}
            END
        END
    END
