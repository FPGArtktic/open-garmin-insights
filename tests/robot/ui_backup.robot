*** Settings ***
Documentation       Backup and restore, clicked through in a real browser.
...
...                 `backup.robot` proves the file is correct and the endpoints refuse what they
...                 should. What it cannot prove is that a person was shown anything, because a
...                 contract shows nobody anything. So this suite asserts the two moments where
...                 the interface is the safeguard: an unencrypted backup names what is in it
...                 before the file exists, and a restore names the file, its age and its size
...                 before it replaces everything.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    data    backup

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${PASSWORD}         a-long-enough-password


*** Keywords ***
Start The Served Application
    [Documentation]    A throwaway database with one row in every table, so a restore is something
    ...    a test can see happen. Seeded before the process starts: DuckDB allows one read-write
    ...    process, so nothing can reach the file once the application holds it.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-backup
    Remove Directory    ${dir}    recursive=${True}
    Seed The Database Before Starting    ${dir}
    Start The Application As A Process    ${dir}
    ${documents}=    Documents Directory Of The Application
    Set Suite Variable    ${DOCUMENTS}    ${documents}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Data Screen
    [Arguments]    ${language}=en    ${width}=1366    ${height}=768
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}/data
    Wait For Elements State    nav    visible
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Elements State    [data-testid="backups-folder"]    visible

Files In The Backup Folder
    ${folder}=    Join Path    ${DOCUMENTS}    backups
    ${exists}=    Run Keyword And Return Status    Directory Should Exist    ${folder}
    IF    not ${exists}
        ${nothing}=    Create List
        RETURN    ${nothing}
    END
    ${files}=    List Files In Directory    ${folder}
    RETURN    ${files}

The Uploaded Name Is Not
    [Arguments]    ${earlier}
    ${now}=    Get Text    [data-testid="backup-uploaded"] >> code
    Should Not Be Equal    ${now}    ${earlier}
    ...    msg=the second upload took the first one's name, so one of the two is gone

Write One Backup Through The Screen
    [Arguments]    ${password}=${EMPTY}
    IF    '${password}' != '${EMPTY}'
        Fill Text    input[data-testid="backup-password"]    ${password}
        Fill Text    input[data-testid="backup-password-again"]    ${password}
    END
    Click    button[data-testid="backup-write"]
    Wait For Elements State    dialog[data-testid="backup-dialog"]    visible
    Click    button[data-testid="backup-dialog-confirm"]
    Wait For Elements State    dialog[data-testid="backup-dialog"]    hidden
    Wait For Elements State    [data-testid="backup-written"]    visible


*** Test Cases ***
The Screen Names The Folder And Nothing Is There To Begin With
    [Tags]    smoke
    Open The Data Screen
    ${folder}=    Get Text    [data-testid="backups-folder"]
    Should Contain    ${folder}    backups
    ...    msg=the screen must say where a backup will go before one is written
    Wait For Elements State    [data-testid="backups-empty"]    visible

A Backup With No Password Names What Is In It Before The File Exists
    [Documentation]    Not encrypted, and every GPS position including the ones at the front door.
    ...    The same warning the plain export carries, because the file is as readable.
    [Tags]    smoke    privacy
    Open The Data Screen
    ${before}=    Files In The Backup Folder
    Click    button[data-testid="backup-write"]
    Wait For Elements State    dialog[data-testid="backup-dialog"]    visible
    ${after}=    Files In The Backup Folder
    Lists Should Be Equal    ${before}    ${after}
    ...    msg=opening the warning wrote a backup before it had been acknowledged
    ${text}=    Get Text    dialog[data-testid="backup-dialog"]
    Should Contain    ${text}    not be encrypted
    Should Contain    ${text}    GPS
    Should Contain    ${text}    front door
    Take Screenshot    filename=${SHOTS}/backup-warning-light-en-1366.png
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="backup-dialog"]    hidden

A Backup With A Password Is Warned About The Password Instead
    [Documentation]    The encrypted case is the safe one for GPS and the dangerous one for the
    ...    password: nobody can open the file without it, us included. Showing the GPS warning
    ...    here as well would teach people to click through both.
    [Tags]    smoke    privacy    encrypted
    Open The Data Screen
    Fill Text    input[data-testid="backup-password"]    ${PASSWORD}
    Fill Text    input[data-testid="backup-password-again"]    ${PASSWORD}
    Click    button[data-testid="backup-write"]
    Wait For Elements State    dialog[data-testid="backup-dialog"]    visible
    ${text}=    Get Text    dialog[data-testid="backup-dialog"]
    Should Contain    ${text}    cannot be recovered
    Should Contain    ${text}    password manager
    Should Not Contain    ${text}    front door
    ...    msg=the encrypted path showed the warning that belongs to the unencrypted one
    Take Screenshot    filename=${SHOTS}/backup-password-light-en-1366.png
    Keyboard Key    press    Escape

Two Passwords That Disagree Cannot Be Confirmed
    [Documentation]    Caught before the request, because the backend would write the first one
    ...    and the user would have typed the second.
    [Tags]    smoke    encrypted
    Open The Data Screen
    Fill Text    input[data-testid="backup-password"]    ${PASSWORD}
    Fill Text    input[data-testid="backup-password-again"]    a-different-password
    ${state}=    Get Element States    button[data-testid="backup-write"]
    Should Contain    ${state}    disabled
    ...    msg=a backup could be asked for with two passwords that do not match
    Fill Text    input[data-testid="backup-password-again"]    ${PASSWORD}
    ${state}=    Get Element States    button[data-testid="backup-write"]
    Should Contain    ${state}    enabled

A Password Below Twelve Characters Cannot Be Confirmed Either
    [Tags]    encrypted
    Open The Data Screen
    Fill Text    input[data-testid="backup-password"]    short123
    Fill Text    input[data-testid="backup-password-again"]    short123
    ${state}=    Get Element States    button[data-testid="backup-write"]
    Should Contain    ${state}    disabled
    ${text}=    Get Text    [data-testid="backup-password"] >> xpath=ancestor::div[1]/..
    Should Contain    ${text}    12

Acknowledging Writes One File And The Screen Lists It
    [Documentation]    The file really appears in the folder it named, the name on screen is the
    ...    name on disk, and the list it joins says it is not encrypted.
    [Tags]    smoke
    Open The Data Screen
    ${before}=    Files In The Backup Folder
    Write One Backup Through The Screen
    ${after}=    Files In The Backup Folder
    ${added}=    Evaluate    [f for f in $after if f not in $before]
    ${count}=    Get Length    ${added}
    Should Be Equal As Integers    ${count}    1    one press wrote ${count} files
    Should End With    ${added}[0]    .ogibackup
    ${reported}=    Get Text    [data-testid="backup-written"]
    Should Contain    ${reported}    ${added}[0]
    ...    msg=the screen named a file that is not the one on disk
    Should Contain    ${reported}    Not encrypted
    Take Screenshot    filename=${SHOTS}/backup-written-light-en-1366.png

The Restore Question Names The File, Its Age And Its Size Before Replacing Anything
    [Documentation]    This is the moment the whole feature turns on. Someone with two backups
    ...    from the same day has nothing but these figures to tell them apart, and the row that
    ...    was clicked is behind the dialog.
    [Tags]    smoke
    Open The Data Screen
    ${before}=    Files In The Backup Folder
    Click    [data-testid="backup-list"] >> tbody >> tr >> nth=0 >> button[data-testid="backup-inspect"]
    Wait For Elements State    dialog[data-testid="restore-dialog"]    visible
    ${named}=    Get Text    [data-testid="restore-filename"]
    Should End With    ${named}    .ogibackup
    List Should Contain Value    ${before}    ${named}
    ...    msg=the dialog named a file that is not in the folder
    ${text}=    Get Text    dialog[data-testid="restore-dialog"]
    Should Contain    ${text}    checksums have been checked
    Should Contain    ${text}    replaces everything
    Should Contain    ${text}    saved first
    ${summary}=    Get Text    [data-testid="restore-summary"]
    Should Contain    ${summary}    2026
    ...    msg=the summary did not say when the backup was made
    Take Screenshot    filename=${SHOTS}/restore-question-light-en-1366.png
    ${after}=    Files In The Backup Folder
    Lists Should Be Equal    ${before}    ${after}
    ...    msg=asking the question changed the folder

Cancelling The Restore Question Restores Nothing
    [Tags]    smoke
    Open The Data Screen
    ${rows_before}=    Get Text    [data-testid="backup-list"] >> tbody >> tr >> nth=0
    Click    [data-testid="backup-list"] >> tbody >> tr >> nth=0 >> button[data-testid="backup-inspect"]
    Wait For Elements State    dialog[data-testid="restore-dialog"]    visible
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="restore-dialog"]    hidden
    Get Element States    [data-testid="backup-restored"]    contains    detached
    ...    message=cancelling the question reported a restore
    # And it can be asked again, which the first attempt at this dialog could not.
    Click    [data-testid="backup-list"] >> tbody >> tr >> nth=0 >> button[data-testid="backup-inspect"]
    Wait For Elements State    dialog[data-testid="restore-dialog"]    visible
    Keyboard Key    press    Escape

An Uploaded Backup Is Restored Under The Name The Server Gave It
    [Documentation]    The whole way through, in a browser: a file from elsewhere is added to the
    ...    folder, inspected, confirmed and put back, and afterwards the screen says the figures
    ...    around it are stale. The row counts really change, so this cannot pass by doing
    ...    nothing. The uploaded name is the server's, never the one that was picked: the server
    ...    does not overwrite, so a taken name lands under a new one.
    [Tags]    smoke    restore
    ${empty}=    A Backup Of An Empty Database
    Open The Data Screen
    Upload File By Selector    input[data-testid="backup-upload"]    ${empty}
    Wait For Elements State    [data-testid="backup-uploaded"]    visible
    ${added}=    Get Text    [data-testid="backup-uploaded"]
    ${files}=    Files In The Backup Folder
    ${name}=    Evaluate    [f for f in $files if f in $added][0]
    List Should Contain Value    ${files}    ${name}

    ${rows}=    Get Text    tr:has-text("activity") >> nth=0
    Should Contain    ${rows}    1
    ...    msg=the database was already empty, so a restore could not be seen

    Click    tr:has-text("${name}") >> button[data-testid="backup-inspect"]
    Wait For Elements State    dialog[data-testid="restore-dialog"]    visible
    ${named}=    Get Text    [data-testid="restore-filename"]
    Should Be Equal    ${named}    ${name}
    ...    msg=the dialog described a different file from the one that was uploaded
    Click    button[data-testid="restore-dialog-confirm"]
    Wait For Elements State    [data-testid="backup-restored"]    visible

    ${result}=    Get Text    [data-testid="backup-restored"]
    Should Contain    ${result}    still show
    ...    msg=the screen did not say that everything else is now out of date
    Get Element States    button[data-testid="backup-reload"]    contains    visible

    # The figures on this very screen must not be left reading from the database that was
    # replaced, because they sit directly under the sentence announcing the replacement.
    ${counts}=    Get Text    tr:has-text("activity") >> nth=0
    Should Not Contain    ${counts}    1
    ...    msg=the table of row counts still shows the replaced database's figures
    Take Screenshot    filename=${SHOTS}/restore-done-light-en-1366.png

    # The copy taken before the restore is the undo, and the Reload this screen offers takes away
    # the one line that named it. So it has to be findable in the list by reading it: a row that
    # says what it is, not a timestamp indistinguishable from every manual backup beside it.
    Click    button[data-testid="backup-reload"]
    Wait For Elements State    [data-testid="backups-folder"]    visible
    Wait For Elements State    tr:has-text("before-restore")    visible
    ...    message=after the reload nothing in the list says which backup is the undo

    # Pinned column, measured at the reference width: a `-before-restore` name is 61 characters,
    # not the 46 the first measurement used, so the widest row in this table is the undo itself.
    ${fit}=    Evaluate JavaScript    ${None}
    ...    () => { const b = document.querySelector('[data-testid="backup-inspect"]'); const r = b.getBoundingClientRect(); return {right: Math.round(r.right), view: window.innerWidth}; }
    Should Be True    ${fit}[right] <= ${fit}[view]
    ...    msg=at 1366 px the restore button is past the right edge once the undo is listed

A Synchronised Backup Folder Asks For A Password Before The Button, Not After
    [Documentation]    Two things this screen must get right when the folder is mirrored: the
    ...    Export button cannot be offered as if it would work, because the server refuses an
    ...    unencrypted write there, and the undo taken before a restore is written somewhere else
    ...    and has to say so.
    ...
    ...    Both in one test because both need the same application: the backup folder mirrored
    ...    and the data folder not, which is what a Windows user with Documents redirected into
    ...    OneDrive actually has. Both folders mirrored would refuse to start, and that is
    ...    `startup.robot`'s test.
    [Tags]    smoke    restore    cloud
    ${root}=    Join Path    ${TEMPDIR}    ogi-ui-backup-synced
    Remove Directory    ${root}    recursive=${True}
    Start The Application With A Synchronised Documents Folder    ${root}
    ${url}=    Get Base Url

    ${empty}=    A Backup Of An Empty Database
    New Context    viewport={'width': 1366, 'height': 768}
    New Page    ${url}/data
    Wait For Elements State    [data-testid="backups-folder"]    visible

    # The reason is on screen before anything is clicked, and it names the service, because the
    # detection is a guess and choosing another folder is the only way out of a wrong one.
    ${why}=    Get Text    [data-testid="backups-synchronised"]
    Should Contain    ${why}    OneDrive
    ...    msg=the screen does not say which service made a password compulsory
    Get Element States    button[data-testid="backup-write"]    contains    disabled
    ...    message=an unencrypted backup was offered into a folder the server will refuse

    # The field itself has to agree. "Password (optional)" and "leave both empty to write the
    # backup unencrypted" sat under that sentence and above the disabled button, and both were
    # false -- three statements about the same thing, one of them true.
    ${hint}=    Get Text    .field:has(input[data-testid="backup-password"])
    Should Not Contain    ${hint}    optional
    ...    msg=the password is still labelled optional in a folder where it is required
    Should Not Contain    ${hint}    Leave both empty
    ...    msg=the hint still offers an unencrypted backup the server will refuse

    # And a password turns it back on, because the folder is not what is refused.
    Fill Text    input[data-testid="backup-password"]    a-long-enough-password
    Fill Text    input[data-testid="backup-password-again"]    a-long-enough-password
    Get Element States    button[data-testid="backup-write"]    contains    enabled
    ...    message=a password was typed and the button stayed off
    Clear Text    input[data-testid="backup-password"]
    Clear Text    input[data-testid="backup-password-again"]
    Get Element States    button[data-testid="backup-write"]    contains    disabled
    ...    message=clearing the password left the button on, so the rest of this test is a lie

    # Uploaded rather than written, since writing one unencrypted here is exactly what is
    # refused, and an encrypted one could not then be restored without typing the password again.
    Upload File By Selector    input[data-testid="backup-upload"]    ${empty}
    Wait For Elements State    [data-testid="backup-uploaded"]    visible
    ${added}=    Get Text    [data-testid="backup-uploaded"]

    Click    tr:has-text("ogibackup") >> nth=0 >> button[data-testid="backup-inspect"]
    Wait For Elements State    dialog[data-testid="restore-dialog"]    visible
    Click    button[data-testid="restore-dialog-confirm"]
    Wait For Elements State    [data-testid="backup-restored"]    visible

    Wait For Elements State    [data-testid="backup-safety-elsewhere"]    visible
    ...    message=the screen named the undo without saying it is not in the folder listed above
    ${said}=    Get Text    [data-testid="backup-safety-elsewhere"]
    Should Not Contain    ${said}    ${root}
    ...    msg=the undo was written inside the synchronised folder after all

    # This sentence was first drawn in the uppercase caption style, because it reused the class
    # the file names beside it use. A screenshot caught it; nothing else did, so it gets an
    # assertion. A whole sentence in capitals is a different thing from a label in capitals.
    ${caps}=    Evaluate JavaScript    [data-testid="backup-safety-elsewhere"]
    ...    (el) => getComputedStyle(el).textTransform
    Should Be Equal    ${caps}    none
    ...    msg=the sentence naming the undo's folder is drawn in the uppercase caption style
    Take Screenshot    filename=${SHOTS}/restore-elsewhere-light-en-1366.png

    # First the other state, which a Windows user whose Documents have always been in OneDrive
    # starts in: every listed file is in the other folder, because each undo went there and an
    # unencrypted one into the mirrored folder is refused. A mark on every row answers nothing,
    # so there is none, and the sentence says "every backup" rather than "some".
    Click    button[data-testid="backup-reload"]
    Wait For Elements State    [data-testid="backups-elsewhere"]    visible
    ${all}=    Get Text    [data-testid="backups-elsewhere"]
    Should Contain    ${all}    Every backup
    ...    msg=with every file in the other folder the note still says only some of them are
    ${unmarked}=    Get Text    tr:has-text("before-restore") >> nth=0
    Should Not Contain    ${unmarked}    other folder
    ...    msg=every row carries a mark that is only meaningful when some rows lack it

    # One encrypted backup into the configured folder, so the list below is mixed: some files
    # here, some in the other folder. That is the only state a per-row mark answers a question
    # in, and it is deliberately not drawn when every row would carry it.
    Fill Text    input[data-testid="backup-password"]    a-long-enough-password
    Fill Text    input[data-testid="backup-password-again"]    a-long-enough-password
    Click    button[data-testid="backup-write"]
    Wait For Elements State    dialog[data-testid="backup-dialog"]    visible
    Click    button[data-testid="backup-dialog-confirm"]
    Wait For Elements State    [data-testid="backup-written"]    visible

    # Writing refreshes the list itself, so the mixed state is already on screen. The row now
    # says it is somewhere else and the folder is named once under the table. Before any of this
    # the undo was not listed at all, so `inspect` answered `no_such_backup` and the only way at
    # it was to add it from elsewhere -- which would have copied it back into the folder that
    # uploads it.
    Wait For Elements State    [data-testid="backups-folder"]    visible
    ${row}=    Get Text    tr:has-text("before-restore") >> nth=0
    Should Contain    ${row}    other folder
    ...    msg=the list does not say which backups are kept outside the folder named above it
    ${note}=    Get Text    [data-testid="backups-elsewhere"]
    Should Not Contain    ${note}    ${root}
    ...    msg=the folder named under the table is the synchronised one
    Should Contain    ${note}    Some backups
    ...    msg=with the list mixed the note still claims every backup is in the other folder
    Click    tr:has-text("before-restore") >> nth=0 >> button[data-testid="backup-inspect"]
    Wait For Elements State    dialog[data-testid="restore-dialog"]    visible
    ...    message=the undo cannot even be inspected, so it cannot be restored from
    Take Screenshot    filename=${SHOTS}/restore-elsewhere-listed-light-en-1366.png

    # The narrow width, where each field used to size to its own contents: the one whose label is
    # longer came out wider, so the pair read as two unrelated controls rather than one question
    # asked twice. Also a screenshot finding, and assertable, so it gets an assertion.
    #
    # What is asserted is that the two **match**, not what they measure and not whether they
    # wrap. Both were measured before this was written: with the rule they share one row at 343 px
    # each, and without it they come out 520 and 197. Asserting on the wrap would have been
    # backwards, since it is the missing rule that makes them wrap.
    Keyboard Key    press    Escape
    Wait For Elements State    dialog[data-testid="restore-dialog"]    hidden
    Set Viewport Size    768    900
    ${pair}=    Evaluate JavaScript    ${None}
    ...    () => { const f = ['backup-password', 'backup-password-again'].map(id => document.querySelector('input[data-testid="' + id + '"]').closest('.field').getBoundingClientRect()); return f.map(r => Math.round(r.width)); }
    Should Be True    max(${pair}) - min(${pair}) <= 1
    ...    msg=the two password fields are different widths at 768 px: ${pair}
    Should Be True    min(${pair}) > 0
    ...    msg=neither password field has a width, so this measures nothing
    Take Screenshot    filename=${SHOTS}/backup-fields-light-en-768.png
    [Teardown]    Stop The Application Process

An Encrypted Backup Says So In The User's Own Language When The Password Is Missing
    [Documentation]    The backend answers `password_required`. Every code it can return has a
    ...    sentence in both languages - `api.robot` holds that rule - and this is where one of
    ...    them is actually read.
    [Tags]    smoke    encrypted    i18n
    Open The Data Screen    pl
    Write One Backup Through The Screen    ${PASSWORD}
    ${written}=    Get Text    [data-testid="backup-written"]
    Should Contain    ${written}    Zaszyfrowana
    ${name}=    Evaluate    [w for w in $written.split() if w.endswith('.ogibackup')][0]
    Click    tr:has-text("${name}") >> button[data-testid="backup-inspect"]
    Wait For Elements State    [data-testid="backups-folder"]    visible
    ${text}=    Get Text    section:has-text("Przywróć kopię zapasową") >> nth=-1
    Should Contain    ${text}    zaszyfrowana
    Should Not Contain    ${text}    password_required    ignore_case=${True}
    ...    msg=the raw error code reached the screen instead of a sentence
    Take Screenshot    filename=${SHOTS}/restore-password-needed-light-pl-1366.png

Adding A Backup From Elsewhere Can Be Reached From The Keyboard
    [Documentation]    The file input is visually hidden, which is the one way to style it. Hidden
    ...    with display:none it would leave the tab order and the control would be mouse-only.
    [Tags]    smoke    accessibility
    Open The Data Screen
    ${reachable}=    Evaluate JavaScript    ${None}
    ...    () => { const i = document.querySelector('input[data-testid="backup-upload"]');
    ...    if (!i) return 'missing';
    ...    const s = getComputedStyle(i);
    ...    return s.display === 'none' || s.visibility === 'hidden' ? 'out of the tab order' : 'ok' }
    Should Be Equal    ${reachable}    ok
    Focus    input[data-testid="backup-upload"]
    ${focused}=    Evaluate JavaScript    ${None}
    ...    () => document.activeElement?.dataset?.testid ?? 'none'
    Should Be Equal    ${focused}    backup-upload
    ...    msg=the control cannot take focus, so a keyboard cannot reach it

A New Failure Replaces The Last One Instead Of Hiding Behind It
    [Documentation]    Four separate failures chained with `??` let a stale one win: after a
    ...    refused upload, asking to restore an encrypted backup without its password still read
    ...    "this file is not a backup", which sends a person to fix the wrong thing.
    [Tags]    smoke
    Open The Data Screen
    Write One Backup Through The Screen    ${PASSWORD}
    ${not_a_backup}=    Set Variable    ${TEMPDIR}/not-a-backup.ogibackup
    Create File    ${not_a_backup}    this file is not a backup at all
    Upload File By Selector    input[data-testid="backup-upload"]    ${not_a_backup}
    Wait For Elements State    [data-testid="backups-folder"] >> xpath=../..    visible
    ${first}=    Get Text    section:has-text("Restore a backup") >> nth=-1
    Should Contain    ${first}    not a backup
    ...    msg=a file that is not a backup was accepted without complaint

    # Now a different failure, from a different action, on the same panel. The row is picked by
    # the filename this test just wrote, not by its protection: `has-text` is a case-insensitive
    # substring, so "Encrypted" matches every "Not encrypted" row the suite left behind, and the
    # test passed alone and broke the moment it ran with company.
    ${sealed}=    Get Text    [data-testid="backup-written"] >> code
    Click    tr:has-text("${sealed}") >> button[data-testid="backup-inspect"]
    Wait For Elements State    [data-testid="backups-folder"]    visible
    ${second}=    Get Text    section:has-text("Restore a backup") >> nth=-1
    Should Contain    ${second}    encrypted
    ...    msg=the password the encrypted backup needs was never mentioned
    Should Not Contain    ${second}    not a backup
    ...    msg=the earlier failure is still on screen, so the new one is hidden behind it
    [Teardown]    Remove File    ${not_a_backup}

The Way To Restore Stays On Screen On A Narrow Laptop
    [Documentation]    A backup filename is 46 characters and the cells do not wrap, so the table
    ...    is wider than the panel on a narrow screen and scrolls sideways with nothing on screen
    ...    to say so. Measured at 768 px before the action column was pinned: the button ran from
    ...    x=747 to x=836 against a 768 px viewport, so 68 of its 89 pixels sat outside and the only
    ...    way back from a bad restore was invisible. 768 is a width this project reviews at.
    [Tags]    smoke
    Open The Data Screen    en    768    900
    Write One Backup Through The Screen
    ${seen}=    Evaluate JavaScript    ${None}
    ...    () => { const b = document.querySelector('[data-testid="backup-inspect"]'); if (!b) return {found: false}; const r = b.getBoundingClientRect(); return {found: true, left: Math.round(r.left), right: Math.round(r.right), view: window.innerWidth}; }
    Should Be True    ${seen}[found]    msg=no restore button on the narrow screen at all
    Should Be True    ${seen}[right] <= ${seen}[view]
    ...    msg=the restore button runs past the right edge, so it is behind a horizontal scroll
    Should Be True    ${seen}[left] >= 0
    ...    msg=the restore button starts off the left edge

The Same File Uploaded Twice Is Renamed, And The Screen Says So
    [Documentation]    An upload never replaces a file already in the folder, so the second one
    ...    lands under a different name. `backup.robot` holds the server to that; what it cannot
    ...    show is that a person was told. Without the hint the screen names a file they did not
    ...    pick, with nothing to explain why, and the user guide promises the opposite.
    [Tags]    smoke
    # Under a name of this test's own. The upload takes the file's basename, and earlier tests
    # in this suite leave backups behind whose timestamps collide within the minute: with the
    # usual name the *first* upload is already a rename, and the precondition below is a lie.
    ${empty}=    A Backup Of An Empty Database
    ${mine}=    Set Variable    ${TEMPDIR}/uploaded-twice-over.ogibackup
    Copy File    ${empty}    ${mine}
    Open The Data Screen
    Upload File By Selector    input[data-testid="backup-upload"]    ${mine}
    Wait For Elements State    [data-testid="backup-uploaded"]    visible
    ${first}=    Get Text    [data-testid="backup-uploaded"] >> code
    Should Be Equal    ${first}    uploaded-twice-over.ogibackup
    ...    msg=a name nothing else in this suite uses was still taken
    ${said}=    Get Text    [data-testid="backup-uploaded"]
    Should Not Contain    ${said}    already there
    ...    msg=the first upload of a name was reported as a rename

    Upload File By Selector    input[data-testid="backup-upload"]    ${mine}
    Wait For Elements State    [data-testid="backup-uploaded"]    visible
    Wait Until Keyword Succeeds    5x    0.4s    The Uploaded Name Is Not    ${first}
    ${second}=    Get Text    [data-testid="backup-uploaded"]
    Should Contain    ${second}    already there
    ...    msg=the screen named a file the user did not pick without saying why
    [Teardown]    Remove File    ${TEMPDIR}/uploaded-twice-over.ogibackup

A Backup That Turned Up While The Computer Was Off Is Said So On Screen
    [Documentation]    The offer belongs to starting up, not to one screen, so it is served at
    ...    first paint and shown above whatever the person opened. It never restores from there:
    ...    a restore replaces every row in the database and the summary with its row counts is
    ...    part of that decision, so the notice offers the Data screen and nothing more.
    ...
    ...    Dismissing it is permanent, so the reload here has to come back quiet.
    [Tags]    smoke    restore    cloud
    ${root}=    Join Path    ${TEMPDIR}    ogi-ui-arrived
    Remove Directory    ${root}    recursive=${True}
    Put Another Computers Backup In The Folder    ${root}
    Start The Application As A Process    ${root}
    ${url}=    Get Base Url

    New Context    viewport={'width': 1366, 'height': 768}
    New Page    ${url}/activities
    Wait For Elements State    [data-testid="arrived-backup"]    visible
    ...    message=a backup that arrived from elsewhere was not mentioned anywhere on screen
    Take Screenshot    filename=${SHOTS}/arrived-light-en-1366.png

    # It leads to the Data screen rather than restoring, and the restore panel is what it lands on.
    Click    button[data-testid="arrived-open"]
    Wait For Elements State    [data-testid="backups-folder"]    visible
    ...    message=the notice did not lead to the screen that can actually restore

    Click    button[data-testid="arrived-dismiss"]
    Get Element States    [data-testid="arrived-backup"]    contains    detached
    ...    message=dismissing the notice left it on screen

    Go To    ${url}/activities
    Get Element States    [data-testid="arrived-backup"]    contains    detached
    ...    message=the notice came back after being dismissed
    [Teardown]    Run Keywords    Close Context    AND    Stop The Application Process
