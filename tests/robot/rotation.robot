*** Settings ***
Documentation       The two files a synchronised folder keeps, and the order that makes replacing
...                 them safe. A sync client mirrors a folder, so a nightly backup under a fresh
...                 name fills the user's cloud quota with copies of a database that mostly did
...                 not change; `latest` and `last-week` are overwritten in place instead.
...
...                 The order is the feature. The new file is verified **before** anything is
...                 promoted, because promoting first and then finding the new file unreadable
...                 would already have destroyed the older of the two copies. The clock is
...                 simulated: a promotion that happens after seven days cannot be tested against
...                 the real one, and a test that waits a week is a test nobody runs.
...
...                 The failure case simulates the **disk**, not the code: `write_backup` runs
...                 for real and a byte of the file it produced is flipped before the rotation
...                 reads it back, which is a half-synced download or a bad sector. The
...                 verification that catches it is the real one.

Library             OgiRotation    WITH NAME    Cloud
Library             Collections

Force Tags          backup    rotation

Test Teardown       Cloud.Close


*** Variables ***
${LATEST}           open-garmin-insights-latest.ogibackup
${LAST_WEEK}        open-garmin-insights-last-week.ogibackup


*** Test Cases ***
The First Turn Leaves One File Under A Fixed Name
    [Documentation]    Nothing to promote yet, so the folder holds exactly one backup and it is
    ...    named for the slot rather than for the day. A timestamped name would be a new file
    ...    every night, which is the thing this exists to avoid.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    ${result}=    Cloud.Rotate On Day    ${0}
    Should Be Equal    ${result}[latest]    ${LATEST}
    Should Be Equal    ${result}[last_week]    ${EMPTY}
    Should Be Equal    ${result}[promoted]    ${False}
    ${files}=    Cloud.Files In The Cloud Folder
    Should Be Equal    ${files}    ${{ ['${LATEST}'] }}
    ...    msg=the first turn left something besides the one file it is allowed

The Second Turn Fills The Weekly Slot Straight Away
    [Documentation]    `last-week` missing counts as reason to promote, so the second backup ever
    ...    written already gives the user two files rather than one. ADR 0012 chose it that way
    ...    and it is worth keeping: the alternative leaves somebody with a single copy for their
    ...    whole first week, which is exactly when a restore is most likely to be needed.
    ...
    ...    The cost is that for a short while both files hold the same day. It resolves on the
    ...    next turn, because from then on promotion needs seven days of difference.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Add A Row To The Database
    ${result}=    Cloud.Rotate On Day    ${0}
    Should Be Equal    ${result}[promoted]    ${True}
    ...    msg=the second backup left the weekly slot empty, so there was still only one copy
    ${files}=    Cloud.Files In The Cloud Folder
    Should Be Equal    ${files}    ${{ sorted(['${LATEST}', '${LAST_WEEK}']) }}
    ${rows}=    Cloud.Rows Recorded In    ${LATEST}    weight
    Should Be Equal As Integers    ${rows}    1
    ...    msg=latest is still the older backup, so the newer one was written and thrown away

Six Days Between The Two Files Is Not Yet A Week
    [Documentation]    The boundary, from below. The seven days are measured **between the two
    ...    files**, `latest` against `last-week`, not between the new backup and either of them.
    ...    That is what makes the older copy a week behind rather than a week old, and an
    ...    off-by-one here would quietly halve the history the user keeps.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Rotate On Day    ${1}
    # Now: last-week is day 0, latest is day 1.
    Cloud.Rotate On Day    ${6}
    # Now: last-week is day 0, latest is day 6 — six days apart.
    ${result}=    Cloud.Rotate On Day    ${9}
    Should Be Equal    ${result}[promoted]    ${False}
    ...    msg=six days between the two files was treated as a week
    ${day}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Should Be Equal    ${day}    2026-01-01
    ...    msg=the weekly copy was replaced before it was a week behind

Seven Days Between The Two Files Promotes
    [Documentation]    The boundary, from above. What lands in the weekly slot is the backup from
    ...    a week earlier, not a second copy of today.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Rotate On Day    ${1}
    Cloud.Add A Row To The Database
    Cloud.Rotate On Day    ${7}
    # Now: last-week is day 0, latest is day 7 — seven days apart.
    ${result}=    Cloud.Rotate On Day    ${9}
    Should Be Equal    ${result}[promoted]    ${True}
    ...    msg=seven days between the two files did not promote
    ${files}=    Cloud.Files In The Cloud Folder
    Should Be Equal    ${files}    ${{ sorted(['${LATEST}', '${LAST_WEEK}']) }}

    ${old_day}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Should Be Equal    ${old_day}    2026-01-08
    ...    msg=the weekly copy is not the backup that was latest a week ago
    ${new_day}=    Cloud.The Day Recorded In    ${LATEST}
    Should Be Equal    ${new_day}    2026-01-10
    ${old_rows}=    Cloud.Rows Recorded In    ${LAST_WEEK}    weight
    Should Be Equal As Integers    ${old_rows}    1
    ...    msg=the promoted file is not the database as it stood when it was written

The Folder Never Grows Past Two Files
    [Documentation]    Ten turns, more than a week apart each time. This is the promise the whole
    ...    design makes to somebody's cloud quota, so it is asserted rather than reasoned about.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    FOR    ${turn}    IN RANGE    10
        ${day}=    Evaluate    ${turn} * 8
        Cloud.Add A Row To The Database    ${turn}
        Cloud.Rotate On Day    ${day}
        ${files}=    Cloud.Files In The Cloud Folder
        Length Should Be    ${files}    ${{ 1 if ${turn} == 0 else 2 }}
        ...    msg=turn ${turn} left a folder that is not the two files it promises
    END
    # Ten backups were written. Two are left, and they are the two most recent turns.
    ${day}=    Cloud.The Day Recorded In    ${LATEST}
    Should Be Equal    ${day}    2026-03-14
    ${older}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Should Be Equal    ${older}    2026-03-06
    ...    msg=the older of the two is not the turn before last

A New Backup That Does Not Verify Keeps Both Existing Files
    [Documentation]    The reason verification comes before promotion rather than after it.
    ...    Promoting first and then discovering the new file is unreadable would already have
    ...    destroyed the older of the two copies, and a backup nobody has read back is not a
    ...    backup. Required by name in the project's testing rules.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Add A Row To The Database
    Cloud.Rotate On Day    ${7}
    ${before}=    Cloud.Files In The Cloud Folder
    Length Should Be    ${before}    2
    ${latest_before}=    Cloud.The Day Recorded In    ${LATEST}
    ${weekly_before}=    Cloud.The Day Recorded In    ${LAST_WEEK}

    ${code}=    Cloud.Rotating On Day With A Damaged Write Fails With    ${21}
    Should Be Equal    ${code}    rotation_unverified
    ...    msg=a backup that could not be read back was promoted into the folder anyway

    ${after}=    Cloud.Files In The Cloud Folder
    Should Be Equal    ${after}    ${before}
    ...    msg=the damaged file was left in the folder, so it holds more than its two
    Should Be Equal    ${{ sorted($after) }}    ${{ sorted(['${LATEST}', '${LAST_WEEK}']) }}
    ...    msg=a part-written file was left behind under a name of its own

    ${latest_after}=    Cloud.The Day Recorded In    ${LATEST}
    Should Be Equal    ${latest_after}    ${latest_before}
    ...    msg=latest was replaced by a backup that did not verify
    ${weekly_after}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Should Be Equal    ${weekly_after}    ${weekly_before}
    ...    msg=the week-old copy was destroyed to make room for a file that did not verify

A Damaged Latest Is Overwritten, Never Promoted
    [Documentation]    If the file in the `latest` slot is the unreadable one — a half-synced
    ...    download, say — promoting it would delete a good week-old backup to make room for a
    ...    corrupt one. The user would be left with two files and no backup.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Add A Row To The Database
    Cloud.Rotate On Day    ${7}
    ${weekly_before}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Cloud.Wreck The File Called    ${LATEST}

    ${result}=    Cloud.Rotate On Day    ${30}
    Should Be Equal    ${result}[promoted]    ${False}
    ...    msg=an unreadable latest was moved into the weekly slot, over a good backup
    ${weekly_after}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Should Be Equal    ${weekly_after}    ${weekly_before}
    ...    msg=the good week-old copy was replaced by one that cannot be read
    ${day}=    Cloud.The Day Recorded In    ${LATEST}
    Should Be Equal    ${day}    2026-01-31
    ...    msg=the damaged file is still in the latest slot

A Turn That Never Finished Leaves Nothing Behind
    [Documentation]    A crash between writing the new file and renaming it to `latest` leaves a
    ...    `-rotating` file in a folder whose whole promise is exactly two. They are cleared at
    ...    the start of a turn rather than the end of one, so a turn that never reached its end
    ...    is still cleaned up.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Leave A File From An Unfinished Turn
    ${before}=    Cloud.Files In The Cloud Folder
    Length Should Be    ${before}    2
    ...    msg=the leftover was not created, so this test proves nothing

    Cloud.Rotate On Day    ${1}
    ${after}=    Cloud.Files In The Cloud Folder
    Should Be Equal    ${after}    ${{ sorted(['${LATEST}', '${LAST_WEEK}']) }}
    ...    msg=a file from an unfinished turn is still in the folder

A Rotation Without A Password Is Refused And Changes Nothing
    [Documentation]    A folder a sync client mirrors is a folder whose contents leave the
    ...    computer, and what leaves this application is encrypted. An unencrypted cloud backup
    ...    would put every GPS position, among them the ones at the user's front door, into
    ...    somebody else's storage.
    ...
    ...    The second half is the ordering promise: a refused rotation leaves both existing files
    ...    exactly as they were.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Rotate On Day    ${7}
    ${before}=    Cloud.Files In The Cloud Folder
    Length Should Be    ${before}    2

    ${code}=    Cloud.Rotating On Day Fails With    ${14}    ${EMPTY}
    Should Be Equal    ${code}    cloud_needs_password
    ...    msg=a folder a sync client mirrors accepted an unencrypted backup

    ${after}=    Cloud.Files In The Cloud Folder
    Should Be Equal    ${after}    ${before}
    ...    msg=a refused rotation changed the folder anyway

An Unreadable Weekly Copy Is Replaced Rather Than Kept
    [Documentation]    A file nobody can open occupying the slot meant for the older copy would
    ...    leave the user with one backup while the folder showed two.
    [Tags]    smoke
    Cloud.Open A Database To Back Up
    Cloud.Rotate On Day    ${0}
    Cloud.Rotate On Day    ${7}
    Cloud.Wreck The File Called    ${LAST_WEEK}
    ${result}=    Cloud.Rotate On Day    ${8}
    Should Be Equal    ${result}[promoted]    ${True}
    ...    msg=an unreadable weekly copy was left in place as though it were a backup
    ${day}=    Cloud.The Day Recorded In    ${LAST_WEEK}
    Should Be Equal    ${day}    2026-01-08
