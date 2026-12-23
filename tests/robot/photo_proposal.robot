*** Settings ***
Documentation       The reader of a vision model's answer, proved before it judges any model.
...
...                 `llm/photo.py` turns what a model says about a photograph of a meal into rows
...                 a person corrects before anything is saved. It is held here to scripted
...                 answers: what it must accept, what it must refuse and with which reason, and
...                 that its limits are the diary's own -- a proposal it accepts is one
...                 `log_food_estimate` would store. The judge `llm_vision.robot` applies to a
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

A Missing Figure Is Refused And Named
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": 150, "kcal_100g": 148, "protein_100g": 10, "carbs_100g": 1.5}]}
    Should Be Equal    ${answer}[problem]    photo_bad_structure
    Should Contain    ${answer}[detail]    fat_100g

A Range In Place Of A Number Is Refused
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": "100-150", "kcal_100g": 148, "protein_100g": 10, "carbs_100g": 1.5, "fat_100g": 11}]}
    Should Be Equal    ${answer}[problem]    photo_bad_structure
    Should Contain    ${answer}[detail]    grams

A Figure No Food Can Have Is Refused
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": 150, "kcal_100g": 1480, "protein_100g": 10, "carbs_100g": 1.5, "fat_100g": 11}]}
    Should Be Equal    ${answer}[problem]    photo_bad_structure
    Should Contain    ${answer}[detail]    kcal_100g
    ${answer}=    Read The Answer
    ...    {"dishes": [{"name": "Eggs", "grams": 150, "kcal_100g": 148, "protein_100g": 60, "carbs_100g": 30, "fat_100g": 20}]}
    Should Be Equal    ${answer}[problem]    photo_bad_structure
    Should Contain    ${answer}[detail]    more than 100 g

What The Reader Accepts The Diary Stores, And What It Refuses The Diary Refuses
    [Documentation]    The limits are imported from the diary, not copied. Held at each edge from
    ...    both sides: a dish at a limit is read and stored, a dish just past it is refused by
    ...    both, so the two cannot drift apart without this failing.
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
        ${read}=    Evaluate    not $answer["problem"]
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
