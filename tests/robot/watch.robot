*** Settings ***
Documentation       Importing activity files from a watch the desktop has already mounted.
...
...                 Stage 1 of "Watch import over USB": the application is handed a folder and
...                 reads ``GARMIN/Activity`` out of it. It never speaks MTP and never opens the
...                 USB device, because two MTP clients cannot share a watch and a desktop file
...                 manager usually has it.
...
...                 The folders here are synthetic. What they are shaped like was measured from
...                 the author's own Fenix 7 on 2026-12-18 -- ``GARMIN/Activity`` holding
...                 lower-case ``.fit`` beside ``GARMIN/Monitor`` holding upper-case ``.FIT``,
...                 flat, with no ``Sleep`` folder at all -- and that copy is git-ignored because
...                 it carries real GPS positions and a device serial.
...
...                 **The promise this suite exists to keep is that the watch is never written
...                 to.** A failed import must not be able to cost the athlete data that exists
...                 nowhere else, which is the only reason reading the device itself is allowed.

Library             OgiWatch
Library             OgiApp
Library             OperatingSystem
Library             Collections

Force Tags          watch

Test Setup          Start A Database
Test Teardown       Close The Database


*** Test Cases ***
A Volume Root Is Enough, And Every Activity Is Imported
    [Documentation]    What a file manager opens is the volume's root, so that is what a user
    ...    will pick. The scanner finds ``GARMIN/Activity`` under it.
    [Tags]    smoke
    ${root}=    A Fresh Folder    root-import
    Build A Watch Folder    ${root}    3
    ${rows}=    Import From    ${root}
    Length Should Be    ${rows}    3
    ${results}=    Results Of    ${rows}
    Should Be Equal    ${results}    ${{ ['imported'] * 3 }}
    ${count}=    Activity Count
    Should Be Equal As Integers    ${count}    3
    ...    msg=the folder's three activities did not all reach the database

The Activity Folder Itself Is Accepted Too
    [Documentation]    Someone who has been here before navigates straight to it.
    ${root}=    A Fresh Folder    activity-folder
    Build A Watch Folder    ${root}    2
    ${inside}=    Join Path    ${root}    GARMIN    Activity
    ${rows}=    Import From    ${inside}
    ${results}=    Results Of    ${rows}
    Should Be Equal    ${results}    ${{ ['imported'] * 2 }}

Importing The Same Folder Twice Changes Nothing
    [Documentation]    The deduplication is the importer's own, because this is the importer.
    ...    A second import of the same watch is the normal case -- a user plugs it in again --
    ...    and it must report duplicates rather than making a second copy of every activity.
    [Tags]    smoke
    ${root}=    A Fresh Folder    twice
    Build A Watch Folder    ${root}    3
    Import From    ${root}
    ${again}=    Import From    ${root}
    ${results}=    Results Of    ${again}
    Should Be Equal    ${results}    ${{ ['duplicate'] * 3 }}
    ${count}=    Activity Count
    Should Be Equal As Integers    ${count}    3
    ...    msg=a second import of the same folder added activities instead of reporting duplicates

Nothing On The Watch Is Written, Moved Or Deleted
    [Documentation]    The safety promise, checked rather than stated: every file under the
    ...    folder is compared by name, size and modification time before and after an import.
    ...
    ...    The modification time is the part that matters. Opening a file for reading leaves it
    ...    alone; opening it for anything else does not, and a mistake here is the one that could
    ...    destroy an activity that exists only on the watch.
    [Tags]    smoke
    ${root}=    A Fresh Folder    read-only
    Build A Watch Folder    ${root}    3
    ${before}=    Snapshot Of    ${root}
    Import From    ${root}
    ${after}=    Snapshot Of    ${root}
    Should Be Equal    ${before}    ${after}
    ...    msg=the import changed the watch folder

A Failed Import Leaves The Watch Alone As Well
    [Documentation]    The same promise on the path where something goes wrong, because that is
    ...    the path nobody tests and the one a user meets when they pick the wrong folder.
    ${root}=    A Fresh Folder    read-only-refused
    Make An Empty Activity Folder    ${root}
    Put A Stray File In    ${root}    GARMIN${/}Activity${/}notes.txt    keep me
    ${before}=    Snapshot Of    ${root}
    ${code}=    Import Refusal From    ${root}
    Should Be Equal    ${code}    folder_has_no_activities
    ${after}=    Snapshot Of    ${root}
    Should Be Equal    ${before}    ${after}
    ...    msg=a refused import still changed the watch folder

The Monitor Folder Is Not Mistaken For The Activity Folder
    [Documentation]    Both are under ``GARMIN`` and both hold FIT files, and only one holds
    ...    activities. Monitoring files are a different message type and importing them as
    ...    activities would write nonsense into ``activity``.
    ${root}=    A Fresh Folder    monitor
    Build A Watch Folder    ${root}    2
    ${monitor}=    Join Path    ${root}    GARMIN    Monitor
    ${resolved}=    Activity Folder Path In    ${monitor}
    Should Be Equal    ${resolved}    none
    ...    msg=the Monitor folder was accepted as the Activity folder
    ${rows}=    Import From    ${root}
    Length Should Be    ${rows}    2
    ...    msg=the monitoring file was imported along with the activities

An Upper-Case .FIT Is Imported Like Any Other
    [Documentation]    The watch writes ``Activity/*.fit`` and ``Monitor/*.FIT`` on one device,
    ...    so a case-sensitive suffix test would import one folder and silently skip the other.
    ...    A file manager copying a folder can change the case of either.
    ${root}=    A Fresh Folder    upper-suffix
    Build A Watch Folder    ${root}    2    suffix=.FIT    monitor_files=0
    ${rows}=    Import From    ${root}
    ${results}=    Results Of    ${rows}
    Should Be Equal    ${results}    ${{ ['imported'] * 2 }}

A Folder Named In Another Case Is Still Found
    [Documentation]    ``garmin/activity`` is the same folder on Windows and a different one on
    ...    Linux, and a copy made by a file manager can arrive either way.
    ${root}=    A Fresh Folder    lower-case
    Build A Watch Folder    ${root}    1    garmin_name=garmin    activity_name=activity
    ${rows}=    Import From    ${root}
    ${results}=    Results Of    ${rows}
    Should Be Equal    ${results}    ${{ ['imported'] }}

A Folder That Is Not A Watch Is Refused, Not Scanned
    [Documentation]    The refusal is what keeps a mistyped path from becoming a walk of the
    ...    whole disk: there is no recursive search to fall back on.
    ${root}=    A Fresh Folder    not-a-watch
    Put A Stray File In    ${root}    holiday.txt
    ${code}=    Import Refusal From    ${root}
    Should Be Equal    ${code}    not_a_watch_folder

A Folder That Does Not Exist Says So
    ${root}=    A Fresh Folder    missing
    ${gone}=    Join Path    ${root}    no-such-volume
    ${code}=    Import Refusal From    ${gone}
    Should Be Equal    ${code}    folder_not_found

A Relative Path Is Refused Before Anything Is Read
    [Documentation]    A relative path is resolved against the server's working directory, which
    ...    is the application's own folder and not anywhere the user meant. ``backup_dir`` had
    ...    the same hole and a relative path wrote a real backup into a git checkout.
    ${code}=    Import Refusal From    GARMIN${/}Activity
    Should Be Equal    ${code}    folder_not_absolute

An Empty Activity Folder Says So Rather Than Reporting Nothing
    [Documentation]    A watch out of the box has the folder and no files. "Imported 0 files" and
    ...    "this is not a watch" are different answers and the user needs the right one.
    ${root}=    A Fresh Folder    empty-activity
    Make An Empty Activity Folder    ${root}
    ${code}=    Import Refusal From    ${root}
    Should Be Equal    ${code}    folder_has_no_activities

Only The Activity Folder Is Read, Never Below It
    [Documentation]    The watch's Activity folder is flat. Not recursing is what stops a wrong
    ...    path from turning into a scan of the disk, so a file one level down is not imported.
    ${root}=    A Fresh Folder    not-recursive
    Build A Watch Folder    ${root}    2    monitor_files=0
    ${deeper}=    Join Path    ${root}    GARMIN    Activity    old
    Create Directory    ${deeper}
    Build A Watch Folder    ${deeper}    3    monitor_files=0
    ${rows}=    Import From    ${root}
    Length Should Be    ${rows}    2
    ...    msg=the importer walked below the Activity folder

A File That Is Not A FIT File Is Left Where It Is
    [Documentation]    A watch folder carries more than activities, and a text file beside them
    ...    is not an error to report -- it was never a candidate.
    ${root}=    A Fresh Folder    stray
    Build A Watch Folder    ${root}    2    monitor_files=0
    Put A Stray File In    ${root}    GARMIN${/}Activity${/}GarminDevice.xml    <device/>
    ${names}=    Fit Files In    ${root}${/}GARMIN${/}Activity
    Length Should Be    ${names}    2
    ${rows}=    Import From    ${root}
    Length Should Be    ${rows}    2

Every File Imported Reaches The Import History
    [Documentation]    The history is the only place a user can find out why a file produced
    ...    nothing, so an outcome the browser is shown and the log never hears about is worse
    ...    than useless. The importer writes them; this checks the watch path does not bypass it.
    ${root}=    A Fresh Folder    history
    Build A Watch Folder    ${root}    3
    Import From    ${root}
    ${log}=    Import Log Rows
    Length Should Be    ${log}    3
    FOR    ${row}    IN    @{log}
        Should Be Equal    ${row}[result]    imported
    END

The Files Are Imported In Name Order
    [Documentation]    The watch names files by start time, so name order is time order, and a
    ...    stable order makes the result list readable and the test reproducible.
    ${root}=    A Fresh Folder    order
    Build A Watch Folder    ${root}    4    monitor_files=0
    ${names}=    Fit Files In    ${root}${/}GARMIN${/}Activity
    ${sorted}=    Copy List    ${names}
    Sort List    ${sorted}
    Should Be Equal    ${names}    ${sorted}

Every Refusal Code Is Declared
    [Documentation]    The declared set is what the contract test reads to check each code has a
    ...    sentence in both languages. A code raised and not declared has no sentence and reaches
    ...    the screen raw.
    ${declared}=    Watch Error Codes
    ${expected}=    Create List
    ...    folder_has_no_activities    folder_not_absolute    folder_not_found
    ...    folder_unreadable    not_a_watch_folder
    Should Be Equal    ${declared}    ${expected}

Nothing Mounted Is An Empty List, Not An Error
    [Documentation]    A watch held by a desktop MTP client is invisible to this process, so an
    ...    empty list of suggestions means only that nothing was found where the application
    ...    looks. Saying "no watch connected" would be a guess presented as a fact.
    ${suggested}=    Suggested Folders
    Should Be True    isinstance($suggested, list)

A Mounted Watch Is Suggested
    [Documentation]    On Linux a desktop MTP backend mounts under ``XDG_RUNTIME_DIR``, so a
    ...    folder there holding ``GARMIN/Activity`` is offered. Windows has no such variable and
    ...    takes the drive-letter path instead, which cannot be faked in a test.
    ${windows}=    This Is Windows
    Skip If    ${windows}    this path is Linux's; Windows has no XDG_RUNTIME_DIR
    ${runtime}=    A Fresh Folder    runtime
    ${mount}=    Join Path    ${runtime}    gvfs    mtp:host=fenix7
    Build A Watch Folder    ${mount}    1    monitor_files=0
    ${suggested}=    Suggested Folders Under    ${runtime}
    Should Contain    ${suggested}    ${mount}

A Folder Under The Mount Point That Is Not A Watch Is Not Suggested
    [Documentation]    Everything under those roots is listed, and most of it is a USB stick.
    ${windows}=    This Is Windows
    Skip If    ${windows}    this path is Linux's; Windows has no XDG_RUNTIME_DIR
    ${runtime}=    A Fresh Folder    runtime-mixed
    ${stick}=    Join Path    ${runtime}    gvfs    usb-stick
    Create Directory    ${stick}
    ${watch}=    Join Path    ${runtime}    gvfs    mtp:host=fenix7
    Build A Watch Folder    ${watch}    1    monitor_files=0
    ${suggested}=    Suggested Folders Under    ${runtime}
    Should Contain    ${suggested}    ${watch}
    Should Not Contain    ${suggested}    ${stick}


Over HTTP: A Folder Is Imported And Then Remembered
    [Documentation]    The endpoint's own path, including the part that only a second request
    ...    can show: the remembered folder has to be in the **running** settings, not only in
    ...    the file, or it appears after a restart and not before.
    [Tags]    http
    [Setup]    A Clean Application
    ${root}=    A Fresh Folder    http-import
    Build A Watch Folder    ${root}    2    monitor_files=0
    ${before}=    Get Json    /api/activities/watch
    Should Be Equal    ${before}[last_used]    ${EMPTY}
    ${answer}=    Ask To Import    ${root}
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal As Integers    ${answer}[body][imported]    2
    ${after}=    Get Json    /api/activities/watch
    Should Be Equal    ${after}[last_used]    ${root}
    ...    msg=the folder was not remembered without a restart
    [Teardown]    Stop Application

Over HTTP: A Refused Folder Is Not Remembered
    [Documentation]    A path that turned out to be wrong is not worth offering again.
    [Tags]    http
    [Setup]    A Clean Application
    ${root}=    A Fresh Folder    http-refused
    Put A Stray File In    ${root}    holiday.txt
    ${answer}=    Ask To Import    ${root}
    Should Be Equal As Integers    ${answer}[status]    422
    Should Be Equal    ${answer}[body][code]    not_a_watch_folder
    ${after}=    Get Json    /api/activities/watch
    Should Be Equal    ${after}[last_used]    ${EMPTY}
    ...    msg=a folder that was refused was remembered anyway
    [Teardown]    Stop Application

Over HTTP: Saving The Folder Does Not Make A One-Off Flag Permanent
    [Documentation]    The settings on disk and the settings running differ by exactly the one-off
    ...    flags -- ``--offline``, ``--port``, ``--no-browser`` and the free port the application
    ...    picked for itself. Saving the running object makes every one of them permanent, which
    ...    is how a user who tried offline mode once would have had no way back but to edit JSON.
    [Tags]    http
    [Setup]    A Clean Application    offline=${True}
    ${root}=    A Fresh Folder    http-offline
    Build A Watch Folder    ${root}    1    monitor_files=0
    ${answer}=    Ask To Import    ${root}
    Should Be Equal As Integers    ${answer}[status]    200
    ${saved}=    Settings On Disk
    Should Be Equal    ${saved}[watch_folder]    ${root}
    Should Not Be True    ${saved.get('offline', False)}
    ...    msg=importing from a watch wrote the one-off --offline flag into the settings file

Over HTTP: A Windows Path Reaches The Endpoint Intact
    [Documentation]    A path full of backslashes must arrive as the characters it is made of.
    ...
    ...    Written out as a literal, a request body is evaluated as a Python expression, and a
    ...    Windows path's backslashes become escape sequences that do not parse. Three tests here
    ...    passed on Linux and failed on both Windows runners for exactly that reason, so the
    ...    shape is checked on every platform now rather than only where the paths have
    ...    backslashes.
    ...
    ...    The folder exists nowhere, which is the point: **a clean refusal** means the string
    ...    got as far as the filesystem, while a parse error never leaves the test at all. Which
    ...    refusal differs by platform and is not what is being checked -- on Windows the path is
    ...    absolute and missing, on Linux it is not absolute at all -- so both are accepted.
    [Tags]    http
    [Setup]    A Clean Application
    ${answer}=    Ask To Import    C:\\Users\\RUNNER~1\\AppData\\Local\\Temp\\nope
    Should Be Equal As Integers    ${answer}[status]    422
    ${refusals}=    Create List    folder_not_found    folder_not_absolute
    Should Contain    ${refusals}    ${answer}[body][code]
    ...    msg=a Windows-shaped path was refused with an unexpected code
    [Teardown]    Stop Application


*** Keywords ***
Ask To Import
    [Documentation]    POST the folder, with the body **built** rather than written out.
    ...
    ...    A literal `{"folder": "${path}"}` is evaluated as a Python expression, so a Windows
    ...    path turns its backslashes into escape sequences and the expression does not parse:
    ...    `C:\Users\RUNNER~1\AppData\Local\Temp\...` failed on both Windows runners while
    ...    passing on Linux, where the same path has forward slashes. Only CI could say so.
    [Arguments]    ${path}
    ${payload}=    Create Dictionary    folder=${path}
    ${answer}=    Post Json    /api/activities/watch    ${payload}
    RETURN    ${answer}

A Clean Application
    [Documentation]    The application over a settings file that holds nothing yet, because the
    ...    suite shares one data directory and a folder remembered by one test is not another
    ...    test's starting point.
    [Arguments]    ${offline}=${False}
    Forget The Settings File
    Start Application    offline=${offline}
    Start A Database

A Fresh Folder
    [Documentation]    An empty folder of this suite's own, under Robot's temporary directory.
    [Arguments]    ${name}
    ${path}=    Join Path    ${TEMPDIR}    ogi-watch    ${name}
    Remove Directory    ${path}    recursive=${True}
    Create Directory    ${path}
    RETURN    ${path}
