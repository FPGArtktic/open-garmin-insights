*** Settings ***
Documentation       The backup written before a migration changes a database that already holds
...                 data. A migration cannot be undone and this is the only undo there is, so
...                 what matters is not only that it is written but that a failure to write it
...                 stops the migration rather than being logged and stepped over.
...
...                 This build has one migration, so a database brought up to date has nothing
...                 pending and the branch is unreachable from outside. The suite writes a probe
...                 migration into the package's own migrations directory and removes it again,
...                 which exercises `available_migrations()` for real.

Library             OgiMigrationBackup    WITH NAME    Migrations
Library             OperatingSystem
Library             Collections

Force Tags          database    backup

Test Teardown       Run Keywords    Migrations.Close    AND    Migrations.Remove The Added Migration


*** Variables ***
${WORK}             ${TEMPDIR}/ogi-migration-backup


*** Test Cases ***
A First Start Writes No Backup
    [Documentation]    The first migration creates the tables, so there is nothing to lose and
    ...    nothing to export. Writing one anyway would put a file in the user's documents folder
    ...    before they own any data.
    [Tags]    smoke
    ${db}    ${backups}=    A Clean Pair Of Folders    first-start
    ${result}=    Migrations.Start Against    ${db}    ${backups}
    ${this_build}=    Migrations.The Schema Version Of This Build
    Should Be Equal As Integers    ${result}[schema_version]    ${this_build}
    ${written}=    Migrations.Backups In    ${backups}
    Should Be Empty    ${written}
    ...    msg=the very first start wrote a backup of a database that did not exist yet

A Start With Nothing Pending Writes No Backup
    [Documentation]    Most starts apply no migration at all. A backup on every start would fill
    ...    the folder with copies of a database nobody changed.
    [Tags]    smoke
    ${db}    ${backups}=    A Clean Pair Of Folders    nothing-pending
    Migrations.Start Against    ${db}    ${backups}
    Migrations.Close
    Migrations.Start Against    ${db}    ${backups}
    ${written}=    Migrations.Backups In    ${backups}
    Should Be Empty    ${written}
    ...    msg=a start that applied no migration still wrote a backup

A Pending Migration Is Backed Up First, And The Name Says So
    [Documentation]    The one case the feature exists for. The copy is named for the version it
    ...    was taken at, so a folder of them reads as a history rather than as a pile.
    [Tags]    smoke
    ${db}    ${backups}=    A Clean Pair Of Folders    pending
    Migrations.Start Against    ${db}    ${backups}
    Migrations.Put One Row In The Database
    Migrations.Close

    Migrations.Add A Migration This Build Has Not Applied
    ${result}=    Migrations.Start Against    ${db}    ${backups}
    Should Be Equal As Integers    ${result}[schema_version]    9999
    ...    msg=the probe migration was not applied, so nothing was being protected

    ${written}=    Migrations.Backups In    ${backups}
    Length Should Be    ${written}    1
    ...    msg=a migration ran against a database holding data with no backup behind it
    ${this_build}=    Migrations.The Schema Version Of This Build
    Should Contain    ${written}[0]    before-migration-${this_build}
    ...    msg=the copy does not say which schema version it was taken at

A Migration's Backup Is Not Written Into A Folder That Uploads It
    [Documentation]    This copy has no password and cannot have one: it is taken at start-up,
    ...    with nobody present to type it. Written into a folder a sync client mirrors it would
    ...    be a readable copy of everything, GPS positions included, uploaded without anybody
    ...    being asked -- the exact thing `POST /api/backup` refuses.
    ...
    ...    Refusing to migrate instead would lock the user out of their own application, so it
    ...    moves: under the data directory, which start-up guarantees is not mirrored. The
    ...    migration still happens, and the undo still exists.
    [Tags]    smoke    privacy    cloud
    ${db}    ${backups}=    A Clean Pair Of Folders    synced
    Migrations.Start Against    ${db}    ${backups}
    Migrations.Put One Row In The Database
    Migrations.Close

    # The data directory is shared by every suite, so what matters is what this migration added,
    # not what the folder holds. Counting files here measured the other suites instead.
    ${elsewhere}=    Migrations.The Folder An Automatic Copy Lands In
    ${before}=    Migrations.Backups In    ${elsewhere}

    Migrations.Pretend The Folder Is Synchronised    ${backups}
    Migrations.Add A Migration This Build Has Not Applied
    ${result}=    Migrations.Start Against    ${db}    ${backups}
    Should Be Equal As Integers    ${result}[schema_version]    9999
    ...    msg=the migration did not run, so the user is locked out instead of protected

    ${in_cloud}=    Migrations.Backups In    ${backups}
    Should Be Empty    ${in_cloud}
    ...    msg=an unencrypted copy of everything was written into the folder that uploads it

    ${after}=    Migrations.Backups In    ${elsewhere}
    ${added}=    Evaluate    [n for n in $after if n not in $before]
    Length Should Be    ${added}    1
    ...    msg=the copy was not written anywhere, so the migration has no undo at all
    ${this_build}=    Migrations.The Schema Version Of This Build
    Should Contain    ${added}[0]    before-migration-${this_build}
    ...    msg=the file that appeared is not the copy this migration took
    [Teardown]    Run Keywords
    ...    Migrations.Stop Pretending
    ...    AND    Migrations.Close
    ...    AND    Migrations.Remove The Added Migration

A Backup That Cannot Be Written Stops The Migration
    [Documentation]    The one case where this feature's absence would cost exactly what it
    ...    exists to protect. The database must be left at its old version, which an older build
    ...    still opens, and the message must say what to fix.
    [Tags]    smoke
    ${db}    ${backups}=    A Clean Pair Of Folders    refused
    Migrations.Start Against    ${db}    ${backups}
    Migrations.Put One Row In The Database
    Migrations.Close

    # A file where the folder should be: the backup cannot be written and nothing can make it.
    Remove Directory    ${backups}    recursive=${True}
    Create File    ${backups}    this is a file, not a folder

    Migrations.Add A Migration This Build Has Not Applied
    ${message}=    Migrations.Starting Fails With    ${db}    ${backups}
    Should Not Be Equal    ${message}    ${EMPTY}
    ...    msg=the migration ran even though its backup could not be written
    Should Contain    ${message}    has not been changed
    ...    msg=the refusal does not say the database was left alone

    # And the database really is untouched: the probe is not recorded as applied.
    Migrations.Remove The Added Migration
    ${result}=    Migrations.Start Against    ${db}    ${TEMPDIR}/ogi-migration-backup-elsewhere
    ${this_build}=    Migrations.The Schema Version Of This Build
    Should Be Equal As Integers    ${result}[schema_version]    ${this_build}
    ...    msg=the refused migration was applied anyway
    ${rows}=    Migrations.Rows In    weight
    Should Be Equal As Integers    ${rows}    1
    ...    msg=the row that was there before the refused migration is gone


*** Keywords ***
A Clean Pair Of Folders
    [Arguments]    ${name}
    ${root}=    Set Variable    ${WORK}-${name}
    Remove Directory    ${root}    recursive=${True}
    Remove File    ${root}
    Create Directory    ${root}
    RETURN    ${root}/live.duckdb    ${root}/backups
