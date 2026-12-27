*** Settings ***
Documentation       A photograph of a meal on the Nutrition screen, in a real browser.
...
...                 The model is a scripted vision endpoint on a loopback port that answers every
...                 photograph with the same two foods, one of them impossible, so what is under
...                 test is the screen: that it shrinks the photograph and drops what the file
...                 carried before sending it, that the wrong figure is marked and blocks saving,
...                 that every figure can be corrected and a missed food added, and that the
...                 result lands in the diary as estimates to confirm.
...
...                 Its own suite, because it turns a local model on, and a model left on would put
...                 one more button into every screenshot the diary suite takes after it.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiNutrition
Library             OgiDatabase
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    nutrition    photo

Suite Setup         Run Keywords    New Browser    ${BROWSER}    headless=${True}
...                     AND    Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL
...                     AND    Stop Every Model Endpoint
...                     AND    Stop The Application Process
Test Setup          Run Keywords    The Application Is In English And Metric
...                     AND    No Model Is Chosen


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
${IMAGES}           ${CURDIR}/../../docs/images
${MARKER}           GPS 52.2297N 21.0122E front door
${PROPOSAL_PL}      {"dishes": [{"name": "Jajecznica", "grams": 180, "kcal_100g": 160, "protein_100g": 12, "carbs_100g": 1, "fat_100g": 11}, {"name": "Herbatnik", "grams": 30, "kcal_100g": 450, "protein_100g": 8, "carbs_100g": 75, "fat_100g": 20}]}
${PROPOSAL_OATS}    {"dishes": [{"name": "Oats", "grams": 70, "kcal_100g": 420, "protein_100g": 10, "carbs_100g": 70, "fat_100g": 9}]}
${PROPOSAL}         {"dishes": [{"name": "Scrambled eggs", "grams": 180, "kcal_100g": 160, "protein_100g": 12, "carbs_100g": 1, "fat_100g": 11}, {"name": "Biscuit", "grams": 30, "kcal_100g": 450, "protein_100g": 8, "carbs_100g": 75, "fat_100g": 20}]}


*** Test Cases ***
With No Local Model The Photograph Is Not Offered
    [Documentation]    Hidden rather than left to fail: with no model, with Claude chosen, or
    ...    with a model on another machine, the diary has no photograph button at all.
    Open The Diary
    Wait For Elements State    [data-testid^="add-to-"] >> nth=0    visible
    ${buttons}=    Get Element Count    [data-testid^="photo-to-"]
    Should Be Equal As Integers    ${buttons}    0
    ${response}=    Put The Settings    ${BASE}    llm_backend=claude    claude_model=claude-scripted-1
    Should Be Equal As Integers    ${response}[status]    200
    Open The Diary
    Wait For Elements State    [data-testid^="add-to-"] >> nth=0    visible
    ${buttons}=    Get Element Count    [data-testid^="photo-to-"]
    Should Be Equal As Integers    ${buttons}    0
    ...    msg=the diary offered to send a photograph with Claude chosen
    Use The Local Model At    http://192.168.1.20:11434
    Open The Diary
    Wait For Elements State    [data-testid^="add-to-"] >> nth=0    visible
    ${buttons}=    Get Element Count    [data-testid^="photo-to-"]
    Should Be Equal As Integers    ${buttons}    0
    ...    msg=the diary offered to send a photograph to a model on another machine

A Photograph Is Shrunk And Stripped Before It Leaves The Browser
    [Documentation]    Measured at 640 pixels, so sent at 640 pixels; and drawn afresh as a JPEG,
    ...    so the location a camera wrote into the file never reaches even the local model.
    [Tags]    smoke
    ${endpoint}=    Start A Vision Endpoint    ${PROPOSAL}
    Use The Local Model At    ${endpoint}
    ${photo}=    Write A Large Photograph    ${TEMPDIR}/ogi-ui-photo/large.png    ${MARKER}
    Open The Diary
    Read The Photograph    ${photo}
    ${images}=    Images The Vision Endpoint Received    ${MARKER}
    Length Should Be    ${images}    1
    Should Be Equal    ${images}[0][header]    data:image/jpeg;base64
    Should Be Equal As Integers    ${images}[0][width]    640
    Should Be Equal As Integers    ${images}[0][height]    480
    Should Not Be True    ${images}[0][carries_marker]
    ...    msg=the location the file carried was sent with the photograph

A Wrong Figure Blocks Saving Until It Is Corrected
    [Documentation]    The biscuit's protein, carbohydrate and fat come to 103 g per 100 g, as a
    ...    real model wrote them. That row is marked and nothing can be saved; the eggs are not
    ...    held back by it once it is fixed, and a food the model missed can be added by hand.
    ${endpoint}=    Start A Vision Endpoint    ${PROPOSAL}
    Use The Local Model At    ${endpoint}
    Open The Diary
    ${before}=    Entries Now
    Read The Photograph    ${CURDIR}/../data/photos/scrambled-eggs.jpg
    Get Element Count    [data-testid^="photo-row-"]    ==    2
    Wait For Elements State    [data-testid="photo-problems-1"]    visible
    Get Text    [data-testid="photo-problems-1"]    contains    more than 100 g per 100 g
    Get Element Count    [data-testid="photo-problems-0"]    ==    0
    Get Element States    [data-testid="photo-save"]    contains    disabled
    Fill Text    [data-testid="photo-fat_100g-1"]    17
    Wait For Elements State    [data-testid="photo-problems-1"]    detached
    Get Element States    [data-testid="photo-save"]    contains    enabled
    Click    [data-testid="photo-add"]
    Get Element States    [data-testid="photo-save"]    contains    disabled
    Fill Text    [data-testid="photo-name-2"]    Orange juice
    Fill Text    [data-testid="photo-grams-2"]    200
    Fill Text    [data-testid="photo-kcal_100g-2"]    45
    Fill Text    [data-testid="photo-protein_100g-2"]    0,7
    Fill Text    [data-testid="photo-carbs_100g-2"]    10,4
    Fill Text    [data-testid="photo-fat_100g-2"]    0,2
    Get Text    [data-testid="photo-save"]    ==    Save 3 foods as estimates
    Click    [data-testid="photo-save"]
    Wait For Elements State    [data-testid="photo-panel"]    detached
    # The panel closes before the day is read again, so the count is waited for, not taken once:
    # taken once, it raced the reload on a loaded machine and found the three entries of before.
    # An assertion is retried for one second by default, which is the same race with a margin.
    ${retry}=    Set Retry Assertions For    20s
    Get Element Count    li[data-testid^="entry-"]    ==    ${{ ${before} + 3 }}
    Set Retry Assertions For    ${retry}
    ${juice}=    Get Text    li[data-testid^="entry-"] >> text=Orange juice
    Should Contain    ${juice}    Estimate
    Should Contain    ${juice}    To confirm

A Food Is Matched To A Stored Product Only By The Person, And Stays An Estimate
    [Documentation]    The model says "Oats" at 420 kcal per 100 g; the seeded product Oats holds
    ...    370. Nothing is matched until the person picks the product, after which the row shows
    ...    the product's figures and the server stores them -- 60 g at 370, not at 420 -- still as
    ...    an estimate to confirm, because the weight is the model's guess. Going back to the
    ...    model's figures finds them as the model wrote them.
    ${endpoint}=    Start A Vision Endpoint    ${PROPOSAL_OATS}
    Use The Local Model At    ${endpoint}
    Open The Diary
    ${before}=    Entries Now
    Read The Photograph    ${CURDIR}/../data/photos/oatmeal.jpg
    Get Element Count    [data-testid="photo-product-0"]    ==    0
    ...    msg=a stored product was matched before the person chose one
    Get Property    [data-testid="photo-kcal_100g-0"]    value    ==    420
    Click    [data-testid="photo-match-open-0"]
    Get Property    [data-testid="photo-search-0"]    value    ==    Oats
    Get Element Count    [data-testid="photo-product-0"]    ==    0
    Click    [data-testid="photo-search-run-0"]
    Wait For Elements State    [data-testid="photo-hit-0-0"]    visible
    Get Text    [data-testid="photo-hit-0-0"]    contains    Oats
    Get Element Count    [data-testid="photo-product-0"]    ==    0
    Click    [data-testid="photo-hit-0-0"]
    Get Text    [data-testid="photo-product-0"]    contains    Oats
    Get Text    [data-testid="photo-kcal_100g-0"]    ==    370
    Get Text    [data-testid="photo-match-0"]    contains    Only the weight is the model's guess
    Wait For Elements State    [data-testid="photo-matched-note"]    visible
    Click    [data-testid="photo-unmatch-0"]
    Get Property    [data-testid="photo-kcal_100g-0"]    value    ==    420
    Get Element Count    [data-testid="photo-matched-note"]    ==    0
    Click    [data-testid="photo-match-open-0"]
    Click    [data-testid="photo-search-run-0"]
    Click    [data-testid="photo-hit-0-0"]
    Fill Text    [data-testid="photo-grams-0"]    60
    Get Text    [data-testid="photo-save"]    ==    Save 1 food as an estimate
    Click    [data-testid="photo-save"]
    Wait For Elements State    [data-testid="photo-panel"]    detached
    ${retry}=    Set Retry Assertions For    20s
    Get Element Count    li[data-testid^="entry-"]    ==    ${{ ${before} + 1 }}
    Set Retry Assertions For    ${retry}
    # Asked by the page itself, with no day given: the server's own today, which is the day the
    # diary opened on. `window.fetch`, so the expression runs in the page and not beside it.
    ${diary}=    Evaluate JavaScript    ${None}
    ...    async () => await (await window.fetch('/api/nutrition')).json()
    ${matched}=    Evaluate
    ...    [e for s in $diary['slots'] for e in s['entries'] if e['estimated'] and e['food_item_id'] is not None]
    Length Should Be    ${matched}    1
    Should Be Equal    ${matched}[0][name]    Oats
    Should Be Equal As Numbers    ${matched}[0][grams]    60
    Should Be Equal As Numbers    ${matched}[0][kcal]    222
    Should Not Be True    ${matched}[0][confirmed]
    Should Contain    ${matched}[0][estimate_basis]    The model proposed: Oats, 70 g
    Should Contain    ${matched}[0][estimate_basis]    stored product Oats

A Model That Cannot See Is Named On Screen
    [Documentation]    A runtime started without the model's projector answers 500; the screen
    ...    says the model cannot read images and keeps the choose control, rather than
    ...    reporting a failed reply.
    ${endpoint}=    Start A Vision Endpoint
    ...    image input is not supported - hint: if this is unexpected, you may need to provide the mmproj
    ...    status=500
    Use The Local Model At    ${endpoint}
    Open The Diary
    Click    [data-testid^="photo-to-"] >> nth=0
    Upload File By Selector    [data-testid="photo-file"]    ${CURDIR}/../data/photos/oatmeal.jpg
    Wait For Elements State    [data-testid="photo-failure"]    visible    20s
    Get Text    [data-testid="photo-failure"]    contains    cannot read images
    Wait For Elements State    [data-testid="photo-file"]    attached
    Get Element Count    [data-testid="photo-rows"]    ==    0

Screenshots Of A Photograph Read Into Rows
    [Documentation]    For review, light and dark at 1366 and 768 px in both languages, with the
    ...    wrong row still marked; and for the user guide, one per language. The table has seven
    ...    columns, so the narrow width is where it would spill sideways, and that is checked.
    ...
    ...    One database per language, for the reason `ui_readme.robot` gives: meal names are the
    ...    person's own data, written in the language the database was created in, and Polish
    ...    labels around a meal called "Breakfast" are a screen no installation can show. The
    ...    model is asked to name foods in the language on screen, so the Polish run gets a
    ...    Polish answer.
    ...
    ...    The servers started here belong to this test's instance of the process library, whose
    ...    scope is TEST, so the suite teardown cannot see them: without this test's own teardown
    ...    every run left the Polish server running (seventeen were found on 2026-12-27).
    [Tags]    screenshots
    [Teardown]    Stop The Application Process
    FOR    ${language}    ${proposal}    IN    en    ${PROPOSAL}    pl    ${PROPOSAL_PL}
        Stop The Application Process
        Start The Seeded Application    ${language}    folder=ogi-ui-photo-shots
        ${endpoint}=    Start A Vision Endpoint    ${proposal}
        Use The Local Model At    ${endpoint}
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
                Open The Diary    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Read The Photograph    ${CURDIR}/../data/photos/scrambled-eggs.jpg
                Wait For Elements State    [data-testid="photo-problems-1"]    visible
                Sleep    200ms
                Take Screenshot    filename=${SHOTS}/nutrition-photo-${theme}-${language}-${width}
                ...    selector=[data-testid="photo-panel"]
                ${overflow}=    Evaluate JavaScript    ${None}
                ...    body=document.documentElement.scrollWidth - document.documentElement.clientWidth
                Should Be True    ${overflow} <= 1
                ...    msg=the photograph panel overflows sideways at ${width} px in ${language}: ${overflow} px
                IF    ${width} == 1366 and '${theme}' == 'light'
                    Take Screenshot    filename=${IMAGES}/nutrition-photo-${language}
                    ...    selector=[data-testid="photo-panel"]
                END
                # The second row matched to a stored product, with the first row's search open
                # and its candidates listed: the two states the matching adds to the table.
                ${oats}=    Set Variable If    '${language}' == 'pl'    Płatki    Oats
                Click    [data-testid="photo-match-open-1"]
                Fill Text    [data-testid="photo-search-1"]    ${oats}
                Click    [data-testid="photo-search-run-1"]
                Click    [data-testid="photo-hit-1-0"]
                Click    [data-testid="photo-match-open-0"]
                Fill Text    [data-testid="photo-search-0"]    ${oats}
                Click    [data-testid="photo-search-run-0"]
                Wait For Elements State    [data-testid="photo-hit-0-0"]    visible
                Sleep    200ms
                Take Screenshot
                ...    filename=${SHOTS}/nutrition-photo-matched-${theme}-${language}-${width}
                ...    selector=[data-testid="photo-panel"]
                ${overflow}=    Evaluate JavaScript    ${None}
                ...    body=document.documentElement.scrollWidth - document.documentElement.clientWidth
                Should Be True    ${overflow} <= 1
                ...    msg=a matched row overflows sideways at ${width} px in ${language}: ${overflow} px
            END
        END
    END


*** Keywords ***
Start The Seeded Application
    [Documentation]    The database is created first, in *language*, because whoever creates it
    ...    names the meals; the seeder would otherwise create it in English.
    ...
    ...    *folder* keeps a second application off the first one's data folder. The suite's own
    ...    application is still running when the screenshot test starts its own, and Windows
    ...    refuses to delete a log file a running process holds (2026-12-27); Linux deleted it
    ...    and let two applications share one folder name without a word.
    [Arguments]    ${language}=en    ${folder}=ogi-ui-photo
    ${dir}=    Join Path    ${TEMPDIR}    ${folder}-${language}
    Remove Directory    ${dir}    recursive=${True}
    Create Directory    ${dir}
    ${file}=    Join Path    ${dir}    open-garmin-insights.duckdb
    Open File Database    ${file}    ${language}
    Close Database
    ${seeded}=    Seed A Diary Into    ${dir}    ${language}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}

No Model Is Chosen
    ${response}=    Put The Settings    ${BASE}    llm_backend=none    llm_base_url=${EMPTY}
    ...    llm_model=${EMPTY}    claude_model=${EMPTY}    offline=${False}
    Should Be Equal As Integers    ${response}[status]    200

Use The Local Model At
    [Arguments]    ${endpoint}
    ${response}=    Put The Settings    ${BASE}    llm_backend=openai_compatible
    ...    llm_base_url=${endpoint}    llm_model=scripted-vision
    Should Be Equal As Integers    ${response}[status]    200

Open The Diary
    [Arguments]    ${language}=en    ${width}=1366
    New Context    viewport={'width': ${width}, 'height': 1000}
    New Page    ${BASE}/nutrition
    Wait For Elements State    nav    visible
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid^="add-to-"] >> nth=0    visible

Read The Photograph
    [Arguments]    ${path}
    Wait For Elements State    [data-testid^="photo-to-"] >> nth=0    visible
    Click    [data-testid^="photo-to-"] >> nth=0
    Upload File By Selector    [data-testid="photo-file"]    ${path}
    Wait For Elements State    [data-testid="photo-rows"]    visible    20s

Entries Now
    ${count}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelectorAll('li[data-testid^="entry-"]').length
    RETURN    ${count}
