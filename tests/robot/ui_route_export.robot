*** Settings ***
Documentation       The route as a video and as an image, made in a real browser (ADR 0028).
...
...                 The activity is the same synthetic lobed loop `ui_route.robot` draws. What is
...                 under test is the whole way to a file: that the dialog says what the file holds
...                 before anything is drawn, that the page renders the frames and the server
...                 writes them into the exports folder, and that what lands there is a file a
...                 real decoder plays at the size and length chosen, read back here by code that
...                 shares nothing with the page's writer. The fallback is forced by taking
...                 `VideoEncoder` away, as a browser without it would have it.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`; the
...                 videos take tens of seconds, so `slow` as well.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiRoute
Library             OperatingSystem

Resource            interface.resource

Force Tags          ui    route    video    slow

Suite Setup         Run Keywords    New Browser    ${BROWSER}    headless=${True}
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
The Dialog Says What The File Holds Before Anything Is Drawn
    [Documentation]    The radius and what it hides, the figures, and that nothing is uploaded,
    ...    all on screen before the button that draws anything. A figure the activity lacks is
    ...    left out of the list and the file; that rule is tested in `routeVideo.test.ts`.
    Open The Export Dialog
    ${holds}=    Get Text    [data-testid="route-export-holds"]
    Should Contain    ${holds}    at least 300 m from each
    # A list in the interface's own words: Intl writes the comma before "and" in English.
    Should Contain    ${holds}    distance, moving time, average pace, and elevation gain
    Should Contain    ${holds}    counted over the drawn route only
    Should Contain    ${holds}    No name, no heart rate and no map
    Should Contain    ${holds}    Nothing is uploaded

With The Radius Off The Dialog Says The Whole Route Is In It
    The Radius Is    0
    Open The Export Dialog
    ${holds}=    Get Text    [data-testid="route-export-holds"]
    Should Contain    ${holds}    because the privacy radius is off
    Should Not Contain    ${holds}    counted over the drawn route only

A Video Is Written To The Exports Folder And Plays
    [Documentation]    Ten seconds, square: 300 frames at 30 per second, written by the page's
    ...    own MP4 writer and decoded by the browser's own decoder from the file on disk.
    Open The Export Dialog
    Select Options By    select[data-testid="route-export-size"]    value    square
    Select Options By    select[data-testid="route-export-length"]    value    10
    Click    [data-testid="route-export-render"]
    Wait For Elements State    [data-testid="route-export-saved"]    visible    timeout=240s
    Get Text    [data-testid="route-export-saved"]    contains    route-20261220-square.mp4
    Get Text    [data-testid="route-export-saved"]    contains    ${EXPORTS}
    ${file}=    Join Path    ${EXPORTS}    route-20261220-square.mp4
    ${mp4}=    Read A Route File    ${file}
    Should Be Equal    ${mp4}[kind]    mp4
    Should Be Equal    ${mp4}[boxes]    ${{ ['ftyp', 'moov', 'mdat'] }}
    Should Be Equal As Integers    ${mp4}[width]    1080
    Should Be Equal As Integers    ${mp4}[height]    1080
    Should Be Equal As Integers    ${mp4}[frames]    300
    Should Be Equal As Integers    ${mp4}[key_frames]    5
    Should Be Equal As Numbers    ${mp4}[duration_s]    10
    ${played}=    Play In The Page    ${file}    video/mp4
    Should Be Equal As Integers    ${played}[width]    1080
    Should Be Equal As Integers    ${played}[height]    1080
    Should Be True    abs(${played}[duration] - 10) < 0.1    msg=the browser read ${played}[duration] s

Without VideoEncoder The Video Is Recorded As WebM, And Says So
    [Documentation]    A browser without WebCodecs records the canvas as it is drawn, in real
    ...    time. The dialog says so before anything is drawn, and the file still plays.
    Open The Activity
    Evaluate JavaScript    ${None}    () => { delete window.VideoEncoder; window.VideoEncoder = undefined }
    Click    [data-testid="route-export-open"]
    Wait For Elements State    [data-testid="route-export-realtime"]    visible
    Select Options By    select[data-testid="route-export-size"]    value    landscape
    Select Options By    select[data-testid="route-export-length"]    value    10
    Click    [data-testid="route-export-render"]
    Wait For Elements State    [data-testid="route-export-saved"]    visible    timeout=120s
    Get Text    [data-testid="route-export-saved"]    contains    route-20261220-landscape.webm
    ${file}=    Join Path    ${EXPORTS}    route-20261220-landscape.webm
    ${webm}=    Read A Route File    ${file}
    Should Be Equal    ${webm}[kind]    webm
    ${played}=    Play In The Page    ${file}    video/webm
    Should Be Equal As Integers    ${played}[width]    1920
    Should Be Equal As Integers    ${played}[height]    1080

The Image Is The Last Frame, As A PNG
    Open The Export Dialog
    Select Options By    select[data-testid="route-export-kind"]    value    image
    Select Options By    select[data-testid="route-export-size"]    value    portrait
    Wait For Elements State    select[data-testid="route-export-length"]    detached
    Click    [data-testid="route-export-render"]
    Wait For Elements State    [data-testid="route-export-saved"]    visible    timeout=60s
    Get Text    [data-testid="route-export-saved"]    contains    route-20261220-portrait.png
    ${png}=    Read A Route File    ${EXPORTS}${/}route-20261220-portrait.png
    Should Be Equal    ${png}[kind]    png
    Should Be Equal As Integers    ${png}[width]    1080
    Should Be Equal As Integers    ${png}[height]    1920

Stopping Leaves Nothing Behind
    [Documentation]    A thirty-second video stopped part-way: the dialog is back where it
    ...    started, and the exports folder holds nothing it did not hold before.
    ${before}=    List Files In Exports
    Open The Export Dialog
    Select Options By    select[data-testid="route-export-length"]    value    30
    Click    [data-testid="route-export-render"]
    Wait For Elements State    [data-testid="route-export-progress"]    visible
    Get Text    [data-testid="route-export-progress"]    matches    [1-9][0-9]* of 900 frames
    Click    [data-testid="route-export-stop"]
    Wait For Elements State    [data-testid="route-export-render"]    visible    timeout=30s
    Get Element Count    [data-testid="route-export-saved"]    ==    0
    ${after}=    List Files In Exports
    Should Be Equal    ${before}    ${after}

Screenshots Of The Export Dialog
    [Documentation]    For review, light and dark at 1366 and 768 px in both languages; and for the
    ...    user guide, the dialog and the image it makes, one of each per language.
    [Tags]    screenshots
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
                Open The Export Dialog    ${language}    ${width}    ${theme}
                Sleep    300ms
                Take Screenshot    filename=${SHOTS}/route-export-${theme}-${language}-${width}
                ...    selector=[data-testid="route-export"]
                ${overflow}=    Evaluate JavaScript    ${None}
                ...    body=document.documentElement.scrollWidth - document.documentElement.clientWidth
                Should Be True    ${overflow} <= 1
                ...    msg=the export dialog overflows sideways at ${width} px in ${language}: ${overflow} px
                IF    ${width} == 1366 and '${theme}' == 'light'
                    Take Screenshot    filename=${IMAGES}/route-export-${language}
                    ...    selector=[data-testid="route-export"]
                    Select Options By    select[data-testid="route-export-kind"]    value    image
                    Select Options By    select[data-testid="route-export-size"]    value    square
                    Click    [data-testid="route-export-render"]
                    Wait For Elements State    [data-testid="route-export-saved"]    visible    timeout=60s
                    ${name}=    Get Text    [data-testid="route-export-saved"]
                    ${made}=    Evaluate    re.search(r'route-[0-9]+-square(-[0-9]+)?\\.png', $name).group(0)    re
                    Copy File    ${EXPORTS}${/}${made}    ${IMAGES}${/}route-image-${language}.png
                END
            END
        END
    END


*** Keywords ***
Start The Application With A Loop
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-route-export
    Remove Directory    ${dir}    recursive=${True}
    Create Directory    ${dir}
    ${id}=    Write A Track Into    ${dir}    loop    2000    elevation_gain_m=46
    Set Suite Variable    ${ACTIVITY}    ${id}
    Set Suite Variable    ${EXPORTS}    ${dir}${/}documents${/}open-garmin-insights${/}exports
    Start A Tile Server
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}

The Radius Is
    [Arguments]    ${metres}
    ${response}=    Put The Settings    ${BASE}    privacy_radius_m=${{ int(${metres}) }}
    Should Be Equal As Integers    ${response}[status]    200

Open The Activity
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/activities/${ACTIVITY}
    Wait For Elements State    nav    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="route-export-open"]    visible

Open The Export Dialog
    [Arguments]    ${language}=en    ${width}=1366    ${theme}=${EMPTY}
    Open The Activity    ${language}    ${width}
    IF    "${theme}"
        ${current}=    Get Attribute    html    data-theme
        IF    "${current}" != "${theme}"
            Click    button[data-testid="theme-toggle"]
        END
    END
    Click    [data-testid="route-export-open"]
    Wait For Elements State    [data-testid="route-export"]    visible
    # The button waits until the browser has said which way it can make a video.
    Wait For Elements State    [data-testid="route-export-render"]    enabled

List Files In Exports
    Create Directory    ${EXPORTS}
    ${files}=    List Files In Directory    ${EXPORTS}
    RETURN    ${files}

Play In The Page
    [Documentation]    Decode the file on disk with the browser's own decoder: its first frame,
    ...    its size and length, and a seek to its end.
    [Arguments]    ${file}    ${type}
    # In pieces: one message to the browser may not exceed 4 MiB, and a video can.
    ${pieces}=    File As Base64 Pieces    ${file}
    Evaluate JavaScript    ${None}    () => { window.__routeFile = [] }
    FOR    ${piece}    IN    @{pieces}
        Evaluate JavaScript    ${None}    (piece) => { window.__routeFile.push(piece) }    arg=${piece}
    END
    ${played}=    Evaluate JavaScript    ${None}
    ...    async (input) => {
    ...      const bytes = Uint8Array.from(window.__routeFile.map((piece) => atob(piece)).join(''), (c) => c.charCodeAt(0));
    ...      const video = document.createElement('video');
    ...      video.muted = true;
    ...      video.src = URL.createObjectURL(new Blob([bytes], { type: input.type }));
    ...      await new Promise((resolve, reject) => {
    ...        video.onloadeddata = resolve;
    ...        video.onerror = () => reject(new Error('could not decode: ' + (video.error && video.error.code)));
    ...      });
    ...      const out = { width: video.videoWidth, height: video.videoHeight, duration: video.duration };
    ...      video.currentTime = Math.max(0, (Number.isFinite(video.duration) ? video.duration : 1) - 0.2);
    ...      await new Promise((resolve) => { video.onseeked = resolve; });
    ...      out.seeked = video.currentTime;
    ...      return out;
    ...    }
    ...    arg=${{ {'type': $type} }}
    RETURN    ${played}
