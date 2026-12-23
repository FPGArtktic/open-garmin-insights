*** Settings ***
Documentation       The built-in assistant: its loop, its two backends, its key and its offline rules.
...
...                 No model is reached. Both SDKs are handed the application's own guarded
...                 client, and that client is handed a script instead of the network, so the
...                 script sits behind the offline guard where the network would be: a request
...                 the guard refuses never reaches it, and the offline tests count exactly that.
...
...                 The tools are the MCP server's own, called in-process, so every rule in the
...                 tool contracts holds here as it does for an external client.

Library             OgiAssistant
Library             Collections

Test Teardown       Stop The Assistant Application

Force Tags          assistant


*** Variables ***
${LOCAL_MODEL}      qwen-scripted
${CLAUDE_MODEL}     claude-scripted-1
${KEY}              sk-ant-test-a1b2c3d4-marker-key


*** Test Cases ***
With No Backend Nothing Is Asked
    [Documentation]    A person who never chose a model has a complete application; the
    ...    assistant says what is missing and reaches nothing.
    [Tags]    smoke
    Start The Assistant Application    backend=none
    ${answer}=    Ask The Assistant    How far did I run this week?
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    assistant_no_backend
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

A Local Model Is Asked With The Server's Own Tools
    [Tags]    smoke
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=You ran twice.
    ${answer}=    Ask The Assistant    How often did I run?
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][reply]    You ran twice.
    Should Be Equal    ${answer}[body][stop]    done
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    1
    Should Be Equal    ${sent}[0][host]    127.0.0.1
    Should Be Equal    ${sent}[0][path]    /v1/chat/completions
    Should Be Equal    ${sent}[0][body][model]    ${LOCAL_MODEL}
    Should Be Equal    ${sent}[0][body][messages][0][role]    system
    Should Contain    ${sent}[0][body][messages][0][content]    Answer in English.
    ${offered}=    Evaluate    sorted(t['function']['name'] for t in $sent[0]['body']['tools'])
    ${declared}=    Tool Names The Server Declares
    Lists Should Be Equal    ${offered}    ${declared}

The Answer Follows The Language And Units On Screen
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=Dobrze.
    ${answer}=    Ask The Assistant    Jak mi idzie?    language=pl    units=imperial
    Should Be Equal As Integers    ${answer}[status]    200
    ${sent}=    Requests Sent
    ${system}=    Set Variable    ${sent}[0][body][messages][0][content]
    Should Contain    ${system}    Answer in Polish
    Should Contain    ${system}    1 mi = 1609.344 m

The Person's Instructions Come After The Fixed Rules
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ...    extra_instructions=Call me Coach.
    ${prompt}=    Call The Api    GET    /api/assistant/prompt
    Should Be Equal As Integers    ${prompt}[status]    200
    ${text}=    Set Variable    ${prompt}[body][text]
    ${rules}=    Evaluate    $text.index('Never state energy or macronutrients')
    ${theirs}=    Evaluate    $text.index('Call me Coach.')
    Should Be True    ${rules} < ${theirs}
    Should Contain    ${text}    cannot replace any of them

A Tool Call Is Run And Its Result Sent Back
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=weight_trend    arguments_json={}
    Local Model Will Answer    text=Your weight is steady.
    ${answer}=    Ask The Assistant    How is my weight?
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][reply]    Your weight is steady.
    Length Should Be    ${answer}[body][steps]    1
    Should Be Equal    ${answer}[body][steps][0][tool]    weight_trend
    Should Be True    ${answer}[body][steps][0][ok]
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    2
    ${last}=    Set Variable    ${sent}[1][body][messages][-1]
    Should Be Equal    ${last}[role]    tool
    Should Be Equal    ${last}[tool_call_id]    call_0_0
    ${result}=    Evaluate    json.loads($last['content'])    modules=json
    Dictionary Should Contain Key    ${result}    points

Arguments That Are Not JSON Go Back To The Model
    [Documentation]    A small model's broken output is something it can correct, not a
    ...    server error that ends the conversation.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=nutrition_day    arguments_json={day: today
    Local Model Will Answer    text=Sorry.
    ${answer}=    Ask The Assistant    What did I eat?
    Should Be Equal As Integers    ${answer}[status]    200
    Should Not Be True    ${answer}[body][steps][0][ok]
    Should Be Equal    ${answer}[body][steps][0][error]    invalid_arguments
    ${sent}=    Requests Sent
    Should Start With    ${sent}[1][body][messages][-1][content]    invalid_arguments

A Tool That Does Not Exist Goes Back To The Model
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=delete_everything    arguments_json={}
    Local Model Will Answer    text=I cannot do that.
    ${answer}=    Ask The Assistant    Delete it all.
    Should Be Equal As Integers    ${answer}[status]    200
    Should Not Be True    ${answer}[body][steps][0][ok]
    Should Be Equal    ${answer}[body][steps][0][error]    unknown_tool
    ${sent}=    Requests Sent
    Should Contain    ${sent}[1][body][messages][-1][content]    delete_everything

A Refused Call Shows The Tool's Own Code
    [Documentation]    The SDK wraps a refusal as "Error executing tool <name>: <code>". The
    ...    screen shows the code the tool raised, not the wrapper, or every failure reads alike.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=query_sql    arguments_json={"sql": "DELETE FROM food_item"}
    Local Model Will Answer    text=That is not allowed.
    ${answer}=    Ask The Assistant    Empty the food table.
    Should Be Equal As Integers    ${answer}[status]    200
    Should Not Be True    ${answer}[body][steps][0][ok]
    Should Be Equal    ${answer}[body][steps][0][error]    query_not_a_select
    ${sent}=    Requests Sent
    Should Contain    ${sent}[1][body][messages][-1][content]    query_not_a_select

Arguments Of The Wrong Shape Are Named As Such
    [Documentation]    JSON that parses but does not fit the tool's schema is the model's mistake
    ...    to correct, and it reads the same as arguments that are not JSON at all.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=nutrition_day    arguments_json={"day": "not a date"}
    Local Model Will Answer    text=Sorry.
    ${answer}=    Ask The Assistant    What did I eat?
    Should Be Equal As Integers    ${answer}[status]    200
    Should Not Be True    ${answer}[body][steps][0][ok]
    Should Be Equal    ${answer}[body][steps][0][error]    invalid_arguments

Two Queries In One Reply Both Run
    [Documentation]    Run at once, the second ``query_sql`` would meet the tool's own
    ...    one-at-a-time lock and be refused for a reason the model cannot act on.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=query_sql    arguments_json={"sql": "SELECT 1 AS a"}
    ...    second_tool=query_sql    second_arguments_json={"sql": "SELECT 2 AS b"}
    Local Model Will Answer    text=Both.
    ${answer}=    Ask The Assistant    Two questions.
    Should Be Equal As Integers    ${answer}[status]    200
    Length Should Be    ${answer}[body][steps]    2
    Should Be True    ${answer}[body][steps][0][ok]
    Should Be True    ${answer}[body][steps][1][ok]

A Turn Is Bounded
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    FOR    ${i}    IN RANGE    12
        Local Model Will Answer    tool=weight_trend    arguments_json={}
    END
    ${answer}=    Ask The Assistant    Keep going.
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][stop]    too_many_steps
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    8

A Long Tool Result Is Cut And Says So
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    tool=query_sql
    ...    arguments_json={"sql": "SELECT repeat('x', 40000) AS s"}
    Local Model Will Answer    text=Long.
    ${answer}=    Ask The Assistant    Something long.
    Should Be Equal As Integers    ${answer}[status]    200
    ${sent}=    Requests Sent
    ${content}=    Set Variable    ${sent}[1][body][messages][-1][content]
    Should Contain    ${content}    [cut: this result was
    ${length}=    Get Length    ${content}
    Should Be True    ${length} < 24500

A Conversation Continues Where It Left Off
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=First answer.
    Local Model Will Answer    text=Second answer.
    ${first}=    Ask The Assistant    First question.
    ${id}=    Set Variable    ${first}[body][conversation_id]
    ${second}=    Ask The Assistant    Second question.    conversation_id=${id}
    Should Be Equal As Integers    ${second}[status]    200
    Should Be Equal    ${second}[body][conversation_id]    ${id}
    ${sent}=    Requests Sent
    ${roles}=    Evaluate    [m['role'] for m in $sent[1]['body']['messages']]
    ${expected}=    Create List    system    user    assistant    user
    Lists Should Be Equal    ${roles}    ${expected}
    Should Be Equal    ${sent}[1][body][messages][1][content]    First question.

A Conversation That Is Gone Says So
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${answer}=    Ask The Assistant    Hello?    conversation_id=feedfacecafebeef
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    assistant_conversation_gone
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

A Conversation Ends When The Model Changes
    [Documentation]    Its messages belong to the model that wrote them.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=Hi.
    ${first}=    Ask The Assistant    Hello.
    ${changed}=    Call The Api    PUT    /api/settings    ${{ {'llm_model': 'another-model'} }}
    Should Be Equal As Integers    ${changed}[status]    200
    ${second}=    Ask The Assistant    Still there?    conversation_id=${first}[body][conversation_id]
    Should Be Equal As Integers    ${second}[status]    404
    Should Be Equal    ${second}[body][code]    assistant_conversation_gone

A Server That Fails On A Reply Is Not Called The Wrong Kind Of Endpoint
    [Documentation]    llama-server answers 500 when a model writes a tool call it cannot parse,
    ...    and the screen said the address was not an OpenAI-compatible endpoint -- sending the
    ...    person to fix an address that was right. A 4xx is the request refused, as for Claude.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Fail With    500
    Local Model Will Fail With    400
    ${server}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${server}[status]    502
    Should Be Equal    ${server}[body][code]    assistant_reply_failed
    ${refused}=    Ask The Assistant    Hello again.
    Should Be Equal    ${refused}[body][code]    assistant_bad_request

A Failed Turn Leaves The Conversation As It Was
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=First answer.
    Local Model Will Fail With    500
    Local Model Will Answer    text=Third answer.
    ${first}=    Ask The Assistant    First question.
    ${id}=    Set Variable    ${first}[body][conversation_id]
    ${failed}=    Ask The Assistant    Second question.    conversation_id=${id}
    Should Be Equal As Integers    ${failed}[status]    502
    Should Be Equal    ${failed}[body][code]    assistant_reply_failed
    ${third}=    Ask The Assistant    Third question.    conversation_id=${id}
    Should Be Equal As Integers    ${third}[status]    200
    ${sent}=    Requests Sent
    ${asked}=    Evaluate    [m['content'] for m in $sent[2]['body']['messages'][1:]]
    ${expected}=    Create List    First question.    First answer.    Third question.
    Lists Should Be Equal    ${asked}    ${expected}

Offline Mode Refuses A Redirect Away From This Computer
    [Documentation]    The guard is on the SDK's client itself, so it judges every request the
    ...    client makes, a redirect included, and not only the address the application named.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ...    offline=${True}
    The Local Endpoint Will Redirect To    https://models.example.com/v1/chat/completions
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    llm_offline_blocked
    ${sent}=    Requests Sent
    ${hosts}=    Evaluate    [r['host'] for r in $sent]
    Should Not Contain    ${hosts}    models.example.com

Claude Needs A Key From The Keyring And Nowhere Else
    [Documentation]    The SDK on its own would use ``ANTHROPIC_API_KEY``.
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Set Environment Variable    ANTHROPIC_API_KEY    sk-ant-from-the-environment
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    assistant_no_key
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

Offline Mode Refuses Claude Before The Keyring Is Asked
    [Documentation]    With no key stored, the answer is still "offline", not "no key": the
    ...    settings are judged first, so offline mode never makes the keyring prompt.
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}    offline=${True}
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    assistant_claude_offline
    ${status}=    Call The Api    GET    /api/assistant/status
    Should Be Equal    ${status}[body][problem]    assistant_claude_offline
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

An Offline Client Refuses Claude Before The SDK Can Retry
    [Documentation]    The settings say online and the client says offline: the client is the
    ...    second line, and it refuses before the SDK, which would report the guard's refusal
    ...    as a connection error and retry it with back-off.
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    ${stored}=    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Should Be Equal As Integers    ${stored}[status]    200
    Use A Guarded Client    offline=${True}
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    assistant_claude_offline
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

Claude Is Reached With The Application's Key At The Application's Address
    [Documentation]    ``ANTHROPIC_BASE_URL`` and ``ANTHROPIC_AUTH_TOKEN`` left in the
    ...    environment can neither redirect the conversation nor stand in for the key.
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Set Environment Variable    ANTHROPIC_BASE_URL    http://elsewhere.example
    Set Environment Variable    ANTHROPIC_AUTH_TOKEN    token-from-the-environment
    ${stored}=    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Should Be Equal As Integers    ${stored}[status]    200
    Claude Will Answer    text=Hello back.
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][reply]    Hello back.
    ${sent}=    Requests Sent
    Should Be Equal    ${sent}[0][host]    api.anthropic.com
    Should Be Equal    ${sent}[0][path]    /v1/messages
    Should Contain    ${sent}[0][credentials]    ${KEY}
    Should Not Contain    ${sent}[0][credentials]    token-from-the-environment
    Should Be Equal    ${sent}[0][body][model]    ${CLAUDE_MODEL}
    Dictionary Should Not Contain Key    ${sent}[0][body]    thinking
    Dictionary Should Not Contain Key    ${sent}[0][body]    tool_choice

Claude's Reply Is Sent Back Unchanged With The Results In One Message
    [Documentation]    A thinking block is readable only by the model that wrote it, and only
    ...    unchanged; every result of one round goes back in one message.
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Claude Will Answer    text=Let me look.    tool=weight_trend    arguments=${{ {} }}
    ...    thinking=signature-one    second_tool=activity_detail
    ...    second_arguments=${{ {'activity_id': 'no-such-activity'} }}
    Claude Will Answer    text=Steady.
    ${answer}=    Ask The Assistant    How is my weight?
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][reply]    Let me look.\n\nSteady.
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    2
    ${echoed}=    Set Variable    ${sent}[1][body][messages][1]
    Should Be Equal    ${echoed}[role]    assistant
    Should Be Equal    ${echoed}[content][0][type]    thinking
    Should Be Equal    ${echoed}[content][0][signature]    signature-one
    ${results}=    Set Variable    ${sent}[1][body][messages][2][content]
    Length Should Be    ${results}    2
    Should Be Equal    ${results}[0][tool_use_id]    toolu_0_0
    Dictionary Should Not Contain Key    ${results}[0]    is_error
    Should Be Equal    ${results}[1][tool_use_id]    toolu_0_1
    Should Be True    ${results}[1][is_error]

A Refusal Is Reported As One
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Claude Will Answer    stop=refusal
    ${answer}=    Ask The Assistant    Something it will not do.
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][stop]    refused
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    1

A Reply Cut At Its Length Runs No Tool
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Claude Will Answer    tool=weight_trend    arguments=${{ {} }}    stop=max_tokens
    ${answer}=    Ask The Assistant    A long one.
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][stop]    truncated
    Length Should Be    ${answer}[body][steps]    0

Claude's Failures Become Codes The Screen Can Explain
    [Template]    Claude Failing With ${status} ${kind} Is Reported As ${code}
    401    authentication_error    assistant_key_rejected
    404    not_found_error    assistant_unknown_model
    429    rate_limit_error    assistant_rate_limited
    529    overloaded_error    assistant_unavailable

A Spent Credit Balance Has Its Own Code
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Claude Will Fail With    400    invalid_request_error
    ...    Your credit balance is too low to access the Anthropic API.
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal    ${answer}[body][code]    assistant_no_credit

The Key Is Kept Only In The Keyring
    [Documentation]    Stored, used, backed up and exported: the key appears in the request it
    ...    authorises and nowhere this application writes.
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    ${stored}=    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Should Not Contain    ${stored}[text]    ${KEY}
    ${state}=    Call The Api    GET    /api/assistant/claude-key
    Should Be True    ${state}[body][stored]
    Should Not Contain    ${state}[text]    ${KEY}
    ${settings}=    Call The Api    GET    /api/settings
    Should Not Contain    ${settings}[text]    ${KEY}
    Claude Will Answer    text=Fine.
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal As Integers    ${answer}[status]    200
    ${sent}=    Requests Sent
    Should Contain    ${sent}[0][credentials]    ${KEY}
    ${backup}=    Call The Api    POST    /api/backup    ${{ {'acknowledged': True} }}
    Should Be Equal As Integers    ${backup}[status]    200
    ${export}=    Call The Api    POST    /api/export    ${{ {'format': 'csv', 'acknowledged': True} }}
    Should Be Equal As Integers    ${export}[status]    200
    ${files}=    Files That Contain    ${KEY}
    Should Be Empty    ${files}
    ${lines}=    Log Lines That Contain    ${KEY}
    Should Be Empty    ${lines}

A Key Is Stored As Typed Or Not At All
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    ${spaced}=    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': 'sk-ant two words'} }}
    Should Be Equal As Integers    ${spaced}[status]    400
    Should Be Equal    ${spaced}[body][code]    assistant_key_malformed
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    ${removed}=    Call The Api    DELETE    /api/assistant/claude-key
    Should Not Be True    ${removed}[body][stored]
    ${state}=    Call The Api    GET    /api/assistant/claude-key
    Should Not Be True    ${state}[body][stored]

Claude's Models Are Listed For The Stored Key
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    ${models}=    Call The Api    POST    /api/assistant/claude-models
    Should Be Equal As Integers    ${models}[status]    200
    Should Be Equal    ${models}[body][models][0][id]    claude-scripted-1
    Should Be Equal    ${models}[body][models][0][name]    Scripted One

Claude's Models Are Not Asked For Offline
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}    offline=${True}
    ${models}=    Call The Api    POST    /api/assistant/claude-models
    Should Be Equal As Integers    ${models}[status]    400
    Should Be Equal    ${models}[body][code]    assistant_claude_offline
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

The Connection Test Times One Trivial Answer And Starts No Conversation
    [Documentation]    No tools and none of the person's data go with it: it asks whether the
    ...    model answers, and how fast, which is the first thing to know about a model that may be
    ...    loading several gigabytes.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=OK
    ${test}=    Call The Api    POST    /api/assistant/test
    Should Be Equal As Integers    ${test}[status]    200
    Should Be Equal    ${test}[body][reply]    OK
    Should Be Equal    ${test}[body][model]    ${LOCAL_MODEL}
    Should Be True    ${test}[body][elapsed_ms] >= 0
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    1
    Dictionary Should Not Contain Key    ${sent}[0][body]    tools
    Length Should Be    ${sent}[0][body][messages]    2

The Connection Test Reaches Claude With The Stored Key, And Not Offline
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Claude Will Answer    text=OK
    ${test}=    Call The Api    POST    /api/assistant/test
    Should Be Equal As Integers    ${test}[status]    200
    ${sent}=    Requests Sent
    Should Contain    ${sent}[0][credentials]    ${KEY}
    Dictionary Should Not Contain Key    ${sent}[0][body]    tools
    Use A Guarded Client    offline=${True}
    ${offline}=    Call The Api    POST    /api/assistant/test
    Should Be Equal    ${offline}[body][code]    assistant_claude_offline
    ${after}=    Requests Sent
    Length Should Be    ${after}    1

Neither SDK Is Loaded At Start-up
    [Documentation]    Eight of the nine screens never reach a model, and start-up has a budget.
    [Tags]    slow
    ${loaded}=    Modules Loaded At Start Up
    Dictionary Should Not Contain Key    ${loaded}    error
    Should Not Be True    ${loaded}[anthropic]
    Should Not Be True    ${loaded}[openai]

Every Code The Assistant Raises Is Declared
    ${raised}=    Assistant Codes In The Source
    ${declared}=    Assistant Codes Declared
    FOR    ${code}    IN    @{raised}
        List Should Contain Value    ${declared}    ${code}
    END


*** Keywords ***
Claude Failing With ${status} ${kind} Is Reported As ${code}
    Start The Assistant Application    backend=claude    model=${CLAUDE_MODEL}
    Call The Api    PUT    /api/assistant/claude-key    ${{ {'key': $KEY} }}
    Claude Will Fail With    ${status}    ${kind}
    ${answer}=    Ask The Assistant    Hello.
    Should Be Equal    ${answer}[body][code]    ${code}
    Stop The Assistant Application
