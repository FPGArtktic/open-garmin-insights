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
    A Sleep Of About A Day    ${asked}[1]
    ...    after writing a backup the schedule did not sleep a day, so it is polling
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
    ...
    ...    An offer from another computer is standing here too, which would also hold the
    ...    schedule. The missing password wins: with none stored nothing can be written, so
    ...    nothing is at risk, and it is the blocker the user has to clear first. Reporting the
    ...    hold would name the second problem and hide the first.
    [Tags]    smoke    cloud
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding Nothing
    A Backup From Elsewhere Is Being Offered    open-garmin-insights-latest.ogibackup
    Run The Schedule For    ${2}
    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    0
    ...    msg=a scheduled backup was written into a mirrored folder with no password to encrypt it
    ${state}=    The Schedule State
    Should Be Equal    ${state}    needs_password
    ...    msg=a schedule blocked both ways reported the hold and hid the missing password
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
    A Sleep Of About A Day    ${asked}[1]
    ...    after a failure the schedule retried within seconds instead of next interval
    A Sleep Of About A Day    ${asked}[2]
    ...    the schedule settled into a retry loop rather than backing off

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

Waking The Schedule Works Out The Due Time Again, It Does Not Take A Backup
    [Documentation]    Measured on the first version of the wake, which reported nothing back:
    ...    `set_settings` is called for **any** settings change, so switching the interface to
    ...    Polish woke the schedule, and the schedule fell straight through to the write. Every
    ...    language toggle took a backup -- burning a keep-last-N slot, or rewriting `latest` in a
    ...    folder a sync client uploads.
    ...
    ...    A wake means "read the settings again and work out when the next one is due". It never
    ...    means "one is due now".
    ...
    ...    This is the one case the recording sleeper cannot reach: it returns at once, so the
    ...    event never wins the race. Here the sleeper parks and the event is set.
    [Tags]    smoke
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    A Scheduled Backup Was Written Here    hours_ago=${1}
    ${what}=    Waking It While It Sleeps
    Should Be Equal As Integers    ${what}[runs]    0
    ...    msg=being woken by a settings change took a backup that was not due
    Should Not Be Equal    ${what}[state]    running
    ...    msg=the schedule was left mid-write after a wake
    Length Should Be    ${what}[slept_for]    2
    ...    msg=the schedule did not go back to sleep after being woken
    Should Be True    ${what}[slept_for][1] > ${{ 22 * 3600 }}
    ...    msg=after a wake the schedule did not sleep out the remainder of the interval

A Cloud Run Is Held While A Backup From Another Computer Is Still Offered
    [Documentation]    Measured, and it is the reason this hold exists: with a foreign `latest`
    ...    **and** a foreign `last-week` in the folder -- what a second computer that has been
    ...    running a while leaves -- one scheduled rotation destroys their newest backup and leaves
    ...    the Data screen offering their older one.
    ...
    ...    The first measurement of this said the foreign backup survived under the other name. It
    ...    had `last-week` missing, which is the rotation's promote-anyway case and the only
    ...    arrangement in which that is true.
    ...
    ...    The window is the part that settles it. The offer appears at start-up and the first
    ...    scheduled run is twenty seconds later, because nothing of ours is in the folder yet. So
    ...    the schedule holds, visibly, until the user accepts or dismisses: a late backup against
    ...    the only copy another computer held.
    [Tags]    smoke    cloud    encrypted
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding The Backup Password
    ${pair}=    A Foreign Cloud Pair Is In The Folder
    A Backup From Elsewhere Is Being Offered    ${pair}[latest]
    Run The Schedule For    ${2}

    ${written}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${written}    0
    ...    msg=the schedule rotated while a backup from another computer was still being offered
    ${state}=    The Schedule State
    Should Be Equal    ${state}    holding
    ...    msg=a schedule held for a pending offer did not say so
    ${code}=    The Schedule Code
    Should Be Equal    ${code}    backup_from_elsewhere_pending
    ${theirs}=    How Many Of Their Backups Are Left
    Should Be Equal As Integers    ${theirs}    2
    ...    msg=a backup from another computer was destroyed before the user answered the offer

Dismissing The Offer Releases The Hold
    [Documentation]    The hold is not a dead end. Dismissing is the user saying they do not want
    ...    that backup, so the schedule runs -- and it runs then rather than at the next due time,
    ...    which for a weekly schedule would be a week away. `POST /api/backup/seen` and the
    ...    restore endpoint both wake it for that reason.
    [Tags]    smoke    cloud    encrypted
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding The Backup Password
    ${pair}=    A Foreign Cloud Pair Is In The Folder
    A Backup From Elsewhere Is Being Offered    ${pair}[latest]
    Run The Schedule For    ${1}
    ${held}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${held}    0
    ...    msg=the hold did not take effect, so this test proves nothing about releasing it

    The User Dismisses The Offer
    Run The Schedule For    ${1}
    ${after}=    How Many Backups It Wrote
    Should Be Equal As Integers    ${after}    1
    ...    msg=the schedule stayed held after the user dismissed the offer
    ${state}=    The Schedule State
    Should Be Equal    ${state}    waiting
    ...    msg=a schedule that has since run still reported itself held

A Schedule Turned Off And On Again Does Not Report Itself Off For Ever
    [Documentation]    A ride-along, and a quiet one: the state only goes back to "waiting" when
    ...    `code` is clear, which is what makes a reported problem survive the wait. Going `off`
    ...    used to leave the old code behind, so a schedule turned off while it was blocked and
    ...    then turned on again would run and go on saying it was off.
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding Nothing
    Run The Schedule For    ${1}
    ${blocked}=    The Schedule Code
    Should Be Equal    ${blocked}    no_password
    ...    msg=the schedule was not blocked, so this test proves nothing about clearing the reason

    The User Changes The Schedule To    off
    Run The Schedule For    ${1}
    ${code}=    The Schedule Code
    Should Be Equal    ${code}    ${EMPTY}
    ...    msg=turning the schedule off left the old reason behind, so turning it on would stick

A Failure Nobody Foresaw Is Reported, Not Fatal
    [Documentation]    `BackupError` and `OSError` are the two that were thought of. Anything else
    ...    -- a `ValueError` from a library two levels down -- used to end the task, leaving the
    ...    state on "running" for ever and re-raising at shutdown. A user would see a schedule that
    ...    claims to be writing a backup and never writes another, with nothing on screen to say
    ...    otherwise.
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Ordinary
    ${what}=    An Unforeseen Failure In The Write
    Should Be Equal    ${what}[state]    failed
    ...    msg=an unforeseen failure left the schedule claiming to be writing a backup
    Should Be Equal    ${what}[code]    unexpected_error
    Should Be Equal As Integers    ${what}[runs]    0
    A Sleep Of About A Day    ${what}[slept_for][1]
    ...    an unforeseen failure was retried within seconds instead of next interval

Only The Settings The Schedule Reads Wake It
    [Documentation]    The schedule reads three settings. Waking it for the interface language is
    ...    not free: a schedule blocked for want of a password reads the keyring on its next pass,
    ...    and on some systems that is a password prompt the user did not ask for.
    ...
    ...    It used to be far worse -- a wake took a backup, so every language toggle wrote one --
    ...    and that is fixed in `_wait`. This is the second line of defence, not the first.
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    ${woken}=    Which Settings Changes Wake The Schedule
    Should Be Equal    ${woken}[backup_schedule]    ${True}
    ...    msg=changing the schedule itself did not reach the schedule
    Should Be Equal    ${woken}[backup_dir]    ${True}
    ...    msg=changing the backup folder did not reach the schedule
    Should Be Equal    ${woken}[backup_keep]    ${True}
    ...    msg=changing the retention limit did not reach the schedule
    Should Be Equal    ${woken}[language]    ${False}
    ...    msg=switching the interface language woke the backup schedule
    Should Be Equal    ${woken}[units]    ${False}
    ...    msg=switching the unit system woke the backup schedule
    Should Be Equal    ${woken}[offline]    ${False}
    ...    msg=switching offline mode woke the backup schedule

A Password Stored While It Waits Gets A Backup Written, Not Another Week Of Waiting
    [Documentation]    The other half of what `PUT /api/backup/password` promises. `backup.robot`
    ...    shows the endpoint asks for a wake; this shows what the wake is worth. Without it the
    ...    user would set a password, be told it was stored, and watch the schedule go on saying
    ...    it needs one -- for a day on a daily schedule, a week on a weekly one, because the
    ...    no-password branch backs off a whole interval like every other failure.
    ...
    ...    The back-off is cleared by being *consumed*: it is read into the due time at the top of
    ...    the loop, so a wake that sends the loop round again recomputes from the schedule rather
    ...    than from the failure. That is worth a test rather than a reading of the code, because
    ...    the ordering of those two lines is the whole behaviour.
    [Tags]    smoke    schedule    keyring
    A Database And An Empty Backup Folder
    The Schedule Is    daily
    The Folder Looks Mirrored
    A Keyring Holding Nothing
    ${what}=    Storing The Password And Waking It

    Should Be Equal    ${what}[stuck_state]    needs_password
    ...    msg=the schedule did not stop for the missing password, so this proves nothing about recovering
    Should Be Equal    ${what}[stuck_code]    no_password
    ...    msg=it stopped, but not for the reason this test is about
    Should Be Equal As Integers    ${what}[wrote_before]    0
    ...    msg=a backup was written before the password was there to encrypt it with

    Should Be Equal As Integers    ${what}[wrote_after]    1
    ...    msg=the password was stored and the schedule was woken, and it still wrote nothing
    Should Be Equal    ${what}[code_after]    ${EMPTY}
    ...    msg=it wrote the backup but still reports the problem it no longer has


*** Keywords ***
A Sleep Of About A Day
    [Arguments]    ${seconds}    ${why}
    [Documentation]    A day, give or take the time the pass itself took.
    ...
    ...    The schedule sleeps `due - now()`, so every second spent writing a backup comes off
    ...    the sleep. An exact 86400 therefore only holds when the whole pass finishes inside one
    ...    second, which is true on an idle Linux runner and false on a loaded Windows one --
    ...    measured in CI at 86398, on a commit that changed nothing in the schedule.
    ...
    ...    A minute of slack keeps the claim sharp. What this is distinguishing is a day from a
    ...    poll, and anything polling asks for seconds.
    Should Be True    ${seconds} > ${{ 86400 - 60 }}
    ...    ${why}: it asked for ${seconds} seconds
    Should Be True    ${seconds} <= 86400
    ...    the schedule asked to sleep ${seconds} seconds, which is longer than its own interval
