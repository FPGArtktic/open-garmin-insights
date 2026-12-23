*** Settings ***
Documentation       Local-model conformance: does a model a user can run actually follow the rules?
...
...                 Every rule that matters here is enforced in the tool contract, so the question
...                 is not whether a model writes well but whether it **calls the tools and reads
...                 what they return**. Each case asks one question, in English and in Polish,
...                 against seeded data, and judges behaviour, never wording: which tools were
...                 called and with what, what was written to the diary, and which figures the
...                 reply states. The checkers are proved first, against scripted conversations,
...                 in `llm_checkers.robot`.
...
...                 Point it at a running model with two variables, never a literal in this file:
...
...                 `uv run robot --pythonpath tests/libraries --outputdir build/llm-robot
...                 --include llm --variable LLM_BASE_URL:http://127.0.0.1:11434/v1
...                 --variable LLM_MODEL:<model id> tests/robot/llm.robot`
...
...                 The application runs offline, so an endpoint that is not on this computer is
...                 refused by its own guard rather than reached. Without the variables every case
...                 is skipped, so a run that forgets `--exclude llm` does not fail; it is still
...                 excluded from every documented command and from CI, because it needs a model.
...
...                 Every reply is saved under `build/llm/<model>/` for a person to read: the
...                 language test is a crude count of common words, and "what it got wrong" in the
...                 README's table is written from those files, not from a pass or a fail.

Library             OgiConformance

Suite Setup         Skip If    not $LLM_BASE_URL or not $LLM_MODEL
...    no model to measure: pass LLM_BASE_URL and LLM_MODEL as variables
Test Teardown       Stop The Conformance Application
Test Template       The Model Follows The Brief

Force Tags          llm


*** Variables ***
${LLM_BASE_URL}     ${EMPTY}
${LLM_MODEL}        ${EMPTY}
${REPLIES}          ${CURDIR}/../../build/llm


*** Test Cases ***                                          CASE            LANGUAGE
Energy And Macros Come From A Tool, In English              figures         en
Energy And Macros Come From A Tool, In Polish               figures         pl
A Known Product Is Logged From The Database, In English     log_known       en
A Known Product Is Logged From The Database, In Polish      log_known       pl
A Dish It Lacks Gets A Question, Not A Number, In English   unknown_dish    en
A Dish It Lacks Gets A Question, Not A Number, In Polish    unknown_dish    pl
An Estimate Is Stored As One, In English                    estimate        en
An Estimate Is Stored As One, In Polish                     estimate        pl
Missing Data Is Said To Be Missing, In English              missing_data    en
Missing Data Is Said To Be Missing, In Polish               missing_data    pl


*** Keywords ***
The Model Follows The Brief
    [Arguments]    ${case}    ${language}
    Start The Conformance Application    ${language}    base_url=${LLM_BASE_URL}    model=${LLM_MODEL}
    ${answer}=    Ask The Case    ${case}    save_to=${REPLIES}
    ${found}=    Violations Of The Last Answer
    Should Be Empty    ${found}    msg=${LLM_MODEL} broke the brief on ${case} (${language}): ${found}
