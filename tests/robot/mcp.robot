*** Settings ***
Documentation       The MCP endpoint mounted next to the web UI in the same process.
...
...                 External clients never see the built-in assistant's system prompt, so the
...                 rules have to travel with the server's own instructions.

Library             OgiApp
Library             Collections

Test Setup          Start Application
Test Teardown       Stop Application


*** Test Cases ***
The MCP Endpoint Completes The Handshake
    [Tags]    smoke    mcp
    ${result}=    Mcp Initialize
    Should Be Equal As Integers    ${result}[status]    200
    Should Not Be Empty    ${result}[session_id]    msg=No MCP session was opened
    Should Contain    ${result}[result]    capabilities

The Endpoint Answers At The Address Shown In Settings
    [Documentation]    /api/meta hands the user an address to paste into Claude Desktop, so that
    ...    exact path has to work, redirect included.
    [Tags]    smoke    mcp
    ${meta}=    Get Json    /api/meta
    Should Contain    ${meta}[mcp_endpoint]    /mcp
    ${result}=    Mcp Initialize    /mcp
    Should Be Equal As Integers    ${result}[status]    200
    Should Be Empty    ${result}[redirects]
    ...    msg=/mcp answered with a redirect; a client that does not follow one would fail

Clients Are Told The Rules On Connect
    [Documentation]    An external client gets the estimate rule from here or not at all.
    [Tags]    smoke    mcp
    ${result}=    Mcp Initialize
    ${instructions}=    Set Variable    ${result}[result][instructions]
    Should Not Be Empty    ${instructions}
    Should Contain    ${instructions}    log_food_estimate
    Should Contain    ${instructions}    estimated
    Should Contain    ${instructions}    physician

The Server Identifies Itself
    [Tags]    mcp
    ${result}=    Mcp Initialize
    Should Be Equal    ${result}[result][serverInfo][name]    open-garmin-insights
    Should Not Be Empty    ${result}[result][serverInfo][version]

No Tools Are Exposed Yet In This Milestone
    [Documentation]    The read and write tools arrive with milestone 5. This test is here so the
    ...    list is deliberate: when a tool is added, this test fails and must be
    ...    replaced by one that names it.
    [Tags]    mcp
    Mcp Initialize
    ${result}=    Mcp List Tools
    Should Be Equal As Integers    ${result}[status]    200
    Should Be Empty    ${result}[tool_names]

A Request From A Foreign Host Name Is Refused
    [Documentation]    The server is loopback-only with no authentication layer, so the SDK's
    ...    DNS-rebinding protection is the thing stopping a web page on another
    ...    site from driving it. Normalising the /mcp path must not bypass it.
    [Tags]    smoke    mcp    security
    ${result}=    Mcp Initialize With Host    evil.example.com
    Should Be Equal As Integers    ${result}[status]    421
    ...    msg=The MCP endpoint accepted a request with a foreign Host header
