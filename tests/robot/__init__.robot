*** Settings ***
Documentation       Backend test suite for open-garmin-insights.
...
...                 Every suite runs against an in-memory DuckDB and an in-process FastAPI
...                 application. No suite reaches the network, and no suite is allowed to touch
...                 the real user data directory: the setup below points the application's data
...                 Documents and Downloads folders into Robot's temporary directory.

Library             OperatingSystem
Suite Setup         Redirect Application Directories


*** Keywords ***
Redirect Application Directories
    [Documentation]    Keep the developer's own database, settings and backups out of the tests.
    ${data}=    Join Path    ${TEMPDIR}    ogi-robot-data
    ${documents}=    Join Path    ${TEMPDIR}    ogi-robot-documents
    ${downloads}=    Join Path    ${TEMPDIR}    ogi-robot-downloads
    Create Directory    ${data}
    Create Directory    ${documents}
    Create Directory    ${downloads}
    Set Environment Variable    OGI_DATA_DIR    ${data}
    Set Environment Variable    OGI_DOCUMENTS_DIR    ${documents}
    Set Environment Variable    OGI_DOWNLOADS_DIR    ${downloads}
    # Map tiles from a loopback port nothing listens on, for in-process applications as well
    # as launched ones: no test may ask OpenStreetMap for a tile, and a run with the network
    # up could not show that one did.
    Set Environment Variable    OGI_TILE_URL    http://127.0.0.1:9/{z}/{x}/{y}.png
