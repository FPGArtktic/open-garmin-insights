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
...                 Online the track lies over map tiles (ADR 0007). The tile server is a fake on
...                 this computer that records what it is asked, because what the usage policy
...                 forbids -- a tile nobody looks at, a Referer, a second fetch of one tile -- can
...                 only be seen from the server's side. Offline, the same screen draws the track on
...                 a plain background and neither the browser nor the server asks for a tile.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             Collections
Library             OgiProcess
Library             OgiRoute
Library             OperatingSystem

Resource            interface.resource

Force Tags          ui    route    privacy

Suite Setup         Run Keywords    New Browser    ${BROWSER}    headless=${True}
...                     AND    Start A Tile Server
...                     AND    Start The Application With A Loop
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop The Application Process
...                     AND    Stop Every Model Endpoint
Test Setup          Run Keywords    The Application Is In English And Metric
...                     AND    The Radius Is    300


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images


*** Test Cases ***
The Map Is Drawn Over Tiles The Application Fetched
    [Documentation]    First in the suite on purpose: the tiles are fetched once and then kept
    ...    on disk, so only the first test to open the activity sees the tile server asked.
    ...    The browser loads nothing from anywhere but this application; the application asks
    ...    the tile server for the tiles in view at one zoom, each once, under its own name and
    ...    with no Referer.
    [Tags]    smoke
    Forget The Tile Requests
    Open The Activity
    Wait For Elements State    [data-testid="route-map"][data-map="tiles"]    visible
    The Tiles Have Drawn
    ${foreign}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource').map((entry) => entry.name).filter((name) => !name.startsWith(location.origin))
    Should Be Empty    ${foreign}    msg=the map loaded something from elsewhere: ${foreign}
    ${requests}=    Tile Requests Received
    Should Not Be Empty    ${requests}
    ${zooms}=    Evaluate    sorted({request['path'].split('/')[1] for request in $requests})
    Length Should Be    ${zooms}    1    msg=tiles were asked for at more than one zoom: ${zooms}
    ${paths}=    Evaluate    [request['path'] for request in $requests]
    List Should Not Contain Duplicates    ${paths}
    FOR    ${request}    IN    @{requests}
        Should Start With    ${request}[user_agent]    open-garmin-insights/
        Should Be Equal    ${request}[referer]    ${None}
        Should Be Equal    ${request}[cache_control]    ${None}
    END
    # Opened again, the same tiles come from the disk: the tile server hears nothing more.
    Forget The Tile Requests
    Open The Activity
    The Tiles Have Drawn
    ${again}=    Tile Requests Received
    Should Be Empty    ${again}

The Map Credits OpenStreetMap In Both Languages
    [Documentation]    A licence condition, not decoration: always visible, linked to the
    ...    copyright page, and the same words in Polish. The zoom buttons say what they do.
    FOR    ${language}    ${zoom_in}    ${zoom_out}    IN    en    Zoom in    Zoom out    pl    Przybliż    Oddal
        Open The Activity    ${language}
        Wait For Elements State    [data-testid="route-attribution"]    visible
        Get Text    [data-testid="route-attribution"]    ==    © OpenStreetMap contributors
        Get Attribute    [data-testid="route-attribution"]    href
        ...    ==    https://www.openstreetmap.org/copyright
        Get Attribute    [data-testid="route-map"] a.leaflet-control-zoom-in    title    ==    ${zoom_in}
        Get Attribute    [data-testid="route-map"] a.leaflet-control-zoom-out    title    ==    ${zoom_out}
    END

Offline, The Route Is Drawn Without Tiles And None Is Asked For
    [Documentation]    Offline mode turned on while the application runs. The screen draws the
    ...    track on a plain background without loading the map's code; the server asks the tile
    ...    server for nothing, even asked directly for a tile it does not hold.
    [Teardown]    Offline Mode Is    ${False}
    Offline Mode Is    ${True}
    Forget The Tile Requests
    Open The Activity
    Wait For Elements State    [data-testid="route-map"][data-map="plain"]    visible
    ${lines}=    Get Element Count    [data-testid="route-line"]
    Should Be Equal As Integers    ${lines}    1
    Wait For Load State    networkidle
    ${loaded}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource').map((entry) => entry.name).filter((name) => name.includes('/api/tiles/') || name.includes('RouteTileMap'))
    Should Be Empty    ${loaded}    msg=offline, the page still loaded: ${loaded}
    ${answer}=    Evaluate JavaScript    ${None}
    ...    async () => { const response = await fetch('/api/tiles/19/0/0.png'); return {status: response.status, code: (await response.json()).code} }
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[code]    tiles_offline
    ${requests}=    Tile Requests Received
    Should Be Empty    ${requests}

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
    Get Attribute    [data-testid="route-map"]    data-map    ==    tiles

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
                The Tiles Have Drawn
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

Offline Mode Is
    [Arguments]    ${offline}
    ${response}=    Put The Settings    ${BASE}    offline=${offline}
    Should Be Equal As Integers    ${response}[status]    200

The Tiles Have Drawn
    [Documentation]    Every tile in view has arrived and been drawn, so a screenshot or a count
    ...    of requests is taken after the map is finished rather than halfway.
    Wait For Elements State    [data-testid="route-map"] img.leaflet-tile-loaded >> nth=0    visible
    Wait For Load State    networkidle
    Wait For Condition    Element Count    [data-testid="route-map"] img.leaflet-tile:not(.leaflet-tile-loaded)    ==    0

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
