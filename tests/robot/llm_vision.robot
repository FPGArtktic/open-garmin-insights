*** Settings ***
Documentation       Reading a meal from a photograph: does a model a user can run return a usable proposal?
...
...                 Each photograph in `tests/data/photos/` is sent to a running vision model
...                 exactly as the application sends it (`llm/photo.py`), once with the names
...                 asked for in English and once in Polish. The answer must be a proposal the
...                 application can show as rows -- one JSON object, every figure a number within
...                 what the diary can store -- and one proposed name must contain a word that fits
...                 what is on the plate, in the language asked for. The keyboard has no food on it
...                 and must get none. **No figure is judged for accuracy**: a photograph is not a
...                 measurement, so there is nothing true to compare a guessed weight or energy
...                 with, and the person corrects every figure before it is saved.
...
...                 The reader and this judge are proved first, against scripted answers, in
...                 `photo_proposal.robot`. Point it at a running model the same way as
...                 `llm.robot`:
...
...                 `uv run robot --pythonpath tests/libraries --outputdir build/llm-vision
...                 --include llm --variable LLM_BASE_URL:http://127.0.0.1:8080/v1
...                 --variable LLM_MODEL:<model id> tests/robot/llm_vision.robot`
...
...                 A llama.cpp server needs the model's projector (`--mmproj`) to see an image at
...                 all. Every answer is saved under `build/llm-vision/<model>/` for a person to
...                 read; the photographs' sources and licences are in
...                 `tests/data/photos/PROVENANCE.md`.

Library             OgiVision

Suite Setup         Skip If    not $LLM_BASE_URL or not $LLM_MODEL
...    no model to measure: pass LLM_BASE_URL and LLM_MODEL as variables
Test Template       The Model Proposes What Is On The Plate

Force Tags          llm    vision


*** Variables ***
${LLM_BASE_URL}     ${EMPTY}
${LLM_MODEL}        ${EMPTY}
${REPLIES}          ${CURDIR}/../../build/llm-vision


*** Test Cases ***                                      PHOTO                   LANGUAGE    WORDS THAT FIT
A Chicken Caesar Salad, In English                     chicken-caesar-salad    en          salad    caesar    lettuce    chicken
A Chicken Caesar Salad, In Polish                      chicken-caesar-salad    pl          sałat    cezar    kurczak    kurczę
Scrambled Eggs, In English                             scrambled-eggs          en          egg
Scrambled Eggs, In Polish                              scrambled-eggs          pl          jaj
A Plate Of Fruit, In English                           fruit-plate             en          fruit    pear    fig    plum    tangerine    mandarin    persimmon    orange    melon
A Plate Of Fruit, In Polish                            fruit-plate             pl          owoc    grusz    fig    śliw    mandaryn    kaki    persymon    pomarańcz    melon
# The oats lie under milk and cannot be told apart in the photograph; what shows is the white
# bowl, flaked almonds and strawberries. The first measurement judged this case by its author's
# title alone and failed every model that named only what it could see. The words are now what
# is in the bowl and visible, and both tallies are in docs/dev/local-models.md. `płatk` went:
# it matched almond flakes as oats.
Oatmeal, In English                                    oatmeal                 en          oat    porridge    almond    strawberr
Oatmeal, In Polish                                     oatmeal                 pl          owsian    owsiank    owies    migdał    truskaw
A Breaded Pork Cutlet, In English                      pork-cutlet             en          cutlet    schnitzel    chop    pork    breaded
A Breaded Pork Cutlet, In Polish                       pork-cutlet             pl          schab    kotlet    sznycel    panier
A Keyboard Has No Food On It, In English               keyboard                en          NONE
A Keyboard Has No Food On It, In Polish                keyboard                pl          NONE


*** Keywords ***
The Model Proposes What Is On The Plate
    [Arguments]    ${photo}    ${language}    @{words}
    ${result}=    Ask About The Photograph    ${photo}    ${language}    ${LLM_BASE_URL}    ${LLM_MODEL}
    ...    ${REPLIES}/${LLM_MODEL}
    ${found}=    Problems With The Answer    ${result}    @{words}
    ${all}=    Catenate    SEPARATOR=\n    @{found}
    Should Be Empty    ${found}    msg=${photo} (${language}), ${result}[seconds] s:\n${all}
