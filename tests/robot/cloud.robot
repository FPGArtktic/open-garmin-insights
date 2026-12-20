*** Settings ***
Documentation       Whether a folder is one a sync client mirrors, and what the application does
...                 about it. There is no interface a desktop sync client offers for asking, so
...                 this is best effort from three signals: an environment variable the client
...                 set, a file it wrote, and a folder name.
...
...                 The bias is towards saying yes, deliberately. A false positive costs a
...                 password nobody strictly needed. A false negative uploads an unencrypted copy
...                 of every GPS position the user owns, among them the ones at their front
...                 door, without asking. The two mistakes are not the same size.
...
...                 The folders are built rather than found: no machine running these tests has
...                 OneDrive on it, and a test that only passes on a machine that does is a test
...                 nobody runs. The decision is what is under test, and the decision is made
...                 from inputs a test can produce exactly.

Library             OgiCloud    WITH NAME    Cloud
Library             Collections
Library             OperatingSystem

Force Tags          cloud    backup

Test Setup          Cloud.A Home Folder Of Its Own
Test Teardown       Cloud.Put Everything Back


*** Test Cases ***
An Ordinary Folder Is Not Mirrored By Anything
    [Documentation]    The common case, and the one a false positive would ruin: somebody who
    ...    keeps their backups in a plain folder must not be made to set a password for nothing.
    [Tags]    smoke
    ${plain}=    Cloud.A Folder Under Home Called    my-backups
    ${found}=    Cloud.What Mirrors    ${plain}
    Should Be Equal    ${found}[service]    ${EMPTY}
    ...    msg=a plain folder was taken for a synchronised one

The OneDrive Environment Variable Is Believed
    [Documentation]    The one authoritative signal here: OneDrive's own installer sets it, so
    ...    this is not a guess. It is tried before the others so the reason shown is the best one.
    [Tags]    smoke
    ${root}=    Cloud.A Folder Under Home Called    OneDrive
    Cloud.The Environment Variable    OneDrive    ${root}
    ${inside}=    Cloud.A Subfolder Of    ${root}    Documents/open-garmin-insights/backups
    ${found}=    Cloud.What Mirrors    ${inside}
    Should Be Equal    ${found}[service]    OneDrive
    Should Contain    ${found}[evidence]    OneDrive environment variable
    ...    msg=the reason given is not one the user can check

A Work Account's OneDrive Is Named After The Company
    [Documentation]    `OneDrive - Contoso` is what a work account produces, so an exact match on
    ...    the folder name would miss every business user. No variable is set here: that is the
    ...    case this exists for, since a launcher that does not pass the session's environment
    ...    through leaves the application with no variable to read.
    [Tags]    smoke
    ${root}=    Cloud.A Folder Under Home Called    OneDrive - Contoso
    ${inside}=    Cloud.A Subfolder Of    ${root}    backups
    ${found}=    Cloud.What Mirrors    ${inside}
    Should Be Equal    ${found}[service]    OneDrive
    ...    msg=a work account's OneDrive folder was not recognised

Dropbox Is Asked Where Its Folder Is Rather Than Guessed At
    [Documentation]    `info.json` is Dropbox's own published way for other programs to find
    ...    this, so it beats a folder name: the folder can be anywhere and can be renamed.
    [Tags]    smoke
    ${moved}=    Cloud.A Folder Under Home Called    somewhere-else
    Cloud.Dropbox Says Its Folder Is    ${moved}
    ${inside}=    Cloud.A Subfolder Of    ${moved}    ogi
    ${found}=    Cloud.What Mirrors    ${inside}
    Should Be Equal    ${found}[service]    Dropbox
    Should Contain    ${found}[evidence]    info.json

A Broken Info File Is Ignored, Not Fatal
    [Documentation]    One signal among several. A client that left a half-written file behind
    ...    must not be the reason a backup cannot be written at all.
    [Tags]    smoke
    Cloud.Dropbox Leaves A Broken Info File
    ${plain}=    Cloud.A Folder Under Home Called    my-backups
    ${found}=    Cloud.What Mirrors    ${plain}
    Should Be Equal    ${found}[service]    ${EMPTY}
    ...    msg=an unreadable info.json changed the answer instead of being skipped

The Known Folder Names Are Recognised
    [Documentation]    The weakest signal and the widest: a client that set no variable and wrote
    ...    no file still usually uses its own name. Each of these is a default somebody has.
    [Tags]    smoke
    FOR    ${name}    ${service}    IN
    ...    Dropbox    Dropbox
    ...    Nextcloud    Nextcloud
    ...    ownCloud    ownCloud
    ...    Google Drive    Google Drive
    ...    Sync    Syncthing
        ${root}=    Cloud.A Folder Under Home Called    ${name}
        ${inside}=    Cloud.A Subfolder Of    ${root}    backups
        ${found}=    Cloud.What Mirrors    ${inside}
        Should Be Equal    ${found}[service]    ${service}
        ...    msg=a folder called ${name} was not recognised as ${service}
    END

A Folder Beside One Of Them Is Not Inside It
    [Documentation]    `Dropbox-old` is not Dropbox, and neither is `~/notDropbox`. Matching on a
    ...    substring would make the detection useless by making it always true.
    [Tags]    smoke
    Cloud.A Folder Under Home Called    Dropbox
    ${beside}=    Cloud.A Folder Under Home Called    Dropbox-old
    ${found}=    Cloud.What Mirrors    ${beside}
    Should Be Equal    ${found}[service]    ${EMPTY}
    ...    msg=a folder whose name merely starts the same was taken for the real one

The Folder Itself Counts, Not Only What Is Under It
    [Documentation]    Somebody who points the backup folder straight at their Dropbox root is in
    ...    exactly the situation this exists for.
    [Tags]    smoke
    ${root}=    Cloud.A Folder Under Home Called    Dropbox
    ${found}=    Cloud.What Mirrors    ${root}
    Should Be Equal    ${found}[service]    Dropbox
    ...    msg=the synchronised folder itself was not treated as synchronised
