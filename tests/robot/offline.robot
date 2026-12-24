*** Settings ***
Documentation       Offline mode means zero outbound connections.
...                 Every request in the application goes through one client module, so this suite
...                 tests that module directly. Nothing here reaches the network.

Library             OgiHttp
Library             OperatingSystem


*** Test Cases ***
A Request To The Internet Is Refused While Offline
    [Tags]    smoke    offline
    ${result}=    Try Request    https://world.openfoodfacts.org/api/v2/product/737628064502.json
    Should Be Equal    ${result}[outcome]    blocked
    ...    msg=Offline mode allowed a request to leave the machine
    Should Be Equal    ${result}[error]    OfflineModeError

A Request To Another Machine On The Local Network Is Also Refused
    [Documentation]    "Offline" means this computer only, not this network.
    [Tags]    smoke    offline
    ${result}=    Try Request    http://192.168.1.50:11434/api/tags
    Should Be Equal    ${result}[outcome]    blocked

A Local Model Endpoint Stays Usable While Offline
    [Documentation]    A loopback LLM endpoint is the whole point of offline mode, so the guard
    ...    must let it through. Port 9 is closed, so the attempt fails on the
    ...    network, which proves it got past the guard.
    [Tags]    smoke    offline
    ${result}=    Try Request    http://127.0.0.1:9/v1/models
    Should Be Equal    ${result}[outcome]    passed_guard
    ...    msg=Offline mode blocked a loopback address

Online Mode Lets A Request Through The Guard
    [Tags]    offline
    ${result}=    Try Request    http://127.0.0.1:9/v1/models    offline=${False}
    Should Be Equal    ${result}[outcome]    passed_guard

Switching To Offline Applies Without A Restart
    [Tags]    smoke    offline
    ${result}=    Try Request After Switching Mode    https://connect.garmin.com/
    Should Be Equal    ${result}[outcome]    blocked
    ...    msg=The mode change only took effect after a restart

Only Addresses On This Machine Count As Loopback
    [Documentation]    The check must not resolve names: a DNS lookup is itself an outbound
    ...    connection, so a host name can never be treated as loopback.
    [Tags]    offline
    FOR    ${host}    IN    127.0.0.1    localhost    ::1    127.5.5.5
        ${loopback}=    Host Is Loopback    ${host}
        Should Be True    ${loopback}    msg=${host} should count as this machine
    END
    FOR    ${host}    IN    0.0.0.0    192.168.1.10    world.openfoodfacts.org    ${EMPTY}
        ${loopback}=    Host Is Loopback    ${host}
        Should Not Be True    ${loopback}    msg=${host} must not count as this machine
    END

The User Agent Names The Application And A Way To Reach The Project
    [Documentation]    Open Food Facts asks for `AppName/Version (ContactEmail)` and the
    ...    OpenStreetMap tile policy for a way to reach the application. The address is the
    ...    project's, one constant in `http.py`, so the header is the same in every copy and
    ...    says nothing about the person running it; while it is empty the repository is named.
    [Tags]    smoke    offline    privacy
    ${agent}=    Get User Agent
    ${address}=    Get Contact Address
    Should Match Regexp    ${agent}    ^open-garmin-insights/[0-9][^ ]* \\(
    IF    "${address}"
        Should Match Regexp    ${address}    ^[^\\s()@]+@[^\\s()@]+\\.[^\\s()@]+$
        ...    msg=The contact address in http.py is not an e-mail address
        Should End With    ${agent}    (${address})
    ELSE
        Should End With    ${agent}    (+https://github.com/FPGArtktic/open-garmin-insights)
        Should Not Contain    ${agent}    @
    END

A Proxy Environment Variable Is Ignored While Offline
    [Documentation]    httpx reads HTTP_PROXY from the environment. A proxy is contacted at its
    ...    own address, so honouring one offline would send even a loopback
    ...    request out to another machine.
    [Tags]    smoke    offline
    ${trusts}=    Client Trusts The Environment    offline=${True}
    Should Not Be True    ${trusts}    msg=Offline mode would use a proxy from the environment
    ${online}=    Client Trusts The Environment    offline=${False}
    Should Be True    ${online}    msg=Online mode should still honour a configured proxy

The Database Cannot Fetch A File Over The Network Either
    [Documentation]    `http.py` is meant to be the only way out of this process, and DuckDB has
    ...    a road of its own: `read_parquet('https://...')` loads `httpfs`,
    ...    installing it from the internet if it is missing, and fetches the file.
    ...    None of that passes the offline guard, because none of it is `http.py`.
    ...
    ...    The port is closed, so a connection cannot succeed -- which is the point.
    ...    What is asserted is that no connection is *attempted*: DuckDB must refuse
    ...    on the missing extension, before any socket. Measured on the red run, the
    ...    unguarded connection spent 0.97 s and reported `Could not connect to
    ...    server error for HTTP HEAD`; the guarded one answers in 0.00 s.
    [Tags]    smoke    offline
    ${result}=    Read A Url Through Duckdb    https://127.0.0.1:1/nothing.parquet
    Should Be Equal    ${result}[outcome]    refused
    ...    msg=DuckDB read a URL: the application has a second way out that the offline guard never sees
    Should Contain    ${result}[error]    httpfs
    ...    msg=DuckDB refused for some other reason, so this says nothing about the network: ${result}[error]
    Should Be True    ${result}[seconds] < 0.5
    ...    msg=the refusal took ${result}[seconds] s, which is long enough to have opened a socket

The Two Settings That Take That Road Away Are Off, And The Third Stays On
    [Documentation]    `enable_external_access` governs local files too, so turning it off would
    ...    break the backup, the plain export and the Parquet import. The fix is
    ...    the other two, which govern only where an *extension* comes from.
    [Tags]    offline
    ${settings}=    Duckdb Extension Settings
    Should Be Equal    ${settings}[autoinstall_known_extensions]    False
    ...    msg=DuckDB may still install an extension from the internet
    Should Be Equal    ${settings}[autoload_known_extensions]    False
    ...    msg=DuckDB may still load an extension on its own, which is what reaches the network
    Should Be Equal    ${settings}[enable_external_access]    True
    ...    msg=local file access is off, so the backup and the export cannot work

Trying To Read A Url Loads Nothing From The Extension Repository
    [Documentation]    With autoload off, only an extension compiled into the binary can be in
    ...    use, and `httpfs` is the one that could open a socket the offline guard
    ...    never sees.
    ...
    ...    The attempt and the question go to **one connection**, which is the whole
    ...    point. Asking a fresh connection what it has loaded can only ever answer
    ...    "nothing", whatever `db.py` does, so a test written that way passes on a
    ...    reverted guard and proves nothing. It has to be the connection that tried.
    [Tags]    offline
    ${foreign}=    Extensions Loaded After Trying To Read    https://127.0.0.1:1/nothing.parquet
    Should Be Empty    ${foreign}
    ...    msg=reading a URL pulled in an extension from the repository: ${foreign}

The Guard Survives The File Being Replaced Underneath The Database
    [Documentation]    `replace_file` closes the connection and opens another, which is the
    ...    third place one is made. A guard set in two of the three comes back on
    ...    after a restore -- the moment a user has just been handed a database file
    ...    from somewhere else.
    [Tags]    offline
    ${folder}=    Join Path    ${TEMPDIR}    ogi-replace-guard
    Remove Directory    ${folder}    recursive=${True}
    ${settings}=    Settings After Replacing The File    ${folder}
    Should Be Equal    ${settings}[autoinstall_known_extensions]    False
    ...    msg=after a restore, DuckDB may install an extension from the internet again
    Should Be Equal    ${settings}[autoload_known_extensions]    False
    ...    msg=after a restore, DuckDB may load an extension on its own again
    [Teardown]    Remove Directory    ${folder}    recursive=${True}
