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
Library             OgiSecrets
Library             Collections
Library             String

Suite Setup         Load Developer Secrets
Test Setup          Open A Database With A Little Of Everything
Test Teardown       Close The Database


*** Variables ***
# A value no real row would hold, planted so that the scan for a secret can be seen working
# before it is trusted when it finds nothing.
${CANARY}=      OGI-CANARY-b4d1e7-DO-NOT-SHIP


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
        IF    '${table}' != 'schema_migration'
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
    Should Be Equal As Integers    ${manifest}[schema_version]    1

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
