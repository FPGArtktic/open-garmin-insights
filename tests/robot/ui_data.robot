*** Settings ***
Documentation       The Data screen, clicked through in a real browser.
...
...                 This suite covers the export half of the screen; `ui_backup.robot` covers
...                 the backup and restore half beside it. The warning is the feature here. The
...                 backend already refuses to write without an acknowledgement, and
...                 `export.robot` proves that; what cannot be proved there is that a person was
...                 shown the consequence, because a contract cannot show anybody anything. So
...                 that is what this suite asserts: that the words are on screen before the
...                 file exists, in both languages, and that the file really appears in the
...                 folder the screen names.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    data    export

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Keywords ***
The Application Opened
    [Arguments]    ${count}
    ${opened}=    Folders The Application Opened    ${DIR}
    Length Should Be    ${opened}    ${count}

Start The Served Application
    [Documentation]    A throwaway database and a throwaway Documents folder, so the export lands
    ...    somewhere the suite owns and the developer's own folder is never touched. The folder
    ...    is asked for rather than spelled out here: the process library chooses it, and a path
    ...    written twice is a path that can disagree with itself.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-data
    Remove Directory    ${dir}    recursive=${True}
    Set Suite Variable    ${DIR}    ${dir}
    # The real application with one function replaced: **Open folder** is noted down rather than
    # shown, so the suite never opens a file manager on the machine it runs on.
    Start The Application Recording Folder Openings    ${dir}
    ${documents}=    Documents Directory Of The Application
    Set Suite Variable    ${DOCUMENTS}    ${documents}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1280    ${height}=900
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}/data
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    button[data-testid="export"]    visible

Files In The Exports Folder
    ${folder}=    Join Path    ${DOCUMENTS}    exports
    ${exists}=    Run Keyword And Return Status    Directory Should Exist    ${folder}
    IF    not ${exists}
        ${nothing}=    Create List
        RETURN    ${nothing}
    END
    ${files}=    List Files In Directory    ${folder}
    RETURN    ${files}


*** Test Cases ***
The Screen Lists Every Table And The Folder The File Will Land In
    [Documentation]    Both before anything is written, so the user can see what they are about
    ...    to export and where it will go.
    [Tags]    smoke
    Open The Data Screen
    Get Text    h1    ==    Data
    Get Element States    table    contains    visible
    ${rows}=    Get Element Count    tbody >> tr
    Should Be True    ${rows} >= 18    only ${rows} tables were listed
    Get Element States    tbody >> text="food_item"    contains    visible
    ${folder}=    Get Text    [data-testid="exports-folder"]
    Should Contain    ${folder}    exports
    ...    msg=the screen must say where the file will go before anything is written

Nothing Is Written Until The Warning Has Been Read
    [Documentation]    Pressing the button opens the dialog and writes nothing. The rule is in
    ...    the contract as well, but this is the half a person actually meets.
    [Tags]    smoke
    Open The Data Screen
    ${before}=    Files In The Exports Folder
    Click    button[data-testid="export"]
    Wait For Elements State    dialog[data-testid="export-dialog"]    visible
    ${after}=    Files In The Exports Folder
    Lists Should Be Equal    ${before}    ${after}
    ...    msg=opening the warning wrote a file before it had been acknowledged

The Warning Names What Is In The File Before The File Exists
    [Documentation]    Not encrypted, every GPS position including the ones at the front door,
    ...    and not a backup. All three in plain words, in the dialog, in English and in Polish.
    [Tags]    smoke    privacy
    Open The Data Screen
    Click    button[data-testid="export"]
    Wait For Elements State    dialog[data-testid="export-dialog"]    visible
    ${text}=    Get Text    dialog[data-testid="export-dialog"]
    Should Contain    ${text}    not encrypted
    Should Contain    ${text}    GPS
    Should Contain    ${text}    front door
    Should Contain    ${text}    not a backup
    Take Screenshot    filename=${SHOTS}/data-warning-light-en-1280.png
    Click    dialog[data-testid="export-dialog"] >> button >> text="Cancel"

The Warning Is In Polish Too
    [Documentation]    Half this application's users read Polish, and this is the one screen
    ...    whose words are the safeguard. An untranslated warning is no warning.
    [Tags]    smoke    privacy    i18n
    Open The Data Screen    pl
    Get Text    h1    ==    Dane
    Click    button[data-testid="export"]
    Wait For Elements State    dialog[data-testid="export-dialog"]    visible
    ${text}=    Get Text    dialog[data-testid="export-dialog"]
    Should Contain    ${text}    nie jest zaszyfrowany
    Should Contain    ${text}    GPS
    Should Contain    ${text}    pod Twoimi drzwiami
    Should Contain    ${text}    nie jest kopia zapasowa
    Take Screenshot    filename=${SHOTS}/data-warning-light-pl-1280.png
    Click    dialog[data-testid="export-dialog"] >> button >> text="Anuluj"

Acknowledging The Warning Writes One File And The Screen Says Where
    [Documentation]    The file really appears in the folder, and the name on screen is the name
    ...    on disk. A screen that reports a file nobody can find is worse than no report.
    [Tags]    smoke
    Open The Data Screen
    ${before}=    Files In The Exports Folder
    Click    button[data-testid="export"]
    Wait For Elements State    dialog[data-testid="export-dialog"]    visible
    Click    button[data-testid="export-dialog-confirm"]
    Wait For Elements State    dialog[data-testid="export-dialog"]    hidden
    Wait For Elements State    [data-testid="written"]    visible
    ${reported}=    Get Text    [data-testid="written"]
    ${after}=    Files In The Exports Folder
    ${added}=    Evaluate    [f for f in $after if f not in $before]
    ${count}=    Get Length    ${added}
    Should Be Equal As Integers    ${count}    1    one press wrote ${count} files
    Should Contain    ${reported}    ${added}[0]
    ...    msg=the screen named a file that is not the one on disk
    Should End With    ${added}[0]    .zip
    Take Screenshot    filename=${SHOTS}/data-written-light-en-1280.png

Choosing One Table Writes An Archive Named After It
    [Documentation]    Exporting a single table is the other thing the screen offers, and it goes
    ...    through the same warning: one table of GPS positions is still GPS.
    [Tags]    smoke
    Open The Data Screen
    ${before}=    Files In The Exports Folder
    Select Options By    select[data-testid="export-scope"]    value    activity_record
    Click    button[data-testid="export"]
    Wait For Elements State    dialog[data-testid="export-dialog"]    visible
    ${text}=    Get Text    dialog[data-testid="export-dialog"]
    Should Contain    ${text}    front door
    Click    button[data-testid="export-dialog-confirm"]
    Wait For Elements State    [data-testid="written"]    visible
    ${after}=    Files In The Exports Folder
    ${added}=    Evaluate    [f for f in $after if f not in $before]
    ${count}=    Get Length    ${added}
    Should Be Equal As Integers    ${count}    1
    Should Contain    ${added}[0]    activity_record

The Warning Can Be Reached And Dismissed From The Keyboard Alone
    [Documentation]    A dialog that only works with a mouse fails the accessibility rule the
    ...    rest of the interface is held to, and this is the dialog that carries the warning.
    ...    Escape must close it without writing anything.
    [Tags]    smoke    accessibility
    Open The Data Screen
    ${before}=    Files In The Exports Folder
    # Opened from the keyboard, not with a click: a dialog reached only by pointer is exactly
    # the fault this is meant to catch, and clicking to open it would hide that.
    Focus    button[data-testid="export"]
    Keyboard Key    press    Enter
    Wait For Elements State    dialog[data-testid="export-dialog"]    visible
    ${inside}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelector('dialog[data-testid="export-dialog"]')?.contains(document.activeElement) ?? false
    Should Be True    ${inside}    focus stayed outside the dialog, so a keyboard cannot reach it
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="export-dialog"]    hidden
    ${after}=    Files In The Exports Folder
    Lists Should Be Equal    ${before}    ${after}
    ...    msg=dismissing the warning wrote a file

Open Folder Asks For The Folder Each Line Names, And Nothing Else
    [Documentation]    Each folder line carries the action, and each asks the server for that
    ...    folder by name: the exports line for the exports folder, the backup line for the
    ...    backup folder. What would have been shown is read back from the launcher's note.
    [Tags]    folders
    Open The Data Screen
    Click    button[data-testid="open-exports-folder"]
    Wait Until Keyword Succeeds    10x    0.2s    The Application Opened    1
    Click    button[data-testid="open-backups-folder"]
    Wait Until Keyword Succeeds    10x    0.2s    The Application Opened    2
    ${opened}=    Folders The Application Opened    ${DIR}
    ${exports}=    Join Path    ${DOCUMENTS}    exports
    ${backups}=    Join Path    ${DOCUMENTS}    backups
    Should Be Equal    ${opened}[0]    ${exports}
    Should Be Equal    ${opened}[1]    ${backups}
    ${failures}=    Get Element Count    [data-testid$="-folder-failure"]
    Should Be Equal As Integers    ${failures}    0
