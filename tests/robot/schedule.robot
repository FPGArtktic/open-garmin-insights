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

Keep Last N Deletes Our Old Copies And Nothing Else
    [Documentation]    Retention is the one place a bug deletes data on purpose, so it works from
    ...    the list of backups **this installation wrote** rather than from a glob. A glob cannot
    ...    tell an ordinary scheduled copy from the undo written before a restore, or from a
    ...    backup a sync client brought from another computer which may be the only copy of what
    ...    that computer held.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily    keep=${2}
    The Folder Looks Ordinary
    A Backup Was Written Here    hours_ago=${5}
    A Backup Was Written Here    hours_ago=${4}
    A Backup Was Written Here    hours_ago=${3}
    ${safety}=    A Safety Copy Is In The Folder
    ${theirs}=    A Backup From Another Computer Is In The Folder
    Run The Schedule For    ${1}

    ${files}=    The Files In The Folder
    Should Contain    ${files}    ${safety}
    ...    msg=keep-last-N deleted the undo written before a restore
    Should Contain    ${files}    ${theirs}
    ...    msg=keep-last-N deleted a backup that arrived from another computer
    # Two of ours, plus the two it must not touch.
    Length Should Be    ${files}    4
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
