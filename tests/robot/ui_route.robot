*** Settings ***
Documentation       The route on an activity's screen, and the privacy radius in Settings, in a real
...                 browser.
...
...                 The activity is a synthetic lobed loop that starts and ends at a made-up front
...                 door, so what the screen is shown is a ring with a gap where home is. What is
...                 under test is that the gap is there and is said, that turning the radius off
...                 cannot happen in one click, that a cancelled "off" leaves nothing changed, and
...                 that the drawing fits at both widths in both themes and both languages.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiRoute
Library             OperatingSystem

Resource            interface.resource

Force Tags          ui    route    privacy

Suite Setup         Run Keywords    New Browser    ${BROWSER}    headless=${True}
...                     AND    Start The Application With A Loop
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop The Application Process
Test Setup          Run Keywords    The Application Is In English And Metric
...                     AND    The Radius Is    300


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images


*** Test Cases ***
The Map Leaves A Gap Where The Route Starts And Ends
    [Documentation]    One line, because the loop's only hidden stretch is the one around home,
    ...    which is both its start and its end; and the panel says how much was hidden.
    [Tags]    smoke
    Open The Activity
    Wait For Elements State    [data-testid="route-map"]    visible
    ${lines}=    Get Element Count    [data-testid="route-line"]
    Should Be Equal As Integers    ${lines}    1
    Get Text    [data-testid="route-privacy"]    contains    300 m
    Get Attribute    [data-testid="route-map"]    aria-label    contains    1 line

The Radius Is Shown In The Chosen Units
    [Documentation]    300 m is 328 yards. The setting is stored in metres either way.
    ${response}=    Put The Settings    ${BASE}    units=imperial
    Should Be Equal As Integers    ${response}[status]    200
    Open The Activity
    Get Text    [data-testid="route-privacy"]    contains    328 yd

Turning It Off Asks First And A Cancel Changes Nothing
    [Documentation]    "Off" opens a dialog that names the consequence. Cancelled, the setting is
    ...    still 300 and the select says so again; confirmed, it is 0, Settings says so, and the
    ...    map says it shows the whole track.
    Open The Settings
    Select Options By    [data-testid="settings-privacy-radius"]    value    0
    Wait For Elements State    [data-testid="settings-privacy-dialog"]    visible
    Get Text    [data-testid="settings-privacy-dialog"]    contains    your home
    Click    [data-testid="settings-privacy-dialog"] >> button >> nth=0
    Wait For Elements State    [data-testid="settings-privacy-dialog"]    hidden
    ${stored}=    Get The Settings    ${BASE}
    Should Be Equal As Integers    ${stored}[privacy_radius_m]    300
    Get Selected Options    [data-testid="settings-privacy-radius"]    value    ==    300

    Select Options By    [data-testid="settings-privacy-radius"]    value    0
    Click    [data-testid="settings-privacy-dialog-confirm"]
    Wait For Elements State    [data-testid="settings-privacy-off"]    visible
    ${stored}=    Get The Settings    ${BASE}
    Should Be Equal As Integers    ${stored}[privacy_radius_m]    0
    Open The Activity
    Get Text    [data-testid="route-privacy"]    contains    whole track

Choosing Off Again Right After A Cancel Still Asks
    [Documentation]    Chromium fires a dialog's close event at the next animation frame, not
    ...    when it closes. Cancelled and chosen again within one frame, the cancel's late close
    ...    event used to arrive after the dialog had opened again and shut it: no question asked,
    ...    the select back at 300, and nothing saying why. Found on a loaded machine, where the
    ...    test above chose "off" twice within ten milliseconds. Done here within one frame on
    ...    purpose, then two frames waited, so the late event has certainly arrived.
    Open The Settings
    Select Options By    [data-testid="settings-privacy-radius"]    value    0
    Wait For Elements State    [data-testid="settings-privacy-dialog"]    visible
    ${state}=    Evaluate JavaScript    ${None}
    ...    async () => {
    ...        const dialog = document.querySelector('[data-testid="settings-privacy-dialog"]')
    ...        const select = document.querySelector('[data-testid="settings-privacy-radius"]')
    ...        dialog.querySelector('footer button').click()
    ...        await new Promise((done) => setTimeout(done, 0))
    ...        const closed = !dialog.open
    ...        select.value = '0'
    ...        select.dispatchEvent(new Event('change', { bubbles: true }))
    ...        await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))
    ...        return { closed, open: dialog.open, select: select.value }
    ...    }
    Should Be True    ${state}[closed]    the cancel did not close the dialog: ${state}
    Should Be True    ${state}[open]    the dialog shut itself after opening again: ${state}
    Should Be Equal    ${state}[select]    0
    ${stored}=    Get The Settings    ${BASE}
    Should Be Equal As Integers    ${stored}[privacy_radius_m]    300

A Distance Is Saved As It Is Chosen
    [Documentation]    Hiding more or less of the track never shows the front door, so no dialog.
    Open The Settings
    Select Options By    [data-testid="settings-privacy-radius"]    value    500
    ${dialogs}=    Get Element States    [data-testid="settings-privacy-dialog"]
    Should Not Contain    ${dialogs}    visible
    ${retry}=    Set Retry Assertions For    20s
    Get Selected Options    [data-testid="settings-privacy-radius"]    value    ==    500
    Set Retry Assertions For    ${retry}
    Wait Until Keyword Succeeds    20s    200ms    The Stored Radius Is    500

A Radius Larger Than The Route Hides All Of It
    [Documentation]    The loop reaches about 2.3 km from home, so at 5 km every point is hidden,
    ...    and the panel says so rather than drawing an empty box, and offers no export.
    The Radius Is    5000
    Open The Activity
    Wait For Elements State    [data-testid="route-all-hidden"]    visible
    ${lines}=    Get Element Count    [data-testid="route-line"]
    Should Be Equal As Integers    ${lines}    0
    # Nothing to show, so nothing to export: the panel offers no video or image.
    Get Element Count    [data-testid="route-export-open"]    ==    0

Screenshots Of The Route
    [Documentation]    For review, light and dark at 1366 and 768 px in both languages; and for the
    ...    user guide, one per language. The drawing must not push the page sideways.
    [Tags]    screenshots
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
                Open The Activity    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Wait For Elements State    [data-testid="route-map"]    visible
                Sleep    200ms
                Take Screenshot    filename=${SHOTS}/route-${theme}-${language}-${width}
                ...    selector=[data-testid="route-panel"]
                ${overflow}=    Evaluate JavaScript    ${None}
                ...    body=document.documentElement.scrollWidth - document.documentElement.clientWidth
                Should Be True    ${overflow} <= 1
                ...    msg=the route panel overflows sideways at ${width} px in ${language}: ${overflow} px
                IF    ${width} == 1366 and '${theme}' == 'light'
                    Take Screenshot    filename=${IMAGES}/route-${language}
                    ...    selector=[data-testid="route-panel"]
                END
            END
        END
    END


*** Keywords ***
Start The Application With A Loop
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-route
    Remove Directory    ${dir}    recursive=${True}
    Create Directory    ${dir}
    ${id}=    Write A Track Into    ${dir}    loop    2000
    Set Suite Variable    ${ACTIVITY}    ${id}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}

The Radius Is
    [Arguments]    ${metres}
    ${response}=    Put The Settings    ${BASE}    privacy_radius_m=${{ int(${metres}) }}
    Should Be Equal As Integers    ${response}[status]    200

The Stored Radius Is
    [Arguments]    ${metres}
    ${stored}=    Get The Settings    ${BASE}
    Should Be Equal As Integers    ${stored}[privacy_radius_m]    ${metres}

Open The Activity
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/activities/${ACTIVITY}
    Wait For Elements State    nav    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="route-panel"]    visible

Open The Settings
    New Context    viewport={'width': 1366, 'height': 1000}
    New Page    ${BASE}/settings
    Wait For Elements State    [data-testid="settings-privacy-radius"]    visible
