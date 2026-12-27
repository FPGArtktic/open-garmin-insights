*** Settings ***
Documentation       The offline audit: every screen, in offline mode, with data in it, and
...                 nothing reaching beyond this computer -- measured, not assumed.
...
...                 Each screen's own suite checks that the controls offline mode forbids are
...                 hidden. What none of them can show is the whole application at once, so this
...                 one walks every screen and records two things the whole time:
...
...                 **every connection the server tries** to an address that is not this
...                 computer, and every name it looks up, through a launcher that wraps Python's
...                 sockets and then runs the real `main()`; and
...
...                 **every resource each page loads**, read from the browser's own record, which
...                 must all come from the application's own address: no font, script or picture
...                 from anywhere else.
...
...                 It then asks, from the page, for each request offline mode exists to refuse --
...                 a model at an address on the network, a name to look up, Open Food Facts,
...                 Garmin, a map tile -- and checks that each was refused with its code and that
...                 the socket record is still empty. Breaking the guard in `http.py` fails this
...                 suite. The tile server is pointed at an address beyond this computer (in the
...                 range kept for documentation, so nothing there answers), because a guard that
...                 failed would otherwise only reach a loopback address the record leaves out.
...
...                 Native libraries that open sockets below Python are out of its sight; see the
...                 launcher's docstring for where those are closed instead.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             Collections
Library             OgiProcess
Library             OgiSeed
Library             OperatingSystem

Force Tags          ui    offline    audit

Suite Setup         Start The Application Offline, Recording Connections
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
...                     AND    Set Environment Variable    OGI_TILE_URL    ${TILE_URL_BEFORE}


*** Variables ***
${BROWSER}          chromium
${TILE_URL_BEFORE}  ${EMPTY}
@{SCREENS}          /    /activities    /activities/progress    /recovery    /nutrition
...                 /fasting    /weight    /charts    /assistant    /data    /settings    /help
...                 /help/offline    /help/updating    /help/troubleshooting    /dev/components


*** Test Cases ***
Every Screen Loads Only From The Application, And The Server Reaches Nothing
    [Tags]    smoke
    ${activity}=    Set Variable    ${IDS}[0]
    @{paths}=    Create List    @{SCREENS}    /activities/${activity}
    FOR    ${path}    IN    @{paths}
        New Page    ${BASE}${path}
        Wait For Elements State    header h1    visible
        Wait For Load State    networkidle
        ${foreign}=    Evaluate JavaScript    ${None}
        ...    () => performance.getEntriesByType('resource').map((entry) => entry.name).filter((name) => !name.startsWith(location.origin))
        Should Be Empty    ${foreign}    msg=${path} loaded resources from elsewhere: ${foreign}
        ${badge}=    Get Element Count    header >> text=Offline
        Should Be Equal As Integers    ${badge}    1    msg=${path} does not say it is offline
        Close Page
    END
    The Server Has Reached Nothing

Each Request Offline Mode Exists To Refuse Is Refused, And Nothing Leaves
    [Documentation]    Asked from the page, as a page could. A model at a network address and a
    ...    model at a name that would have to be looked up; a barcode and a search at Open Food
    ...    Facts; a Garmin sign-in and a sync; a map tile. Each must come back refused, and the socket record
    ...    must still be empty afterwards.
    New Page    ${BASE}/settings
    Wait For Elements State    header h1    visible
    ${answers}=    Evaluate JavaScript    ${None}
    ...    async () => {
    ...    const ask = async (path, body) => {
    ...    const response = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    ...    let code = null; try { code = (await response.json()).code ?? null } catch {}
    ...    return {path, status: response.status, code};
    ...    };
    ...    return [
    ...    await ask('/api/llm/models', {base_url: 'http://192.0.2.10:11434/v1'}),
    ...    await ask('/api/llm/models', {base_url: 'http://models.example.invalid/v1'}),
    ...    await ask('/api/off/lookup', {ean: '5900259127773'}),
    ...    await ask('/api/off/search', {query: 'oats'}),
    ...    await ask('/api/garmin/login', {email: 'someone@example.invalid', password: 'not a real one'}),
    ...    await ask('/api/garmin/sync', {}),
    ...    await fetch('/api/tiles/14/9000/5400.png').then(async (response) => ({path: '/api/tiles', status: response.status, code: (await response.json()).code})),
    ...    ];
    ...    }
    # The code, not merely a failure: a 404 or a 422 would also be "refused", and would say
    # nothing about offline mode.
    @{codes}=    Create List    llm_offline_blocked    llm_offline_blocked    off_is_offline
    ...    off_is_offline    garmin_offline    garmin_offline    tiles_offline
    FOR    ${answer}    ${code}    IN ZIP    ${answers}    ${codes}
        Should Be Equal    ${answer}[code]    ${code}
        ...    msg=${answer}[path] was not refused as offline: ${answer}
    END
    The Server Has Reached Nothing


*** Keywords ***
Start The Application Offline, Recording Connections
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-offline
    Remove Directory    ${dir}    recursive=${True}
    Set Suite Variable    ${DIR}    ${dir}
    Set Suite Variable    ${TILE_URL_BEFORE}    %{OGI_TILE_URL=}
    Set Environment Variable    OGI_TILE_URL    http://192.0.2.10/{z}/{x}/{y}.png
    Start The Application Recording Connections    ${dir}    offline=${True}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    # Data in it, so the screens draw what they draw for a real user rather than empty states:
    # uploading files is the one way in that offline mode keeps.
    ${seeded}=    Seed Improving Runs    ${BASE}    count=8
    Set Suite Variable    ${IDS}    ${seeded}[activity_ids]
    New Browser    ${BROWSER}    headless=${True}
    New Context    viewport={'width': 1366, 'height': 900}

The Server Has Reached Nothing
    ${tried}=    Connections The Application Tried    ${DIR}
    Should Be Empty    ${tried}    msg=offline, the server tried to reach: ${tried}
