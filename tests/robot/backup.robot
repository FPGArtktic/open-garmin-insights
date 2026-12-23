*** Settings ***
Documentation       The backup file: a ZIP of Parquet, the settings, and a manifest that names
...                 every file with its SHA-256.
...
...                 This suite covers writing one and checking one. Restoring is separate on
...                 purpose: a file that cannot be verified must never be restored, so the
...                 checking has to stand on its own first.
...
...                 Every archive is read back through `zipfile`, `json` and DuckDB's own Parquet
...                 reader rather than through the writer's helpers. The one exception is
...                 `verify_backup`, which is the thing under test.

Library             OgiBackup
Library             OgiKeyring
Library             OgiSecrets
Library             Collections
Library             String

Suite Setup         Load Developer Secrets
Test Setup          Open A Database With A Little Of Everything
Test Teardown       Close The Database


*** Variables ***
# A value no real row would hold, planted so that the scan for a secret can be seen working
# before it is trusted when it finds nothing.
${CANARY}=              OGI-CANARY-b4d1e7-DO-NOT-SHIP

# Long enough to pass the floor, because the floor is length and nothing else.
${PASSWORD}=            a-long-enough-password
${WRONG_PASSWORD}=      a-different-password


*** Test Cases ***
A Backup Holds One Parquet File Per Table, The Settings And A Manifest
    [Documentation]    The three things ADR 0012 says are in it, and nothing else. A table that
    ...    a later migration adds appears here without this test being touched, because the list
    ...    is read from the database rather than written down.
    [Tags]    smoke    backup
    ${tables}=    Tables In The Database
    ${path}=    Write A Backup
    ${members}=    Members In    ${path}

    ${expected}=    Create List    manifest.json    settings.json
    FOR    ${table}    IN    @{tables}
        IF    '${table}' not in ('schema_migration', 'off_product')
            Append To List    ${expected}    tables/${table}.parquet
        END
    END
    Sort List    ${expected}
    Lists Should Be Equal    ${members}    ${expected}

The Archive Carries No SQL, And So No Local Path
    [Documentation]    DuckDB's own export writes schema.sql and load.sql beside the Parquet
    ...    files, and load.sql spells out the absolute path of every one of them. Shipping it
    ...    would put a local path inside the archive for no reason, and SQL that arrived in an
    ...    uploaded file is never executed here.
    [Tags]    backup    privacy
    ${path}=    Write A Backup
    ${members}=    Members In    ${path}
    FOR    ${member}    IN    @{members}
        Should Not End With    ${member}    .sql
    END
    ${text}=    All Archive Text    ${path}
    Should Not Contain    ${text}    COPY activity FROM

The One Table A Backup Does Not Carry Is The Migration Log
    [Documentation]    Restoring applies the migrations itself, which writes that table's rows,
    ...    so carrying them would collide on the primary key. The schema version is in the
    ...    manifest instead, which is what a restore reads.
    [Tags]    backup
    ${path}=    Write A Backup
    ${members}=    Members In    ${path}
    Should Not Contain    ${members}    tables/schema_migration.parquet
    ${manifest}=    The Manifest In    ${path}
    ${this_build}=    The Schema Version Of This Build
    Should Be Equal As Integers    ${manifest}[schema_version]    ${this_build}

The Open Food Facts Catalogue Is Not In A Backup
    [Documentation]    ADR 0018: a public catalogue the user downloaded and can download again
    ...    would add at least 113 MB to every backup, rewritten on every scheduled cloud run. The
    ...    sample database holds a catalogue row, so this looks at a table with something in it
    ...    to leave out, and the manifest must not count it either.
    [Tags]    smoke    backup    catalogue
    ${in_catalogue}=    Rows In Table    off_product
    Should Be Equal As Integers    ${in_catalogue}    1
    ${path}=    Write A Backup
    ${members}=    Members In    ${path}
    Should Not Contain    ${members}    tables/off_product.parquet
    ${manifest}=    The Manifest In    ${path}
    Dictionary Should Not Contain Key    ${manifest}[tables]    off_product

Every Row Is In The File, And The Manifest Says How Many
    [Documentation]    Counted three ways: in the database, in the Parquet file as a stranger's
    ...    DuckDB would read it, and in the manifest. A figure that agrees with itself but not
    ...    with the data would pass a comparison against only one of them.
    [Tags]    smoke    backup
    ${path}=    Write A Backup
    ${tables}=    Tables The Backup Carries    ${path}
    Should Be True    len(${tables}) >= 18
    FOR    ${table}    IN    @{tables}
        ${in_database}=    Rows In Table    ${table}
        ${in_file}=    Rows Actually In    ${path}    ${table}
        ${in_manifest}=    Rows Recorded For    ${path}    ${table}
        Should Be Equal As Integers    ${in_file}    ${in_database}
        ...    msg=${table}: the Parquet file holds ${in_file} rows, the database ${in_database}
        Should Be Equal As Integers    ${in_manifest}    ${in_database}
        ...    msg=${table}: the manifest claims ${in_manifest} rows, the database ${in_database}
    END

A Table's Columns Survive The Round Trip
    [Documentation]    Every column the schema declares is in the Parquet file, in order. A
    ...    restore loads by column name, so a column silently missing here would restore as NULL
    ...    for every row and nothing would say so.
    [Tags]    backup
    ${path}=    Write A Backup
    FOR    ${table}    IN    activity    weight    food_log    activity_record
        ${in_file}=    Columns Actually In    ${path}    ${table}
        ${in_schema}=    Columns Of Table    ${table}
        Lists Should Be Equal    ${in_file}    ${in_schema}    ignore_order=${True}
        ...    msg=${table}: the Parquet file and the schema disagree about the columns
    END

The Settings Travel With The Backup
    [Documentation]    So a restore onto a new machine does not come up in the wrong language.
    [Tags]    backup
    ${path}=    Write A Backup    language=pl
    ${settings}=    The Settings In    ${path}
    Should Be Equal    ${settings}[language]    pl
    Should Be Equal    ${settings}[units]    metric

A Backup Carries No Secret
    [Documentation]    No token, no API key, no password: after restoring onto a new machine the
    ...    user signs in to Garmin again. The scan is first shown finding a planted value, so a
    ...    green result is evidence rather than a property of an empty database.
    [Tags]    smoke    backup    privacy
    Plant A Canary In The Database    ${CANARY}
    ${path}=    Write A Backup
    ${text}=    All Archive Text    ${path}
    Should Contain    ${text}    ${CANARY}
    ...    msg=the scan cannot find a value that is definitely in the archive, so it proves nothing

    ${configured}=    Secret Is Configured    OGI_GARMIN_API_KEY
    IF    ${configured}
        ${leaked}=    Secret Appears In Text    OGI_GARMIN_API_KEY    ${text}
        Should Not Be True    ${leaked}
    ELSE
        Log    No OGI_GARMIN_API_KEY in .env, so there is no developer key to look for.
    END
    FOR    ${word}    IN    password    api_key    access_token    refresh_token
        Should Not Contain    ${text}    ${word}
    END

The Creation Time Is Readable Without Reading The Data
    [Documentation]    It is what lets the application notice a newer backup in a folder, and for
    ...    an encrypted file it must be readable without the password.
    [Tags]    backup
    ${path}=    Write A Backup
    ${when}=    The Creation Time In    ${path}
    Should Be Equal    ${when}    2026-12-20T11:05:00+00:00

The Newest Backup Is The One Whose Own Header Is Newest
    [Documentation]    Never the newest modification time: a sync client rewrites that when it
    ...    downloads a file, so a copy that arrived from another computer this morning would look
    ...    like the newest backup there is.
    [Tags]    backup
    ${first}=    Write A Backup
    ${second}=    Write A Backup
    Put A File That Is Not A Backup In The Folder    open-garmin-insights-99999999-2359.ogibackup
    ${newest}=    The Newest Backup In The Folder
    Should Not Be Equal    ${newest}    ${EMPTY}
    Should Not Contain    ${newest}    99999999
    ...    msg=a file that is not a backup at all was taken for the newest one

Two Backups In One Minute Do Not Overwrite Each Other
    [Documentation]    The stamp is to the minute, so without a counter the second would replace
    ...    the first, which for a backup means losing the only copy there was.
    [Tags]    backup
    ${first}=    Write A Backup
    ${second}=    Write A Backup
    Should Not Be Equal    ${first}    ${second}
    ${files}=    Files In The Backup Folder
    Length Should Be    ${files}    2

A Backup That Checks Out Says So
    [Documentation]    Every file the manifest names is present with the right SHA-256, and the
    ...    archive holds nothing else.
    [Tags]    smoke    backup
    ${path}=    Write A Backup
    ${verdict}=    Verifying Says    ${path}
    Should Be Equal    ${verdict}    ok

A Changed Byte Inside A Table Is Caught
    [Documentation]    Not by a different hash: a flipped bit in a compressed member makes the
    ...    decompressor fail first. Either way the file is not the one that was written, which is
    ...    the answer the caller needs.
    [Tags]    smoke    backup
    ${path}=    Write A Backup
    ${damaged}=    A Copy With A Flipped Byte Inside    ${path}    meal_slot
    ${verdict}=    Verifying Says    ${damaged}
    Should Be Equal    ${verdict}    checksum_mismatch

A File Smuggled In Beside The Checked Ones Is Caught
    [Documentation]    The manifest names what is checked, so anything it does not name would
    ...    otherwise travel inside a verified archive unexamined.
    [Tags]    backup
    ${path}=    Write A Backup
    ${tampered}=    A Copy With An Extra File    ${path}    tables/surprise.parquet
    ${verdict}=    Verifying Says    ${tampered}
    Should Be Equal    ${verdict}    unknown_member

A Member The Manifest Names But The Archive Lacks Is Caught
    [Tags]    backup
    ${path}=    Write A Backup
    ${gutted}=    A Copy Without    ${path}    tables/weight.parquet
    ${verdict}=    Verifying Says    ${gutted}
    Should Be Equal    ${verdict}    missing_member

A Truncated File Is Not Mistaken For A Backup
    [Tags]    backup
    ${path}=    Write A Backup
    ${cut}=    A Copy Cut Short    ${path}
    ${verdict}=    Verifying Says    ${cut}
    Should Be Equal    ${verdict}    not_a_backup

Something That Is Not An Archive Is Refused
    [Tags]    backup
    Put A File That Is Not A Backup In The Folder    notes.ogibackup
    ${folder}=    The Backup Folder
    ${verdict}=    Reading The Manifest Says    ${folder}/notes.ogibackup
    Should Be Equal    ${verdict}    not_a_backup

A Backup From A Newer Build Is Refused, Not Guessed At
    [Documentation]    A format version this build does not know means a layout it does not know.
    ...    Reading it anyway would be guessing with the user's only copy of their data.
    [Tags]    smoke    backup
    ${path}=    Write A Backup
    ${newer}=    A Copy Whose Manifest Says    ${path}    format_version=${99}
    ${verdict}=    Reading The Manifest Says    ${newer}
    Should Be Equal    ${verdict}    backup_too_new

A Manifest Missing A Key Says Which One
    [Tags]    backup
    ${path}=    Write A Backup
    ${broken}=    A Copy Whose Manifest Says    ${path}    created_at=<<drop>>
    ${verdict}=    Reading The Manifest Says    ${broken}
    Should Be Equal    ${verdict}    manifest_incomplete

A ZIP That Is Not One Of Ours Is Not A Backup
    [Documentation]    The manifest names the format, so another application's archive is
    ...    refused before anything inside it is read.
    [Tags]    backup
    ${path}=    Write A Backup
    ${foreign}=    A Copy Whose Manifest Says    ${path}    format=some-other-application
    ${verdict}=    Reading The Manifest Says    ${foreign}
    Should Be Equal    ${verdict}    not_a_backup

A Backup Of A Closed Database Says So Instead Of Raising
    [Documentation]    The case a backup taken while the application shuts down would hit.
    [Tags]    backup
    Close The Database
    ${code}=    Writing A Backup Fails With
    Should Be Equal    ${code}    database_unreadable
    [Teardown]    No Operation

A Destination That Cannot Be Made Is Reported As Such
    [Tags]    backup
    ${folder}=    The Backup Folder
    Put A File That Is Not A Backup In The Folder    in-the-way
    ${code}=    Writing A Backup Fails With    ${folder}/in-the-way/deeper
    Should Be Equal    ${code}    destination_unwritable

A Failed Write Says Why, And Its Own Cleanup Never Becomes The Failure
    [Documentation]    The half-written archive is removed when a write fails. Here removing it
    ...    is itself impossible, because a directory sits under that name, and the caller must
    ...    still be told that the write failed rather than being handed the cleanup's own error.
    ...    That is the mistake this project already made once, in the plain export.
    [Tags]    smoke    backup
    Put A Directory Where The Partial Archive Goes
    ${code}=    Writing A Backup Fails With
    Should Be Equal    ${code}    write_failed
    ${files}=    Files In The Backup Folder
    Should Be Empty    ${files}
    ...    msg=a failed backup left a file in the folder: ${files}

A Staging Area That Cannot Be Made Is Reported Rather Than Raised
    [Documentation]    The other half of the failure path, which fails before the archive is
    ...    written. It cannot show the cleanup working, so it is a separate case that only
    ...    checks the code and that the folder is untouched.
    [Tags]    backup
    ${code}=    Writing Into A Broken Staging Area Fails With
    Should Be Equal    ${code}    write_failed
    ${files}=    Files In The Backup Folder
    Should Be Empty    ${files}
    ...    msg=a failed backup left something in the folder: ${files}

Restoring Puts Back Exactly What Was There
    [Documentation]    Not only the row counts: every row of four tables is compared as text in
    ...    a fixed order. A restore that loaded the right number of wrong rows would satisfy a
    ...    comparison of counts alone.
    [Tags]    smoke    backup    restore
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    ${activity}=    Contents Of Table    activity    activity_id
    ${food}=    Contents Of Table    food_item    food_item_id
    ${slots}=    Contents Of Table    meal_slot    meal_slot_id
    ${weights}=    Contents Of Table    weight    day

    Wreck The Database
    ${gone}=    Rows In Table    food_item
    Should Be Equal As Integers    ${gone}    0

    ${result}=    Restore From    ${path}
    ${this_build}=    The Schema Version Of This Build
    Should Be Equal As Integers    ${result}[schema_version_restored]    ${this_build}
    Should Be Equal As Integers    ${result}[schema_version_now]    ${this_build}

    ${activity_now}=    Contents Of Table    activity    activity_id
    ${food_now}=    Contents Of Table    food_item    food_item_id
    ${slots_now}=    Contents Of Table    meal_slot    meal_slot_id
    ${weights_now}=    Contents Of Table    weight    day
    Lists Should Be Equal    ${activity}    ${activity_now}    msg=activity came back different
    Lists Should Be Equal    ${food}    ${food_now}    msg=food_item came back different
    Lists Should Be Equal    ${slots}    ${slots_now}    msg=meal_slot came back different
    Lists Should Be Equal    ${weights}    ${weights_now}    msg=weight came back different
    [Teardown]    Close The Database

A Restore Leaves The Catalogue Empty And Everything Else As It Was
    [Documentation]    The one thing in the database a restore loses, by decision (ADR 0018):
    ...    the catalogue is not in the file, and a restore replaces the whole database. The user
    ...    still has the dump it came from. Everything the user owns must come back regardless.
    [Tags]    smoke    backup    restore    catalogue
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    ${food}=    Contents Of Table    food_item    food_item_id
    ${before}=    Rows In Table    off_product
    Should Be Equal As Integers    ${before}    1

    ${result}=    Restore From    ${path}
    Dictionary Should Not Contain Key    ${result}[rows]    off_product
    ${after}=    Rows In Table    off_product
    Should Be Equal As Integers    ${after}    0
    ...    msg=a restore cannot bring back a catalogue the backup never held
    ${food_now}=    Contents Of Table    food_item    food_item_id
    Lists Should Be Equal    ${food}    ${food_now}    msg=food_item came back different
    [Teardown]    Close The Database

A Backup From Schema Version 1 Is Restored And Migrated Forward
    [Documentation]    A backup written by an older build holds the older schema. A restore
    ...    builds a database at that version, loads it, and only then migrates forward, so the
    ...    rows land in the shape they were written in. Schema version 1 has no catalogue, so the
    ...    restored database gains an empty one rather than failing on a table it never had, and
    ...    no sets or lengths. `activity` is compared on the columns it had then: version 4 added
    ...    four, and a restore must keep every value without inventing one for them.
    [Tags]    smoke    backup    restore    migrations
    [Setup]    Open A Database In A File Held At Schema Version    1
    ${path}=    Write A Backup
    ${manifest}=    The Manifest In    ${path}
    Should Be Equal As Integers    ${manifest}[schema_version]    1
    ${then}=    Columns Of Table    activity
    ${activity}=    Contents Of Table    activity    activity_id    ${then}
    ${food}=    Contents Of Table    food_item    food_item_id
    ${weights}=    Contents Of Table    weight    day
    Wreck The Database

    ${result}=    Restore From    ${path}
    ${this_build}=    The Schema Version Of This Build
    Should Be True    ${this_build} > 1
    Should Be Equal As Integers    ${result}[schema_version_restored]    1
    Should Be Equal As Integers    ${result}[schema_version_now]    ${this_build}
    ${activity_now}=    Contents Of Table    activity    activity_id    ${then}
    ${food_now}=    Contents Of Table    food_item    food_item_id
    ${weights_now}=    Contents Of Table    weight    day
    Lists Should Be Equal    ${activity}    ${activity_now}    msg=activity came back different
    Lists Should Be Equal    ${food}    ${food_now}    msg=food_item came back different
    Lists Should Be Equal    ${weights}    ${weights_now}    msg=weight came back different
    ${catalogue}=    Rows In Table    off_product
    Should Be Equal As Integers    ${catalogue}    0
    ${sets}=    Rows In Table    activity_set
    Should Be Equal As Integers    ${sets}    0
    ${added}=    Contents Of Table    activity    activity_id
    ...    ${{['pool_length_m', 'pool_length_unit', 'num_lengths', 'total_reps']}}
    FOR    ${row}    IN    @{added}
        Should Be Equal    ${row}    ${SPACE}|${SPACE}${SPACE}|${SPACE}${SPACE}|${SPACE}
        ...    msg=a column the backup never had came back with a value in it
    END
    [Teardown]    Close The Database

The Key After A Restore Is Not A Key That Was Restored
    [Documentation]    Seven tables take their primary key from a sequence, and a fresh database
    ...    file starts every one of them at 1. Seen red: without the advance this insert fails
    ...    with `Duplicate key "food_item_id: 1" violates primary key constraint`, so nothing new
    ...    can be added to any of those seven tables after a restore. It fails loudly only
    ...    because nothing upserts into a sequence-keyed table today; a writer following this
    ...    project's own idempotent-write convention would overwrite the restored row silently.
    [Tags]    smoke    backup    restore
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    Wreck The Database
    Restore From    ${path}
    ${id}=    Add A Food Item    nowy produkt
    Should Be True    ${id} > 1
    ...    msg=the sequence handed out ${id}, which a restored row already holds
    ${rows}=    Rows In Table    food_item
    Should Be Equal As Integers    ${rows}    2
    ...    msg=the insert overwrote a restored row instead of adding one
    [Teardown]    Close The Database

A Restore Under A Running Application Is Seen By Every Thread
    [Documentation]    The file is swapped inside the Database object, so the MCP server and the
    ...    API, which were handed that object when the process started, keep working. The request
    ...    handlers run off the main thread and each holds its own cursor, so a swap that only
    ...    worked for the thread that performed it would pass a single-threaded test and fail
    ...    here.
    [Tags]    smoke    backup    restore
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${before}=    Ask The Application    /api/activities
    Should Be Equal As Integers    ${before}[total]    1

    ${path}=    Write A Backup
    Wreck The Database
    Restore From    ${path}

    ${after}=    Ask The Application    /api/activities
    Should Be Equal As Integers    ${after}[total]    1
    ...    msg=the application is still answering from the database that was replaced
    ${health}=    Ask The Application    /api/health
    ${this_build}=    The Schema Version Of This Build
    Should Be Equal As Integers    ${health}[schema_version]    ${this_build}
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Restore Saves The Database It Is About To Destroy
    [Documentation]    A restore from a file that turns out to be the wrong one is otherwise
    ...    irreversible, and for one person's own training data there is no second copy.
    [Tags]    smoke    backup    restore
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    ${result}=    Restore From    ${path}
    Should Not Be Equal    ${result}[safety_backup]    ${EMPTY}
    ${saved}=    Files In The Safety Folder
    Length Should Be    ${saved}    1
    # It is the undo, and it has to be findable tomorrow. Named with the plain timestamp it was
    # indistinguishable from every manual backup in the list, so a person who restored the wrong
    # file and reloaded the screen had nothing left but their memory of a filename.
    Should Contain    ${saved}[0]    before-restore
    ...    msg=the copy taken before a restore looks like any other backup in the folder
    [Teardown]    Close The Database

A Restore That Cannot Be Trusted Leaves The Database Alone
    [Documentation]    Verification comes before anything is touched, so a damaged backup costs
    ...    the user nothing. This is the ordering the whole feature rests on.
    [Tags]    smoke    backup    restore
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    ${damaged}=    A Copy With A Flipped Byte Inside    ${path}    meal_slot
    ${code}=    Restoring From Fails With    ${damaged}
    Should Be Equal    ${code}    checksum_mismatch
    ${rows}=    Rows In Table    food_item
    Should Be Equal As Integers    ${rows}    1
    ...    msg=a refused restore changed the database anyway
    ${saved}=    Files In The Safety Folder
    Should Be Empty    ${saved}
    ...    msg=a backup was taken for a restore that was never going to happen
    [Teardown]    Close The Database

A Restore From A Newer Schema Is Refused
    [Documentation]    A backup from a build with migrations this one does not have describes
    ...    tables this one cannot make. Loading it anyway would be guessing with the user's only
    ...    copy of their data.
    [Tags]    backup    restore
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    ${newer}=    A Copy Whose Manifest Says    ${path}    schema_version=${99}
    ${code}=    Restoring From Fails With    ${newer}
    Should Be Equal    ${code}    backup_too_new
    [Teardown]    Close The Database

Restoring Leaves No Working File Behind
    [Documentation]    The new database is built in a staging area and swapped in, so the data
    ...    folder must hold the database and nothing else afterwards.
    [Tags]    backup    restore
    [Setup]    Open A Database In A File
    ${path}=    Write A Backup
    Wreck The Database
    Restore From    ${path}
    ${files}=    Files Beside The Live Database
    Length Should Be    ${files}    1
    ...    msg=the data folder holds ${files}
    [Teardown]    Close The Database

An Encrypted Backup Does Not Carry Its Data In The Clear
    [Documentation]    The canary is plainly visible in a plain archive and must not be findable
    ...    in a sealed one. Both halves are asserted, because a scan of a file that never held the
    ...    value would be green whatever the encryption did.
    [Tags]    smoke    backup    encrypted    privacy
    Plant A Canary In The Database    ${CANARY}
    ${plain}=    Write A Backup
    ${plain_text}=    All Archive Text    ${plain}
    Should Contain    ${plain_text}    ${CANARY}
    ...    msg=the canary is not even in the plain archive, so the sealed one proves nothing

    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    ${found}=    Raw Bytes Contain    ${sealed}    ${CANARY}
    Should Not Be True    ${found}    msg=the encrypted backup holds the canary in the clear

An Encrypted Backup Tells Its Age Without Its Password
    [Documentation]    A cloud folder's rotation decides what to promote from the creation time
    ...    in each file's own header, and the application may hold no password at all.
    [Tags]    smoke    backup    encrypted
    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    ${when}=    The Creation Time Without A Password    ${sealed}
    Should Be Equal    ${when}    2026-12-20T11:05:00+00:00
    ${newest}=    The Newest Backup In The Folder
    Should Be Equal    ${newest}    open-garmin-insights-20261220-1105.ogibackup

An Encrypted Backup Is Not Read Without Its Password
    [Documentation]    And a wrong password is reported as a wrong password, not as a damaged
    ...    file, which is the whole reason for the check record at nonce counter 0.
    [Tags]    smoke    backup    encrypted
    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    ${verdict}=    Reading The Manifest Says    ${sealed}
    Should Be Equal    ${verdict}    password_required
    ${verdict}=    Reading The Manifest With Says    ${sealed}    ${WRONG_PASSWORD}
    Should Be Equal    ${verdict}    wrong_password
    ${verdict}=    Reading The Manifest With Says    ${sealed}    ${PASSWORD}
    Should Be Equal    ${verdict}    ok
    ${verdict}=    Verifying With Says    ${sealed}    ${PASSWORD}
    Should Be Equal    ${verdict}    ok

Restoring From An Encrypted Backup Puts Everything Back
    [Tags]    smoke    backup    encrypted    restore
    [Setup]    Open A Database In A File
    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    Wreck The Database
    ${code}=    Restoring With Password Fails With    ${sealed}    ${WRONG_PASSWORD}
    Should Be Equal    ${code}    wrong_password
    ${rows}=    Rows In Table    food_item
    Should Be Equal As Integers    ${rows}    0
    ...    msg=a restore refused for a wrong password changed the database anyway

    ${result}=    Restore From With Password    ${sealed}    ${PASSWORD}
    ${rows}=    Rows In Table    food_item
    Should Be Equal As Integers    ${rows}    1
    [Teardown]    Close The Database

The Copy Saved Before An Encrypted Restore Is Itself Encrypted
    [Documentation]    Writing a plaintext copy of a database the user chose to encrypt, into the
    ...    folder their sync client watches, would undo that choice without mentioning it.
    [Tags]    smoke    backup    encrypted    restore    privacy
    [Setup]    Open A Database In A File
    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    Restore From With Password    ${sealed}    ${PASSWORD}
    ${protected}=    The Safety Backup Is Encrypted
    Should Be True    ${protected}
    ...    msg=restoring an encrypted backup left an unencrypted copy of the data behind
    [Teardown]    Close The Database

A Failed Encrypted Write Cleans Up Too
    [Documentation]    The encrypted path writes the archive in the staging area and seals it into
    ...    the partial name, so it fails at a different point than the plain one and has its own
    ...    cleanup to get wrong.
    [Tags]    smoke    backup    encrypted
    Put A Directory Where The Partial Archive Goes
    ${code}=    Writing An Encrypted Backup Fails With    ${PASSWORD}
    Should Be Equal    ${code}    write_failed
    ${files}=    Files In The Backup Folder
    Should Be Empty    ${files}
    ...    msg=a failed encrypted backup left a file in the folder: ${files}

A Password Too Short For A Backup Is Refused Before Anything Is Written
    [Tags]    smoke    backup    encrypted
    ${code}=    Writing An Encrypted Backup Fails With    krótkie
    Should Be Equal    ${code}    password_too_short
    ${files}=    Files In The Backup Folder
    Should Be Empty    ${files}

The Backup Folder Is Listed Without Any Password
    [Documentation]    An encrypted backup's age is in its plaintext header, so the screen can be
    ...    shown and a newer file noticed before anyone types anything.
    [Tags]    smoke    backup    api
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${empty}=    Ask The Application    /api/backup
    Should Be Empty    ${empty}[files]

    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    ${listed}=    Ask The Application    /api/backup
    Length Should Be    ${listed}[files]    1
    Should Be Equal    ${listed}[files][0][filename]    ${listed}[newest]
    Should Be True    ${listed}[files][0][encrypted]
    Should Be True    ${listed}[files][0][size_bytes] > 0
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

An Unencrypted Backup Needs The Same Acknowledgement As A Plain Export
    [Documentation]    Its Parquet files are readable by anything, this user's GPS positions
    ...    included. An encrypted backup is the safe case and needs none, which is the only
    ...    difference between the two requests.
    [Tags]    smoke    backup    api    privacy
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${refused}=    Post To The Application    /api/backup
    Should Be Equal As Integers    ${refused}[status]    400
    Should Be Equal    ${refused}[code]    not_acknowledged
    ${listed}=    Ask The Application    /api/backup
    Should Be Empty    ${listed}[files]    msg=a refused request wrote a backup anyway

    ${plain}=    Post To The Application    /api/backup    acknowledged=true
    Should Be Equal As Integers    ${plain}[status]    200
    Should Not Be True    ${plain}[body][encrypted]

    ${sealed}=    Post To The Application    /api/backup    password=${PASSWORD}
    Should Be Equal As Integers    ${sealed}[status]    200
    Should Be True    ${sealed}[body][encrypted]
    ...    msg=an encrypted backup was asked for and an unencrypted one was written
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Backup Is Named, Never Pathed
    [Documentation]    The name arrives in a request, so it is checked rather than trusted. No
    ...    request can read or write anywhere but the backup folder.
    [Tags]    smoke    backup    api    privacy
    [Setup]    Open A Database In A File
    Serve The Live Database
    FOR    ${name}    IN
    ...    ../../../etc/passwd.ogibackup
    ...    /etc/passwd.ogibackup
    ...    notes.txt
    ...    ${EMPTY}
        ${refused}=    Post To The Application    /api/backup/inspect    filename=${name}
        Should Be Equal As Integers    ${refused}[status]    400
        Should Be Equal    ${refused}[code]    not_a_backup_name    msg=${name} was accepted
    END
    ${missing}=    Post To The Application    /api/backup/inspect
    ...    filename=open-garmin-insights-19700101-0000.ogibackup
    Should Be Equal As Integers    ${missing}[status]    404
    Should Be Equal    ${missing}[code]    no_such_backup
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

Inspecting A Backup Answers With What A Restore Would Put Back
    [Documentation]    The summary shown before the confirmation is a summary of a file whose
    ...    checksums have already been checked, so nobody confirms a restore of a broken file.
    [Tags]    smoke    backup    api
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${written}=    Post To The Application    /api/backup    acknowledged=true
    ${name}=    Set Variable    ${written}[body][filename]

    ${summary}=    Post To The Application    /api/backup/inspect    filename=${name}
    Should Be Equal As Integers    ${summary}[status]    200
    Should Be True    ${summary}[body][verified]
    ${this_build}=    The Schema Version Of This Build
    Should Be Equal As Integers    ${summary}[body][schema_version]    ${this_build}
    Should Be Equal As Integers    ${summary}[body][total_rows]    ${written}[body][total_rows]
    Should Not Be True    ${summary}[body][encrypted]
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

An Encrypted Backup Is Inspected Only With Its Password
    [Tags]    smoke    backup    api    encrypted
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${written}=    Post To The Application    /api/backup    password=${PASSWORD}
    ${name}=    Set Variable    ${written}[body][filename]

    ${refused}=    Post To The Application    /api/backup/inspect    filename=${name}
    Should Be Equal    ${refused}[code]    password_required
    ${wrong}=    Post To The Application    /api/backup/inspect
    ...    filename=${name}    password=${WRONG_PASSWORD}
    Should Be Equal    ${wrong}[code]    wrong_password
    ${right}=    Post To The Application    /api/backup/inspect
    ...    filename=${name}    password=${PASSWORD}
    Should Be Equal As Integers    ${right}[status]    200
    Should Be True    ${right}[body][encrypted]
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

An Unencrypted Backup Is Refused When The Folder Is One A Sync Client Mirrors
    [Documentation]    An acknowledgement covers a readable file that stays on this computer.
    ...    It cannot cover one that leaves it: the dialog the user answered did not say the file
    ...    would be uploaded, because at the time it was written nothing said it would be.
    ...
    ...    So the acknowledgement stops being enough and a password becomes the only way, which
    ...    is the rule for a synchronised target. The folder is still offered and still listed --
    ...    it is the unencrypted write that is refused, not the folder.
    [Tags]    smoke    backup    api    privacy    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    Pretend The Backup Folder Is Synchronised

    ${refused}=    Post To The Application    /api/backup    acknowledged=true
    Should Be Equal As Integers    ${refused}[status]    400
    Should Be Equal    ${refused}[code]    cloud_needs_password
    ...    msg=an acknowledged unencrypted backup was written into a folder that is uploaded
    # Only the configured folder, which is where the refused write would have gone. The listing
    # covers two folders whenever the first is mirrored, and the second is the shared Robot data
    # directory every suite's automatic copies land in, so counting all of them measures those.
    ${listed}=    Ask The Application    /api/backup
    ${here}=    Evaluate    [f for f in $listed["files"] if f["directory"] is None]
    Should Be Empty    ${here}    msg=a refused request wrote a backup anyway

    ${sealed}=    Post To The Application    /api/backup    password=${PASSWORD}
    Should Be Equal As Integers    ${sealed}[status]    200
    ...    msg=a password was given and the backup was still refused
    Should Be True    ${sealed}[body][encrypted]

    # And the filter above is not vacuous: an encrypted write into the same folder does appear
    # with `directory` unset, so an empty list means nothing was written rather than that nothing
    # is ever counted.
    ${after}=    Ask The Application    /api/backup
    ${now}=    Evaluate    [f["filename"] for f in $after["files"] if f["directory"] is None]
    Should Contain    ${now}    ${sealed}[body][filename]
    ...    msg=a backup written into the configured folder is not listed as being in it
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

Two Folders Never Hold One Name, Because A Name Is How A Backup Is Asked For
    [Documentation]    Every request names a file and the server resolves it against both
    ...    folders, the configured one first. So a name present in both would put two identical
    ...    rows on screen and the second could never be reached -- and for a restore, which
    ...    replaces every row in the database, "you got the other one" is not an answer.
    ...
    ...    An upload is where a user can choose the name, so it is where the collision is made:
    ...    write a backup into the configured folder, then upload a file with exactly that name.
    ...    It goes to the second folder, as every upload does when the first is mirrored, and has
    ...    to come out named differently.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    Pretend The Backup Folder Is Synchronised

    # Through the endpoint, not the library helper: the helper writes straight into the folder
    # and would itself take a name the other folder already holds, which is the very thing under
    # test. The shared data directory accumulates copies across suites, so a setup that does not
    # go through the real writer depends on what ran before it.
    ${first}=    Post To The Application    /api/backup    password=${PASSWORD}
    Should Be Equal As Integers    ${first}[status]    200
    ${taken}=    Set Variable    ${first}[body][filename]
    ${mine}=    The Backup Named    ${taken}

    ${added}=    Upload A Backup To The Application    ${mine}    filename=${taken}
    Should Be Equal As Integers    ${added}[status]    200
    Should Not Be Equal    ${added}[body][filename]    ${taken}
    ...    msg=the upload took a name already used in the other folder: ${taken}
    Should Not Be Equal    ${added}[body][directory]    ${None}
    ...    msg=the upload was placed in the mirrored folder after all

    # And the listing agrees: the contested name appears once, so the row the user clicks is the
    # file they get. Only that name -- the second folder is the shared Robot data directory and
    # counting everything in it would measure what other suites left behind.
    ${listed}=    Ask The Application    /api/backup
    ${names}=    Evaluate    [f["filename"] for f in $listed["files"]]
    ${times}=    Evaluate    $names.count("${taken}")
    Should Be Equal As Integers    ${times}    1
    ...    msg=the name ${taken} is listed ${times} times, so a request cannot say which is meant
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

A Backup Written Here Does Not Take A Name The Other Folder Uses
    [Documentation]    Four writers put backups in these folders: the undo before a restore, the
    ...    copy before a migration, an upload, and this endpoint. The first three were given the
    ...    other folder's names to avoid and this one was missed, so writing a backup in the same
    ...    minute as a relocated copy produced two rows with one name -- which is what the
    ...    screenshot of the Data screen showed.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    Pretend The Backup Folder Is Synchronised

    ${away}=    The Folder An Automatic Copy Lands In
    ${there}=    Write A Backup Into    ${away}
    ${taken}=    Evaluate    __import__("pathlib").Path(r"${there}").name

    ${written}=    Post To The Application    /api/backup    password=${PASSWORD}
    Should Be Equal As Integers    ${written}[status]    200
    Should Not Be Equal    ${written}[body][filename]    ${taken}
    ...    msg=a backup written through the endpoint took a name the other folder already uses
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

A Row Names Its Own File, Even When The Other Folder Holds That Name Too
    [Documentation]    Making every write unique across both folders is not enough, because the
    ...    configured folder is written by a sync client as well: a file can arrive there under a
    ...    name the other folder is already using, and nothing the application does prevents it.
    ...
    ...    So the listing says which folder each row is in, and a request repeats it back. Both
    ...    folders are still tried either way, so a caller that says nothing -- an MCP client, a
    ...    script -- reaches every file as before; the flag only decides which is tried first.
    ...
    ...    The two files are deliberately different: one encrypted, one not. A summary that
    ...    describes the wrong one then says so in a field a test can read, rather than being a
    ...    difference nobody could see.
    [Tags]    smoke    backup    api    restore    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    Pretend The Backup Folder Is Synchronised

    # The undo's folder first, with a plain backup, then the same name in the configured folder
    # with an encrypted one. A sync client put the second there.
    ${away}=    The Folder An Automatic Copy Lands In
    ${there}=    Write A Backup Into    ${away}
    ${name}=    Evaluate    __import__("pathlib").Path(r"${there}").name
    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    Copy A File Into The Backup Folder    ${sealed}    filename=${name}

    # Asked for without a hint, the configured folder wins: that is the listing's own order.
    ${here}=    Post To The Application    /api/backup/inspect    filename=${name}
    ...    password=${PASSWORD}
    Should Be Equal As Integers    ${here}[status]    200
    Should Be True    ${here}[body][encrypted]
    ...    msg=without a hint the name did not resolve to the configured folder's file

    # Asked for as the other folder's, it is the other folder's.
    # No password here, deliberately: the other folder's file is unencrypted, so needing one is
    # itself the evidence that the wrong file was reached.
    ${other}=    Post To The Application    /api/backup/inspect    filename=${name}
    ...    elsewhere=true
    Should Be Equal As Integers    ${other}[status]    200
    ...    msg=the row marked as being elsewhere reached the encrypted file in the other folder, which then wanted a password: ${other}[code]
    Should Not Be True    ${other}[body][encrypted]
    ...    msg=the row marked as being elsewhere was described by the configured folder's file
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

A Synchronised Backup Folder Is Reported With The Reason It Was Taken For One
    [Documentation]    The screen has to be able to say why a password is suddenly required, and
    ...    the user has to be able to check it: "because OneDrive says so" is a claim they can
    ...    verify, and "for your safety" is not. Nothing turns a wrong guess off, so the
    ...    reason has to be specific enough that the user can choose another folder instead.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database

    ${plain}=    Ask The Application    /api/backup
    Should Be Equal    ${plain}[synchronised_by]    ${None}
    ...    msg=an ordinary backup folder was reported as synchronised

    Pretend The Backup Folder Is Synchronised
    ${synced}=    Ask The Application    /api/backup
    Should Be Equal    ${synced}[synchronised_by]    OneDrive
    Should Contain    ${synced}[synchronised_because]    OneDrive
    ...    msg=the reason given is not one the user can check
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

The Copy Taken Before A Restore Is Not Uploaded Either
    [Documentation]    The endpoint refuses an unencrypted backup into a synchronised folder, and
    ...    the copy taken before a restore would otherwise walk straight past that refusal: it is
    ...    written by the application, not asked for, and it goes into the same folder.
    ...
    ...    So when it would be unencrypted it goes under the data directory instead, which
    ...    start-up guarantees is not mirrored. The response says where, because a name alone
    ...    would send the user looking in a folder the file is not in -- and this is the one file
    ...    that undoes the restore they just ran.
    [Tags]    smoke    backup    api    restore    privacy    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${written}=    Post To The Application    /api/backup    acknowledged=true
    ${name}=    Set Variable    ${written}[body][filename]
    Wreck The Database

    Pretend The Backup Folder Is Synchronised
    ${done}=    Post To The Application    /api/backup/restore
    ...    filename=${name}    acknowledged=true
    Should Be Equal As Integers    ${done}[status]    200
    Should Not Be Equal    ${done}[body][safety_backup]    ${None}
    ...    msg=no undo was saved at all

    ${elsewhere}=    The Folder An Automatic Copy Lands In
    Should Be Equal    ${done}[body][safety_backup_directory]    ${elsewhere}
    ...    msg=the response does not say the copy went somewhere other than the backup folder
    ${landed}=    Files In    ${elsewhere}
    Should Contain    ${landed}    ${done}[body][safety_backup]
    ...    msg=the response named a folder the copy is not in
    ${in_cloud}=    The Backup Folder
    ${cloud_files}=    Files In    ${in_cloud}
    Should Not Contain    ${cloud_files}    ${done}[body][safety_backup]
    ...    msg=an unencrypted undo was written into the folder that uploads it
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

The Undo Written Somewhere Else Can Still Be Restored From
    [Documentation]    The point of the undo is that it undoes. Writing it where the application
    ...    will not then look for it does not protect anything, it loses it: the listing read one
    ...    folder and a filename resolved against one folder, so the copy came back `no_such_backup`
    ...    and the only way at it was to add it from elsewhere -- which would have copied it
    ...    straight back into the folder that uploads it.
    ...
    ...    So both folders are listed and both can be restored from. The second is named on the
    ...    row, and only on the rows that are in it.
    [Tags]    smoke    backup    api    restore    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${written}=    Post To The Application    /api/backup    acknowledged=true
    ${name}=    Set Variable    ${written}[body][filename]
    Wreck The Database

    Pretend The Backup Folder Is Synchronised
    ${done}=    Post To The Application    /api/backup/restore
    ...    filename=${name}    acknowledged=true
    ${undo}=    Set Variable    ${done}[body][safety_backup]
    Should Not Be Equal    ${done}[body][safety_backup_directory]    ${None}
    ...    msg=the undo did not move, so this test is not about anything

    ${listed}=    Ask The Application    /api/backup
    ${names}=    Evaluate    [f["filename"] for f in $listed["files"]]
    Should Contain    ${names}    ${undo}
    ...    msg=the undo is not listed, so nobody can find it
    ${row}=    Evaluate    [f for f in $listed["files"] if f["filename"] == $undo][0]
    Should Be Equal    ${row}[directory]    ${done}[body][safety_backup_directory]
    ...    msg=the row does not say which folder it is in

    # And a row that is where the user expects says nothing, so the exception stays visible.
    # Asked about this test's own file, not about everything listed: the data directory is shared
    # by every suite, so the folder holds whatever ran first.
    ${mine}=    Evaluate    [f for f in $listed["files"] if f["filename"] == $name][0]
    Should Be Equal    ${mine}[directory]    ${None}
    ...    msg=a file in the folder named at the top of the screen repeated it on its row

    ${seen}=    Post To The Application    /api/backup/inspect    filename=${undo}
    Should Be Equal As Integers    ${seen}[status]    200
    ...    msg=the undo cannot be inspected, so the dialog that confirms a restore cannot be shown
    ${back}=    Post To The Application    /api/backup/restore
    ...    filename=${undo}    acknowledged=true
    Should Be Equal As Integers    ${back}[status]    200
    ...    msg=the undo cannot be restored from, which is the only thing it is for
    Should Be True    ${back}[body][total_rows] > 0
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

An Uploaded Backup Is Not Handed To The Sync Client Either
    [Documentation]    The user picked this file to restore from, not to publish. Dropped into a
    ...    mirrored folder it is a readable copy of their whole history, uploaded within seconds
    ...    of them choosing it, and they were never asked.
    ...
    ...    Refusing it is not available: a plain backup could then not be restored at all on a
    ...    machine whose Documents are in OneDrive, which is most Windows machines. It goes to
    ...    the other folder, which is listed and restorable, so it costs nothing.
    [Tags]    smoke    backup    api    privacy    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${source}=    Write A Backup
    Pretend The Backup Folder Is Synchronised

    ${added}=    Upload A Backup To The Application    ${source}    brought-from-elsewhere.ogibackup
    Should Be Equal As Integers    ${added}[status]    200
    ${where}=    Set Variable    ${added}[body][directory]
    Should Not Be Equal    ${where}    ${None}
    ...    msg=the uploaded file was put in the folder that uploads it
    ${in_cloud}=    The Backup Folder
    ${cloud_files}=    Files In    ${in_cloud}
    Should Not Contain    ${cloud_files}    ${added}[body][filename]
    ...    msg=a readable copy of everything was handed to the sync client

    ${restored}=    Post To The Application    /api/backup/restore
    ...    filename=${added}[body][filename]    acknowledged=true
    Should Be Equal As Integers    ${restored}[status]    200
    ...    msg=the file was put somewhere it cannot be restored from, which is worse than before
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

An Encrypted Undo Stays In The Backup Folder
    [Documentation]    The other half, and the one that must not move: restoring an encrypted
    ...    backup gives the copy the same password, and an encrypted backup in a synchronised
    ...    folder is the case the whole feature exists for. Moving it would be a regression
    ...    dressed as caution, and would put the undo somewhere the user does not look.
    [Tags]    smoke    backup    api    restore    cloud
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${written}=    Post To The Application    /api/backup    password=${PASSWORD}
    ${name}=    Set Variable    ${written}[body][filename]
    Wreck The Database

    Pretend The Backup Folder Is Synchronised
    ${done}=    Post To The Application    /api/backup/restore
    ...    filename=${name}    acknowledged=true    password=${PASSWORD}
    Should Be Equal As Integers    ${done}[status]    200
    Should Be Equal    ${done}[body][safety_backup_directory]    ${None}
    ...    msg=an encrypted undo was moved out of the folder the user looks in
    ${in_cloud}=    The Backup Folder
    ${cloud_files}=    Files In    ${in_cloud}
    Should Contain    ${cloud_files}    ${done}[body][safety_backup]
    ...    msg=the undo is not in the folder the response implies it is in
    [Teardown]    Run Keywords
    ...    Stop Pretending The Backup Folder Is Synchronised
    ...    AND    Stop Serving
    ...    AND    Close The Database

A Restore Over HTTP Always Needs An Acknowledgement
    [Documentation]    Whatever the file. It replaces every row in the database, and for one
    ...    person's own training data the rows it replaces exist nowhere else.
    [Tags]    smoke    backup    api    restore
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${written}=    Post To The Application    /api/backup    acknowledged=true
    ${name}=    Set Variable    ${written}[body][filename]
    Wreck The Database

    ${refused}=    Post To The Application    /api/backup/restore    filename=${name}
    Should Be Equal As Integers    ${refused}[status]    400
    Should Be Equal    ${refused}[code]    not_acknowledged
    ${rows}=    Rows In Table    food_item
    Should Be Equal As Integers    ${rows}    0    msg=a refused restore changed the database

    ${done}=    Post To The Application    /api/backup/restore
    ...    filename=${name}    acknowledged=true
    Should Be Equal As Integers    ${done}[status]    200
    ${this_build}=    The Schema Version Of This Build
    Should Be Equal As Integers    ${done}[body][schema_version_now]    ${this_build}
    Should Not Be Equal    ${done}[body][safety_backup]    ${None}
    ${rows}=    Rows In Table    food_item
    Should Be Equal As Integers    ${rows}    1

    ${after}=    Ask The Application    /api/activities
    Should Be Equal As Integers    ${after}[total]    1
    ...    msg=the application is answering from the database that was replaced
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Backup From Elsewhere Can Be Uploaded, And Nothing Else Can
    [Documentation]    Uploading only puts the file where the other endpoints can see it. It is
    ...    read back once, so something that is not a backup is refused rather than left lying in
    ...    the folder.
    [Tags]    smoke    backup    api
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${sealed}=    Write An Encrypted Backup    ${PASSWORD}
    ${sent}=    Upload A Backup To The Application    ${sealed}    from-elsewhere.ogibackup
    Should Be Equal As Integers    ${sent}[status]    200
    Should Be Equal    ${sent}[body][filename]    from-elsewhere.ogibackup
    Should Be True    ${sent}[body][encrypted]

    ${listed}=    Ask The Application    /api/backup
    Length Should Be    ${listed}[files]    2

    ${wrong_kind}=    Upload A Backup To The Application    ${sealed}    notes.txt
    Should Be Equal    ${wrong_kind}[code]    not_a_backup_name
    ${listed}=    Ask The Application    /api/backup
    Length Should Be    ${listed}[files]    2    msg=a refused upload left a file behind

    # The same name again. An upload never replaces a file already in the folder, so the second
    # one is renamed and the caller is told what it was actually called. A client that trusted
    # the name it picked would then describe, inspect and restore the *first* file while
    # believing it held the second.
    ${again}=    Upload A Backup To The Application    ${sealed}    from-elsewhere.ogibackup
    Should Be Equal As Integers    ${again}[status]    200
    Should Not Be Equal    ${again}[body][filename]    from-elsewhere.ogibackup
    ...    msg=the second upload took the first one's name, so one of the two is gone
    ${listed}=    Ask The Application    /api/backup
    Length Should Be    ${listed}[files]    3    msg=a renamed upload did not land beside the first
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

Something That Is Not A Backup At All Is Refused On Upload
    [Tags]    backup    api
    [Setup]    Open A Database In A File
    Serve The Live Database
    Put A File That Is Not A Backup In The Folder    pretend.ogibackup
    ${folder}=    The Backup Folder
    ${sent}=    Upload A Backup To The Application    ${folder}/pretend.ogibackup
    Should Be Equal As Integers    ${sent}[status]    400
    Should Be Equal    ${sent}[code]    not_a_backup
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Folder Full Of Things That Are Not Backups Still Lists
    [Documentation]    The backup folder is the user's own and may hold anything, including a
    ...    directory named like a backup - an earlier bug created exactly one. The listing is
    ...    the panel's first paint, so an unreadable entry must be left out, not raise.
    [Tags]    smoke    backup    api
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${planted}=    Fill The Backup Folder With Things That Are Not Backups
    Length Should Be    ${planted}    5
    ${listed}=    Ask The Application    /api/backup
    Should Be Empty    ${listed}[files]    msg=something that is not a backup was listed as one
    Should Be Equal    ${listed}[newest]    ${None}

    ${real}=    Post To The Application    /api/backup    acknowledged=true
    Should Be Equal As Integers    ${real}[status]    200
    ${listed}=    Ask The Application    /api/backup
    Length Should Be    ${listed}[files]    1
    ...    msg=the real backup was lost among the things that are not backups
    Should Be Equal    ${listed}[files][0][filename]    ${listed}[newest]
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Password Below The Floor Is Refused With Its Own Code
    [Documentation]    The error a user meets most often. It must be the password's own code, not
    ...    a crash from an unwrapped CryptoError, because the sentence on screen is chosen by it.
    [Tags]    smoke    backup    api
    [Setup]    Open A Database In A File
    Serve The Live Database
    ${refused}=    Post To The Application    /api/backup    password=short123
    Should Be Equal As Integers    ${refused}[status]    400
    Should Be Equal    ${refused}[code]    password_too_short
    ${listed}=    Ask The Application    /api/backup
    Should Be Empty    ${listed}[files]    msg=a refused password left a file behind
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Password For Another File Does Not Lock The Undo
    [Documentation]    The safety copy is the undo. A caller may hold a password for a *different*
    ...    backup - an interface with a single password box does exactly that - and inheriting it
    ...    onto the copy of a plain restore would lock the one file that exists to put things back
    ...    behind a password nobody chose for it. The encrypted case above still inherits, and must.
    [Tags]    smoke    backup    restore    encrypted    privacy
    [Setup]    Open A Database In A File
    ${plain}=    Write A Backup
    Restore From With Password    ${plain}    ${PASSWORD}
    ${protected}=    The Safety Backup Is Encrypted
    Should Not Be True    ${protected}
    ...    msg=restoring an unencrypted backup locked the undo behind a password meant for another file
    [Teardown]    Close The Database

A Backup That Arrived From Another Computer Is Offered Once, And Only Once
    [Documentation]    Two computers share a folder through a sync client, and the one that was
    ...    switched off has no way of knowing a newer backup turned up. So the application looks
    ...    when it starts, and says so.
    ...
    ...    What it compares against is **what this installation has written or dismissed**, kept
    ...    in a file beside the database and never in it: a restore replaces every row, so a
    ...    marker stored in the database would arrive from whichever computer made the backup.
    ...
    ...    Never the file's modification time, which a sync client rewrites on download. A copy
    ...    that landed this morning looks new by that measure whatever its header says.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${quiet}=    Ask The Application    /api/meta
    Should Be Equal    ${quiet}[arrived]    ${None}
    ...    msg=an empty folder produced an offer

    # A backup this computer made is never news, whoever looks at it afterwards.
    Write A Backup
    Start The Application Again
    ${ours}=    Ask The Application    /api/meta
    Should Be Equal    ${ours}[arrived]    ${None}
    ...    msg=the application offered to restore a backup it had just written itself

    ${theirs}=    A Backup Another Computer Made
    Start The Application Again
    ${found}=    Ask The Application    /api/meta
    Should Not Be Equal    ${found}[arrived]    ${None}
    ...    msg=a backup that arrived from elsewhere was not noticed
    Should Be Equal    ${found}[arrived][filename]    ${theirs}
    Should Not Be True    ${found}[arrived][too_new]
    ...    msg=a backup from this same build was reported as needing a newer one

    # Dismissed once, gone for good: by the file's age, not its name, so everything older than
    # it goes quiet too.
    ${gone}=    Post To The Application    /api/backup/seen    filename=${theirs}
    Should Be Equal As Integers    ${gone}[status]    204
    Start The Application Again
    ${after}=    Ask The Application    /api/meta
    Should Be Equal    ${after}[arrived]    ${None}
    ...    msg=the offer came back after being dismissed

    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

Choosing A Different Backup Folder Looks In It Without A Restart
    [Documentation]    The offer is worked out when the application starts, because the question
    ...    it answers is "did something turn up while this computer was off". The folder was then
    ...    something only a hand-edited settings file could change, so start-up was the only
    ...    moment it could change at.
    ...
    ...    Settings put the folder on a screen, and that breaks the assumption: the notice would
    ...    go on describing the folder configured at start-up while the schedule -- which reads
    ...    the folder every time it runs -- held for a backup the Data screen was not offering,
    ...    with no way out of that state but a restart the user has no reason to suspect.
    ...
    ...    So the backup goes into a folder the application was **not** pointed at, and the test
    ...    checks twice: silent while the folder is unchosen, offered the moment it is.
    [Tags]    smoke    backup    api    cloud    settings
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${elsewhere}=    A Second Backup Folder
    ${theirs}=    A Backup Another Computer Made    into=${elsewhere}
    ${unchosen}=    Ask The Application    /api/meta
    Should Be Equal    ${unchosen}[arrived]    ${None}
    ...    msg=a backup in a folder the application was never pointed at was offered anyway

    ${saved}=    Put To The Application    /api/settings    backup_dir=${elsewhere}
    Should Be Equal As Integers    ${saved}[status]    200
    Should Be Equal    ${saved}[body][backup_dir]    ${elsewhere}

    ${found}=    Ask The Application    /api/meta
    Should Not Be Equal    ${found}[arrived]    ${None}
    ...    msg=the folder was changed and the application kept looking in the old one
    Should Be Equal    ${found}[arrived][filename]    ${theirs}
    ...    msg=the offer named ${found}[arrived][filename] rather than the backup in the new folder

    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Backup Is Judged By Its Own Header, Not By When It Was Downloaded
    [Documentation]    A sync client rewrites a file's modification time when it downloads it, so
    ...    a copy made last month and pulled down this morning is the newest file in the folder by
    ...    that measure and the oldest by its own account. Sorting on the file system would then
    ...    offer whichever file a client happened to re-fetch most recently.
    ...
    ...    So the folder gets two backups from elsewhere whose two orderings disagree: the newer
    ...    one by header is left alone, and the older one is touched so that it is the newest file
    ...    on disk. Exactly one of the two answers names the right file.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${newer}=    A Backup Another Computer Made    hours_ahead=${2}
    ${older}=    A Backup Another Computer Made    hours_ahead=${-48}
    Touch The Backup    ${older}
    Start The Application Again
    ${seen}=    Ask The Application    /api/meta
    Should Not Be Equal    ${seen}[arrived]    ${None}
    ...    msg=neither backup from elsewhere was offered, so this test proves nothing
    Should Be Equal    ${seen}[arrived][filename]    ${newer}
    ...    msg=the backup offered was the one most recently written to disk, not the newest one made
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

An Encrypted Backup Is The One That Really Arrives, And Is Read Without Its Password
    [Documentation]    Two computers share a folder a sync client mirrors, and an unencrypted
    ...    backup is refused there, so what actually turns up in this scenario is **always
    ...    encrypted**. The start-up check has no password: nobody is at the screen yet, and the
    ...    password may only be in the keyring if the user consented.
    ...
    ...    That is precisely why the creation time and the schema version sit in a plaintext
    ...    header. This test is what proves the main path works at all; the unencrypted tests
    ...    around it exercise a case the mirrored folder will not allow.
    ...
    ...    The fixed name is part of it. Cloud rotation writes `...-latest.ogibackup` for ever, so
    ...    the second half checks that a dismissal is not a dismissal of the **name**: the next
    ...    file to carry it is offered.
    [Tags]    smoke    backup    api    cloud    crypto
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${theirs}=    A Backup Another Computer Made    password=a-password-of-her-own
    ...    named=open-garmin-insights-latest.ogibackup
    Should Be True    ${{ $theirs == 'open-garmin-insights-latest.ogibackup' }}
    Backup Is Encrypted    ${theirs}
    Start The Application Again
    ${found}=    Ask The Application    /api/meta
    Should Not Be Equal    ${found}[arrived]    ${None}
    ...    msg=an encrypted backup from elsewhere was not noticed, which is the only kind that arrives
    Should Be Equal    ${found}[arrived][filename]    ${theirs}
    Should Not Be True    ${found}[arrived][too_new]
    ...    msg=the schema version was not read from the plaintext header

    # Dismissed without a password, because the start-up check never has one.
    ${gone}=    Post To The Application    /api/backup/seen    filename=${theirs}
    Should Be Equal As Integers    ${gone}[status]    204
    Start The Application Again
    ${after}=    Ask The Application    /api/meta
    Should Be Equal    ${after}[arrived]    ${None}
    ...    msg=an encrypted backup could not be dismissed without its password

    # Rotation overwrites that same name with a newer file, which is news again.
    A Backup Another Computer Made    hours_ahead=${5}    password=a-password-of-her-own
    ...    named=open-garmin-insights-latest.ogibackup
    Start The Application Again
    ${again}=    Ask The Application    /api/meta
    Should Not Be Equal    ${again}[arrived]    ${None}
    ...    msg=a newer backup under the rotated name was taken for the one already dismissed

    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Backup Written Here Does Not Silence One That Arrived And Was Never Shown
    [Documentation]    Measured defect, found before this feature was committed: a single "seen
    ...    through" watermark advanced to the moment of every write, so a backup that had arrived
    ...    from elsewhere an hour earlier -- and had never been dismissed -- went quiet as soon as
    ...    this computer wrote a backup of its own. The user had been told to come back for it.
    ...
    ...    The flow the user guide prescribes makes it worse: a backup from a newer build says
    ...    "update first", the update brings a migration, the migration writes a safety copy, and
    ...    the thing they were told to return for has vanished. That is the silent false negative
    ...    the design exists to avoid, so what is remembered is the **backups written here**, not
    ...    a watermark over everything older.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${theirs}=    A Backup Another Computer Made    hours_ahead=${-1}
    Start The Application Again
    ${before}=    Ask The Application    /api/meta
    Should Be Equal    ${before}[arrived][filename]    ${theirs}
    ...    msg=the backup that arrived was not offered, so this test proves nothing

    # This computer makes a backup of its own, as a user may at any time, and as a migration does
    # without being asked. The file that arrived is older, and still nobody has seen it.
    ${ours}=    Post To The Application    /api/backup    acknowledged=true
    Should Be Equal As Integers    ${ours}[status]    200
    Start The Application Again
    ${after}=    Ask The Application    /api/meta
    Should Not Be Equal    ${after}[arrived]    ${None}
    ...    msg=writing our own backup silenced one that arrived from elsewhere and was never shown
    Should Be Equal    ${after}[arrived][filename]    ${theirs}
    ...    msg=the offer after our own write named a different file

    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

A Backup From A Newer Build Is Still Mentioned, And Says It Cannot Be Read
    [Documentation]    Two computers sharing a folder are not updated on the same day, so the
    ...    older one will meet a backup whose schema version it does not know. Staying silent
    ...    about it would be the worst answer available: the user would see nothing, conclude the
    ...    sync is broken, and have no way to learn that the fix is to update.
    ...
    ...    So it is reported like any other, with the one difference the user can act on -- that
    ...    it cannot be restored as things stand. The interface has its own sentence for this,
    ...    and this test is what proves the flag that chooses it is ever set.
    [Tags]    smoke    backup    api    cloud
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${theirs}=    A Backup Another Computer Made
    Say The Backup Came From A Newer Build    ${theirs}
    Start The Application Again
    ${found}=    Ask The Application    /api/meta
    Should Not Be Equal    ${found}[arrived]    ${None}
    ...    msg=a backup from a newer build was passed over in silence, so the user cannot learn to update
    Should Be Equal    ${found}[arrived][filename]    ${theirs}
    Should Be True    ${found}[arrived][too_new]
    ...    msg=a backup written on a later schema version was reported as restorable

    # And it is still dismissable: a user who will not update should not be told for ever.
    ${gone}=    Post To The Application    /api/backup/seen    filename=${theirs}
    Should Be Equal As Integers    ${gone}[status]    204
    Start The Application Again
    ${after}=    Ask The Application    /api/meta
    Should Be Equal    ${after}[arrived]    ${None}
    ...    msg=a backup from a newer build could not be dismissed

    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

Restoring A Backup Stops The Offer Without Waiting For A Restart
    [Documentation]    The offer is worked out once, at start-up, so it lives in application state
    ...    rather than being recomputed per request -- `/api/meta` is on the path to the first
    ...    paint of every screen and must not scan a folder. The cost of that choice is that the
    ...    state has to be refreshed by hand wherever the answer changes.
    ...
    ...    Measured before this was committed: it was not, so after restoring the very backup it
    ...    had offered, the application went on inviting the user to restore the file they had
    ...    just restored, for the rest of the session.
    [Tags]    smoke    backup    api    restore    cloud
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${theirs}=    A Backup Another Computer Made
    Start The Application Again
    ${before}=    Ask The Application    /api/meta
    Should Be Equal    ${before}[arrived][filename]    ${theirs}
    ...    msg=the backup that arrived was not offered, so this test proves nothing

    ${put}=    Post To The Application    /api/backup/restore    filename=${theirs}
    ...    acknowledged=true
    Should Be Equal As Integers    ${put}[status]    200

    # No restart: the same running application, asked again.
    ${after}=    Ask The Application    /api/meta
    Should Be Equal    ${after}[arrived]    ${None}
    ...    msg=the application still offered the backup it had just restored

    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

Restoring A Backup That Arrived Stops It Being Offered Again
    [Documentation]    The file just put back is the least newsworthy thing on the disk, and the
    ...    offer has to know it: otherwise the next start invites the user to restore what they
    ...    have, every time, for ever.
    [Tags]    smoke    backup    api    restore    cloud
    [Setup]    Open A Database In A File
    Forget Which Backups Have Been Seen
    Serve The Live Database

    ${theirs}=    A Backup Another Computer Made
    Start The Application Again
    ${found}=    Ask The Application    /api/meta
    Should Be Equal    ${found}[arrived][filename]    ${theirs}
    ...    msg=the backup that arrived was not offered, so this test proves nothing

    ${put}=    Post To The Application    /api/backup/restore    filename=${theirs}
    ...    acknowledged=true
    Should Be Equal As Integers    ${put}[status]    200
    Start The Application Again
    ${after}=    Ask The Application    /api/meta
    Should Be Equal    ${after}[arrived]    ${None}
    ...    msg=the application offered to restore the backup it had just restored
    [Teardown]    Run Keywords    Stop Serving    AND    Close The Database

The Password For The Schedule Is Stored Only After An Explicit Consent
    [Documentation]    A password the schedule can use has to outlive the browser tab, so it goes
    ...    into the platform's own store. That is a different promise from the rest of this
    ...    application: it stays there between sessions, where the schedule can read it while
    ...    nobody is at the keyboard, so it is not stored on a single click. `DELETE` takes it
    ...    back out, so the consent can be withdrawn -- which is why this test also removes it.
    ...
    ...    The keyring here is an in-memory one, installed before the first request. Without
    ...    that, this test would write a password into the developer's real keyring under the
    ...    application's own service name, and leave it there.
    [Tags]    smoke    backup    keyring
    [Teardown]    Run Keywords    Restore The Real Keyring    AND    Stop Serving
    ...    AND    Close The Database
    A Keyring That Works
    Serve The Live Database
    Watch For A Wake

    ${before}=    Ask The Application    /api/backup/password
    Should Not Be True    ${before}[stored]
    ...    msg=something was already stored before the test stored anything
    Should Be Equal    ${before}[state]    ready

    ${refused}=    Put To The Application    /api/backup/password
    ...    password=a-long-enough-password    consent=false
    Should Be Equal As Integers    ${refused}[status]    400
    ...    msg=a request with no consent was not refused
    Should Be Equal    ${refused}[code]    consent_required
    ...    msg=a password was stored without the user agreeing to it
    ${still}=    Ask The Application    /api/backup/password
    Should Not Be True    ${still}[stored]
    ...    msg=the refusal still stored the password

    ${short}=    Put To The Application    /api/backup/password    password=short    consent=true
    Should Be Equal As Integers    ${short}[status]    400
    ...    msg=a short password was not refused with the API's own error shape, so the field is validating it and the answer carries pydantic's code instead
    Should Be Equal    ${short}[code]    password_too_short
    ...    msg=a password shorter than an encrypted backup allows was accepted for the schedule

    ${stored}=    Put To The Application    /api/backup/password
    ...    password=a-long-enough-password    consent=true
    Should Be Equal As Integers    ${stored}[status]    200
    Should Be True    ${stored}[body][stored]
    ${now}=    Ask The Application    /api/backup/password
    Should Be True    ${now}[stored]
    ...    msg=the password was accepted but is not there afterwards
    ${matches}=    The Stored Password Matches    a-long-enough-password
    Should Be True    ${matches}
    ...    msg=something was stored, but not the password that was sent

    ${gone}=    Delete From The Application    /api/backup/password
    Should Be Equal As Integers    ${gone}[status]    200
    Should Not Be True    ${gone}[body][stored]
    ${after}=    Ask The Application    /api/backup/password
    Should Not Be True    ${after}[stored]
    ...    msg=the password is still stored after being removed

Storing Or Removing The Password Asks The Schedule To Think Again
    [Documentation]    The schedule's no-password branch backs off for a whole interval, so a
    ...    password stored now would otherwise leave it reporting `needs_password` for up to a
    ...    week: the user would have done everything asked of them and watched nothing happen.
    ...
    ...    This asserts the endpoint *asks* for a wake. That a wake then works the due time out
    ...    again instead of writing is `schedule.robot`'s to prove, and it does.
    [Tags]    backup    keyring    schedule
    [Teardown]    Run Keywords    Restore The Real Keyring    AND    Stop Serving
    ...    AND    Close The Database
    A Keyring That Works
    Serve The Live Database
    Watch For A Wake

    ${refused}=    Put To The Application    /api/backup/password
    ...    password=a-long-enough-password    consent=false
    ${after_refusal}=    How Often The Schedule Was Woken
    Should Be Equal As Integers    ${after_refusal}    0
    ...    msg=a refused request woke the schedule, which has nothing new to act on

    Put To The Application    /api/backup/password    password=a-long-enough-password
    ...    consent=true
    ${after_storing}=    How Often The Schedule Was Woken
    Should Be Equal As Integers    ${after_storing}    1
    ...    msg=storing a password left the schedule waiting out its back-off, still saying it needs one

    Delete From The Application    /api/backup/password
    ${after_removing}=    How Often The Schedule Was Woken
    Should Be Equal As Integers    ${after_removing}    2
    ...    msg=removing the password left the schedule believing it still has one

The Password Endpoints Never Report The Password, In The Answer Or In The Log
    [Documentation]    The one endpoint that is given a password in order to keep it. It answers
    ...    with whether the keyring could be reached and whether something is in it, and there is
    ...    deliberately no way to ask whether a password is right: checking one means writing a
    ...    backup with it.
    [Tags]    smoke    backup    keyring    security
    [Teardown]    Run Keywords    Stop Recording The Logs    AND    Restore The Real Keyring
    ...    AND    Stop Serving    AND    Close The Database
    A Keyring That Works
    Serve The Live Database
    Start Recording The Logs
    ${secret}=    Set Variable    a-long-enough-password

    # The refusals matter more than the acceptance here: a refused request is the one that
    # produces a validation error, and a validation error is what carries the body.
    ${no_consent}=    Put To The Application    /api/backup/password    password=${secret}
    ...    consent=false
    ${too_short}=    Put To The Application    /api/backup/password    password=short
    ...    consent=true
    ${wrong_type}=    Put To The Application    /api/backup/password    password=${12345678}
    ...    consent=true
    ${stored}=    Put To The Application    /api/backup/password    password=${secret}
    ...    consent=true
    ${state}=    Ask The Application    /api/backup/password
    ${removed}=    Delete From The Application    /api/backup/password

    Should Not Contain    ${{ str($no_consent) }}    ${secret}
    ...    msg=a request refused for want of consent answered with the password it was sent
    Should Not Contain    ${{ str($wrong_type) }}    12345678
    ...    msg=a request refused for its type answered with the value it was sent
    Should Not Contain    ${{ str($stored) }}    ${secret}
    ...    msg=storing the password answered with the password
    Should Not Contain    ${{ str($state) }}    ${secret}
    ...    msg=the state endpoint answered with the password
    Should Not Contain    ${{ str($removed) }}    ${secret}
    ...    msg=removing the password answered with the password
    ${leaked}=    The Recorded Logs Mention    ${secret}
    Should Not Be True    ${leaked}
    ...    msg=the password reached the log, where hard constraint 7 says no secret may go
    ${typed_leak}=    The Recorded Logs Mention    12345678
    Should Not Be True    ${typed_leak}
    ...    msg=a value refused only for its type reached the log

A Locked Keyring Stores Nothing And Says Which Problem It Is
    [Documentation]    The branch the keyring codes exist for. "The store refused us" and "you
    ...    have not set one" are different problems with different answers, and collapsing them
    ...    would send the user to the wrong one -- which is the whole reason `secret_store`
    ...    reports a state rather than just `None`.
    ...
    ...    Nothing is stored and nothing is woken: there is no new fact for the schedule to act
    ...    on, and waking it would only make it rediscover the same locked store.
    [Tags]    backup    keyring
    [Teardown]    Run Keywords    Restore The Real Keyring    AND    Stop Serving
    ...    AND    Close The Database
    A Keyring That Is Locked
    Serve The Live Database
    Watch For A Wake

    ${refused}=    Put To The Application    /api/backup/password
    ...    password=a-long-enough-password    consent=true
    Should Be Equal As Integers    ${refused}[status]    400
    ...    msg=a locked keyring was not reported as a refusal
    Should Be Equal    ${refused}[code]    keyring_locked
    ...    msg=a locked store was reported as something else, so the user is told to fix the wrong thing
    ${woken}=    How Often The Schedule Was Woken
    Should Be Equal As Integers    ${woken}    0
    ...    msg=a request that stored nothing still woke the schedule
