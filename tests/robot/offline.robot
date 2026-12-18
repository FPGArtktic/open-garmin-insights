*** Settings ***
Documentation       Offline mode means zero outbound connections.
...                 Every request in the application goes through one client module, so this suite
...                 tests that module directly. Nothing here reaches the network.

Library             OgiHttp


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

The User Agent Is Descriptive And Carries No Personal Data
    [Documentation]    Open Food Facts asks for a descriptive User-Agent; privacy forbids
    ...    putting anything about the person in it.
    [Tags]    smoke    offline    privacy
    ${agent}=    Get User Agent
    Should Contain    ${agent}    open-garmin-insights
    Should Contain    ${agent}    github.com
    Should Not Contain    ${agent}    @

A Proxy Environment Variable Is Ignored While Offline
    [Documentation]    httpx reads HTTP_PROXY from the environment. A proxy is contacted at its
    ...    own address, so honouring one offline would send even a loopback
    ...    request out to another machine.
    [Tags]    smoke    offline
    ${trusts}=    Client Trusts The Environment    offline=${True}
    Should Not Be True    ${trusts}    msg=Offline mode would use a proxy from the environment
    ${online}=    Client Trusts The Environment    offline=${False}
    Should Be True    ${online}    msg=Online mode should still honour a configured proxy
