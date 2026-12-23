*** Settings ***
Documentation       The Quit action, clicked in a real browser against a real process.
...
...                 The Windows executable runs without a console window, so there is no window
...                 to close and no terminal to press Ctrl+C in: this button is how a person
...                 stops it. Three things have to hold, and only a real process shows them.
...
...                 **Cancel changes nothing.** The dialog names the consequence, and backing out
...                 of it leaves the server answering.
...
...                 **Quit ends the process by itself, with exit code 0.** Not stopped by the
...                 suite: the suite only waits, so a server that never stops is a failure here
...                 rather than something the teardown quietly cleans up.
...
...                 **The page says it has stopped.** After the answer every request fails, so the
...                 alternative is every screen failing one request at a time.
...
...                 `startup.robot` asks the endpoint directly; this suite asks through the page.
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem

Resource            interface.resource

Force Tags          ui    quit

Suite Setup         New Browser    ${BROWSER}    headless=${True}
Suite Teardown      Close Browser    ALL
# A process per test, not per suite: `OgiProcess` is test-scoped, so a process the suite setup
# started is invisible to the tests, and the second test ends its process on purpose anyway.
Test Setup          Start The Served Application
Test Teardown       Stop The Application Process


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Test Cases ***
Cancelling Quit Leaves The Application Running
    [Documentation]    The dialog says that the whole application stops, not this tab; Escape
    ...    closes it, and the server is still there afterwards.
    [Tags]    smoke
    Click    [data-testid="quit"]
    Wait For Elements State    [data-testid="quit-dialog"]    visible
    ${body}=    Get Text    [data-testid="quit-dialog"]
    Should Contain    ${body}    not only this tab
    ...    msg=the dialog does not say that the whole application stops
    Keyboard Key    press    Escape
    Wait For Elements State    [data-testid="quit-dialog"]    detached
    # Closed, the dialog is not in the page at all: mounted all the time, its hidden heading
    # was the first `h2` on every screen and broke twenty tests that looked for the screen's.
    ${dialogs}=    Get Element Count    dialog
    Should Be Equal As Integers    ${dialogs}    0    msg=a closed Quit dialog is still in the page
    ${focused}=    Get Attribute    *:focus    data-testid
    Should Be Equal    ${focused}    quit    msg=focus did not come back to the Quit button
    ${health}=    Get From The Running Process    /api/health
    Should Be Equal As Integers    ${health}[status]    200
    ...    msg=cancelling Quit stopped the application

Every Menu Item Keeps Its Name On A Narrow Screen
    [Documentation]    Below 900 px the menu shows icons only: the text is `display: none` and
    ...    the icons are decorative, so a link or button reaches a screen reader with whatever
    ...    name it carries besides. Before Quit was added every link here had none. Asked by
    ...    role and name, the way assistive technology asks.
    New Context    viewport={'width': 768, 'height': 1000}
    New Page    ${BASE}/
    Wait For Elements State    [data-testid="quit"]    visible
    ${label}=    Get Text    [data-testid="quit"]
    Should Be Empty    ${label}    msg=the narrow menu shows the Quit label beside the icon
    FOR    ${name}    IN    Overview    Activities    Recovery    Nutrition    Body weight
    ...    Charts    Assistant    Data    Settings    Components
        ${found}=    Get Element Count    role=link[name="${name}"]
        Should Be Equal As Integers    ${found}    1    msg=the narrow menu's ${name} link has no name
    END
    ${quit}=    Get Element Count    role=button[name="Quit"]
    Should Be Equal As Integers    ${quit}    1    msg=the narrow menu's Quit button has no name

Quit Stops The Process By Itself And The Page Says So
    [Documentation]    Reached from the keyboard, as every control is held to: Tab to the
    ...    button, Enter to open the dialog, then the confirm button.
    [Tags]    smoke
    Focus    [data-testid="quit"]
    Keyboard Key    press    Enter
    Wait For Elements State    [data-testid="quit-dialog"]    visible
    Click    [data-testid="quit-dialog-confirm"]
    Wait For Elements State    [data-testid="app-stopped"]    visible
    ${text}=    Get Text    [data-testid="app-stopped"]
    Should Contain    ${text}    The application has stopped
    ${nav}=    Get Element Count    [data-testid="main-nav"]
    Should Be Equal As Integers    ${nav}    0
    ...    msg=the screens are still offered after the server has stopped
    Create Directory    ${SHOTS}
    Take Screenshot    ${SHOTS}/quit-stopped-light-en.png
    ${ended}=    How The Application Process Ended
    Should Not Be True    ${ended}[still_running]    msg=the process was still running after Quit
    Should Be Equal As Integers    ${ended}[exit_code]    0
    ...    msg=Quit ended the process with a failure code:\n${ended}[output]


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-quit
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Test Variable    ${BASE}    ${url}
    The Application Is In English And Metric
    New Context    viewport={'width': 1366, 'height': 768}
    New Page    ${BASE}/
    Wait For Elements State    [data-testid="quit"]    visible
