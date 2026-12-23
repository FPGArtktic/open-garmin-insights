*** Settings ***
Documentation       The Settings screen, clicked through in a real browser.
...
...                 Two things make this screen worth its own suite rather than a few assertions
...                 on the Data screen's.
...
...                 **A choice here has to reach the file.** Language and units live in the
...                 browser's own storage, which is what makes the browser's choice win over the
...                 backend's, and it also meant that nothing a user ever did reached
...                 `settings.json`: the stored setting stayed at whatever the first start
...                 detected. A screen offering to change a setting and changing only this
...                 browser would be a screen that lies, and every test that looked at the select
...                 rather than at the file would have passed.
...
...                 **A typed path can be wrong.** The backup folder was a bare string that took
...                 anything: measured against a running application, a relative path wrote a
...                 backup into the folder the application was started from, and an existing file
...                 reached `mkdir` and answered `500`. The endpoint refuses both now, and this
...                 suite asserts the user is told which.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    settings

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop Every Model Endpoint
...                     AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-settings
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    Set Suite Variable    ${DATA}    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Settings Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=1000
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}/settings
    Wait For Elements State    [data-testid="settings-backup-dir"]    visible    15s
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END

The Settings On Disk
    [Documentation]    Read from the file, not through a keyword: `OgiProcess` has TEST scope, so
    ...    the instance a test holds is not the one the suite setup started the application with.
    ...
    ...    A first start writes no settings file at all, so its absence is a real answer and not a
    ...    broken suite: it means nothing the user did on this screen ever reached the server.
    ...    `Get File` would report that as `FileNotFoundError`, which reads like a misconfigured
    ...    test -- measured, on the run that proved these assertions can fail.
    ${exists}=    Run Keyword And Return Status    File Should Exist    ${DATA}${/}settings.json
    Should Be True    ${exists}
    ...    msg=no settings file was written at all, so nothing chosen on this screen left the browser
    ${raw}=    Get File    ${DATA}${/}settings.json
    ${parsed}=    Evaluate    json.loads($raw)    json
    RETURN    ${parsed}

Show It Dark, In Polish And Narrow
    Select Options By    select[data-testid="language-select"]    value    pl
    Click    button[data-testid="theme-toggle"]
    Set Viewport Size    768    1000


*** Test Cases ***
The Screen Shows What Is Actually Saved
    [Documentation]    The starting point. Everything else here changes a setting, so a screen
    ...    that showed defaults rather than the file would make all of them meaningless.
    [Tags]    smoke
    Open The Settings Screen
    # Against the endpoint rather than the file: a first start writes no `settings.json` at all
    # -- measured -- so a test that read the file here would be testing whether anything had
    # been saved yet rather than whether the screen shows what is set.
    ${served}=    Read The Settings Endpoint
    ${on_screen}=    Get Property    input[data-testid="settings-backup-keep"]    value
    Should Be Equal As Integers    ${on_screen}    ${served}[backup_keep]
    ...    msg=the screen showed a number of backups the application does not have
    Wait For Elements State    [data-testid="settings-mcp"]    visible
    ${address}=    Get Text    [data-testid="settings-mcp"]
    Should Contain    ${address}    /mcp
    ...    msg=the address another program connects to was not shown
    Should Contain    ${address}    127.0.0.1
    ...    msg=the address offered was not a loopback one

Choosing A Language Here Reaches The File, Not Only This Browser
    [Documentation]    The reason this screen needed a write path of its own. `setLanguage` puts
    ...    the choice in `localStorage` and nowhere else; `settings.json` is what another browser
    ...    starts from. Asserting on the select, or on the page's own words, would pass either
    ...    way -- so this asserts on the file.
    [Tags]    smoke
    Open The Settings Screen
    Select Options By    select[data-testid="settings-language"]    value    pl
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Language Is    pl
    # And back, so the rest of the suite starts where it expects to.
    Select Options By    select[data-testid="settings-language"]    value    en
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Language Is    en

Choosing Units Here Reaches The File Too
    [Documentation]    The same path, and worth its own test because it is a different store with
    ...    its own rule: the browser's choice wins once it has been made.
    [Tags]    smoke
    Open The Settings Screen
    Select Options By    select[data-testid="settings-units"]    value    imperial
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Units Are    imperial
    Select Options By    select[data-testid="settings-units"]    value    metric
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Units Are    metric

A Choice Made In The Bar At The Top Is Remembered Too
    [Documentation]    The language and the unit system can be changed in two places: here, and
    ...    in the bar at the top of every window. **Both save**, and that is a decision rather
    ...    than an accident.
    ...
    ...    The alternative was that only this screen saves. It was rejected because the two
    ...    controls would then look identical and behave differently, and the screen itself would
    ...    give no hint: the select here is bound to the *active* language, so an interface
    ...    switched to Polish from the bar would show "Polish" on a screen whose file said
    ...    English, and nothing anywhere would say which one another browser was going to get.
    ...
    ...    A fresh context is how that is checked. It has no `localStorage`, so what it shows is
    ...    what the server stored -- which is exactly the position another browser, or this one
    ...    after its data is cleared, starts from.
    [Tags]    smoke
    Open The Settings Screen
    Select Options By    select[data-testid="language-select"]    value    pl
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Language Is    pl
    Select Options By    select#unit-select    value    imperial
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Units Are    imperial

    New Context    viewport={'width': 1366, 'height': 768}
    New Page    ${BASE}/settings
    Wait For Elements State    [data-testid="settings-backup-dir"]    visible    15s
    ${language}=    Get Selected Options    select[data-testid="language-select"]    value
    Should Be Equal    ${language}[0]    pl
    ...    msg=a language chosen in the bar was forgotten, so another browser starts in the old one
    ${units}=    Get Selected Options    select#unit-select    value
    Should Be Equal    ${units}[0]    imperial
    ...    msg=units chosen in the bar were forgotten, so another browser starts in the old ones

Offline Mode Is Saved And Takes Effect At Once
    [Documentation]    Not merely stored: the one HTTP client in the application is told, so a
    ...    request to anything that is not this computer is refused from the moment the switch
    ...    moves. The file is the half this can see from here; `offline.robot` asserts the other.
    [Tags]    smoke
    Open The Settings Screen
    Click    input[role="switch"]
    Wait Until Keyword Succeeds    5x    0.4s    Offline On Disk Is    ${True}
    ${meta}=    Read The Meta
    Should Be True    ${meta}[offline]
    ...    msg=the application still reported itself as online after offline mode was turned on
    Click    input[role="switch"]
    Wait Until Keyword Succeeds    5x    0.4s    Offline On Disk Is    ${False}

A Backup Folder That Cannot Hold Backups Is Refused, With The Reason
    [Documentation]    Three refusals, each with its own sentence, because "that is not a folder"
    ...    and "that folder cannot be written to" send the user to different places.
    ...
    ...    A relative path is the one worth spelling out: it is not an error anywhere in the
    ...    operating system, it simply resolves against whatever folder the application was
    ...    started from. Measured before this was refused, `relative/path` wrote a real backup
    ...    into a git checkout.
    [Tags]    smoke
    Open The Settings Screen
    Fill Text    input[data-testid="settings-backup-dir"]    relative/path
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-dir"] >> xpath=../..    visible
    ${said}=    Get Text    section:has([data-testid="settings-backup-dir"])
    Should Contain    ${said}    full path
    ...    msg=a relative folder was refused without saying what was wrong with it
    ${settings}=    The Settings On Disk
    Should Not Be Equal    ${settings}[backup_dir]    relative/path
    ...    msg=a relative folder was saved anyway

Choosing A Folder Saves It And Says Where Backups Now Go
    [Documentation]    The whole point of the panel. Until this screen existed the folder could
    ...    be changed only by editing `settings.json` by hand.
    [Tags]    smoke
    ${chosen}=    Join Path    ${TEMPDIR}    ogi-ui-settings-elsewhere
    Create Directory    ${chosen}
    Open The Settings Screen
    Fill Text    input[data-testid="settings-backup-dir"]    ${chosen}
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    ...    message=the folder was accepted but the screen never said so
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[backup_dir]    ${chosen}
    ...    msg=the folder shown as saved never reached the file
    ${where}=    Get Text    [data-testid="settings-backup-where"]
    Should Contain    ${where}    ogi-ui-settings-elsewhere
    ...    msg=the screen did not say where backups now go
    Take Screenshot    filename=${SHOTS}/settings-light-en-1366.png    fullPage=${True}
    Show It Dark, In Polish And Narrow
    Take Screenshot    filename=${SHOTS}/settings-dark-pl-768.png    fullPage=${True}

    # Back to the default, through the button that exists for it.
    Set Viewport Size    1366    1000
    Select Options By    select[data-testid="language-select"]    value    en
    Click    button >> text="Use the default folder"
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[backup_dir]    ${EMPTY}
    ...    msg=the default folder was not restored

A Folder Typed While A Save Is In Flight Is Not Reverted
    [Documentation]    The panel used to write the server's answer back into both fields the
    ...    moment the request resolved, so anything typed while it was in flight was overwritten
    ...    and the Save button went dead with the component believing nothing had changed. On a
    ...    local server that window is milliseconds, which is why it read as a mystery rather
    ...    than a race.
    ...
    ...    The window is made wide here rather than waited for: `window.fetch` is wrapped so the
    ...    write reaches the server, the answer arrives, and the application is kept from seeing
    ...    it until this test says so. The wrapper is the test's, not the application's -- nothing
    ...    shipped knows about it.
    ...
    ...    The count of held requests is asserted before anything is typed. Without it a wrapper
    ...    that stopped matching would leave a test that passes against the very defect it is for.
    [Tags]    settings    backup
    [Teardown]    Let Go Of Any Held Save
    ${first}=    Join Path    ${TEMPDIR}    ogi-ui-settings-in-flight-first
    ${second}=    Join Path    ${TEMPDIR}    ogi-ui-settings-in-flight-second
    Create Directory    ${first}
    Create Directory    ${second}
    Open The Settings Screen
    Hold The Next Settings Save
    Fill Text    input[data-testid="settings-backup-dir"]    ${first}
    Click    button[data-testid="settings-backup-save"]
    Wait Until Keyword Succeeds    20x    200ms    One Save Is Being Held

    # Typed while the server has already stored the first folder and the browser does not know.
    Fill Text    input[data-testid="settings-backup-dir"]    ${second}
    Fill Text    input[data-testid="settings-backup-keep"]    4
    Release The Held Save
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    ...    message=the held save never finished, so this test proved nothing about what it left

    ${dir}=    Get Property    input[data-testid="settings-backup-dir"]    value
    Should Be Equal    ${dir}    ${second}
    ...    msg=the folder typed during the save was reverted to the one being saved
    ${keep}=    Get Property    input[data-testid="settings-backup-keep"]    value
    Should Be Equal    ${keep}    4
    ...    msg=the count typed during the save was reverted to the one being saved
    Get Element States    button[data-testid="settings-backup-save"]    contains    enabled
    ...    message=Save went dead on text that was never sent, so there was no way to send it

    # And it is sendable: the second folder reaches the file on the next press.
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[backup_dir]    ${second}
    ...    msg=what survived on screen could not be saved
    Should Be Equal As Integers    ${settings}[backup_keep]    4
    ...    msg=the count that survived on screen could not be saved
    Restore The Default Backup Folder

A Folder And A Count Nobody Touched Are Shown As The File Holds Them
    [Documentation]    The other half, and it pulls the opposite way. The folder is sent trimmed
    ...    and the count is sent as a number, so a field left alone has to be snapped to what was
    ...    stored -- otherwise `/path ` with a space in front sits in the field against a stored `/path`, `007`
    ...    against a stored `7`, and Save stays live for ever on a file that already agrees.
    ...
    ...    So the answer is written back only into a field that still holds the text it was sent
    ...    with. Dropping the write-back altogether would fix the race above and break this.
    [Tags]    settings    backup
    ${chosen}=    Join Path    ${TEMPDIR}    ogi-ui-settings-padded
    Create Directory    ${chosen}
    Open The Settings Screen
    Fill Text    input[data-testid="settings-backup-dir"]    ${SPACE}${chosen}${SPACE}
    Fill Text    input[data-testid="settings-backup-keep"]    007
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    ...    message=the padded folder was never accepted

    ${dir}=    Get Property    input[data-testid="settings-backup-dir"]    value
    Should Be Equal    ${dir}    ${chosen}
    ...    msg=the field still shows the padding, so it disagrees with the file it just wrote
    ${keep}=    Get Property    input[data-testid="settings-backup-keep"]    value
    Should Be Equal    ${keep}    7
    ...    msg=the field still shows 007, so it disagrees with the 7 in the file
    Get Element States    button[data-testid="settings-backup-save"]    contains    disabled
    ...    message=Save stayed live after a save that left nothing further to send
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[backup_dir]    ${chosen}
    ...    msg=the trimmed folder is not what reached the file
    Restore The Default Backup Folder

Asking An Endpoint What It Serves Lists Its Models, None Of Them Measured
    [Documentation]    Nobody should have to type a model identifier, so the screen asks. A real
    ...    server on a real loopback socket, because this suite drives the application as a
    ...    separate process and cannot reach inside it, and because loopback is exactly the kind
    ...    of address this feature is for.
    ...
    ...    Two things are asserted that a backend test cannot:
    ...
    ...    **Every model is marked unmeasured.** The models measured with the `llm` conformance
    ...    suite are named in the README, but an endpoint lists a model under whatever alias it
    ...    was given, so no name here can be matched to a result. "This model cannot call tools"
    ...    is the single most useful thing to know before downloading several gigabytes, and a
    ...    model shown without that mark reads as working.
    ...
    ...    **A model the endpoint called unloaded says so.** Choosing one makes the first request
    ...    read gigabytes from disk, so the screen has to be able to say that rather than appear
    ...    frozen later.
    [Tags]    smoke
    ${runtime}=    Start A Model Endpoint    llama_swap
    Open The Settings Screen
    Fill Text    input[data-testid="settings-model-endpoint"]    ${runtime}
    Click    button[data-testid="settings-model-ask"]
    Wait For Elements State    [data-testid="settings-model-list"]    visible    15s

    ${ids}=    The Texts Of    [data-testid="settings-model-list"] .identifier
    Lists Should Be Equal    ${ids}    ${{ ["bielik-4.5b-v3", "gemma-4-e4b"] }}
    ...    msg=the screen listed ${ids} rather than what the endpoint offered

    ${marks}=    The Texts Of    [data-testid="settings-model-list"] .badge
    Should Contain    ${marks}    unmeasured
    ...    msg=no model was marked unmeasured, so every one of them reads as known to work
    Should Contain    ${marks}    not loaded
    ...    msg=a model the endpoint called unloaded was not said to be unloaded
    Wait For Elements State    [data-testid="settings-model-unloaded-note"]    visible
    ...    message=nothing explained why an unloaded model takes so long to answer the first time

    # Asking writes nothing. It saved the address at first, and that stored half a pair: the new
    # runtime's address beside the old runtime's model, which works nowhere.
    ${settings}=    The Settings On Disk
    Should Not Be Equal    ${settings}[llm_base_url]    ${runtime}
    ...    msg=asking saved the address on its own, leaving it paired with whatever model was set

    # A radio is a finished choice of both halves, so it fills the field and saves the pair.
    Click    [data-testid="settings-model-list"] input[value="gemma-4-e4b"]
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Model Is    gemma-4-e4b
    ${typed}=    Get Property    input[data-testid="settings-model-name"]    value
    Should Be Equal    ${typed}    gemma-4-e4b
    ...    msg=the radio saved the model but left the field showing ${typed}
    The Saved Endpoint Is    ${runtime}

A Model Can Be Named By Hand, And The Named One Is Still There Tomorrow
    [Documentation]    The list is the convenience; this field is what the panel rests on.
    ...
    ...    **Not every runtime answers.** `bitnet.cpp`, something behind a proxy, a build that
    ...    serves the chat API and not `/v1/models` -- for any of them the list stays empty, and
    ...    without a field there would be no way to name a model at all. The project requires the
    ...    field for exactly that reason, and no endpoint is started here: the fallback has to
    ...    work when nothing answers, which is when it is needed.
    ...
    ...    **And the list is gone the moment the screen is left.** So a model chosen yesterday
    ...    would be shown nowhere while still being the identifier the assistant would use. The
    ...    navigation is the only way to check that, because the component is rebuilt by it.
    ...
    ...    The backend is asserted too. This panel only ever speaks to an OpenAI-compatible
    ...    endpoint, so a model named here belongs to one; leaving `llm_backend` at `none` would
    ...    make the assistant report no backend configured to a user who had chosen a model and
    ...    been told it was remembered.
    [Tags]    smoke
    # An address with nothing behind it, which is the position this field is for: the runtime is
    # there and running, it simply does not serve a list of models.
    ${silent}=    An Address Nothing Is Listening On
    Open The Settings Screen
    Fill Text    input[data-testid="settings-model-endpoint"]    ${silent}
    Click    button[data-testid="settings-model-ask"]
    Wait For Elements State    [data-testid="settings-model-endpoint-error"]    visible    20s

    Fill Text    input[data-testid="settings-model-name"]    bitnet-b1.58-2b-4t
    Click    button[data-testid="settings-model-save"]
    Wait For Elements State    [data-testid="settings-model-saved"]    visible    10s
    ...    message=the pair was saved but the screen never said so
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Model Is    bitnet-b1.58-2b-4t
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[llm_backend]    openai_compatible
    ...    msg=a model was named but the backend stayed ${settings}[llm_backend]
    Should Be Equal    ${settings}[llm_base_url]    ${silent}
    ...    msg=the model was saved against ${settings}[llm_base_url], which is not where it lives

    Click    nav >> a >> text="Data"
    Wait For Elements State    [data-testid="schedule-every"]    visible    10s
    Click    nav >> a >> text="Settings"
    Wait For Elements State    [data-testid="settings-model-name"]    visible    10s
    ${shown}=    Get Property    input[data-testid="settings-model-name"]    value
    Should Be Equal    ${shown}    bitnet-b1.58-2b-4t
    ...    msg=the saved model was shown nowhere after coming back, though it is still the one saved
    ${address}=    Get Property    input[data-testid="settings-model-endpoint"]    value
    Should Be Equal    ${address}    ${silent}
    ...    msg=the address the model belongs to was forgotten, so only half the pair came back

    # Clearing it clears the backend with it: an endpoint without a model is not a backend.
    Fill Text    input[data-testid="settings-model-name"]    ${EMPTY}
    Click    button[data-testid="settings-model-save"]
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Model Is    ${EMPTY}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[llm_backend]    none
    ...    msg=the model was cleared but the backend stayed ${settings}[llm_backend]
    Should Be Equal    ${settings}[llm_base_url]    ${silent}
    ...    msg=clearing the model took the address with it, though the runtime is still there
    Wait For Elements State    [data-testid="settings-model-none"]    visible
    ...    message=nothing said that no model is chosen

A List Stops Being Shown Once The Address It Came From Is Changed
    [Documentation]    A radio writes the address that is in the field, so a list left standing
    ...    after the field was retyped would pair one runtime's model with another's address --
    ...    and silently, because the identifier the user clicked is right there in front of them.
    ...
    ...    So the list is shown only while it still describes what is in the field. Retyping the
    ...    address takes it away, which is also the honest thing to show: those models are what
    ...    the *other* address offered.
    [Tags]    smoke
    ${runtime}=    Start A Model Endpoint    llama_swap
    ${elsewhere}=    An Address Nothing Is Listening On
    Open The Settings Screen
    Fill Text    input[data-testid="settings-model-endpoint"]    ${runtime}
    Click    button[data-testid="settings-model-ask"]
    Wait For Elements State    [data-testid="settings-model-list"]    visible    15s

    Fill Text    input[data-testid="settings-model-endpoint"]    ${elsewhere}
    Wait For Elements State    [data-testid="settings-model-list"]    detached    5s
    ...    message=a list from one address was left standing over another, so a click would pair that runtime's model with this runtime's address
    ${found}=    Get Element Count    [data-testid="settings-model-found"]
    Should Be Equal As Integers    ${found}    0
    ...    msg=the screen still counted models that belong to a different address

A Runtime That Moved Can Be Recorded, Though Nothing Answers At Either Address
    [Documentation]    The path that made the field alone insufficient, and it is the ordinary
    ...    one: a model is already saved, the runtime is moved to another port, and the new
    ...    address has to be recorded.
    ...
    ...    Nothing else could record it. Asking is what saves an address and asking is exactly
    ...    what fails here; a `change` on the identifier does not fire, because the identifier
    ...    has not changed -- only the port it lives behind has. So the address was simply
    ...    unsavable, and the application would have gone on pointing at the old port.
    ...
    ...    Two addresses, both silent, because a runtime that will not answer `/v1/models` is
    ...    the whole reason this panel has a field rather than only a list.
    [Tags]    smoke
    ${was}=    An Address Nothing Is Listening On
    ${now}=    An Address Nothing Is Listening On
    Open The Settings Screen
    Fill Text    input[data-testid="settings-model-endpoint"]    ${was}
    Fill Text    input[data-testid="settings-model-name"]    qwen3-4b
    Click    button[data-testid="settings-model-save"]
    Wait For Elements State    [data-testid="settings-model-saved"]    visible    10s
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Endpoint Is    ${was}

    # The runtime moved. The model did not change, and nothing answers at the new address either.
    Fill Text    input[data-testid="settings-model-endpoint"]    ${now}
    Click    button[data-testid="settings-model-ask"]
    Wait For Elements State    [data-testid="settings-model-endpoint-error"]    visible    20s
    Click    button[data-testid="settings-model-save"]
    Wait For Elements State    [data-testid="settings-model-saved"]    visible    10s
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Endpoint Is    ${now}
    The Saved Model Is    qwen3-4b

    # And a model with no address is not a backend, however it got there.
    Fill Text    input[data-testid="settings-model-endpoint"]    ${EMPTY}
    Click    button[data-testid="settings-model-save"]
    Wait Until Keyword Succeeds    5x    0.4s    The Saved Endpoint Is    ${EMPTY}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[llm_backend]    none
    ...    msg=a model with no address was reported as a working backend

An Endpoint That Does Not Answer Says So On Screen, In Both Languages
    [Documentation]    The ways this fails are fixed by different things, and the user is the only
    ...    one who can do any of them. So the reason is on screen, in their own language, rather
    ...    than "something went wrong" -- and never as the bare code, which `t()` returns when it
    ...    finds no sentence.
    ...
    ...    The address points at a port that was free a moment ago, so nothing is listening and
    ...    nothing is reached: the failure is a refusal, and no network is touched.
    [Tags]    smoke
    ${nowhere}=    An Address Nothing Is Listening On
    FOR    ${language}    IN    en    pl
        Open The Settings Screen    language=${language}
        Fill Text    input[data-testid="settings-model-endpoint"]    ${nowhere}
        Click    button[data-testid="settings-model-ask"]
        Wait For Elements State    [data-testid="settings-model-endpoint-error"]    visible    20s
        ${said}=    Get Text    [data-testid="settings-model-endpoint-error"]
        Should Not Be Empty    ${said}
        Should Not Contain    ${said}    llm_
        ...    msg=the screen showed the code "${said}" rather than a sentence in ${language}
        ${listed}=    Get Element Count    [data-testid="settings-model-list"]
        Should Be Equal As Integers    ${listed}    0
        ...    msg=a list of models was shown although the endpoint never answered
    END

Leaving The Screen And Coming Back Shows The Saved Numbers, Not The Defaults
    [Documentation]    A screen that reads its values once and keeps them in a component would
    ...    pass every test above and still show stale numbers the second time it is opened. The
    ...    navigation is the test.
    [Tags]    smoke
    Open The Settings Screen
    Fill Text    input[data-testid="settings-backup-keep"]    7
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    Click    nav >> a >> text="Data"
    Wait For Elements State    [data-testid="schedule-every"]    visible    10s
    Click    nav >> a >> text="Settings"
    Wait For Elements State    [data-testid="settings-backup-keep"]    visible    10s
    ${shown}=    Get Property    input[data-testid="settings-backup-keep"]    value
    Should Be Equal As Integers    ${shown}    7
    ...    msg=the screen went back to the default instead of what had been saved
    [Teardown]    Put The Number Of Backups Back


A List That Arrived Late Is Not Pinned To The Address Now In The Field
    [Documentation]    The list is labelled with the address it came from, and shown only while
    ...    the field still holds that address -- so that one runtime's models can never be
    ...    presented as living at another's. The label was read **after** the reply, though, and
    ...    the field stays editable while a request is in flight: only the button is disabled.
    ...
    ...    So retyping the address during a slow ask labelled the old runtime's answer with the
    ...    new address, the comparison found them equal, and the screen offered one runtime's
    ...    models as the ones served at the other's port. Choosing one saved that pair. Nothing
    ...    warned, because every part looked right on its own.
    ...
    ...    A slow endpoint is the ordinary case, not a contrived one: a listed but unloaded model
    ...    makes the first request read gigabytes.
    [Tags]    smoke
    ${slow}=    Start A Model Endpoint    llama_swap    answer_after=3
    ${other}=    Start A Model Endpoint    ollama
    Open The Settings Screen

    Fill Text    input[data-testid="settings-model-endpoint"]    ${slow}
    Click    button[data-testid="settings-model-ask"]
    # While that one is still thinking, change the address. The button is disabled; the field
    # is not, and a user who mistyped a port would do exactly this.
    Fill Text    input[data-testid="settings-model-endpoint"]    ${other}
    Sleep    5s

    # The reply from the first endpoint has landed by now. It must not be shown against the
    # address in the field, because it did not come from there.
    ${visible}=    Get Element States    [data-testid="settings-model-list"]
    Should Not Contain    ${visible}    visible
    ...    msg=a list fetched from one address is on screen beside another address
    ${note}=    Get Element States    [data-testid="settings-model-found"]
    Should Not Contain    ${note}    visible
    ...    msg=the screen says it found models at an address it never asked

    # And asking the address that is actually in the field gives that endpoint's models.
    Click    button[data-testid="settings-model-ask"]
    Wait For Elements State    [data-testid="settings-model-list"]    visible    15s
    ${ids}=    The Texts Of    [data-testid="settings-model-list"] .identifier
    Lists Should Be Equal    ${ids}    ${{ ["gemma3:4b", "qwen2.5:7b"] }}
    ...    msg=the list shows ${ids}, which is not what the address in the field serves


A Meal Is Added, Renamed, Moved And Removed, And The Diary Follows
    [Documentation]    The meals are the user's own rows. A name typed here reaches the database,
    ...    the order reaches the Nutrition screen, and the order is changed with buttons, so a
    ...    keyboard does it as well as a mouse.
    [Tags]    meals
    Open The Settings Screen
    Wait For Elements State    [data-testid="meal-slots"] >> li >> nth=0    visible    10s
    ${before}=    Read The Meals
    Fill Text    input[data-testid="meal-slot-new"]    Late snack
    Click    button[data-testid="meal-slot-add"]
    Wait For Condition    Element Count    [data-testid="meal-slots"] >> li    ==    ${{ len($before) + 1 }}
    ${meals}=    Read The Meals
    ${added}=    Set Variable    ${meals}[-1]
    Should Be Equal    ${added}[name]    Late snack
    ${id}=    Set Variable    ${added}[meal_slot_id]
    Fill Text    input[data-testid="meal-slot-name-${id}"]    Supper
    Click    button[data-testid="meal-slot-save-${id}"]
    Wait Until Keyword Succeeds    10s    0.2s    The Meal Is Called    ${id}    Supper
    # Moved up from the keyboard: focus the button and press Enter, once the panel has read the
    # list back after the rename and given its buttons back.
    Wait For Elements State    button[data-testid="meal-slot-up-${id}"]    enabled    10s
    Focus    button[data-testid="meal-slot-up-${id}"]
    Keyboard Key    press    Enter
    Wait Until Keyword Succeeds    10s    0.2s    The Meal Sits At    ${id}    ${{ len($before) - 1 }}
    Click    nav >> a >> text="Nutrition"
    Wait For Elements State    [data-testid="meal-${id}"]    visible    10s
    ${titles}=    Get Texts Of Every Meal On The Nutrition Screen
    ${last_two}=    Evaluate    $titles[-2:]
    Should Be Equal    ${last_two}[0]    Supper    msg=the diary does not show the new name in the new place
    Click    nav >> a >> text="Settings"
    Wait For Elements State    button[data-testid="meal-slot-remove-${id}"]    visible    10s
    Click    button[data-testid="meal-slot-remove-${id}"]
    Wait For Elements State    [data-testid="meal-slot-${id}"]    detached    10s
    ${after}=    Read The Meals
    Length Should Be    ${after}    ${{ len($before) }}
    [Teardown]    Remove The Meal Named    Supper

A Name Another Meal Has Is Refused, And What Was Typed Stays To Be Corrected
    [Tags]    meals
    Open The Settings Screen
    Wait For Elements State    [data-testid="meal-slots"] >> li >> nth=0    visible    10s
    ${meals}=    Read The Meals
    ${first}=    Set Variable    ${meals}[0]
    ${second}=    Set Variable    ${meals}[1]
    ${clash}=    Evaluate    $first["name"].upper()
    # Save is shown only for a name that has been changed, and Enter in the field saves too.
    Wait For Elements State    button[data-testid="meal-slot-save-${second}[meal_slot_id]"]    hidden
    Fill Text    input[data-testid="meal-slot-name-${second}[meal_slot_id]"]    ${clash}
    Wait For Elements State    button[data-testid="meal-slot-save-${second}[meal_slot_id]"]    visible
    Keyboard Key    press    Enter
    Wait For Elements State    [data-testid="meal-slots-failure"]    visible    10s
    ${said}=    Get Text    [data-testid="meal-slots-failure"]
    Should Contain    ${said}    Another meal already has that name
    ${kept}=    Get Property    input[data-testid="meal-slot-name-${second}[meal_slot_id]"]    value
    Should Be Equal    ${kept}    ${clash}    msg=the refused name was wiped instead of left to correct
    ${stored}=    Read The Meals
    Should Be Equal    ${stored}[1][name]    ${second}[name]


A Weekday Gets A Target Of Its Own, And Gives It Back
    [Documentation]    The guide said a lighter Sunday is set on this screen, and there was no
    ...    such control: the overrides existed in the database and the API only. Weekdays are
    ...    numbered Monday 0 to Sunday 6 on the server, so the row named for a day must be the one
    ...    that changes what applies on that day, and nothing else; and the diary must say in
    ...    words, not only in a colour, that the day it shows has a target of its own.
    [Tags]    targets
    # The diary opens on the server's today, so today's weekday is the one given a target.
    ${diary}=    Read The Endpoint    /api/nutrition
    ${today}=    Set Variable    ${diary}[day]
    ${weekday}=    Evaluate    __import__('datetime').date.fromisoformat($today).weekday()
    ${tomorrow}=    Evaluate
    ...    str(__import__('datetime').date.fromisoformat($today) + __import__('datetime').timedelta(days=1))
    Open The Settings Screen
    Wait For Elements State    [data-testid="target-day-6"]    visible    10s
    ${name}=    Get Text    [data-testid="target-day-6"] >> th
    Should Be Equal    ${name}    Sunday    msg=the row the server calls 6 is not Sunday
    Click    button[data-testid="target-edit-${weekday}"]
    Fill Text    input[data-testid="weekday-target-kcal"]    1800
    # A decimal comma is read, as everywhere a figure is typed.
    Fill Text    input[data-testid="weekday-target-protein"]    120,5
    Fill Text    input[data-testid="weekday-target-water"]    2000
    Click    button[data-testid="weekday-target-save"]
    Wait For Elements State    [data-testid="target-editor"]    detached    10s
    ${row}=    Get Text    [data-testid="target-day-${weekday}"]
    Should Contain    ${row}    1,800 kcal
    Should Contain    ${row}    120.5
    ${own}=    Read The Endpoint    /api/nutrition/targets/day?day=${today}
    Should Be True    ${own}[is_override]    msg=today does not use the target set for its weekday
    Should Be Equal As Numbers    ${own}[kcal]    1800
    Should Be Equal As Numbers    ${own}[protein_g]    120.5
    # Opened again and saved untouched, the form must give back what it was filled with. A
    # figure shown with a thousands separator, "1,800", reads back as 1.8 under the rule that
    # takes a comma for a decimal point.
    Click    button[data-testid="target-edit-${weekday}"]
    ${shown}=    Get Property    input[data-testid="weekday-target-kcal"]    value
    Click    button[data-testid="weekday-target-save"]
    Wait For Elements State    [data-testid="target-editor"]    detached    10s
    ${again}=    Read The Endpoint    /api/nutrition/targets/day?day=${today}
    Should Be Equal As Numbers    ${again}[kcal]    1800
    ...    msg=saving the untouched form changed the energy; the field read "${shown}"
    Should Be Equal As Numbers    ${again}[protein_g]    120.5
    Should Be Equal As Numbers    ${again}[water_ml]    2000
    ${next}=    Read The Endpoint    /api/nutrition/targets/day?day=${tomorrow}
    IF    $next is not None
        Should Not Be True    ${next}[is_override]    msg=the next day took this weekday's target
    END
    New Page    ${BASE}/nutrition
    Wait For Elements State    [data-testid="diary-totals"]    visible    10s
    ${totals}=    Get Text    [data-testid="diary-totals"]
    Should Contain    ${totals}    This weekday's target
    New Page    ${BASE}/settings
    Click    button[data-testid="target-clear-${weekday}"]
    Wait For Elements State    button[data-testid="target-clear-${weekday}"]    detached    10s
    ${all}=    Read The Endpoint    /api/nutrition/targets
    ${weekdays}=    Evaluate    [row["weekday"] for row in $all]
    Should Not Contain    ${weekdays}    ${weekday}    msg=the day kept its own target after being given back
    [Teardown]    Give The Weekday Back    ${weekday}


*** Keywords ***
The Meal Is Called
    [Arguments]    ${id}    ${name}
    ${meals}=    Read The Meals
    ${found}=    Evaluate    [m["name"] for m in $meals if m["meal_slot_id"] == int($id)]
    Should Be Equal    ${found}[0]    ${name}

The Meal Sits At
    [Arguments]    ${id}    ${index}
    ${meals}=    Read The Meals
    ${ids}=    Evaluate    [m["meal_slot_id"] for m in $meals]
    Should Be Equal As Integers    ${ids}[${index}]    ${id}

Get Texts Of Every Meal On The Nutrition Screen
    ${titles}=    Create List
    ${elements}=    Get Elements    [data-testid^="meal-"] >> h2
    FOR    ${element}    IN    @{elements}
        ${text}=    Get Text    ${element}
        Append To List    ${titles}    ${text}
    END
    RETURN    ${titles}

The Saved Language Is
    [Arguments]    ${expected}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[language]    ${expected}
    ...    msg=the language was changed on screen but ${expected} never reached the file

The Saved Units Are
    [Arguments]    ${expected}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[units]    ${expected}
    ...    msg=the units were changed on screen but ${expected} never reached the file

The Texts Of
    [Arguments]    ${selector}
    [Documentation]    Every matching element's text, as a list. The Browser library reads one
    ...    element's text at a time, and an assertion against a list says what it found when it
    ...    fails rather than only that one element did not match.
    ${elements}=    Get Elements    ${selector}
    ${texts}=    Create List
    FOR    ${element}    IN    @{elements}
        ${text}=    Get Text    ${element}
        Append To List    ${texts}    ${text}
    END
    RETURN    ${texts}

The Saved Endpoint Is
    [Arguments]    ${expected}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[llm_base_url]    ${expected}
    ...    msg=the address was not saved as ${expected}, so the model points nowhere next start

The Saved Model Is
    [Arguments]    ${expected}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[llm_model]    ${expected}
    ...    msg=a model was chosen on screen but ${expected} never reached the file

Offline On Disk Is
    [Arguments]    ${expected}
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[offline]    ${expected}
    ...    msg=offline mode was switched on screen but the file still says otherwise

Read The Settings Endpoint
    ${response}=    Evaluate
    ...    __import__('json').loads(__import__('urllib.request', fromlist=['x']).urlopen('${BASE}/api/settings').read())
    RETURN    ${response}

Read The Endpoint
    [Arguments]    ${path}
    ${response}=    Evaluate
    ...    __import__('json').loads(__import__('urllib.request', fromlist=['x']).urlopen('${BASE}${path}').read())
    RETURN    ${response}

Give The Weekday Back
    [Documentation]    Teardown: the suite shares one application, so a weekday target a test set
    ...    must not be left for the next test to find. Deleting one that is not there is harmless.
    [Arguments]    ${weekday}
    Evaluate
    ...    __import__('urllib.request', fromlist=['x']).urlopen(__import__('urllib.request', fromlist=['x']).Request('${BASE}/api/nutrition/targets/${weekday}', method='DELETE'))

Read The Meals
    ${response}=    Evaluate
    ...    __import__('json').loads(__import__('urllib.request', fromlist=['x']).urlopen('${BASE}/api/meal-slots').read())
    RETURN    ${response}

Remove The Meal Named
    [Documentation]    Teardown: the suite shares one application, so a meal a test added must
    ...    not be left for the next test, or its screenshots, to find.
    [Arguments]    ${name}
    ${meals}=    Read The Meals
    FOR    ${meal}    IN    @{meals}
        IF    $meal["name"] == $name
            Evaluate
            ...    __import__('urllib.request', fromlist=['x']).urlopen(__import__('urllib.request', fromlist=['x']).Request('${BASE}/api/meal-slots/${meal}[meal_slot_id]', method='DELETE'))
        END
    END

Read The Meta
    ${response}=    Evaluate
    ...    __import__('json').loads(__import__('urllib.request', fromlist=['x']).urlopen('${BASE}/api/meta').read())
    RETURN    ${response}

Put The Number Of Backups Back
    Fill Text    input[data-testid="settings-backup-keep"]    10
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s

Hold The Next Settings Save
    [Documentation]    Wrap `window.fetch` so the next settings write reaches the server and its
    ...    answer arrives, but the application is kept from seeing that answer until this test
    ...    releases it. `api.ts` calls the global at call time, so a patch applied after the page
    ...    has loaded is seen by every later request.
    ...
    ...    Only a `PUT` to the settings endpoint is held, and only the first one. The screen also
    ...    reads `/api/meta` and `/api/settings`, and holding those would stop the panel rendering
    ...    at all; holding every write would hang the save this test makes afterwards to prove
    ...    that what survived on screen can still be sent. Measured: it hung for ten seconds and
    ...    the test failed on a timeout rather than on the thing it is about.
    Evaluate JavaScript    ${None}
    ...    () => {
    ...    const real = window.fetch;
    ...    window.__ogiHeld = 0;
    ...    window.__ogiRelease = null;
    ...    window.fetch = async (...a) => {
    ...    const url = String(a[0] || '');
    ...    const method = (a[1] && a[1].method) || 'GET';
    ...    const answer = await real(...a);
    ...    const mine = url.includes('/api/settings') && method === 'PUT' && window.__ogiHeld === 0;
    ...    if (mine) {
    ...    window.__ogiHeld = 1;
    ...    await new Promise((go) => { window.__ogiRelease = go; });
    ...    }
    ...    return answer;
    ...    };
    ...    window.__ogiRestore = () => { window.fetch = real; };
    ...    }

One Save Is Being Held
    [Documentation]    Asserted before anything is typed, because a wrapper that no longer
    ...    matches would otherwise leave a test that passes against the defect it exists for.
    ${held}=    Evaluate JavaScript    ${None}    () => window.__ogiHeld
    Should Be Equal As Integers    ${held}    1
    ...    msg=no settings write was caught, so nothing was typed during one

Release The Held Save
    Evaluate JavaScript    ${None}
    ...    () => {
    ...    if (window.__ogiRelease) {
    ...    const go = window.__ogiRelease;
    ...    window.__ogiRelease = null;
    ...    go();
    ...    }
    ...    }

Let Go Of Any Held Save
    [Documentation]    Teardown. A failure before the release would otherwise leave a request
    ...    hanging and `window.fetch` wrapped under every test that runs after this one.
    Run Keyword And Ignore Error    Release The Held Save
    Run Keyword And Ignore Error    Evaluate JavaScript    ${None}
    ...    () => { if (window.__ogiRestore) { window.__ogiRestore(); } }

Restore The Default Backup Folder
    [Documentation]    These tests leave a folder of their own in the file, and the suite shares
    ...    one running application. Put it back through the button that exists for it, so a later
    ...    test reads the state a first start would have.
    Click    button >> text="Use the default folder"
    Fill Text    input[data-testid="settings-backup-keep"]    10
    Click    button[data-testid="settings-backup-save"]
    Wait For Elements State    [data-testid="settings-backup-saved"]    visible    10s
    ...    message=the default folder was not restored, so a later test starts from this one
