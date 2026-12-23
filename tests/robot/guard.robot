*** Settings ***
Documentation       Another site open in the same browser is kept out of the server (ADR 0029).
...
...                 The server binds to 127.0.0.1 and has no password, so the one thing between a
...                 page on another site and the API is `guard.py`. Each of its three checks has a
...                 test here that sends the headers a browser would, because TestClient on its own
...                 sends neither `Origin` nor `Sec-Fetch-Site` and so never meets two of them.

Library             OgiApp
Library             Collections

Test Setup          Start Application
Test Teardown       Stop Application

Force Tags          security    guard


*** Variables ***
${OWN}          http://127.0.0.1:8777


*** Test Cases ***
A Foreign Host Name Is Refused Everywhere
    [Documentation]    A page whose name was made to resolve to 127.0.0.1 (DNS rebinding) sends
    ...    its own name as Host. The interface, the API and MCP all refuse it, so the page
    ...    gets neither the data nor a copy of the interface to run against it.
    [Tags]    smoke
    ${headers}=    Create Dictionary    Host=evil.example.com
    FOR    ${path}    IN    /    /api/meta    /api/activities    /mcp
        ${answer}=    Request With Headers    GET    ${path}    ${headers}
        Should Be Equal As Integers    ${answer}[status]    421    msg=${path} answered a foreign Host
        Should Be Equal    ${answer}[body][code]    foreign_host
    END

A Foreign Host Name Cannot Write Either
    ${headers}=    Create Dictionary    Host=evil.example.com
    ${body}=    Create Dictionary    language=pl
    ${answer}=    Request With Headers    PUT    /api/settings    ${headers}    ${body}
    Should Be Equal As Integers    ${answer}[status]    421
    ${meta}=    Get Json    /api/meta
    Should Be Equal    ${meta}[language]    en    msg=The refused write changed a setting

Every Loopback Name Is Accepted, On Any Port
    [Documentation]    The application opens the browser at 127.0.0.1, but a user who types
    ...    localhost, or a client that speaks IPv6, reaches the same server.
    FOR    ${host}    IN    127.0.0.1:8777    localhost:8777    [::1]:8777    127.0.0.1    LOCALHOST:9000
        ${headers}=    Create Dictionary    Host=${host}
        ${answer}=    Request With Headers    GET    /api/health    ${headers}
        Should Be Equal As Integers    ${answer}[status]    200    msg=${host} was refused
    END

A Name That Only Starts Like A Loopback One Is Refused
    [Documentation]    `127.0.0.1.evil.example` and `localhost.evil.example` are somebody
    ...    else's names; a check by prefix would let them through.
    FOR    ${host}    IN    127.0.0.1.evil.example    localhost.evil.example:8777    user@127.0.0.1    ${EMPTY}
        ${headers}=    Create Dictionary    Host=${host}
        ${answer}=    Request With Headers    GET    /api/health    ${headers}
        Should Be Equal As Integers    ${answer}[status]    421    msg=${host} was accepted
    END

A Write From Another Origin Is Refused
    [Documentation]    A form or a script on another site can send a write to 127.0.0.1 without
    ...    rebinding anything; the browser then names that site in `Origin`. So does a page
    ...    served by another program on this computer, on another port, and a sandboxed or
    ...    local file page, which sends `null`.
    [Tags]    smoke
    ${body}=    Create Dictionary    language=pl
    FOR    ${origin}    IN    http://evil.example    http://127.0.0.1:5000    http://localhost:8777    https://127.0.0.1:8777    null
        ${headers}=    Create Dictionary    Origin=${origin}
        ${answer}=    Request With Headers    PUT    /api/settings    ${headers}    ${body}
        Should Be Equal As Integers    ${answer}[status]    403    msg=A write from ${origin} was accepted
        Should Be Equal    ${answer}[body][code]    foreign_origin
    END
    ${meta}=    Get Json    /api/meta
    Should Be Equal    ${meta}[language]    en    msg=A refused write changed a setting

A Write From The Application's Own Page Is Accepted
    [Documentation]    The page served at 127.0.0.1:8777 names exactly that origin, and the
    ...    same page reached as localhost names localhost, with Host to match.
    ${body}=    Create Dictionary    language=pl
    ${headers}=    Create Dictionary    Origin=${OWN}    Sec-Fetch-Site=same-origin
    ${answer}=    Request With Headers    PUT    /api/settings    ${headers}    ${body}
    Should Be Equal As Integers    ${answer}[status]    200
    ${body}=    Create Dictionary    language=en
    ${headers}=    Create Dictionary    Host=localhost:8777    Origin=http://localhost:8777
    ${answer}=    Request With Headers    PUT    /api/settings    ${headers}    ${body}
    Should Be Equal As Integers    ${answer}[status]    200

A Program That Is Not A Browser Can Still Write
    [Documentation]    Measured on 2026-12-23: Node's fetch and Python's httpx send neither
    ...    `Origin` nor `Sec-Fetch-Site`, so an MCP client or a script on this computer is
    ...    let through. That is the point: it already runs here and needs no page to do it.
    ${body}=    Create Dictionary    language=pl
    ${headers}=    Create Dictionary    Sec-Fetch-Mode=cors
    ${answer}=    Request With Headers    PUT    /api/settings    ${headers}    ${body}
    Should Be Equal As Integers    ${answer}[status]    200

A Read From Another Site Is Refused
    [Documentation]    Without rebinding another site cannot read the answer, but it can still
    ...    make the request, from a link, a picture or a script tag. The browser says so in
    ...    `Sec-Fetch-Site`, and for the API anything but the page itself or the user typing
    ...    the address is refused.
    FOR    ${site}    IN    cross-site    same-site
        ${headers}=    Create Dictionary    Sec-Fetch-Site=${site}
        ${answer}=    Request With Headers    GET    /api/activities    ${headers}
        Should Be Equal As Integers    ${answer}[status]    403    msg=A ${site} read was accepted
        Should Be Equal    ${answer}[body][code]    foreign_origin
    END
    FOR    ${site}    IN    same-origin    none    SAME-ORIGIN
        ${headers}=    Create Dictionary    Sec-Fetch-Site=${site}
        ${answer}=    Request With Headers    GET    /api/activities    ${headers}
        Should Be Equal As Integers    ${answer}[status]    200    msg=A ${site} read was refused
    END

The Interface Itself Can Be Opened From A Link Elsewhere
    [Documentation]    Only the API and MCP are closed to other sites. A link to the
    ...    application from a bookmark page or a search result still opens it.
    ${headers}=    Create Dictionary    Sec-Fetch-Site=cross-site
    ${answer}=    Request With Headers    GET    /    ${headers}
    Should Not Be Equal As Integers    ${answer}[status]    403
    Should Not Be Equal As Integers    ${answer}[status]    421

MCP Is Closed To Another Site As Well
    [Documentation]    A browser-based MCP tool on another port is another origin and is
    ...    refused, which is stricter than the SDK, whose own check accepts any loopback port.
    ${request}=    Evaluate    {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    ${headers}=    Create Dictionary    Origin=http://localhost:6274    Sec-Fetch-Site=same-site
    ...    Accept=application/json, text/event-stream
    ${answer}=    Request With Headers    POST    /mcp/    ${headers}    ${request}
    Should Be Equal As Integers    ${answer}[status]    403

MCP Is Closed To A Cross-Site Fetch Without An Origin
    [Documentation]    The fetch-site check covers `/mcp` as well as `/api`. A GET carries no
    ...    `Origin`, so without this test only the origin check would be seen refusing
    ...    anything on `/mcp`.
    ${headers}=    Create Dictionary    Sec-Fetch-Site=cross-site    Accept=text/event-stream
    ${answer}=    Request With Headers    GET    /mcp/    ${headers}
    Should Be Equal As Integers    ${answer}[status]    403
    Should Be Equal    ${answer}[body][code]    foreign_origin

The SDK's Own Host Check Still Stands Behind The Guard
    [Documentation]    The guard answers first now, so without this a change in how the SDK is
    ...    mounted could switch its protection off and nothing would notice.
    ${answer}=    Mcp Alone With Host    evil.example.com
    Should Be Equal As Integers    ${answer}[status]    421
    Should Contain    ${answer}[body]    Invalid Host header
