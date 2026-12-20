*** Settings ***
Documentation     The OS keyring: the only place this application stores a secret, and what it
...               does when that place cannot be reached.
...
...               A scheduled encrypted backup needs its password while nobody is at the keyboard,
...               which is the only reason a password is kept at all. ADR 0014 settles where it
...               goes; this suite is what holds the three failure states apart, because "unlock
...               your keyring", "this system has no keyring" and "nothing is stored" send the
...               user to three different places and collapsing them makes a backup that is merely
...               not set up look broken.
...
...               **The user's own credential store is never touched.** Every test installs a
...               backend of its own, and the failure states come from backends that behave that
...               way rather than from whatever the machine happens to have.
Library           OgiKeyring
Suite Teardown    Restore The Real Keyring
Force Tags        keyring

*** Test Cases ***
Asking Whether This System Has A Keyring Never Raises, On Any Platform
    [Documentation]    This is the one test that uses **the platform's own choice** rather than a
    ...    backend of its own, because it asks a question that has to be safe to ask before
    ...    anything is offered to the user: Settings calls it to decide whether to offer to
    ...    remember a password at all.
    ...
    ...    It cannot assert a value, because the answer is a property of the machine -- a Linux CI
    ...    runner has no session and reports `unavailable`, a desktop with an unlocked keyring
    ...    reports `ready`. What it asserts is that the call **answers** rather than raising, and
    ...    that it answers with one of the three states and nothing else. Robot logs the value, so
    ...    the CI artifact records what each platform actually said -- which is how the Windows
    ...    answer gets measured at all, since no Windows machine is available to this project.
    ...
    ...    Nothing is stored and nothing is read, so the user's own credential store is untouched.
    [Tags]    smoke
    Restore The Real Keyring
    ${state}=    The Keyring State
    Log    this platform reports: ${state}    level=WARN
    Should Contain    ${{ ['ready', 'locked', 'unavailable'] }}    ${state}
    ...    msg=the keyring probe answered with something no screen knows how to act on

    # And what the backend does when actually asked, which is not the same question: choosing a
    # backend and being able to reach it are different, and a headless machine can do the first
    # and not the second. A read for an account that cannot exist, so nothing is stored.
    ${asked}=    Asking The Platform Keyring For Nothing Says
    Log    asking it for real: ${asked}    level=WARN

A Password Goes In And Only Its Presence Comes Out
    [Documentation]    The round trip, and the rule that nothing which can read a secret ever
    ...    returns one: the keywords report whether it is there and whether it matches, compared
    ...    inside the process, because Robot writes every return value into a log CI uploads.
    [Tags]    smoke
    A Keyring That Works
    ${state}=    The Keyring State
    Should Be Equal    ${state}    ready

    ${put}=    Remembering A Password Says    a-password-twelve-long
    Should Be Equal    ${put}    ready
    ${there}=    A Password Is Stored
    Should Be True    ${there}    msg=a password that was stored could not be found again
    ${same}=    The Stored Password Matches    a-password-twelve-long
    Should Be True    ${same}    msg=the password read back was not the one stored

    ${gone}=    Forgetting The Password Says
    Should Be Equal    ${gone}    ready
    ${still}=    A Password Is Stored
    Should Not Be True    ${still}    msg=the password was still there after being forgotten

Forgetting A Password That Was Never There Is Not A Failure
    [Documentation]    Withdrawing consent must work whatever the current state is. A user who
    ...    never stored one, or who stored one on a machine whose keyring has since been cleared,
    ...    would otherwise meet an error for asking for the state they are already in.
    A Keyring That Works
    ${gone}=    Forgetting The Password Says
    Should Be Equal    ${gone}    ready

A Locked Keyring Is Not The Same Answer As An Empty One
    [Documentation]    The distinction this suite exists for. A locked keyring is a keyring: the
    ...    password may well be in it, and the user can unlock it. Reporting that as "nothing
    ...    stored" would turn a scheduled backup off and tell the user it was never set up.
    [Tags]    smoke
    A Keyring That Is Locked
    ${read}=    Reading The Password Says
    Should Be Equal    ${read}    locked
    ...    msg=a locked keyring was reported as something other than locked
    ${put}=    Remembering A Password Says    a-password-twelve-long
    Should Be Equal    ${put}    locked
    ...    msg=storing into a locked keyring did not report the lock
    ${gone}=    Forgetting The Password Says
    Should Be Equal    ${gone}    locked

A System With No Keyring Says So, Rather Than Raising
    [Documentation]    Measured: with no session, keyring raises NoKeyringError from both get and
    ...    set. That is a state the Data screen reports, not an error that stops the application --
    ...    eight of the nine screens have nothing to do with backups.
    [Tags]    smoke
    A System With No Keyring
    ${state}=    The Keyring State
    Should Be Equal    ${state}    unavailable
    ...    msg=a system with no keyring was offered as one that could keep a password
    ${read}=    Reading The Password Says
    Should Be Equal    ${read}    unavailable
    ${put}=    Remembering A Password Says    a-password-twelve-long
    Should Be Equal    ${put}    unavailable
    ${gone}=    Forgetting The Password Says
    Should Be Equal    ${gone}    unavailable

A Backend That Refuses For Its Own Reasons Is Reported, Not Re-Raised
    [Documentation]    `keyring` has a generic error its backends may raise for anything else.
    ...    Letting it out would crash whatever asked; it is reported as unavailable instead, which
    ...    is the honest summary from the application's point of view.
    A Keyring That Refuses
    ${read}=    Reading The Password Says
    Should Be Equal    ${read}    unavailable
    ${put}=    Remembering A Password Says    a-password-twelve-long
    Should Be Equal    ${put}    unavailable

The Password Never Reaches A Log
    [Documentation]    Hard constraint: secrets never reach the database, the logs or the
    ...    repository. Every path here logs something -- which account, which failure -- so this
    ...    drives all four states while recording the application's own logger and asserts the
    ...    secret appears in none of it.
    [Tags]    smoke
    Start Recording The Logs
    A Keyring That Works
    Remembering A Password Says    a-password-nobody-should-see
    Reading The Password Says
    Forgetting The Password Says
    A Keyring That Is Locked
    Remembering A Password Says    a-password-nobody-should-see
    Reading The Password Says
    A System With No Keyring
    Remembering A Password Says    a-password-nobody-should-see
    Reading The Password Says
    A Keyring That Refuses
    Remembering A Password Says    a-password-nobody-should-see
    Reading The Password Says
    ${leaked}=    The Recorded Logs Mention    a-password-nobody-should-see
    Should Not Be True    ${leaked}
    ...    msg=the password was written to a log, which CI uploads as an artifact
    [Teardown]    Stop Recording The Logs
