*** Settings ***
Documentation       The application as a user actually starts it.
...
...                 The other suites drive the app in-process, which cannot catch a mistake inside
...                 main() itself. This suite launches the real command against a throwaway data
...                 directory. It is also what the CI smoke job runs.

Library             OgiProcess
Library             OperatingSystem
Library             Collections

Test Teardown       Stop The Application Process


*** Test Cases ***
The Installed Command Starts And Answers
    [Tags]    smoke    startup
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-health
    Remove Directory    ${dir}    recursive=${True}
    ${port}=    Start The Application As A Process    ${dir}
    ${response}=    Get From The Running Process    /api/health
    Should Be Equal As Integers    ${response}[status]    200
    Should Be Equal    ${response}[body][status]    ok
    Should Be True    ${response}[body][database_ready]

The Running Application Keeps Its Data In A File
    [Documentation]    main() must open the database at the configured path. Running on an
    ...    in-memory database would look healthy and silently lose everything.
    [Tags]    smoke    startup    persistence
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-file
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${files}=    List Files In The Data Directory
    Should Contain    ${files}    open-garmin-insights.duckdb
    ...    msg=The application did not create a database file, so it ran in memory

A One-Off Command Line Flag Is Not Written To The Settings File
    [Documentation]    --offline and a busy-port fallback must not become permanent: the MCP
    ...    address the user pasted into a client would drift, and offline mode
    ...    would stay on after a restart.
    [Tags]    smoke    startup    settings
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-flags
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}    offline=${True}
    ${health}=    Get From The Running Process    /api/health
    Should Be True    ${health}[body][offline]    msg=--offline did not reach the application
    ${stored}=    Read Stored Settings
    ${persisted}=    Evaluate    bool($stored.get("offline"))
    Should Not Be True    ${persisted}
    ...    msg=--offline was persisted and would survive the next start

The Running Application Serves The MCP Endpoint
    [Tags]    smoke    startup    mcp
    ${dir}=    Join Path    ${TEMPDIR}    ogi-process-mcp
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    ${meta}=    Get From The Running Process    /api/meta
    Should Be Equal As Integers    ${meta}[status]    200
    Should Contain    ${meta}[body][mcp_endpoint]    /mcp
