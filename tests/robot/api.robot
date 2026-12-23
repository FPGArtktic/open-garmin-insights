*** Settings ***
Documentation       The HTTP API: what it answers and the shape of what it answers.
...                 The backend returns codes and data, never a translated sentence.

Library             OgiApp
Library             OgiKeyring
Library             Collections
Library             OperatingSystem

Test Setup          Start Application
Test Teardown       Stop Application


*** Test Cases ***
Health Reports A Ready Database
    [Documentation]    The CI smoke test asserts on exactly this endpoint.
    [Tags]    smoke    api
    ${body}=    Get Json    /api/health
    Should Be Equal    ${body}[status]    ok
    Should Be True    ${body}[database_ready]
    Should Be True    ${body}[schema_version] > 0
    Should Not Be True    ${body}[offline]

Quit Refuses Where There Is No Server To Stop
    [Documentation]    An application built for a test client has no server. Answering "quitting"
    ...    there would be a claim nothing backs, so it refuses with a code the interface says
    ...    in words. The real stop is `startup.robot`'s, on a real process.
    [Tags]    api    quit
    ${answer}=    Post Json    /api/quit    ${{ {} }}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    quit_unavailable

Open Folder Opens The Backup And Export Folders, By Name
    [Documentation]    The file manager is replaced, so the suite only sees which folder the
    ...    application would have shown. The answer names it too, so the page can say which.
    [Tags]    api    folders
    FOR    ${which}    IN    backups    exports
        ${expected}=    The Folder The Application Writes    ${which}
        ${answer}=    Open A Folder    ${which}
        Should Be Equal As Integers    ${answer}[status]    200
        Should Be Equal    ${answer}[body][path]    ${expected}
        Should Be Equal    ${answer}[handed]    ${{ [$expected] }}
    END

Open Folder Takes A Name, Never A Path
    [Documentation]    A loopback server that opened whatever path it was handed would still let
    ...    any page in the browser make this computer open things. Only the two names work.
    [Tags]    api    folders
    ${answer}=    Open A Folder    documents
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    unknown_folder
    Should Be Empty    ${answer}[handed]
    ${answer}=    Open A Folder    ..%2F..%2Fetc
    Should Be Empty    ${answer}[handed]
    Should Be True    ${answer}[status] >= 400

A System With No File Manager Is Told So
    [Tags]    api    folders
    ${answer}=    Open A Folder    exports    opener=missing
    Should Be Equal As Integers    ${answer}[status]    503
    Should Be Equal    ${answer}[body][code]    folder_open_unavailable

Meta Tells The Frontend Where Everything Is
    [Tags]    smoke    api
    ${body}=    Get Json    /api/meta
    Should Be Equal    ${body}[language]    en
    Lists Should Be Equal    ${body}[languages]    ${{ ["en", "pl"] }}
    Should Contain    ${body}[mcp_endpoint]    /mcp
    Should Start With    ${body}[mcp_endpoint]    http://127.0.0.1:
    Should Not Be Empty    ${body}[documents_dir]
    Should Not Be Empty    ${body}[backup_dir]

Settings Can Be Read And Changed
    [Documentation]    The UI sends only the fields that changed.
    [Tags]    smoke    api    settings
    ${before}=    Get Json    /api/settings
    Should Be Equal    ${before}[language]    en
    ${response}=    Put Json    /api/settings    ${{ {"language": "pl", "sync_interval_hours": 12} }}
    Should Be Equal As Integers    ${response}[status]    200
    Should Be Equal    ${response}[body][language]    pl
    Should Be Equal As Integers    ${response}[body][sync_interval_hours]    12
    ${after}=    Get Json    /api/settings
    Should Be Equal    ${after}[language]    pl    msg=The change was not applied to the running app

Turning Offline Mode On Is Visible Straight Away
    [Tags]    smoke    api    offline
    ${response}=    Put Json    /api/settings    ${{ {"offline": True} }}
    Should Be Equal As Integers    ${response}[status]    200
    ${health}=    Get Json    /api/health
    Should Be True    ${health}[offline]    msg=Offline mode did not reach the running application

An Out Of Range Setting Is Refused
    [Documentation]    Validation lives in the contract, so a bad value never reaches the file.
    [Tags]    api    settings
    ${response}=    Put Json    /api/settings    ${{ {"sync_interval_hours": 0} }}
    Should Be Equal As Integers    ${response}[status]    422
    ${settings}=    Get Json    /api/settings
    Should Be Equal As Integers    ${settings}[sync_interval_hours]    6

A Backup Folder That Cannot Hold Backups Is Refused Before It Is Saved
    [Documentation]    The field was a bare string that took whatever it was given, and the
    ...    things it took were measured against a running application rather than imagined.
    ...
    ...    A **relative** path is an error nowhere in the operating system: it resolves against
    ...    the folder the application happened to be started from. `relative/path` wrote a real
    ...    backup into a git checkout. Where a packaged application starts is not something a
    ...    user chooses, so the backup would land somewhere nobody could find it.
    ...
    ...    An existing **file** is not a folder, and it reached `mkdir`: the `FileExistsError`
    ...    came back as `500 Internal Server Error` from a request to set where backups go,
    ...    which is the one answer an API is never allowed to give.
    ...
    ...    A path **under** a file cannot be created at all, and that is the third code: the
    ...    folder is neither there nor makeable, which is what `destination_unwritable` says.
    [Tags]    smoke    api    settings
    ${before}=    Get Json    /api/settings
    ${a_file}=    Set Variable    ${TEMPDIR}/ogi-not-a-folder.txt
    Create File    ${a_file}    not a folder

    ${refusals}=    Create Dictionary
    ...    relative/path=path_not_absolute
    ...    ${a_file}=path_not_a_folder
    ...    ${a_file}${/}under-a-file=destination_unwritable
    FOR    ${folder}    ${code}    IN    &{refusals}
        ${response}=    Put Json    /api/settings    ${{ {"backup_dir": $folder} }}
        Should Be Equal As Integers    ${response}[status]    400
        ...    msg=${folder} was answered with ${response}[status], not a refusal
        Should Be Equal    ${response}[body][code]    ${code}
        ...    msg=${folder} was refused as ${response}[body][code] rather than ${code}
    END

    ${after}=    Get Json    /api/settings
    Should Be Equal    ${after}[backup_dir]    ${before}[backup_dir]
    ...    msg=a refused folder was saved anyway
    [Teardown]    Run Keywords    Remove File    ${a_file}    AND    Stop Application

A Backup Folder That Can Hold Backups Is Accepted And Nothing Is Left In It
    [Documentation]    The other side of the refusal. Writability is established by writing,
    ...    which is the only way to establish it, so the test that proves the folder is accepted
    ...    also proves the probe file does not survive: a stray dotfile in the folder the user
    ...    chose would be this application littering where it asked them to keep their backups.
    [Tags]    api    settings
    ${folder}=    Set Variable    ${TEMPDIR}${/}ogi-backup-target
    Remove Directory    ${folder}    recursive=True
    ${response}=    Put Json    /api/settings    ${{ {"backup_dir": $folder} }}
    Should Be Equal As Integers    ${response}[status]    200
    Should Be Equal    ${response}[body][backup_dir]    ${folder}
    Directory Should Exist    ${folder}
    ...    msg=the folder was accepted but never created, so the first backup would fail
    ${left}=    List Directory    ${folder}
    Should Be Empty    ${left}
    ...    msg=the writability check left ${left} behind in the folder the user chose
    [Teardown]    Run Keywords    Remove Directory    ${folder}    recursive=True
    ...    AND    Stop Application

The Endpoint Is Asked What It Serves, And Only Its Identifiers Are Relied On
    [Documentation]    Nobody should have to type a model identifier, so Settings asks the
    ...    endpoint. What may be assumed of the answer was measured against two running runtimes:
    ...
    ...    **Only `id` is always there.** One returned `{id, object, created, owned_by}` and
    ...    nothing else; the other added `name`, `description` and a `status`. So both shapes are
    ...    answered here, and the sparse one must come back as two usable models rather than as a
    ...    list of blanks.
    ...
    ...    **A model may be listed but not loaded.** One runtime reported `status: unloaded`, and
    ...    choosing such a model makes the first request read gigabytes from disk. That is carried
    ...    through as three values -- loaded, not loaded, and an endpoint that did not say --
    ...    because collapsing the third would have the screen state something nobody measured.
    [Tags]    smoke    api    settings
    Serve A Model Endpoint    ollama
    ${sparse}=    Post Json    /api/llm/models    ${{ {"base_url": "http://127.0.0.1:11434"} }}
    Should Be Equal As Integers    ${sparse}[status]    200
    ${ids}=    Evaluate    [m["id"] for m in $sparse["body"]["models"]]
    Lists Should Be Equal    ${ids}    ${{ ["gemma3:4b", "qwen2.5:7b"] }}
    ...    msg=the sparse answer did not come back as two usable models
    Should Be Equal    ${sparse}[body][models][0][loaded]    ${None}
    ...    msg=an endpoint that said nothing about loading was reported as though it had

    ${asked}=    What The Endpoint Was Asked
    Should Be Equal    ${asked}[0]    http://127.0.0.1:11434/v1/models
    ...    msg=the address asked was ${asked}[0]

    Serve A Model Endpoint    llama_swap
    ${rich}=    Post Json    /api/llm/models    ${{ {"base_url": "http://127.0.0.1:8080/v1"} }}
    Should Be Equal As Integers    ${rich}[status]    200
    Should Be Equal    ${rich}[body][models][0][name]    Bielik 4.5B v3 Instruct
    Should Be True    ${rich}[body][models][0][loaded]
    Should Not Be True    ${rich}[body][models][1][loaded]
    ...    msg=a model the endpoint called unloaded was reported as ready
    Should Not Be True    ${rich}[body][measured]
    ...    msg=a model was reported as measured, and none of them has been

    # The OpenAI-compatible root is what the other setting is usually written as, so appending
    # blindly would ask for /v1/v1/models and the endpoint would answer 404 -- reported, correctly
    # and uselessly, as "not an OpenAI-compatible endpoint".
    ${asked}=    What The Endpoint Was Asked
    Should Be Equal    ${asked}[0]    http://127.0.0.1:8080/v1/models
    ...    msg=an address already ending in /v1 was asked for ${asked}[0]

A Model Endpoint That Cannot Be Asked Says Which Way It Failed
    [Documentation]    "Something went wrong" is the one answer this is not allowed to give: the
    ...    six failures are fixed by six different things, and the user is the only one who can
    ...    do any of them.
    [Tags]    smoke    api    settings
    ${none}=    Post Json    /api/llm/models    ${{ {"base_url": ""} }}
    Should Be Equal As Integers    ${none}[status]    502
    Should Be Equal    ${none}[body][code]    llm_no_endpoint

    ${refusals}=    Create Dictionary
    ...    refused=llm_refused
    ...    slow=llm_timed_out
    ...    html=llm_not_compatible
    ...    not_a_model_list=llm_not_compatible
    FOR    ${shape}    ${code}    IN    &{refusals}
        Serve A Model Endpoint    ${shape}
        ${response}=    Post Json    /api/llm/models    ${{ {"base_url": "http://127.0.0.1:1"} }}
        Should Be Equal As Integers    ${response}[status]    502
        Should Be Equal    ${response}[body][code]    ${code}
        ...    msg=${shape} was reported as ${response}[body][code] rather than ${code}
    END

    Serve A Model Endpoint    ollama    status=404
    ${missing}=    Post Json    /api/llm/models    ${{ {"base_url": "http://127.0.0.1:1"} }}
    Should Be Equal    ${missing}[body][code]    llm_not_compatible
    ...    msg=an endpoint answering 404 was not reported as incompatible

Offline Mode Refuses An Endpoint It Could Never Reach, At The Moment It Is Saved
    [Documentation]    Asking used to be the only thing that judged whether an address is on this
    ...    computer, and asking no longer saves -- so without this, offline mode stored
    ...    `https://api.example.com/v1` and answered 200, under a hint that says the address has
    ...    to be on this computer. Measured before it was refused.
    ...
    ...    The judgement is `http.py`'s own `is_loopback_host`, on the normalised URL, so saving
    ...    and asking agree and a schemeless address still has a host to judge.
    [Tags]    smoke    api    settings    offline
    [Setup]    Start Application    offline=${True}
    FOR    ${raw}    IN    https://api.example.com/v1    http://192.168.1.50:11434
        ${response}=    Put Json    /api/settings    ${{ {"llm_base_url": $raw} }}
        Should Be Equal As Integers    ${response}[status]    400
        ...    msg=offline mode stored ${raw}, which it could never reach
        Should Be Equal    ${response}[body][code]    llm_offline_blocked
        ...    msg=${raw} was refused as ${response}[body][code] rather than llm_offline_blocked
    END

    # A model on this computer is the whole point of offline mode, with or without a scheme.
    FOR    ${raw}    IN    127.0.0.1:11434    http://localhost:8080/v1
        ${response}=    Put Json    /api/settings    ${{ {"llm_base_url": $raw} }}
        Should Be Equal As Integers    ${response}[status]    200
        ...    msg=offline mode refused ${raw}, which is on this computer
    END

    # And leaving offline mode in the same breath as naming a remote endpoint is coherent.
    ${both}=    Put Json    /api/settings    ${{ {"offline": False, "llm_base_url": "https://api.example.com/v1"} }}
    Should Be Equal As Integers    ${both}[status]    200
    ...    msg=turning offline off and naming a remote endpoint at once was refused

An Endpoint Address Is Judged Before It Is Stored, Not Only Before It Is Asked
    [Documentation]    The settings endpoint takes the address through a different door from
    ...    discovery, and that door is the one a model named by hand goes through: naming a model
    ...    by hand is for a runtime that will not answer `/v1/models`, so nothing ever asks the
    ...    address and nothing would ever judge it. A field that took any string would store
    ...    whatever was typed and the mistake would surface where it cannot be explained.
    ...
    ...    The judgement is `models_url`'s, so an address refused when it is saved is refused
    ...    when it is asked, with the same code and so the same sentence on screen.
    [Tags]    smoke    api    settings
    FOR    ${raw}    IN    not an address at all    ftp://127.0.0.1    http://127.0.0.1:abc
        ${response}=    Put Json    /api/settings    ${{ {"llm_base_url": $raw} }}
        Should Be Equal As Integers    ${response}[status]    400
        ...    msg=${raw} was stored as a model endpoint, answered ${response}[status]
        Should Be Equal    ${response}[body][code]    llm_not_an_address
        ...    msg=${raw} was refused as ${response}[body][code] rather than llm_not_an_address
    END

    # And the ones that are addresses, including the common form with no scheme.
    FOR    ${raw}    IN    127.0.0.1:11434    http://127.0.0.1:11434    ${EMPTY}
        ${response}=    Put Json    /api/settings    ${{ {"llm_base_url": $raw} }}
        Should Be Equal As Integers    ${response}[status]    200
        ...    msg=${raw} was refused as a model endpoint, answered ${response}[status]
        Should Be Equal    ${response}[body][llm_base_url]    ${raw}
        ...    msg=${raw} was stored as ${response}[body][llm_base_url]
    END

Something That Is Not An Address Says So, And A Bare Loopback Address Is One
    [Documentation]    Both halves were measured by sending real nonsense through the endpoint
    ...    rather than imagined. `httpx.InvalidURL` is not an `httpx.HTTPError`, so it escaped
    ...    every `except` in discovery and came back as HTTP 500 -- a crash report, for a typing
    ...    mistake the user can fix in a second.
    ...
    ...    The other half is the opposite mistake. An address is commonly written without a
    ...    scheme -- `127.0.0.1:11434` -- and that parses with an empty host, so offline mode
    ...    answered `llm_offline_blocked`: it told someone who had typed a loopback address to
    ...    use a loopback address. The scheme is assumed instead, which is also what a browser
    ...    does with the same text.
    [Tags]    smoke    api    settings
    @{nonsense}=    Create List
    ...    http://127.0.0.1:abc
    ...    http://[::1
    ...    ftp://127.0.0.1
    ...    not an address at all
    ...    http://
    FOR    ${raw}    IN    @{nonsense}
        ${response}=    Post Json    /api/llm/models    ${{ {"base_url": $raw} }}
        Should Be Equal As Integers    ${response}[status]    502
        ...    msg=${raw} was answered with ${response}[status], and 500 is a crash, not an answer
        Should Be Equal    ${response}[body][code]    llm_not_an_address
        ...    msg=${raw} was reported as ${response}[body][code] rather than llm_not_an_address
    END

    Serve A Model Endpoint    ollama
    FOR    ${raw}    IN    127.0.0.1:11434    localhost:11434
        ${response}=    Post Json    /api/llm/models    ${{ {"base_url": $raw} }}
        Should Be Equal As Integers    ${response}[status]    200
        ...    msg=${raw} was refused, though it is how an address is commonly written
        Should Start With    ${response}[body][endpoint]    http://${raw}
        ...    msg=${raw} was asked at ${response}[body][endpoint], which is a different computer
    END

Discovery Is Allowed Offline On This Computer And Refused Anywhere Else
    [Documentation]    Offline mode means zero outbound connections, and a model on a loopback
    ...    address is not an outbound connection: a local runtime is the whole point of offline
    ...    mode, so the one place in this application allowed to speak while offline is this one.
    ...
    ...    The refusal has its own code because it is fixed by a different thing from every other
    ...    failure here: not by starting a runtime, but by using a loopback address or turning
    ...    offline mode off.
    [Tags]    smoke    api    settings    offline
    [Setup]    Start Application    offline=${True}
    Serve A Model Endpoint    ollama
    ${local}=    Post Json    /api/llm/models    ${{ {"base_url": "http://127.0.0.1:11434"} }}
    Should Be Equal As Integers    ${local}[status]    200
    ...    msg=a model on this computer was refused in offline mode

    ${bare}=    Post Json    /api/llm/models    ${{ {"base_url": "127.0.0.1:11434"} }}
    Should Be Equal As Integers    ${bare}[status]    200
    ...    msg=a loopback address with no scheme was refused in the one mode where that answer is least true

    ${remote}=    Post Json    /api/llm/models    ${{ {"base_url": "https://api.example.com/v1"} }}
    Should Be Equal As Integers    ${remote}[status]    502
    Should Be Equal    ${remote}[body][code]    llm_offline_blocked
    ...    msg=offline mode let a request leave this computer, or did not say why it did not
    ${asked}=    What The Endpoint Was Asked
    Should Be Equal As Integers    ${{ len($asked) }}    2
    ...    msg=the two loopback addresses should be the only requests made: ${asked}
    Should Not Contain Match    ${asked}    *example.com*
    ...    msg=offline mode let a request reach another computer: ${asked}

Every Code Model Discovery Can Fail With Is Declared
    [Documentation]    `DISCOVERY_CODES` is what the sentence-parity test reads, because these
    ...    codes reach `detail=` through a variable and a search of the source cannot see them.
    ...    A list kept by hand goes stale exactly when it matters, so it is checked from the other
    ...    side: every code raised in the source must be in the declaration.
    [Tags]    smoke    api    settings    i18n
    ${raised}=    Discovery Codes In The Source
    ${declared}=    Discovery Codes Declared
    Lists Should Be Equal    ${raised}    ${declared}
    ...    msg=the codes raised in llm/discovery.py and the ones it declares have drifted apart

An Unknown Setting Is Ignored Rather Than Stored
    [Tags]    api    settings
    ${response}=    Put Json    /api/settings    ${{ {"nonsense": "value"} }}
    Should Be Equal As Integers    ${response}[status]    200
    ${settings}=    Get Json    /api/settings
    Dictionary Should Not Contain Key    ${settings}    nonsense

An Unknown API Path Answers With A Code, Not A Sentence
    [Documentation]    Translated wording belongs to the frontend; the backend returns codes.
    [Tags]    smoke    api    i18n
    ${response}=    Get Response    /api/does-not-exist
    Should Be Equal As Integers    ${response}[status]    404
    Should Be Equal    ${response}[body][code]    not_found
    Dictionary Should Not Contain Key    ${response}[body]    detail_message

Every Error Code The Backend Can Return Has A Sentence In Both Languages
    [Documentation]    Comparing en.json with pl.json cannot find this. A code missing from both
    ...    is missing from neither relative to the other, so key parity passes and the user is
    ...    shown the literal key: t() returns the key when it finds nothing. The codes are read
    ...    from the backend's own source, which is the only side that knows them all.
    [Tags]    smoke    api    i18n
    ${codes}=    Error Codes The Backend Can Return
    Should Be True    len($codes) > 25    msg=The codes were not found in the source at all
    ${missing_en}=    Error Codes Without A Sentence    en
    Should Be Empty    ${missing_en}    msg=English has no sentence for: ${missing_en}
    ${missing_pl}=    Error Codes Without A Sentence    pl
    Should Be Empty    ${missing_pl}    msg=Polish has no sentence for: ${missing_pl}

Every Reason The Importer Can Give Is One The Interface Can Say
    [Documentation]    `import_log.detail` holds two different things: a code this application
    ...    chose, and the words of a library that failed. Only the first is translated, and the
    ...    interface decides which is which by checking the code against a list of its own. Two
    ...    lists in two languages' worth of files drift apart silently -- a sixth code added to
    ...    the importer would reach a Polish screen in English, which is exactly how this was
    ...    found -- so both are read from their own source and compared here.
    [Tags]    smoke    api    import    i18n
    ${written}=    Import Reason Codes In The Source
    Should Be True    len($written) >= 5    msg=no reason codes were found in the importer at all
    ${known}=    Import Reason Codes The Interface Translates
    Lists Should Be Equal    ${written}    ${known}
    ...    msg=the importer writes ${written} but the interface translates ${known}
    ${missing_en}=    Import Reasons Without A Sentence    en
    Should Be Empty    ${missing_en}    msg=English has no sentence for: ${missing_en}
    ${missing_pl}=    Import Reasons Without A Sentence    pl
    Should Be Empty    ${missing_pl}    msg=Polish has no sentence for: ${missing_pl}

Every Reason A Catalogue Row Is Skipped Is Counted, Shown And Said
    [Documentation]    The same drift as the file importer's reasons, in three places this
    ...    time: the SQL that decides, the tuple the tally is built from, and the list the panel
    ...    prints a line for. Read from each source, so a reason added to one alone fails here.
    [Tags]    smoke    api    catalogue    i18n
    ${reasons}=    Catalogue Refusal Reasons
    Should Be True    len($reasons['declared']) >= 4    msg=no reasons were found at all
    Lists Should Be Equal    ${reasons}[written]    ${reasons}[declared]
    Lists Should Be Equal    ${reasons}[shown]    ${reasons}[declared]
    ${missing_en}=    Catalogue Reasons Without A Sentence    en
    Should Be Empty    ${missing_en}    msg=English has no sentence for: ${missing_en}
    ${missing_pl}=    Catalogue Reasons Without A Sentence    pl
    Should Be Empty    ${missing_pl}    msg=Polish has no sentence for: ${missing_pl}

Two Different Failures Do Not Read As One Sentence
    [Documentation]    A wrong password and a damaged file send a user to different places.
    ...    One wording for both would send them to the wrong one.
    [Tags]    api    i18n
    ${repeated_en}=    Sentences That Repeat Another    en
    Should Be Empty    ${repeated_en}    msg=These English errors share a sentence: ${repeated_en}
    ${repeated_pl}=    Sentences That Repeat Another    pl
    Should Be Empty    ${repeated_pl}    msg=These Polish errors share a sentence: ${repeated_pl}

Meal Slots Are Served In Display Order
    [Tags]    smoke    api    nutrition
    ${slots}=    Get Json    /api/meal-slots
    Length Should Be    ${slots}    6
    ${positions}=    Evaluate    [s["position"] for s in $slots]
    ${sorted}=    Evaluate    sorted($positions)
    Lists Should Be Equal    ${positions}    ${sorted}

The API Documents Itself
    [Tags]    api
    ${paths}=    Get Openapi Paths
    Should Contain    ${paths}    /api/health
    Should Contain    ${paths}    /api/meta
    Should Contain    ${paths}    /api/settings

A Busy Port Makes The Application Choose The Next One
    [Documentation]    Hard constraint: if the default port is busy, pick the next free one.
    [Tags]    smoke    startup
    ${result}=    Occupy Port And Find Next    8899
    Should Be True    ${result}[chosen] > ${result}[held]
    ...    msg=A busy port was offered anyway

A Page Path Is Served By The Single Page Application
    [Documentation]    Once the frontend is built, an unknown page path returns the application
    ...    shell so a deep link and the browser back button work; the client router
    ...    then shows its own not-found state. An unknown /api path must NOT behave
    ...    this way, which the previous test covers.
    [Tags]    smoke    api
    ${status}=    Get Status Code    /not-a-page
    Should Be True    ${status} in (200, 404)
    ...    msg=A page path should be the application shell (200) or, before the frontend is built, 404

An Unknown API Path Never Returns A Web Page
    [Documentation]    The frontend fallback must not swallow /api. A client asking for JSON that
    ...    receives HTML with a 200 has no way to tell that it went wrong.
    [Tags]    smoke    api
    ${response}=    Get Response    /api/typo/here
    Should Be Equal As Integers    ${response}[status]    404
    Should Be Equal    ${response}[body][code]    not_found

Nothing Served To The Browser Points At A CDN
    [Documentation]    Nothing may be loaded from a CDN. FastAPI's interactive documentation
    ...    page loads Swagger from cdn.jsdelivr.net, and because that is the browser's own
    ...    request the offline guard in http.py cannot stop it: an offline user opening the
    ...    page would still reach the internet. So the page is disabled, and this test watches
    ...    everything the application serves as HTML.
    [Tags]    smoke    offline
    FOR    ${path}    IN    /    /api/docs    /api/redoc    /index.html
        ${urls}=    Find External Urls In    ${path}
        Should Be Empty    ${urls}    ${path} serves a link to somewhere outside the machine: ${urls}
    END

The Interactive Documentation Page Is Not Served
    [Documentation]    It cannot be served without a CDN, so it is not served at all. The
    ...    schema itself is local and stays available.
    [Tags]    smoke
    ${status}=    Get Status Code    /api/docs
    Should Be Equal As Integers    ${status}    404
    ${schema}=    Get Status Code    /api/openapi.json
    Should Be Equal As Integers    ${schema}    200

The Export Endpoint Lists Every Table And Where The File Would Land
    [Documentation]    The Data screen needs both before it can offer anything, and the folder
    ...    comes from the application's configuration, never from the request.
    [Tags]    smoke    api    export
    ${body}=    Get Json    /api/export
    ${count}=    Get Length    ${body}[tables]
    Should Be True    ${count} >= 18    only ${count} tables were offered
    Should Contain    ${body}[directory]    exports

An Export Is Refused Until The Warning Has Been Acknowledged
    [Documentation]    The file is unencrypted and holds every GPS position in the database.
    ...    The rule lives in the contract, not only in a dialog, because anything may call this.
    [Tags]    smoke    api    export
    ${before}=    Files In The Exports Folder
    ${payload}=    Create Dictionary    format=csv
    ${response}=    Post Json    /api/export    ${payload}
    Should Be Equal As Integers    ${response}[status]    400
    Should Be Equal    ${response}[body][code]    not_acknowledged
    ${after}=    Files In The Exports Folder
    # Compared against itself, not against an empty folder: the folder is a fixed path under
    # Robot's temporary directory, so an archive another run wrote is still sitting there and
    # "empty" would fail for a reason that has nothing to do with this endpoint.
    Lists Should Be Equal    ${before}    ${after}
    ...    msg=a refused export still wrote a file

An Acknowledged Export Writes One Archive Into The Exports Folder
    [Documentation]    And answers with the name, so the screen can say where the file landed.
    [Tags]    smoke    api    export
    ${payload}=    Create Dictionary    format=csv    acknowledged=${True}
    ${response}=    Post Json    /api/export    ${payload}
    Should Be Equal As Integers    ${response}[status]    200
    ${name}=    Set Variable    ${response}[body][filename]
    Should End With    ${name}    .zip
    ${files}=    Files In The Exports Folder
    List Should Contain Value    ${files}    ${name}
    Should Be Equal    ${response}[body][format]    csv

An Export Of A Table That Does Not Exist Says So By Name
    [Documentation]    Its own code, not a bare "bad request": the screen has to say which.
    [Tags]    smoke    api    export
    ${tables}=    Create List    no_such_table
    ${payload}=    Create Dictionary    format=csv    tables=${tables}    acknowledged=${True}
    ${response}=    Post Json    /api/export    ${payload}
    Should Be Equal As Integers    ${response}[status]    400
    Should Be Equal    ${response}[body][code]    no_such_table

A Rejected Body Is Never Echoed, In The Answer Or In The Log
    [Documentation]    A pydantic error carries `input`, and for a missing field that `input` is
    ...    the *whole body*. Both `/api/backup/inspect` and `/api/backup/restore` take a password
    ...    beside a required `filename`, so a request that forgot the filename wrote the backup
    ...    password into the log in clear. The answer was already safe -- the handler replaces
    ...    pydantic's `detail` with a code -- but the same handler logged `exc.errors()` whole.
    ...
    ...    The log is not the lesser half. Secrets never reach the logs is a hard rule, and on
    ...    Windows the log file is the only place a user can read anything, because that build
    ...    has no console window.
    ...
    ...    Every shape is checked, because each fills `input` differently: a missing field puts
    ...    the whole body there, a wrong type puts the value on its own, and a body that is not
    ...    an object puts the body there. A later field gaining `min_length` would put the value
    ...    there too, which is why no password field carries one.
    [Tags]    smoke    api    security
    [Setup]    Run Keywords    Start Application    AND    Start Recording The Logs
    [Teardown]    Run Keywords    Stop Recording The Logs    AND    Stop Application
    ${secret}=    Set Variable    correct-horse-battery-staple

    ${missing}=    Create Dictionary    password=${secret}
    ${a}=    Post Anything    /api/backup/inspect    ${missing}
    ${restoring}=    Create Dictionary    password=${secret}    acknowledged=${True}
    ${b}=    Post Anything    /api/backup/restore    ${restoring}
    ${typed}=    Create Dictionary    password=${12345678}    acknowledged=${True}
    ${c}=    Post Anything    /api/backup    ${typed}
    ${d}=    Post Anything    /api/backup/inspect    ${secret}
    ${e}=    Post Anything    /api/backup/restore    ${{ [$secret] }}

    FOR    ${answer}    IN    ${a}    ${b}    ${c}    ${d}    ${e}
        Should Be Equal As Integers    ${answer}[status_code]    422
        ...    msg=a body that does not fit the schema was not refused with 422
        Should Not Contain    ${answer}[text]    ${secret}
        ...    msg=the answer echoed the password back to the client
        Should Be Equal    ${answer}[text]    {"code":"invalid"}
        ...    msg=the answer is not the API error shape, so it may carry pydantic's own detail
    END

    ${echoed}=    The Recorded Logs Mention    ${secret}
    Should Not Be True    ${echoed}
    ...    msg=the password reached the log, where hard constraint 7 says no secret may go
    ${typed_echo}=    The Recorded Logs Mention    12345678
    Should Not Be True    ${typed_echo}
    ...    msg=a value rejected only for its type still reached the log
    ${said}=    The Recorded Logs Mention    body.filename
    Should Be True    ${said}
    ...    msg=nothing was logged about the refusal, so a developer cannot see what was wrong

Every Code The Backend Can Return Has A Sentence, Including The Ones No Search Finds
    [Documentation]    Comparing the two translation files with each other cannot find a code
    ...    missing from both, so the codes are read from the backend. But reading them from the
    ...    *source* misses any code that reaches `detail=` through a variable, and the password
    ...    endpoints hand it one: `keyring_locked`, `keyring_unavailable` and `password_too_short`
    ...    all arrive that way. The schedule is worse -- it assigns through a fallback, so
    ...    `no_password` appeared nowhere a search could see.
    ...
    ...    So the schedule declares its codes and this reads the declaration. A hand-kept list is
    ...    the very thing this suite warns against, which is why the second half checks it from
    ...    the other side: every literal in the source must be in the declaration.
    [Tags]    smoke    api    i18n
    ${declared}=    Schedule Status Codes Declared
    ${literals}=    Schedule Status Codes In The Source
    FOR    ${code}    IN    @{literals}
        Should Contain    ${declared}    ${code}
        ...    msg=the schedule can report a code it does not declare, so nothing checks it has a sentence
    END
    FOR    ${language}    IN    en    pl
        ${missing}=    Error Codes Without A Sentence    ${language}
        Should Be Empty    ${missing}
        ...    msg=the backend can return a code this language has no sentence for, so the user is shown the key
        ${repeated}=    Sentences That Repeat Another    ${language}
        Should Be Empty    ${repeated}
        ...    msg=two different failures read as one sentence, so the user cannot tell them apart
    END

Every State The Backup Schedule Can Be In Has A Sentence In Both Languages
    [Documentation]    The codes above say what went wrong; the state says what the schedule *is*,
    ...    and the Data screen shows it in place of a figure. A state with no sentence is shown as
    ...    the literal key, because `t()` returns the key when it finds nothing -- so the failure
    ...    looks the same in both languages and key parity, which only compares the two files with
    ...    each other, passes while both are wrong.
    ...
    ...    Read from `ScheduleState` rather than from a list here, so adding a state fails this
    ...    test instead of quietly reaching the screen untranslated.
    [Tags]    smoke    api    i18n
    FOR    ${language}    IN    en    pl
        ${missing}=    Schedule States Without A Sentence    ${language}
        Should Be Empty    ${missing}
        ...    msg=the Data screen would show these schedule states as a raw key in ${language}
    END

The Minimum Password Length Is The Same On Both Sides
    [Documentation]    `password.ts` keeps its own copy of the minimum rather than asking the
    ...    server for it, so that a password field can say "at least 12 characters" before any
    ...    request has been answered. The cost of that choice is that the two can drift, and the
    ...    way it shows up is a field that accepts a password the server then refuses with
    ...    `password_too_short` -- which reads, to the user, as the application contradicting
    ...    itself. So the copy is compared with `crypto.MIN_PASSWORD_LENGTH` here.
    [Tags]    smoke    api
    ${lengths}=    The Two Minimum Password Lengths
    Should Be Equal As Integers    ${lengths}[frontend]    ${lengths}[backend]
    ...    msg=the interface and the file format disagree about how long a backup password must be

The Import History Is Empty Before Anything Is Uploaded
    [Tags]    smoke    api    import
    ${body}=    Get Json    /api/activities/imports
    Should Be Empty    ${body}[entries]
    Should Be Equal As Integers    ${body}[total]    0
    Should Be Equal As Integers    ${body}[imported]    0
    Should Be Equal As Integers    ${body}[errors]    0

Uploading Reports Every File Separately
    [Documentation]    The per-file answer is the point: a batch where one file is a duplicate
    ...    and another is not must report both rather than one verdict for the batch.
    [Tags]    api    import
    ${answer}=    Upload Activity Files    first.fit    second.fit
    Should Be Equal As Integers    ${answer}[status]    200
    ${report}=    Set Variable    ${answer}[body]
    Length Should Be    ${report}[files]    2
    Should Be Equal As Integers    ${report}[imported]    2
    Should Be Equal As Integers    ${report}[duplicates]    0
    ${names}=    Evaluate    [f["filename"] for f in $report["files"]]
    Lists Should Be Equal    ${names}    ${{ ["first.fit", "second.fit"] }}
    ${results}=    Evaluate    sorted({f["result"] for f in $report["files"]})
    Lists Should Be Equal    ${results}    ${{ ["imported"] }}

The Same File Twice Is A Duplicate, Not A Second Activity
    [Documentation]    Re-uploading is a no-op by design, and it is how somebody recovers after
    ...    copying the same folder twice. It must be reported, not hidden and not counted as an
    ...    error.
    [Tags]    smoke    api    import
    ${answers}=    Upload One File Twice
    Should Be Equal As Integers    ${answers}[0][imported]    1
    Should Be Equal As Integers    ${answers}[1][imported]    0
    Should Be Equal As Integers    ${answers}[1][duplicates]    1
    Should Be Equal    ${answers}[1][files][0][result]    duplicate
    ${listed}=    Get Json    /api/activities
    Should Be Equal As Integers    ${listed}[total]    1
    ...    msg=the same file was stored twice

The History Remembers A Duplicate, Which Leaves No Activity Behind
    [Documentation]    An activity row exists only for a file that became one, so for every other
    ...    outcome the log is the only record there is.
    [Tags]    api    import
    Upload One File Twice
    ${body}=    Get Json    /api/activities/imports
    Should Be Equal As Integers    ${body}[total]    2
    Should Be Equal As Integers    ${body}[imported]    1
    Should Be Equal As Integers    ${body}[duplicates]    1
    Should Be Equal    ${body}[entries][0][result]    duplicate
    ...    msg=the history is not newest first

A ZIP Archive Is Unpacked And Its Contents Reported
    [Tags]    api    import
    ${answer}=    Upload Activity Files    export.zip
    Should Be Equal As Integers    ${answer}[body][imported]    1
    ${listed}=    Get Json    /api/activities
    Should Be Equal As Integers    ${listed}[total]    1

A Run Is Typed On Import, And The Athlete's Own Type Wins Until They Clear It
    [Documentation]    The list, the detail and the page of session types read one stored
    ...    answer. A run three seconds long is too short to compare with anything, which is a
    ...    real answer and is said as one; the athlete's type then wins over it and is marked as
    ...    theirs, with the rules' answer kept beside it.
    [Tags]    smoke    api    classify
    Upload Activity Files    run.fit
    ${listed}=    Get Json    /api/activities
    ${row}=    Set Variable    ${listed}[items][0]
    Should Be Equal    ${row}[session_type]    unclassified
    Should Not Be True    ${row}[session_type_overridden]
    ${detail}=    Get Json    /api/activities/${row}[activity_id]
    Should Be Equal    ${detail}[session_type][rule]    too_short
    Should Be Equal As Integers    ${detail}[session_type][window_days]    90
    ${set}=    Put Json    /api/activities/${row}[activity_id]/session-type    ${{ {"session_type": "race"} }}
    Should Be Equal As Integers    ${set}[status]    200
    Should Be Equal    ${set}[body][session_type]    race
    Should Be Equal    ${set}[body][rules_type]    unclassified
    Should Be Equal    ${set}[body][rule]    too_short
    ${listed}=    Get Json    /api/activities
    Should Be True    ${listed}[items][0][session_type_overridden]
    Should Be Equal    ${listed}[items][0][session_type]    race
    ${races}=    Get Json    /api/session-types?session_type=race
    Should Be Equal As Integers    ${races}[total]    1
    Should Be Equal As Integers    ${races}[counts][race]    1
    ${cleared}=    Put Json    /api/activities/${row}[activity_id]/session-type    ${{ {"session_type": None} }}
    Should Be Equal    ${cleared}[body][session_type]    unclassified
    Should Be Equal    ${cleared}[body][override_type]    ${None}

A Session Type That Cannot Be Set Is Refused With A Code
    [Tags]    api    classify
    Upload Activity Files    run.fit
    ${listed}=    Get Json    /api/activities
    ${id}=    Set Variable    ${listed}[items][0][activity_id]
    ${unknown}=    Put Json    /api/activities/${id}/session-type    ${{ {"session_type": "jogging"} }}
    Should Be Equal As Integers    ${unknown}[status]    400
    Should Be Equal    ${unknown}[body][code]    session_type_unknown
    ${missing}=    Put Json    /api/activities/nothing-here/session-type    ${{ {"session_type": "easy"} }}
    Should Be Equal As Integers    ${missing}[status]    404
    Should Be Equal    ${missing}[body][code]    activity_not_found
    ${filter}=    Get Response    /api/session-types?session_type=jogging
    Should Be Equal As Integers    ${filter}[status]    400

The Import History Is Not Read As An Activity Named "imports"
    [Documentation]    FastAPI matches routes in the order they are declared and a path parameter
    ...    matches any single segment, so `/api/activities/imports` declared below
    ...    `/api/activities/{activity_id}` is never reached: it becomes a request for an activity
    ...    called "imports" and fails inside a query instead of answering. This asserts the
    ...    declaration order, which is the only thing that keeps them apart.
    [Tags]    smoke    api    import
    # From the source file, not from the OpenAPI document: that one is sorted here, and sorted
    # paths put `imports` before `{activity_id}` whatever the declaration order, so the check
    # would have passed in both worlds.
    ${paths}=    Activity Routes In Source Order
    ${literal}=    Evaluate    $paths.index("/activities/imports")
    ${parameterised}=    Evaluate    $paths.index("/activities/{activity_id}")
    Should Be True    ${literal} < ${parameterised}
    ...    msg=/api/activities/imports is declared after the route that swallows it
    ${body}=    Get Json    /api/activities/imports
    Dictionary Should Contain Key    ${body}    entries
    ...    msg=the import history answered with something that is not an import history
