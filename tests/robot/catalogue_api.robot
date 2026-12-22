*** Settings ***
Documentation       The catalogue's HTTP endpoints, and the one stream every background job reports on.
...
...                 An import runs in a thread of its own and reports through
...                 `GET /api/jobs/events`, which is open only while a job runs. A 40-row file
...                 imports in milliseconds, so every test that needs an import to be *running* opens
...                 the application with a gate: the import stops after each slice until the test
...                 lets it go. See docs/adr/0019-background-jobs-and-the-progress-stream.md.

Library             OgiCatalogueApi
Library             Collections
Library             OperatingSystem

Test Setup          Open A Database With No Catalogue
Test Teardown       Close Everything

Force Tags          nutrition    catalogue    api


*** Test Cases ***
# -- nothing imported yet ----------------------------------------------------------------

An Empty Catalogue Says So, And There Is Nothing To Stream
    [Documentation]    With no job running the stream answers 204, which an `EventSource` takes
    ...    as the end. A stream that opened and closed at once would be reconnected to every few
    ...    seconds, which is polling by another name.
    [Tags]    smoke
    Open The Application
    ${status}=    Get Json    /api/catalogue
    Should Be Equal As Integers    ${status}[status]    200
    Should Be Equal As Integers    ${status}[body][products]    0
    Should Be Equal    ${status}[body][job]    ${None}
    ${stream}=    Get Json    /api/jobs/events
    Should Be Equal As Integers    ${stream}[status]    204

# -- sparing the user a typed path ---------------------------------------------------------

The Status Offers The Parquet Files In Downloads, Newest First
    [Documentation]    Typing an absolute path is the hardest part of this for the person the
    ...    application is written for, and a downloaded dump is almost always in Downloads. Only
    ...    `.parquet` files are offered, in either case, never a folder that happens to be named
    ...    like one, and no more than five: past that it is a search for the file manager.
    Open The Application
    A Downloads Folder Holding    a.parquet    notes.txt    b.PARQUET    folder.parquet/
    ...    c.parquet    d.parquet    e.parquet    f.parquet
    ${status}=    Get Json    /api/catalogue
    ${names}=    The File Names    ${status}[body][suggestions]
    ${expected}=    Create List    f.parquet    e.parquet    d.parquet    c.parquet    b.PARQUET
    Lists Should Be Equal    ${names}    ${expected}
    Should Be Equal    ${status}[body][last_file]    ${EMPTY}

A Missing Downloads Folder Is No Suggestions, Not An Error
    Open The Application
    ${folder}=    A Downloads Folder Holding
    Remove Directory    ${folder}
    ${status}=    Get Json    /api/catalogue
    Should Be Equal As Integers    ${status}[status]    200
    Should Be Empty    ${status}[body][suggestions]

The File Of An Accepted Import Is Remembered, A Refused One Is Not
    [Documentation]    Remembered once the file has passed the check, in the live settings and
    ...    on disk, so a newer download saved under the same name is one press away after a
    ...    restart. A path that turned out to be wrong is never offered again.
    Open The Application
    ${folder}=    A Folder
    ${refused}=    Start Importing    ${folder}
    Should Be Equal As Integers    ${refused}[status]    422
    ${status}=    Get Json    /api/catalogue
    Should Be Equal    ${status}[body][last_file]    ${EMPTY}
    ${dump}=    A Dump Of Every Case
    ${started}=    Start Importing    ${dump}
    Should Be Equal As Integers    ${started}[status]    202
    Wait For Every Job
    ${status}=    Get Json    /api/catalogue
    Should Be Equal    ${status}[body][last_file]    ${dump}
    ${saved}=    The Remembered Catalogue File
    Should Be Equal    ${saved}    ${dump}
    # Deleted since: no longer offered, so it cannot stand ahead of the download that replaced it.
    Remove File    ${dump}
    ${status}=    Get Json    /api/catalogue
    Should Be Equal    ${status}[body][last_file]    ${EMPTY}

# -- checking a file -----------------------------------------------------------------------

A File Is Checked From Its Footer Before Anything Is Read
    Open The Application
    ${dump}=    A Dump Of Every Case
    ${body}=    Create Dictionary    path=${dump}
    ${answer}=    Post Json    /api/catalogue/check    ${body}
    Should Be Equal As Integers    ${answer}[status]    200
    ${cases}=    The Case Names
    ${count}=    Get Length    ${cases}
    Should Be Equal As Integers    ${answer}[body][rows]    ${count}
    Should Be True    ${answer}[body][size_bytes] > 0

A Wrong Path Is Answered At Once And Starts Nothing
    [Documentation]    The file is checked inside the request that asks for the import, so a
    ...    mistyped path is an answer on screen and never an event on a stream nobody opened.
    [Tags]    smoke
    Open The Application
    ${folder}=    A Folder
    ${not_parquet}=    A File That Is Not Parquet
    FOR    ${path}    ${code}    IN
    ...    https://example.org/food.parquet    catalogue_path_not_local
    ...    ${folder}    catalogue_path_is_folder
    ...    ${not_parquet}    catalogue_file_unreadable
    ...    food.parquet    catalogue_path_relative
        ${answer}=    Start Importing    ${path}
        Should Be Equal As Integers    ${answer}[status]    422
        Should Be Equal    ${answer}[body][code]    ${code}
    END
    ${status}=    Get Json    /api/catalogue
    Should Be Equal    ${status}[body][job]    ${None}
    ${stream}=    Get Json    /api/jobs/events
    Should Be Equal As Integers    ${stream}[status]    204

# -- importing ---------------------------------------------------------------------------

An Import Reports Its Progress And Its Result On The Stream, Then The Stream Ends
    [Tags]    smoke
    Open The Application    chunk_rows=5    hold=${True}
    ${dump}=    A Dump Of Every Case
    ${started}=    Start Importing    ${dump}
    Should Be Equal As Integers    ${started}[status]    202
    Should Be Equal    ${started}[body][state]    running
    Should Be Equal    ${started}[body][kind]    catalogue_import
    ${cases}=    The Case Names
    ${count}=    Get Length    ${cases}
    Should Be Equal As Integers    ${started}[body][total]    ${count}
    ...    msg=the first answer did not say how many rows there are
    ${held}=    Wait Until The Import Is Held
    Should Be True    ${held}
    ${stream}=    Open The Job Stream
    Let The Import Go
    ${stream}=    Wait For The Stream To End    ${stream}
    Should Be True    ${stream}[ended]    msg=the stream stayed open after the import ended
    Should Be Equal    ${stream}[error]    ${EMPTY}
    ${jobs}=    The Events Named    ${stream}    job
    ${idle}=    The Events Named    ${stream}    idle
    Length Should Be    ${idle}    1
    ${last}=    Get From List    ${stream}[events]    -1
    Should Be Equal    ${last}[event]    idle    msg=the stream did not end with idle
    ${final}=    Get From List    ${jobs}    -1
    Should Be Equal    ${final}[state]    finished
    Should Be Equal As Integers    ${final}[done]    ${final}[total]
    ${previous}=    Set Variable    ${0}
    FOR    ${event}    IN    @{jobs}
        Should Be True    ${event}[done] >= ${previous}    msg=progress went backwards
        ${previous}=    Set Variable    ${event}[done]
    END
    ${status}=    Get Json    /api/catalogue
    Should Be Equal As Integers    ${status}[body][products]    ${final}[result][products]
    Should Be Equal    ${status}[body][job][state]    finished
    Should Be Equal As Integers    ${status}[body][job][result][accepted]
    ...    ${final}[result][accepted]

A Page Opened Halfway Through Is Told How Far The Import Has Got
    Open The Application    chunk_rows=5    hold=${True}
    ${dump}=    A Dump Of Every Case
    Start Importing    ${dump}
    Wait Until The Import Is Held
    ${stream}=    Open The Job Stream
    ${first}=    Get From List    ${stream}[events]    0
    Should Be Equal    ${first}[event]    job
    Should Be Equal    ${first}[data][state]    running
    Should Be Equal As Integers    ${first}[data][done]    5
    Should Be True    ${first}[data][total] > 5
    Let The Import Go
    Wait For The Stream To End    ${stream}

The Catalogue Works Offline, Which Is What It Is For
    [Tags]    offline
    Open The Application    offline=${True}
    ${dump}=    A Dump Of Every Case
    ${started}=    Start Importing    ${dump}
    Should Be Equal As Integers    ${started}[status]    202
    ${ended}=    Wait For Every Job
    Should Be True    ${ended}
    ${found}=    Get Json    /api/catalogue/search?query=jogurt
    Should Be Equal As Integers    ${found}[status]    200
    Should Not Be Empty    ${found}[body]
    ${chosen}=    Get From List    ${found}[body]    0
    ${body}=    Create Dictionary    ean=${chosen}[ean]
    ${product}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${product}[status]    200
    Should Be Equal    ${product}[body][origin]    catalogue
    Should Be Equal    ${product}[body][product][name]    ${chosen}[name]

# -- one at a time -------------------------------------------------------------------------

While An Import Runs, A Second One, A Removal And A Restore Are Refused
    [Documentation]    Each would undo the import or pull the database from under it. Refused at
    ...    once, never queued, so the screen can say why.
    [Tags]    smoke
    Open The Application    hold=${True}
    ${dump}=    A Dump Of Every Case
    Start Importing    ${dump}
    Wait Until The Import Is Held
    ${second}=    Start Importing    ${dump}
    Should Be Equal As Integers    ${second}[status]    409
    Should Be Equal    ${second}[body][code]    catalogue_busy
    ${removal}=    Delete    /api/catalogue
    Should Be Equal As Integers    ${removal}[status]    409
    Should Be Equal    ${removal}[body][code]    catalogue_busy
    ${body}=    Create Dictionary    filename=any.ogibackup    acknowledged=${True}
    ${restore}=    Post Json    /api/backup/restore    ${body}
    Should Be Equal As Integers    ${restore}[status]    409
    Should Be Equal    ${restore}[body][code]    job_running
    Let The Import Go
    ${ended}=    Wait For Every Job
    Should Be True    ${ended}
    ${again}=    Start Importing    ${dump}
    Should Be Equal As Integers    ${again}[status]    202
    ...    msg=the refusal outlived the import it was for

No Import Starts While A Restore Holds The Database
    Open The Application
    ${dump}=    A Dump Of Every Case
    ${answer}=    Start An Import While The Board Is Held    ${dump}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    job_running

# -- cancelling ----------------------------------------------------------------------------

A Cancelled Import Leaves The Catalogue As It Was, And Says So
    [Tags]    smoke
    Open The Application
    ${first}=    A Dump Of    first.parquet    5900000000017=100    5900000000024=200
    Start Importing    ${first}
    Wait For Every Job
    ${dump}=    A Dump Of Every Case
    Close The Application
    Open The Application    chunk_rows=5    hold=${True}
    Start Importing    ${dump}
    Wait Until The Import Is Held
    ${stream}=    Open The Job Stream
    ${cancel}=    Delete    /api/catalogue/import
    Should Be Equal As Integers    ${cancel}[status]    200
    ${stream}=    Wait For The Stream To End    ${stream}
    ${jobs}=    The Events Named    ${stream}    job
    ${final}=    Get From List    ${jobs}    -1
    Should Be Equal    ${final}[state]    cancelled
    Should Be Equal    ${final}[code]    catalogue_import_cancelled
    ${status}=    Get Json    /api/catalogue
    Should Be Equal As Integers    ${status}[body][products]    2
    ${kept}=    Get Json    /api/catalogue/search?query=5900000000024
    Should Be Equal As Integers    ${kept}[body][0][kcal_100g]    200

Cancelling When Nothing Runs Says So
    Open The Application
    ${answer}=    Delete    /api/catalogue/import
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    no_import_running

A Cancel Reaches The Statement Running Now, Not Only The Next Slice
    [Documentation]    A slice of the real dump is 250 000 rows. Waiting for it to end before
    ...    stopping would make Cancel look broken, so a job says how to interrupt what it is
    ...    running, and a cancel calls that at once -- even one that arrived before the job had
    ...    said how.
    Open The Application    hold=${True}
    ${recorded}=    A Job Whose Interrupt Is Recorded
    Wait Until The Import Is Held
    Cancel The Job    recorded
    Should Be Equal    ${recorded}[calls]    ${{["interrupt"]}}
    ${early}=    A Cancel Before The Interrupt Is Registered
    Should Be Equal    ${early}    ${{["interrupt"]}}

# -- stopping the application ----------------------------------------------------------------

Stopping The Application Ends Every Stream At Once
    [Documentation]    Measured on uvicorn 0.58: on Ctrl+C it waits for every open connection to
    ...    close before it runs the application's shutdown, and the stream of a running import
    ...    stays open until the import ends. So the exit handler ends every stream itself. Here the
    ...    import is still held at the gate, so the stream can only end because the application
    ...    is stopping.
    [Tags]    smoke
    Open The Application    hold=${True}
    ${dump}=    A Dump Of Every Case
    Start Importing    ${dump}
    Wait Until The Import Is Held
    ${stream}=    Open The Job Stream
    Stop The Application As A Signal Would
    ${stream}=    Wait For The Stream To End    ${stream}
    Should Be True    ${stream}[ended]    msg=the stream outlived the signal to stop
    ${last}=    Get From List    ${stream}[events]    -1
    Should Be Equal    ${last}[event]    idle
    ${answer}=    Start Importing    ${dump}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    shutting_down

Shutting Down During An Import Cancels It And Waits For It
    [Documentation]    The database is closed as soon as the server returns. A worker still
    ...    writing then would fail halfway, so shutdown cancels the import and waits for its thread.
    Open The Application    hold=${True}
    ${dump}=    A Dump Of Every Case
    Start Importing    ${dump}
    Wait Until The Import Is Held
    ${after}=    Close The Application
    Should Be Equal    ${after}[state]    cancelled
    Should Be Equal    ${after}[code]    catalogue_import_cancelled
    Should Not Be True    ${after}[thread_alive]
    Open The Application
    ${status}=    Get Json    /api/catalogue
    Should Be Equal As Integers    ${status}[body][products]    0

# -- searching and removing ----------------------------------------------------------------

Searching The Catalogue Returns Candidates, And Removing It Empties It
    Open The Application
    ${dump}=    A Dump Of Every Case
    Start Importing    ${dump}
    Wait For Every Job
    ${found}=    Get Json    /api/catalogue/search?query=jogurt&limit=2
    Should Be Equal As Integers    ${found}[status]    200
    ${count}=    Get Length    ${found}[body]
    Should Be True    0 < ${count} <= 2
    ${candidates}=    Set Variable    ${found}[body]
    FOR    ${candidate}    IN    @{candidates}
        Should Be True    ${candidate}[complete]
    END
    ${status}=    Get Json    /api/catalogue
    ${removed}=    Delete    /api/catalogue
    Should Be Equal As Integers    ${removed}[status]    200
    Should Be Equal As Integers    ${removed}[body][removed]    ${status}[body][products]
    ${after}=    Get Json    /api/catalogue
    Should Be Equal As Integers    ${after}[body][products]    0
    # The last import's tally no longer describes anything, and a page opened now would show
    # "18 products imported" beside an empty catalogue.
    Should Be Equal    ${after}[body][job]    ${None}
