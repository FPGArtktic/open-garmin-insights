*** Settings ***
Documentation       The Assistant screen and the assistant's half of Settings, in a real browser.
...
...                 The model is a scripted endpoint on a loopback port: every question makes one
...                 call to ``weight_trend`` and gets one answer. What is under test is the screen,
...                 not a model -- that the answer is shown as text, that the tool it used is listed
...                 under it, that the conversation survives leaving the screen, and that choosing
...                 Claude is never undone by tidying the local model.
...
...                 The keyring is the suite's own file, set up by ``OgiProcess``, so a key typed
...                 here never reaches this machine's real keyring.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    assistant

Suite Setup         Start The Served Application
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop Every Model Endpoint
...                     AND    Stop The Application Process
Test Setup          Run Keywords    The Application Is In English And Metric
...                     AND    The Assistant Is Off


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images
${KEY}              sk-ant-ui-test-0123456789


*** Test Cases ***
With No Model The Screen Says Where To Choose One
    [Documentation]    A person who never chose a model has a complete application, and this
    ...    screen says what is missing and where it is chosen rather than offering a question box
    ...    that can only fail.
    [Tags]    smoke
    Open The Assistant Screen
    Wait For Elements State    [data-testid="assistant-not-ready"]    visible
    ${boxes}=    Get Element Count    textarea[data-testid="assistant-question"]
    Should Be Equal As Integers    ${boxes}    0
    ...    msg=a question box was offered with no model to answer it
    Click    [data-testid="assistant-settings-link"]
    Wait For Elements State    [data-testid="settings-assistant"]    visible    10s

A Question Is Answered As Text, With The Tool It Used Listed Under It
    [Documentation]    The reply is the one string on this screen nobody in the project wrote, so
    ...    it is shown as text: markup in it stays visible characters and never becomes an
    ...    element. The tool the model called is listed, so the answer can be traced to figures.
    [Tags]    smoke
    ${endpoint}=    Start A Chat Endpoint    reply=Your weight is steady.\n<b>not markup</b>
    Use The Local Model At    ${endpoint}
    Open The Assistant Screen
    Ask    How is my weight?
    Wait For Elements State    [data-testid="assistant-reply"]    visible    20s
    ${text}=    Get Text    [data-testid="assistant-reply"]
    Should Contain    ${text}    Your weight is steady.
    Should Contain    ${text}    <b>not markup</b>
    ...    msg=markup in the model's reply was not shown as the characters it is
    ${elements}=    Get Element Count    [data-testid="assistant-reply"] b
    Should Be Equal As Integers    ${elements}    0
    ...    msg=markup in the model's reply became an element of the page
    ${summary}=    Get Text    [data-testid="assistant-steps"] summary
    Should Be Equal    ${summary}    1 tool call
    Click    [data-testid="assistant-steps"] summary
    ${steps}=    Get Text    [data-testid="assistant-steps"]
    Should Contain    ${steps}    weight_trend

The Conversation Survives Leaving The Screen, And Ends When Asked
    [Documentation]    The server holds the conversation while the application runs; a screen
    ...    that emptied itself on every visit to another screen would hide what it still holds.
    ${endpoint}=    Start A Chat Endpoint
    Use The Local Model At    ${endpoint}
    Open The Assistant Screen
    Fill Text    textarea[data-testid="assistant-question"]    First question
    Press Keys    textarea[data-testid="assistant-question"]    Control+Enter
    Wait For Elements State    [data-testid="assistant-reply"]    visible    20s
    ...    message=Ctrl+Enter did not send the question
    Click    nav >> a >> text="Data"
    Wait For Elements State    [data-testid="schedule-every"]    visible    10s
    Click    nav >> a >> text="Assistant"
    Wait For Elements State    [data-testid="assistant-reply"]    visible    10s
    ...    message=coming back to the screen emptied a conversation the server still holds
    Ask    Second question
    Wait Until Keyword Succeeds    20x    0.5s    There Are Replies    2
    Click    [data-testid="assistant-start-over"]
    Wait For Elements State    [data-testid="assistant-exchanges"]    detached    5s

Choosing Claude Shows Its Panel, And Tidying The Local Model Does Not Undo It
    [Documentation]    The local panel used to write the backend every time it saved, so
    ...    correcting a local address would have switched someone who uses Claude back to a
    ...    local endpoint without a word. And the key goes into the keyring and out of the page.
    Open The Settings Screen
    Select Options By    select[data-testid="settings-assistant-backend"]    value    claude
    Wait For Elements State    [data-testid="settings-claude"]    visible    10s
    Wait For Elements State    [data-testid="settings-claude-key-none"]    visible    10s
    Fill Text    input[data-testid="settings-claude-key"]    ${KEY}
    Click    button[data-testid="settings-claude-key-save"]
    Wait For Elements State    [data-testid="settings-claude-key-stored"]    visible    10s
    ${left}=    Get Property    input[data-testid="settings-claude-key"]    value
    Should Be Empty    ${left}    msg=the key stayed in the page after it was stored
    ${page}=    Get Page Source
    Should Not Contain    ${page}    ${KEY}

    ${silent}=    An Address Nothing Is Listening On
    Fill Text    input[data-testid="settings-model-endpoint"]    ${silent}
    Fill Text    input[data-testid="settings-model-name"]    some-local-model
    Click    button[data-testid="settings-model-save"]
    Wait For Elements State    [data-testid="settings-model-saved"]    visible    10s
    ${settings}=    The Settings On Disk
    Should Be Equal    ${settings}[llm_backend]    claude
    ...    msg=saving a local model switched the assistant away from Claude
    Should Be Equal    ${settings}[llm_model]    some-local-model

    Click    button[data-testid="settings-claude-key-remove"]
    Wait For Elements State    [data-testid="settings-claude-key-none"]    visible    10s

The Connection Test Says Which Model Answered And How Fast
    [Documentation]    A local model that is still loading answers slowly the first time, and
    ...    Settings is where the person should find that out.
    ${endpoint}=    Start A Chat Endpoint
    Use The Local Model At    ${endpoint}
    Open The Settings Screen
    Click    button[data-testid="settings-assistant-test"]
    Wait For Elements State    [data-testid="settings-assistant-tested"]    visible    20s
    ${said}=    Get Text    [data-testid="settings-assistant-tested"]
    Should Contain    ${said}    Model scripted answered in
    Should Contain    ${said}    OK

Screenshots Of The Assistant's Settings And Its Empty State
    [Documentation]    The states a person meets before the first answer: no model chosen,
    ...    the fixed rules open, a connection tested, and the Claude panel with a key stored.
    [Tags]    screenshot
    Open The Assistant Screen
    Wait For Elements State    [data-testid="assistant-not-ready"]    visible
    Take Screenshot    ${SHOTS}/assistant-not-ready-light-en-1366    fullPage=${True}
    ${endpoint}=    Start A Chat Endpoint
    Use The Local Model At    ${endpoint}
    Open The Settings Screen
    Fill Text    textarea[data-testid="settings-assistant-extra"]    Answer in short sentences.
    Click    button[data-testid="settings-assistant-extra-save"]
    Wait For Elements State    [data-testid="settings-assistant-extra-saved"]    visible
    Click    button[data-testid="settings-assistant-test"]
    Wait For Elements State    [data-testid="settings-assistant-tested"]    visible    20s
    Click    button[data-testid="settings-assistant-prompt"]
    Wait For Elements State    [data-testid="settings-assistant-prompt-text"]    visible
    ${rules}=    Get Text    [data-testid="settings-assistant-prompt-text"]
    Should Contain    ${rules}    Answer in short sentences.
    Take Screenshot    ${SHOTS}/assistant-settings-light-en-1366
    ...    selector=[data-testid="settings-assistant"]
    Select Options By    select[data-testid="settings-assistant-backend"]    value    claude
    Wait For Elements State    [data-testid="settings-claude-key-none"]    visible    10s
    Fill Text    input[data-testid="settings-claude-key"]    ${KEY}
    Click    button[data-testid="settings-claude-key-save"]
    Wait For Elements State    [data-testid="settings-claude-key-stored"]    visible    10s
    Take Screenshot    ${SHOTS}/assistant-claude-light-en-1366    selector=[data-testid="settings-claude"]
    Select Options By    select[data-testid="language-select"]    value    pl
    Click    button[data-testid="theme-toggle"]
    Set Viewport Size    768    1000
    Sleep    0.3s
    Take Screenshot    ${SHOTS}/assistant-claude-dark-pl-768    selector=[data-testid="settings-claude"]
    Click    button[data-testid="settings-claude-key-remove"]
    Wait For Elements State    [data-testid="settings-claude-key-none"]    visible    10s
    Put The Settings    ${BASE}    llm_extra_instructions=${EMPTY}

Offline, Claude Is Not Offered And Its Panel Is Gone
    [Documentation]    Hidden rather than left to fail. A Claude chosen before offline mode was
    ...    switched on is still shown as chosen, with a sentence saying it is not asked.
    [Tags]    offline
    ${response}=    Put The Settings    ${BASE}    llm_backend=claude    claude_model=claude-x
    ...    offline=${True}
    Should Be Equal As Integers    ${response}[status]    200
    Open The Settings Screen
    Wait For Elements State    [data-testid="settings-claude-offline"]    visible    10s
    ${panels}=    Get Element Count    [data-testid="settings-claude"]
    Should Be Equal As Integers    ${panels}    0    msg=the Claude panel was offered offline
    Select Options By    select[data-testid="settings-assistant-backend"]    value    none
    Wait Until Keyword Succeeds    5x    0.4s    Claude Is Not Offered
    Put The Settings    ${BASE}    offline=${False}

Screenshots Of A Conversation
    [Documentation]    Light and dark, both languages, both widths, and the guide's own picture.
    ...    Reviewed by eye against the visual design rules. The scripted reply says what this
    ...    suite's empty database actually holds -- no weigh-in -- so the guide's picture shows
    ...    the assistant reporting missing data, not a figure nobody measured.
    [Tags]    screenshot
    FOR    ${language}    IN    en    pl
        IF    '${language}' == 'pl'
            ${reply}=    Set Variable
            ...    W ostatnich 30 dniach nie ma żadnego pomiaru masy ciała, więc nie ma z czego wyznaczyć trendu.
            ${question}=    Set Variable    Jak zmieniała się moja masa ciała w tym miesiącu?
        ELSE
            ${reply}=    Set Variable
            ...    There is no weigh-in in the last 30 days, so there is no trend to report.
            ${question}=    Set Variable    How has my weight changed this month?
        END
        ${endpoint}=    Start A Chat Endpoint    reply=${reply}
        Use The Local Model At    ${endpoint}
        FOR    ${width}    IN    1366    768
            Open The Assistant Screen    ${language}    ${width}
            Ask    ${question}
            Wait For Elements State    [data-testid="assistant-reply"]    visible    20s
            Take Screenshot    ${SHOTS}/assistant-light-${language}-${width}    fullPage=${True}
            Click    button[data-testid="theme-toggle"]
            Sleep    0.2s    reason=the theme swap repaints from the tokens
            Take Screenshot    ${SHOTS}/assistant-dark-${language}-${width}    fullPage=${True}
            IF    ${width} == 1366
                Click    button[data-testid="theme-toggle"]
                Sleep    0.2s
                Take Screenshot    filename=${IMAGES}/assistant-${language}.png
                ...    selector=[data-testid="assistant-conversation"]
            END
            Click    [data-testid="assistant-start-over"]
        END
    END


*** Keywords ***
Start The Served Application
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-assistant
    Remove Directory    ${dir}    recursive=${True}
    Start The Application As A Process    ${dir}
    Set Suite Variable    ${DATA}    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

The Assistant Is Off
    ${response}=    Put The Settings    ${BASE}    llm_backend=none    llm_base_url=${EMPTY}
    ...    llm_model=${EMPTY}    claude_model=${EMPTY}    offline=${False}
    Should Be Equal As Integers    ${response}[status]    200
    ...    msg=the suite could not turn the assistant off; the server said: ${response}[said]

Use The Local Model At
    [Arguments]    ${endpoint}
    ${response}=    Put The Settings    ${BASE}    llm_backend=openai_compatible
    ...    llm_base_url=${endpoint}    llm_model=scripted
    Should Be Equal As Integers    ${response}[status]    200

Open The Assistant Screen
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/assistant
    IF    '${language}' != 'en'
        Select Options By    select[data-testid="language-select"]    value    ${language}
    END
    Wait For Load State    networkidle

Open The Settings Screen
    New Context    viewport={'width': 1366, 'height': 1000}
    New Page    ${BASE}/settings
    Wait For Elements State    [data-testid="settings-assistant"]    visible    15s

Ask
    [Arguments]    ${question}
    Fill Text    textarea[data-testid="assistant-question"]    ${question}
    Click    button[data-testid="assistant-ask"]

There Are Replies
    [Arguments]    ${count}
    ${replies}=    Get Element Count    [data-testid="assistant-reply"]
    Should Be Equal As Integers    ${replies}    ${count}

Claude Is Not Offered
    ${options}=    Get Select Options    select[data-testid="settings-assistant-backend"]
    ${values}=    Evaluate    [o['value'] for o in $options]
    Should Not Contain    ${values}    claude

The Settings On Disk
    [Documentation]    Read from the file: what reached the server, not what the page shows.
    ${raw}=    Get File    ${DATA}${/}settings.json
    ${parsed}=    Evaluate    json.loads($raw)    json
    RETURN    ${parsed}
