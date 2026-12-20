*** Settings ***
Documentation     The backup schedule: the timer that turns the rotation.
...
...               `backup_schedule` has accepted `off`, `daily` and `weekly` since milestone 1 and
...               nothing acted on it, so the application offered a schedule it did not run. ADR
...               0014 settles the shape; this suite holds the three things about it that are
...               deliberate -- it sleeps until due rather than polling, it reads when this
...               computer last backed up from what it wrote rather than from the folder, and a
...               mirrored folder with no stored password is a visible state rather than a quiet
...               redirect to the unmirrored one.
...
...               The sleeper is injected and returns at once, recording what it was asked to wait
...               for. That recording is the evidence: sleeping until due asks for the interval
...               once, polling asks for a small number over and over. A test that waited a day
...               would be a test nobody runs.
Library           OgiSchedule
Library           OgiKeyring
Test Teardown     Close The Schedule
Force Tags        backup    schedule

*** Test Cases ***
A Schedule Set To Off Starts Nothing At All
    [Documentation]    The performance budget allows no background work except the configured sync
    ...    and backup schedule, and an idle server must cost nothing. "Off" therefore starts no
    ...    task rather than one that wakes up to decide it has nothing to do -- which would be
    ...    indistinguishable from a bug on a laptop watching its battery.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    off
    ${asked}=    Run The Schedule For    ${3}
    Should Be Empty    ${asked}
    ...    msg=a schedule set to off still asked to be woken up
    ${state}=    The Schedule State
    Should Be Equal    ${state}    off
    ${files}=    The Files In The Folder
    Should Be Empty    ${files}    msg=a schedule set to off wrote a backup

A Due Backup Is Written, And Then It Sleeps A Whole Day
    [Documentation]    The two halves of "no polling": it writes when due, and the next thing it
    ...    asks for is the interval itself. A schedule that woke every minute to check would pass
    ...    the first half and fail the second.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    ${asked}=    Run The Schedule For    ${2}
    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    2
    ...    msg=a daily schedule with nothing in the folder did not take a backup
    Should Be Equal As Integers    ${asked}[1]    86400
    ...    msg=after writing a backup the schedule did not sleep a day, so it is polling
    ${files}=    The Files In The Folder
    Length Should Be    ${files}    2

A Backup Owed From Before The Machine Was On Is Taken Shortly After Start
    [Documentation]    A laptop that is off at midnight every night would never take a daily
    ...    backup if the schedule waited for the next period boundary. So an overdue one is taken
    ...    shortly after start -- shortly, not immediately, because start-up has a two-second
    ...    budget and exporting the database does not fit inside it.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    A Backup Was Written Here    hours_ago=${48}
    ${asked}=    Run The Schedule For    ${1}
    Should Be True    ${asked}[0] <= 30
    ...    msg=a backup two days overdue was scheduled for later instead of shortly after start
    Should Be True    ${asked}[0] > 0
    ...    msg=the overdue backup was taken during start-up, which has a two-second budget

A Schedule That Is Not Due Yet Waits Out The Remainder
    [Documentation]    The other direction: a backup written an hour ago means a daily schedule
    ...    sleeps the remaining twenty-three, not a fresh twenty-four and not zero.
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    A Backup Was Written Here    hours_ago=${1}
    ${asked}=    Run The Schedule For    ${1}
    Should Be True    ${asked}[0] > ${{ 22 * 3600 }}
    ...    msg=a schedule due in 23 hours woke far too early
    Should Be True    ${asked}[0] < ${{ 24 * 3600 }}
    ...    msg=a backup written an hour ago restarted the whole interval

A Mirrored Folder With No Stored Password Writes Nothing, And Says Why
    [Documentation]    The decision this suite exists to protect. A backup landing in a mirrored
    ...    folder is uploaded, so it must be encrypted, and nobody is present to type the
    ...    password. Without one the schedule reports a state the Data screen can act on.
    ...
    ...    It must **not** quietly write into the unmirrored fallback folder instead. That folder
    ...    exists so a copy the application takes on its own behalf is not uploaded; using it to
    ...    paper over a missing password would hand the user a local-only backup while the
    ...    interface said cloud.
    [Tags]    smoke    cloud
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding Nothing
    Run The Schedule For    ${2}
    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    0
    ...    msg=a scheduled backup was written into a mirrored folder with no password to encrypt it
    ${state}=    The Schedule State
    Should Be Equal    ${state}    needs_password
    ...    msg=a schedule that cannot run for want of a password did not say so
    ${code}=    The Schedule Code
    Should Be Equal    ${code}    no_password
    ${files}=    The Files In The Folder
    Should Be Empty    ${files}

A Mirrored Folder With A Stored Password Writes The Rotating Pair
    [Documentation]    With the password in the keyring the same schedule runs, and into a
    ...    mirrored folder it rotates rather than accumulating: a backup under a fresh timestamped
    ...    name every night fills the user's cloud quota with copies of a database that mostly did
    ...    not change.
    [Tags]    smoke    cloud    encrypted
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding The Backup Password
    Run The Schedule For    ${2}
    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    2
    ...    msg=a schedule with its password in the keyring still did not run
    ${files}=    The Files In The Folder
    Should Contain    ${files}    open-garmin-insights-latest.ogibackup
    ...    msg=a scheduled cloud backup did not write the fixed name the rotation uses
    Length Should Be    ${files}    2
    ...    msg=a mirrored folder ended up with something other than the two files of the pair

Keep Last N Deletes The Schedule\'s Own Copies And Nothing Else
    [Documentation]    Retention is the one place a bug deletes data on purpose, so a file has to
    ...    pass two tests before it may go: this installation wrote it, by the creation time in its
    ...    own header, **and** its name carries the schedule\'s own label.
    ...
    ...    Either test alone lets something through, and the first version had only the first.
    ...    Measured then: a backup the user had made by hand was in the written list and matched the
    ...    plain-timestamp pattern, so `keep=1` deleted it -- while the guide, the changelog and the
    ...    ADR all said only scheduled copies are removed.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily    keep=${2}
    The Folder Looks Ordinary
    A Scheduled Backup Was Written Here    hours_ago=${5}
    A Scheduled Backup Was Written Here    hours_ago=${4}
    A Scheduled Backup Was Written Here    hours_ago=${3}
    ${by_hand}=    A Backup Made By Hand Is In The Folder    hours_ago=${10}
    ${safety}=    A Safety Copy Is In The Folder
    ${theirs}=    A Backup From Another Computer Is In The Folder
    Run The Schedule For    ${1}

    ${files}=    The Files In The Folder
    Should Contain    ${files}    ${by_hand}
    ...    msg=keep-last-N deleted a backup the user made by hand
    Should Contain    ${files}    ${safety}
    ...    msg=keep-last-N deleted the undo written before a restore
    Should Contain    ${files}    ${theirs}
    ...    msg=keep-last-N deleted a backup that arrived from another computer
    # Two scheduled copies, plus the three it must not touch.
    Length Should Be    ${files}    5
    ...    msg=keep-last-N kept the wrong number of files

The Schedule Leaves No Half-Written Archive Behind
    [Documentation]    A sync client watches the folder, so it must never see a partial file: the
    ...    archive is assembled under a temporary name and renamed into place only when complete.
    ...    This checks the schedule's own writes obey that, cancellation included.
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    Run The Schedule For    ${3}
    ${partial}=    Partial Files Left Behind
    Should Be Empty    ${partial}
    ...    msg=the schedule left a half-written archive where a sync client would upload it

A Problem Worth Reporting Outlives The Day The Schedule Spends Waiting
    [Documentation]    Measured before this was committed: the state was set to "waiting" at the
    ...    top of every pass, so a schedule blocked for want of a password spent a day waiting and
    ...    a moment reporting. The Data screen reads this at first paint, which in practice means
    ...    it would always have seen a schedule that looks healthy and never runs.
    ...
    ...    So a reported problem survives the wait, and only a run that worked resolves it. This
    ...    drives the blocked schedule for several wakeups and then gives it its password.
    [Tags]    smoke    cloud
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding Nothing
    Run The Schedule For    ${4}
    ${state}=    The Schedule State
    Should Be Equal    ${state}    needs_password
    ...    msg=the reason the schedule cannot run was overwritten by waiting for the next attempt

    A Keyring Holding The Backup Password
    Run The Schedule For    ${2}
    ${after}=    The Schedule State
    Should Be Equal    ${after}    waiting
    ...    msg=a schedule that has since run successfully still reported itself blocked
    ${code}=    The Schedule Code
    Should Be Equal    ${code}    ${EMPTY}
    ...    msg=a successful run left the old error code behind

A Write That Cannot Be Done Is Tried Again Next Interval, Not Every Twenty Seconds
    [Documentation]    Measured on the first version: a fresh install whose every write failed
    ...    asked for twenty seconds, five times over -- an export attempt three times a minute
    ...    against a disk that is full or a folder that has gone away, for as long as the
    ...    application is open.
    ...
    ...    The grace period is for a backup owed from before the machine was switched on. It is not
    ...    a retry interval, and reusing it as one turns a reported failure into a busy loop.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    The Folder Cannot Be Written To
    ${asked}=    Run The Schedule For    ${3}
    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    0
    ...    msg=a backup was somehow written into a folder that cannot exist
    ${state}=    The Schedule State
    Should Be Equal    ${state}    failed
    ...    msg=a schedule whose every write failed did not report a failure
    Should Be Equal As Integers    ${asked}[1]    86400
    ...    msg=after a failure the schedule retried within seconds instead of next interval
    Should Be Equal As Integers    ${asked}[2]    86400
    ...    msg=the schedule settled into a retry loop rather than backing off

Turning The Schedule Off Stops It Without A Restart
    [Documentation]    Measured on the first version: the task captured the settings object at
    ...    start-up, so a schedule turned off in Settings went on writing a backup every night
    ...    until the application was restarted. The settings are now re-read on every pass.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    At Wakeup The User Changes The Schedule To    ${1}    off
    Run The Schedule For    ${4}
    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    0
    ...    msg=a schedule turned off while it was asleep still wrote a backup
    ${state}=    The Schedule State
    Should Be Equal    ${state}    off
    ...    msg=a schedule turned off while it was asleep did not report itself off

Turning The Schedule On Starts It Without A Restart
    [Documentation]    The other direction, and the one the sleeper cannot reach: "off" runs no
    ...    task, so there is nothing asleep to wake and the switch has to start one. Measured
    ...    before the hook existed -- turning the schedule on in Settings did nothing at all until
    ...    the application was restarted, which a user has no reason to suspect.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    off
    The Folder Looks Ordinary
    ${what}=    Turning It On While It Runs
    Should Be Equal    ${what}[before][task]    ${False}
    ...    msg=a schedule set to off started a task anyway
    Should Be Equal    ${what}[before][state]    off
    Should Be Equal    ${what}[after][task]    ${True}
    ...    msg=turning the schedule on started nothing, so it would wait for a restart
    Should Not Be Equal    ${what}[after][state]    off
    ...    msg=turning the schedule on left it reporting itself off

A New Backup Folder Is Not Covered By A Backup That Was Never In It
    [Documentation]    "When did this computer last back up" is answered from what this
    ...    installation wrote **and is still in the folder it is writing to**. Measured on the first
    ...    version, which read the marker alone: a user who pointed the setting at a new folder was
    ...    told they were covered by a backup that had never been there, and the new folder stayed
    ...    empty for a day.
    ...
    ...    The folder alone would be the other wrong answer: a mirrored folder holds the other
    ...    computer\'s backups too, and another machine\'s backup does not protect this machine.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    A Scheduled Backup Was Written Here    hours_ago=${1}
    ${asked}=    Run The Schedule For    ${1}
    Should Be True    ${asked}[0] > ${{ 22 * 3600 }}
    ...    msg=a backup written an hour ago did not count, so the schedule woke far too early

    ${other}=    A Second Empty Folder
    The User Points The Backup Folder At    ${other}
    ${again}=    Run The Schedule For    ${1}
    Should Be True    ${again}[0] <= 30
    ...    msg=a brand new backup folder was reported as covered by a backup that was never in it

The Offer Of A Backup From Elsewhere Is Recomputed After Every Run
    [Documentation]    Measured on the first version: the folder held a foreign
    ...    `open-garmin-insights-latest.ogibackup`, the rotation promoted it to `last-week` and
    ...    wrote its own `latest` -- and `/api/meta` went on offering `latest`, which by then held
    ...    this computer\'s own data. The notice would have been a lie, and accepting it would have
    ...    restored a different file from the one the user agreed to.
    ...
    ...    The foreign backup itself survives, under the other name. What was wrong was the name.
    [Tags]    smoke    cloud    encrypted
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding The Backup Password
    ${theirs}=    A Backup From Another Computer Is The Cloud Latest
    Run The Schedule For    ${1}

    ${offers}=    The Offer After Each Run
    Length Should Be    ${offers}    1
    ...    msg=the offer was not recomputed after the scheduled backup ran
    Should Not Be Equal    ${offers}[0]    ${theirs}
    ...    msg=the offer still named the file the rotation had just overwritten with our own backup
    Should Be Equal    ${offers}[0]    open-garmin-insights-last-week.ogibackup
    ...    msg=the offer lost track of the foreign backup the rotation moved

Stopping The Schedule Waits For A Backup That Is Still Being Written
    [Documentation]    Cancelling the task does not stop the thread: `asyncio.to_thread` hands back
    ...    a future, and cancelling the await returns at once while the export carries on. So
    ...    "cancellation is awaited" is only true if something waits for that future.
    ...
    ...    It matters because the archive is assembled under a temporary name and renamed into
    ...    place only when complete. A write still running when the process exits leaves a
    ...    `.partial` file in a folder a sync client watches, which is exactly what the atomic write
    ...    exists to prevent.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    ${what}=    Stopping It While It Writes
    Should Be Equal    ${what}[export_started]    ${True}
    ...    msg=the export never started, so this test would pass whatever stopping did
    Should Be Equal    ${what}[while_writing][export_finished]    ${False}
    ...    msg=the export finished on its own, so this test proved nothing
    Should Be Equal    ${what}[while_writing][stop_returned]    ${False}
    ...    msg=stopping returned while a backup was still being written to the folder
    Should Be Equal    ${what}[after][export_finished]    ${True}
    ...    msg=the export never finished
