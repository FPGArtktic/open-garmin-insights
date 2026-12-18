*** Settings ***
Documentation       Opt-in integration checks that are allowed to use a developer's own
...                 credentials from the git-ignored .env file.
...
...                 EXCLUDED FROM EVERY NORMAL RUN AND FROM CI. The project rule is that tests
...                 never reach the network: Garmin and Open Food Facts are mocked, so a job that
...                 needs an outbound connection is a bug in the test. These cases exist so a
...                 developer can verify a real credential by hand:
...
...                     uv run robot --pythonpath tests/libraries --include network tests/robot
...
...                 No keyword here returns a secret. Robot writes return values into log.html,
...                 which CI uploads as an artifact, so the keywords report names and lengths.

Library             OgiSecrets
Library             OgiHttp

Force Tags          network

Suite Setup         Load Developer Secrets


*** Test Cases ***
A Garmin Credential Is Configured For Integration Checks
    [Documentation]    Confirms .env was found and parsed, without putting the value anywhere.
    ${configured}=    Secret Is Configured    OGI_GARMIN_API_KEY
    Should Be True    ${configured}
    ...    msg=Set OGI_GARMIN_API_KEY in .env (copy .env.example) to run the network checks
    ${length}=    Get Secret Length    OGI_GARMIN_API_KEY
    Should Be True    ${length} > 40    msg=The credential looks truncated

A Credential Is Never Written Into The Test Log
    [Documentation]    The one rule that matters for a secret in a test run: it must not end up
    ...    in log.html, which CI keeps as an artifact.
    ${agent}=    Get User Agent
    ${leaked}=    Secret Appears In Text    OGI_GARMIN_API_KEY    ${agent}
    Should Not Be True    ${leaked}    msg=The credential leaked into the User-Agent header

Offline Mode Blocks The Credentialed Endpoint Too
    [Documentation]    Holding a key changes nothing about offline mode: it is about connections,
    ...    not about authorisation.
    ${result}=    Try Request    https://connectapi.garmin.com/wellness-api/rest/dailySummary
    Should Be Equal    ${result}[outcome]    blocked
