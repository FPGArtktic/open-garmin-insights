*** Settings ***
Documentation       The MCP endpoint as an external program meets it.
...
...                 `mcp.robot` writes the protocol by hand through a test client inside the same
...                 process. Here the application is started as its own process and the official
...                 SDK client -- what Claude Desktop-style programs are built on -- connects over
...                 real HTTP. It is not Claude Desktop or OpenCode; no such program has been tried.

Library             OgiProcess
Library             OgiMcpClient
Library             OperatingSystem
Library             Collections

Test Teardown       Stop The Application Process


*** Test Cases ***
An SDK Client Connects And Sees Every Tool
    [Tags]    mcp
    ${dir}=    A Fresh Data Directory    ogi-mcp-client-tools
    ${port}=    Start The Application As A Process    ${dir}
    ${session}=    Connect An MCP Client    ${port}
    Should Be Equal    ${session}[server]    open-garmin-insights
    ${expected}=    Evaluate    sorted(__import__('open_garmin_insights.mcp_server', fromlist=['TOOL_NAMES']).TOOL_NAMES)
    Lists Should Be Equal    ${session}[tools]    ${expected}
    Should Contain    ${session}[instructions]    log_food_estimate
    ...    msg=an external client gets the estimate rule from the instructions or not at all

An SDK Client Reads A Tool's Answer And A Tool's Refusal
    [Documentation]    The contract's error code has to survive the SDK's own result handling,
    ...    since that is the only place an external client learns what it did wrong.
    [Tags]    mcp
    ${dir}=    A Fresh Data Directory    ogi-mcp-client-calls
    ${port}=    Start The Application As A Process    ${dir}
    ${found}=    Call A Tool Through An MCP Client    ${port}    search_food    query=oat
    Should Not Be True    ${found}[is_error]
    Should Be Equal    ${found}[structured]    ${{ {'products': [], 'catalogue': [], 'near': []} }}
    ${refused}=    Call A Tool Through An MCP Client    ${port}    log_food
    ...    day=2026-12-23    meal_slot_id=1    grams=80
    Should Be True    ${refused}[is_error]
    Should Contain    ${refused}[text]    give_a_product_or_a_recipe


*** Keywords ***
A Fresh Data Directory
    [Arguments]    ${name}
    ${dir}=    Join Path    ${TEMPDIR}    ${name}
    Remove Directory    ${dir}    recursive=${True}
    RETURN    ${dir}
