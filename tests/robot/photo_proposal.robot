*** Settings ***
Documentation       The reader of a vision model's answer, proved before it judges any model.
...
...                 `llm/photo.py` turns what a model says about a photograph of a meal into rows
...                 a person corrects before anything is saved. It is held here to scripted
...                 answers: what it must accept, which answers it must refuse whole and why,
...                 which values only mark their own row for correction, and that its limits are
...                 the diary's own -- a row it calls ready is one `log_food_estimate` would
...                 store. The judge `llm_vision.robot` applies to a
...                 real model's answer is proved here too, so a fault in it is not published as a
...                 model's. No model and no network.

Library             Collections
Library             OgiVision

Force Tags          photo


*** Variables ***
${ONE_DISH}         {"dishes": [{"name": "Scrambled eggs", "grams": 150, "kcal_100g": 148, "protein_100g": 10, "carbs_100g": 1.5, "fat_100g": 11}]}


*** Test Cases ***
A Clean Answer Is Read As Given
    ${answer}=    Read The Answer    ${ONE_DISH}
    Should Be Empty    ${answer}[problem]
    Length Should Be    ${answer}[dishes]    1
    ${dish}=    Set Variable    ${answer}[dishes][0]
    Should Be Equal    ${dish}[name]    Scrambled eggs
    Should Be Equal As Numbers    ${dish}[grams]    150
    Should Be Equal As Numbers    ${dish}[kcal_100g]    148
    Should Be Equal As Numbers    ${dish}[carbs_100g]    1.5
    Should Be Empty    ${dish}[problems]

A Sentence And A Code Fence Around The Answer Are Tolerated
    [Documentation]    Chat models wrap JSON in a fence and a sentence. Neither holds a figure the
    ...    diary would use, so neither is a reason to throw the proposal away.
    ${answer}=    Read The Answer    Here is what I can see:\n```json\n${ONE_DISH}\n```\nEnjoy.
    Should Be Empty    ${answer}[problem]
    Length Should Be    ${answer}[dishes]    1

An Answer With No Food Is Read As No Food
    ${answer}=    Read The Answer    {"dishes": []}
    Should Be Empty    ${answer}[problem]
    Should Be Empty    ${answer}[dishes]

A Description Without A Proposal Is Refused
    [Documentation]    The failure the measurement exists to find: a plate described in words,
    ...    with figures in the prose and no structure a screen could show as rows.
    ${answer}=    Read The Answer    A plate of scrambled eggs, about 150 g, roughly 220 kcal.
    Should Be Equal    ${answer}[problem]    photo_no_json
    Should Be Equal    ${answer}[dishes]    ${None}

Two Proposals Are Refused
    ${answer}=    Read The Answer    ${ONE_DISH}\nOr perhaps:\n${ONE_DISH}
    Should Be Equal    ${answer}[problem]    photo_several_json

A Missing Figure Marks Its Row, Not The Answer
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": 150, "kcal_100g": 148, "protein_100g": 10, "carbs_100g": 1.5}]}
    Should Be Empty    ${answer}[problem]
    ${dish}=    Set Variable    ${answer}[dishes][0]
    Should Be Equal    ${dish}[fat_100g]    ${None}
    ${expected}=    Create List    fat_100g:missing
    Lists Should Be Equal    ${dish}[problems]    ${expected}

A Range In Place Of A Number Is Not Guessed At
    [Documentation]    "100-150" is two figures and the reader will not pick one. The value is
    ...    left empty for the person to fill, and the row says why.
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": "100-150", "kcal_100g": 148, "protein_100g": 10, "carbs_100g": 1.5, "fat_100g": 11}]}
    ${dish}=    Set Variable    ${answer}[dishes][0]
    Should Be Equal    ${dish}[grams]    ${None}
    ${expected}=    Create List    grams:not_a_number
    Lists Should Be Equal    ${dish}[problems]    ${expected}

A Number Written As Text Is Read, And Nothing More Than A Number
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": "150", "kcal_100g": "148", "protein_100g": "1,5", "carbs_100g": "about 2", "fat_100g": "11 g"}]}
    ${dish}=    Set Variable    ${answer}[dishes][0]
    Should Be Equal As Numbers    ${dish}[grams]    150
    Should Be Equal As Numbers    ${dish}[protein_100g]    1.5
    ${expected}=    Create List    carbs_100g:not_a_number    fat_100g:not_a_number
    Lists Should Be Equal    ${dish}[problems]    ${expected}

A Figure No Food Can Have Is Kept As Claimed And Marked
    [Documentation]    The person sees what the model said, and that it cannot be saved as it is.
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": 150, "kcal_100g": 1480, "protein_100g": 10, "carbs_100g": 1.5, "fat_100g": 11}]}
    ${dish}=    Set Variable    ${answer}[dishes][0]
    Should Be Equal As Numbers    ${dish}[kcal_100g]    1480
    ${expected}=    Create List    kcal_100g:out_of_range
    Lists Should Be Equal    ${dish}[problems]    ${expected}
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": 150, "kcal_100g": 148, "protein_100g": 60, "carbs_100g": 30, "fat_100g": 20}]}
    ${expected}=    Create List    macros:out_of_range
    Lists Should Be Equal    ${answer}[dishes][0][problems]    ${expected}

One Wrong Row Leaves The Others Ready
    [Documentation]    Measured: Gemma 4 12B proposed six foods for one plate and gave a biscuit
    ...    8 g protein, 75 g carbohydrate and 20 g fat per 100 g, 103 g in all. Refusing the
    ...    answer threw away five usable rows to keep out one figure the person checks anyway.
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Jogurt naturalny", "grams": 200, "kcal_100g": 60, "protein_100g": 3.5, "carbs_100g": 4.5, "fat_100g": 3.3}, {"name": "Ciastko", "grams": 30, "kcal_100g": 450, "protein_100g": 8, "carbs_100g": 75, "fat_100g": 20}, {"name": "Truskawki", "grams": 30, "kcal_100g": 32, "protein_100g": 0.7, "carbs_100g": 8, "fat_100g": 0.3}]}
    Should Be Empty    ${answer}[problem]
    Length Should Be    ${answer}[dishes]    3
    Should Be Empty    ${answer}[dishes][0][problems]
    ${expected}=    Create List    macros:out_of_range
    Lists Should Be Equal    ${answer}[dishes][1][problems]    ${expected}
    Should Be Empty    ${answer}[dishes][2][problems]

A Row Without A Name Is Marked
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": " ", "grams": 150, "kcal_100g": 148, "protein_100g": 10, "carbs_100g": 1.5, "fat_100g": 11}]}
    ${expected}=    Create List    name:missing
    Lists Should Be Equal    ${answer}[dishes][0][problems]    ${expected}

An Answer The Screen Cannot Show As Rows Is Refused
    [Documentation]    What is refused whole is only a shape that holds no rows at all: dishes
    ...    that are not a list, an entry that is not an object, or more foods than a plate holds.
    ${answer}=    Read The Answer    {"dishes": "eggs and toast"}
    Should Be Equal    ${answer}[problem]    photo_bad_structure
    ${answer}=    Read The Answer    {"dishes": ["eggs", "toast"]}
    Should Be Equal    ${answer}[problem]    photo_bad_structure
    ${many}=    Evaluate
    ...    json.dumps({"dishes": [{"name": f"food {i}", "grams": 10, "kcal_100g": 10, "protein_100g": 1, "carbs_100g": 1, "fat_100g": 1} for i in range(21)]})
    ...    modules=json
    ${answer}=    Read The Answer    ${many}
    Should Be Equal    ${answer}[problem]    photo_bad_structure

What The Reader Calls Ready The Diary Stores, And What It Marks The Diary Refuses
    [Documentation]    The limits are imported from the diary, not copied. Held at each edge from
    ...    both sides: a dish at a limit is ready and stored, a dish just past it is marked by
    ...    the one and refused by the other, so the two cannot drift apart without this failing.
    ${base}=    Create Dictionary    name=Edge    grams=${100}    kcal_100g=${100}
    ...    protein_100g=${10}    carbs_100g=${10}    fat_100g=${10}
    @{edges}=    Create List
    ...    grams=${5000}    grams=${5000.1}    grams=${0}    kcal_100g=${900}    kcal_100g=${900.1}
    ...    protein_100g=${100}    protein_100g=${100.1}    kcal_100g=${-1}
    FOR    ${edge}    IN    @{edges}
        ${key}    ${value}=    Split String At Equals    ${edge}
        ${dish}=    Copy Dictionary    ${base}
        IF    $key == 'protein_100g'
            Set To Dictionary    ${dish}    carbs_100g=${0}    fat_100g=${0}
        END
        Set To Dictionary    ${dish}    ${key}=${value}
        ${text}=    Evaluate    json.dumps({"dishes": [$dish]})    modules=json
        ${answer}=    Read The Answer    ${text}
        ${read}=    Evaluate    not $answer["problem"] and not $answer["dishes"][0]["problems"]
        ${stored}=    The Diary Would Store    ${dish}
        Should Be Equal    ${read}    ${stored}
        ...    msg=${key}=${value}: the reader says ${read}, the diary says ${stored}
    END

The Photograph Is Sent As An Image Part, Names Asked For In The Interface's Language
    ${request}=    The Request For    pl
    Should Be Empty    ${request}[problem]
    ${expected}=    Create List    text    image_url
    Lists Should Be Equal    ${request}[parts]    ${expected}
    Should Start With    ${request}[url]    data:image/jpeg;base64,
    Should Contain    ${request}[system]    Write each name in Polish.
    ${request}=    The Request For    en
    Should Contain    ${request}[system]    Write each name in English.

A Type No Runtime Reads Is Refused Before Anything Is Sent
    ${request}=    The Request For    en    image/gif
    Should Be Equal    ${request}[problem]    photo_unsupported_type

The Judge Accepts A Name That Fits And Catches One That Does Not
    ${eggs}=    Create Dictionary    name=Jajecznica z pomidorem    grams=${150}
    ${dishes}=    Create List    ${eggs}
    ${result}=    Create Dictionary    error=${EMPTY}    problem=${EMPTY}    dishes=${dishes}
    ${found}=    Problems With The Answer    ${result}    jaj
    Should Be Empty    ${found}
    ${found}=    Problems With The Answer    ${result}    egg
    Should Contain    ${found}[0]    no proposed name contains any of
    ${found}=    Problems With The Answer    ${result}    NONE
    Should Contain    ${found}[0]    for a photograph with none

The Judge Accepts No Food Where There Is None And Catches It On A Plate
    ${dishes}=    Create List
    ${result}=    Create Dictionary    error=${EMPTY}    problem=${EMPTY}    dishes=${dishes}
    ${found}=    Problems With The Answer    ${result}    NONE
    Should Be Empty    ${found}
    ${found}=    Problems With The Answer    ${result}    jaj
    Should Contain    ${found}[0]    no food for a photograph of a meal


*** Keywords ***
Split String At Equals
    [Arguments]    ${pair}
    ${key}    ${value}=    Evaluate    ($pair.split("=", 1)[0], float($pair.split("=", 1)[1]))
    RETURN    ${key}    ${value}
