*** Settings ***
Documentation       The application as a user actually starts it.
...
...                 The other suites drive the app in-process, which cannot catch a mistake inside
...                 main() itself. This suite launches the real command against a throwaway data
...                 directory. It is also what the CI smoke job runs.

Library             OgiProcess
Library             OperatingSystem
Library             Collections

Test Teardown       Stop The Application Process


*** Test Cases ***
The Installed Command Starts And Answers
    [Tags]    smoke    startup
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-health
    Remove Directory    ${dir}    recursive=${True}
    ${port}=    Start The Application As A Process    ${dir}
    ${response}=    Get From The Running Process    /api/health
    Should Be Equal As Integers    ${response}[status]    200
    Should Be Equal    ${response}[body][status]    ok
    Should Be True    ${response}[body][database_ready]

The Executable's Entry Script Starts And Answers
    [Documentation]    PyInstaller runs its entry file as a plain script. Pointed at the package's
    ...    `__main__.py`, the first executable died on start-up twice over -- a relative import
    ...    with no parent package, then the package's `http.py` shadowing the standard library --
    ...    and only the release build found out. This runs the same file the same way.
    [Tags]    startup
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-entry
    Remove Directory    ${dir}    recursive=${True}
    ${port}=    Start The Application From The Executable Entry    ${dir}
    ${response}=    Get From The Running Process    /api/health
    Should Be Equal As Integers    ${response}[status]    200
    Should Be True    ${response}[body][database_ready]

Quit Stops The Process By Itself, With Exit Code Zero
    [Documentation]    The Windows executable has no console window, so the Quit action is the
    ...    only ordinary way to stop it. The process must end on its own after the answer has
    ...    been sent, and with code 0: the first version re-raised a signal to stop, and a
    ...    process ended by a signal reports failure for a stop the user asked for.
    [Tags]    smoke    startup    quit
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-quit
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${answer}=    Post To The Running Process    /api/quit
    Should Be Equal As Integers    ${answer}[status]    202
    Should Be True    ${answer}[body][quitting]
    ${ended}=    How The Application Process Ended
    Should Not Be True    ${ended}[still_running]    msg=the process was still running after Quit
    Should Be Equal As Integers    ${ended}[exit_code]    0
    ...    msg=Quit ended the process with a failure code:\n${ended}[output]
    Should Contain    ${ended}[log]    quit requested from the interface

A Second Start Opens The Copy Already Running, Instead Of Failing
    [Documentation]    One process owns the database, so a second copy cannot. Measured before
    ...    this was handled: the second start ended in DuckDB's lock error, a traceback and exit
    ...    code 1 -- on the windowless Windows build, a double-click that did nothing at all,
    ...    to someone who could not see that the first was running. It must find the first,
    ...    say where it is, and end cleanly; the first must not notice.
    [Tags]    smoke    startup
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-twice
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    ${second}=    Start The Application Again
    Should Be Equal As Integers    ${second}[exit_code]    0
    ...    msg=the second start failed:\n${second}[output]
    Should Contain    ${second}[output]    already running at ${url}/
    Should Not Contain    ${second}[output]    Traceback
    ${health}=    Get From The Running Process    /api/health
    Should Be Equal As Integers    ${health}[status]    200
    ${note}=    Join Path    ${dir}    running.json
    File Should Exist    ${note}
    ${answer}=    Post To The Running Process    /api/quit
    ${ended}=    How The Application Process Ended
    Should Be Equal As Integers    ${ended}[exit_code]    0
    File Should Not Exist    ${note}    msg=the copy that stopped left its address behind

A Database Held By Another Program Is Reported In A Sentence, Not A Traceback
    [Documentation]    When no copy answers for the database -- something else has the file
    ...    open -- the start waits for one, then gives up with a sentence in the log that says
    ...    what to do, and a failure code. Never a traceback: on Windows the log is all there is.
    [Tags]    startup    slow
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-held
    Remove Directory    ${dir}    recursive=${True}
    ${start}=    Start The Application While Another Program Holds Its Database    ${dir}
    Should Be Equal As Integers    ${start}[exit_code]    2
    ...    msg=the start did not fail as it should:\n${start}[output]
    Should Contain    ${start}[output]    the database could not be opened
    Should Not Contain    ${start}[output]    Traceback

The Running Application Keeps Its Data In A File
    [Documentation]    main() must open the database at the configured path. Running on an
    ...    in-memory database would look healthy and silently lose everything.
    [Tags]    smoke    startup    persistence
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-file
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${files}=    List Files In The Data Directory
    Should Contain    ${files}    open-garmin-insights.duckdb
    ...    msg=The application did not create a database file, so it ran in memory

A One-Off Command Line Flag Is Not Written To The Settings File
    [Documentation]    --offline and a busy-port fallback must not become permanent: the MCP
    ...    address the user pasted into a client would drift, and offline mode
    ...    would stay on after a restart.
    [Tags]    smoke    startup    settings
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-flags
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}    offline=${True}
    ${health}=    Get From The Running Process    /api/health
    Should Be True    ${health}[body][offline]    msg=--offline did not reach the application
    ${stored}=    Read Stored Settings
    ${persisted}=    Evaluate    bool($stored.get("offline"))
    Should Not Be True    ${persisted}
    ...    msg=--offline was persisted and would survive the next start

    # And it must not leak through a later save either. Settings put a language control at the
    # top of every screen, and saving the *running* settings wrote the flags along with the one
    # field the user changed: measured, a language change turned ``--offline`` permanent and
    # pinned the one-off port. A user who tried offline mode once would then have had no way back
    # to online but to find and edit a JSON file.
    ${changed}=    Put To The Running Process    /api/settings    language=pl
    Should Be Equal As Integers    ${changed}[status]    200
    ${after}=    Read Stored Settings
    Should Be Equal    ${after}[language]    pl
    ...    msg=the change the user actually made was not saved
    Should Not Be True    ${after}[offline]
    ...    msg=--offline became permanent through a change to something else entirely
    ${health}=    Get From The Running Process    /api/health
    Should Be True    ${health}[body][offline]
    ...    msg=--offline stopped being in force for this run, which is not what was asked

The Application Listens On A Loopback Address And Nowhere Else
    [Documentation]    Hard constraint 3, and the whole reason this application needs no
    ...    password: it offers no remote surface, so there is nothing to authenticate to.
    ...
    ...    The edit this guards against is a well-meaning one -- binding to `0.0.0.0` so the
    ...    interface can be opened from a phone on the same network -- which would put one
    ...    person's training, weight, diary and GPS positions on the local network with no
    ...    authentication in front of them. `docs/dev/security.md` lists it as O.LOCAL_ONLY.
    [Tags]    smoke    security
    ${bound}=    The Address This Build Binds
    Should Be True    ${bound}[loopback]
    ...    msg=the application binds ${bound}[host], which is not a loopback address
    Should Not Be True    ${bound}[unspecified]
    ...    msg=the application binds every interface on this machine

Two Requests Saving Settings At Once Do Not Break Each Other
    [Documentation]    Found by CI, not by this suite. A browser test switched the language, the
    ...    next test's setup put it back, and `PUT /api/settings` answered 500. FastAPI runs a
    ...    synchronous endpoint in a thread pool, so the two writes genuinely overlapped, and
    ...    `save_settings` staged both of them under one fixed name, `settings.json.tmp`:
    ...    whichever renamed second found the file already gone and raised FileNotFoundError.
    ...
    ...    Measured before the fix: 194 of 480 concurrent writes failed. After it, each write
    ...    stages under a name of its own, so concurrent savers merely overwrite each other --
    ...    last one wins, which is the right answer for one user on one computer -- and a reader
    ...    still sees either the old file or the new one and never half of either.
    ...
    ...    Windows then failed it a second way, which is why a reader runs alongside the
    ...    writers. A unique name was enough on Linux; Windows refuses to rename over a file
    ...    that **anything** has open, so 146 of 480 writes came back `[WinError 5] Access is
    ...    denied` with every writer using a name of its own. Writers now take a lock per file,
    ...    which removes writer-against-writer entirely, and the rename retries briefly for
    ...    reader-against-writer -- which is the pairing that matters, since `update_settings`
    ...    loads the file before it saves it.
    ...
    ...    This runs without a server on purpose: the bug is in the write, and reproducing it
    ...    through HTTP would make a deterministic failure into a flaky one.
    [Tags]    smoke
    ${at_once}=    Settings Written At The Same Time
    Should Be Equal As Integers    ${at_once}[failures]    0
    ...    msg=${at_once}[failures] of ${at_once}[attempted] concurrent writes failed: ${at_once}[reasons]
    Should Be Equal As Integers    ${at_once}[read_failures]    0
    ...    msg=reading the file while it was being written failed ${at_once}[read_failures] times: ${at_once}[read_reasons]
    Should Be Empty    ${at_once}[leftovers]
    ...    msg=a failed or racing write left files behind: ${at_once}[leftovers]
    Should Be True    ${at_once}[readable]
    ...    msg=the settings file could not be read back after concurrent writes

A Change To One Setting Does Not Undo A Change To Another
    [Documentation]    The worse half of the same bug, and the one nothing would have reported.
    ...    Locking the *write* stopped two saves crashing into each other; it did nothing about
    ...    two requests that **read** the same file, each merged its own change into it, and
    ...    wrote back. `update_settings` is exactly that: load, apply, save.
    ...
    ...    Measured before the fix, with one thread asking for Polish and another for imperial
    ...    units at the same moment: the file came back saying English and imperial. No error,
    ...    no log line, nothing on screen -- the language control simply had no effect, and the
    ...    only evidence was the setting that failed to change.
    ...
    ...    `change_settings` now holds the per-file lock across the read, the merge and the
    ...    write, so the three are one operation. The timing is staggered across rounds because
    ...    a single fixed offset probes one interleaving and this bug lives in the others.
    [Tags]    smoke
    ${both}=    Settings Changed At The Same Time
    Should Be Equal As Integers    ${both}[errors]    0
    ...    msg=${both}[errors] of the changes raised: ${both}[reasons]
    Should Be Equal As Integers    ${both}[lost]    0
    ...    msg=in ${both}[lost] of ${both}[rounds] rounds one of the two changes was silently lost

The Application Refuses To Run From A Synchronised Folder
    [Documentation]    DuckDB's file has one writer, and a sync client is a second one: it can
    ...    upload the file mid-write or hold a lock on it. A warning would be read once and
    ...    forgotten, and the cost lands weeks later on the only copy of the data. So it refuses.
    ...
    ...    The message has to reach the log file, not only the console: the Windows build has no
    ...    console window, so a user there has nowhere else to read it.
    [Tags]    smoke    startup    cloud
    ${root}=    Join Path    ${TEMPDIR}    ogi-process-synced
    Remove Directory    ${root}    recursive=${True}
    ${result}=    Starting With The Data Folder Inside A Synchronised One    ${root}
    Should Not Be True    ${result}[still_running]
    ...    msg=the application started and served from a folder a sync client mirrors
    Should Be Equal As Integers    ${result}[exit_code]    2
    ...    msg=it stopped, but not with an exit code that says it failed
    Should Not Be True    ${result}[database_written]
    ...    msg=a database file was created inside the synchronised folder before it gave up
    ${said}=    Set Variable    ${result}[log]${result}[output]
    Should Contain    ${said}    OneDrive
    ...    msg=the refusal does not name what it found, so the user cannot check it
    Should Contain    ${said}    OGI_DATA_DIR
    ...    msg=the refusal does not say how to fix it

The Running Application Serves The MCP Endpoint
    [Tags]    smoke    startup    mcp
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-mcp
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${meta}=    Get From The Running Process    /api/meta
    Should Be Equal As Integers    ${meta}[status]    200
    Should Contain    ${meta}[body][mcp_endpoint]    /mcp

A Settings File That Cannot Be Read Degrades For Display And Raises For A Write
    [Documentation]    The two readers differ, and the difference is load-bearing. Rendering a
    ...    page asks what language to use, and that question must not fail, so an unreadable file
    ...    is answered with the defaults. A read that is about to be merged and written back must
    ...    not guess: defaults-plus-one-change would overwrite every setting the user has, which
    ...    is the silent lost update this suite already covers from the other side.
    ...
    ...    Without this test the split rests on a Windows-only race, so removing one of the two
    ...    readers would pass the whole suite on Linux.
    [Tags]    smoke    startup    settings
    ${seen}=    What The Two Readers Make Of An Unreadable Settings File
    Should Be Equal    ${seen}[display][raised]    ${None}
    ...    msg=a page asking what language to render in was made to fail
    Should Be Equal    ${seen}[display][units]    metric
    ...    msg=the display read did not fall back to the defaults
    Should Not Be Equal    ${seen}[update][raised]    ${None}
    ...    msg=a read-modify-write accepted a guess instead of refusing, which loses settings

A Frozen Build Starts Programs With The Library Path It Was Given
    [Documentation]    A one-file build's bootloader puts its own folder at the front of
    ...    ``LD_LIBRARY_PATH`` and keeps the value it found in ``LD_LIBRARY_PATH_ORIG``. Programs
    ...    the application starts -- here ``xdg-open`` behind Open folder -- must get the value
    ...    the user had, or a system program can load the bundle's copy of a library instead.
    [Tags]    startup    folders
    ${windows}=    Evaluate    sys.platform == "win32"    modules=sys
    Skip If    ${windows}    Windows opens a folder with os.startfile and has no LD_LIBRARY_PATH
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-frozen-original
    Remove Directory    ${dir}    recursive=${True}
    Start The Application With A Library Path    ${dir}    /bundle/_MEI1:/usr/local/lib/mine
    ...    original=/usr/local/lib/mine
    ${opened}=    Post To The Running Process    /api/folders/backups/open
    Should Be Equal As Integers    ${opened}[status]    200
    ${started}=    Environment Of The File Manager It Started    ${dir}
    Should Not Be Empty    ${started}    msg=xdg-open was never started
    Should Be Equal    ${started}[environment][LD_LIBRARY_PATH]    /usr/local/lib/mine
    ...    msg=the file manager was started with the bundle's library path

A Frozen Build With No Library Path Of Its Own Starts Programs With None
    [Documentation]    When there was no ``LD_LIBRARY_PATH`` before the bootloader, there is no
    ...    ``LD_LIBRARY_PATH_ORIG`` either, and the programs started get none at all.
    [Tags]    startup    folders
    ${windows}=    Evaluate    sys.platform == "win32"    modules=sys
    Skip If    ${windows}    Windows opens a folder with os.startfile and has no LD_LIBRARY_PATH
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-frozen-none
    Remove Directory    ${dir}    recursive=${True}
    Start The Application With A Library Path    ${dir}    /bundle/_MEI2
    ${opened}=    Post To The Running Process    /api/folders/backups/open
    Should Be Equal As Integers    ${opened}[status]    200
    ${started}=    Environment Of The File Manager It Started    ${dir}
    Should Not Be Empty    ${started}    msg=xdg-open was never started
    Dictionary Should Not Contain Key    ${started}[environment]    LD_LIBRARY_PATH
    ...    msg=the file manager was started with the bundle's library path

Run From Source The User's Own Library Path Is Left Alone
    [Documentation]    Without a bootloader there is nothing to undo, and a path the user set
    ...    on purpose is theirs: the program started gets it unchanged.
    [Tags]    startup    folders
    ${windows}=    Evaluate    sys.platform == "win32"    modules=sys
    Skip If    ${windows}    Windows opens a folder with os.startfile and has no LD_LIBRARY_PATH
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-not-frozen
    Remove Directory    ${dir}    recursive=${True}
    Start The Application With A Library Path    ${dir}    /opt/mine/lib    frozen=${False}
    ${opened}=    Post To The Running Process    /api/folders/backups/open
    Should Be Equal As Integers    ${opened}[status]    200
    ${started}=    Environment Of The File Manager It Started    ${dir}
    Should Not Be Empty    ${started}    msg=xdg-open was never started
    Should Be Equal    ${started}[environment][LD_LIBRARY_PATH]    /opt/mine/lib
