*** Settings ***
Documentation       A photograph of a meal: sent to the local model, read into rows, kept nowhere,
...                 and saved only as estimates, all together or not at all.
...
...                 No model is reached. The application's own guarded client is handed a script
...                 in place of the network, behind the offline guard, as in `assistant.robot`.
...                 The photographs are the ones `llm_vision.robot` measures real models with.

Library             OgiPhotoApi
Library             Collections

Test Teardown       Stop The Assistant Application

Force Tags          photo


*** Variables ***
${LOCAL_MODEL}      gemma-scripted
${DAY}              2026-12-23
${TWO_FOODS}        {"dishes": [{"name": "Scrambled eggs", "grams": 180, "kcal_100g": 160, "protein_100g": 12, "carbs_100g": 1, "fat_100g": 11}, {"name": "Spinach", "grams": 40, "kcal_100g": 23, "protein_100g": 2.9, "carbs_100g": 3.6, "fat_100g": 0.4}]}


*** Test Cases ***
A Photograph Comes Back As Rows To Correct
    [Tags]    smoke
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=Here you are:\n```json\n${TWO_FOODS}\n```
    ${answer}=    Send A Photograph    scrambled-eggs    language=pl
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][model]    ${LOCAL_MODEL}
    Length Should Be    ${answer}[body][rows]    2
    Should Be Equal    ${answer}[body][rows][0][name]    Scrambled eggs
    Should Be Equal As Numbers    ${answer}[body][rows][0][grams]    180
    Should Be Empty    ${answer}[body][rows][0][problems]
    Should Be Equal As Numbers    ${answer}[body][limits][kcal_100g_max]    900
    ${sent}=    Image Sent To The Model
    Should Be Equal    ${sent}[host]    127.0.0.1
    Should Be Equal    ${sent}[model]    ${LOCAL_MODEL}
    Should Be Equal    ${sent}[header]    data:image/jpeg;base64
    ${original}=    Photograph Bytes    scrambled-eggs
    Should Be Equal    ${sent}[bytes]    ${original}
    ...    msg=the model must be sent the photograph exactly as it arrived
    ${requests}=    Requests Sent
    Should Contain    ${requests}[0][body][messages][0][content]    Write each name in Polish.

A Wrong Figure Marks Its Row And Leaves The Others
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer
    ...    text={"dishes": [{"name": "Jogurt", "grams": 200, "kcal_100g": 60, "protein_100g": 3.5, "carbs_100g": 4.5, "fat_100g": 3.3}, {"name": "Ciastko", "grams": 30, "kcal_100g": 450, "protein_100g": 8, "carbs_100g": 75, "fat_100g": 20}]}
    ${answer}=    Send A Photograph    oatmeal
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Empty    ${answer}[body][rows][0][problems]
    ${problem}=    Create Dictionary    field=macros    code=out_of_range
    ${expected}=    Create List    ${problem}
    Lists Should Be Equal    ${answer}[body][rows][1][problems]    ${expected}

The Photograph Is Kept Nowhere
    [Documentation]    Read, proposed from, and dropped: not in the data folder, not in the
    ...    documents folder, not in the log, in either form it travels in.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=${TWO_FOODS}
    ${answer}=    Send A Photograph    scrambled-eggs
    Should Be Equal As Integers    ${answer}[status]    200
    ${places}=    Places Holding The Photograph    scrambled-eggs
    Should Be Empty    ${places}

The Claude Backend Is Never Sent A Photograph
    [Documentation]    A photograph that leaves the computer would need the person's choice each
    ...    time, and this version offers none: with Claude chosen, nothing is sent anywhere.
    Start The Assistant Application    backend=claude    model=claude-scripted-1
    ${answer}=    Send A Photograph
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    photo_needs_local_model
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

With No Model Nothing Is Sent
    Start The Assistant Application    backend=none
    ${answer}=    Send A Photograph
    Should Be Equal    ${answer}[body][code]    photo_needs_local_model
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

A Model On Another Machine Is Never Sent A Photograph
    [Documentation]    Online, the assistant may use a model anywhere; a photograph may not. A
    ...    model on the person's own network would still carry the picture of their table out of
    ...    this computer, which needs a choice this version does not offer.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${saved}=    Call The Api    PUT    /api/settings    ${{ {'llm_base_url': 'http://192.168.1.20:11434'} }}
    Should Be Equal As Integers    ${saved}[status]    200
    ${status}=    Call The Api    GET    /api/assistant/status
    Should Be Equal    ${status}[body][problem]    ${None}
    Should Not Be True    ${status}[body][reads_photographs]
    ...    msg=the diary would offer a photograph to a model on another machine
    ${answer}=    Send A Photograph
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    photo_needs_local_model
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

A Redirect Away From This Computer Is Refused, Online Too
    [Documentation]    The guard is on the client itself, so a local endpoint that answers with a
    ...    redirect cannot pass the photograph on, even with offline mode off.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${status}=    Call The Api    GET    /api/assistant/status
    Should Be True    ${status}[body][reads_photographs]
    The Local Endpoint Will Redirect To    https://models.example.com/v1/chat/completions
    ${answer}=    Send A Photograph
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    photo_needs_local_model
    ${sent}=    Requests Sent
    ${hosts}=    Evaluate    [r['host'] for r in $sent]
    Should Not Contain    ${hosts}    models.example.com

Offline Mode Still Reads A Photograph On This Computer
    [Documentation]    A local model is not a network service: the loopback endpoint is allowed
    ...    in offline mode, as it is for the assistant.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}    offline=${True}
    Local Model Will Answer    text=${TWO_FOODS}
    ${answer}=    Send A Photograph
    Should Be Equal As Integers    ${answer}[status]    200
    Length Should Be    ${answer}[body][rows]    2

A Model That Cannot See Is Named As Such
    [Documentation]    Measured: llama-server started without the model's projector answers 500
    ...    with this sentence. The person must hear that the model cannot see, not that a reply
    ...    failed.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Fail With Message    500
    ...    image input is not supported - hint: if this is unexpected, you may need to provide the mmproj
    ${answer}=    Send A Photograph
    Should Be Equal As Integers    ${answer}[status]    502
    Should Be Equal    ${answer}[body][code]    photo_model_cannot_see

An Answer In Words Is Refused With Its Reason
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    Local Model Will Answer    text=A plate of scrambled eggs with spinach, about 350 kcal.
    ${answer}=    Send A Photograph
    Should Be Equal As Integers    ${answer}[status]    502
    Should Be Equal    ${answer}[body][code]    photo_no_json

What Is Not A Photograph Is Refused Before Anything Is Sent
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${answer}=    Send A Photograph    mime=image/gif
    Should Be Equal As Integers    ${answer}[status]    415
    Should Be Equal    ${answer}[body][code]    photo_unsupported_type
    ${answer}=    Send Bytes As A Photograph    ${EMPTY}
    Should Be Equal    ${answer}[body][code]    photo_empty
    ${answer}=    Send Bytes As A Photograph    ${4194305}
    Should Be Equal As Integers    ${answer}[status]    413
    Should Be Equal    ${answer}[body][code]    photo_too_large
    ${sent}=    Requests Sent
    Length Should Be    ${sent}    0

Accepted Rows Are Stored Together, As Estimates To Confirm
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${before}=    Entries In The Diary    ${DAY}
    ${slots}=    Call The Api    GET    /api/meal-slots
    ${slot}=    Set Variable    ${slots}[body][0][meal_slot_id]
    ${eggs}=    Create Dictionary    name=Scrambled eggs    grams=${150}    kcal_100g=${160}
    ...    protein_100g=${12}    carbs_100g=${1}    fat_100g=${11}
    ...    basis=Photograph; the model proposed Scrambled eggs, 180 g
    ${spinach}=    Create Dictionary    name=Spinach    grams=${40}    kcal_100g=${23}
    ...    protein_100g=${2.9}    carbs_100g=${3.6}    fat_100g=${0.4}
    ...    basis=Photograph; the model proposed Spinach, 40 g
    ${estimates}=    Create List    ${eggs}    ${spinach}
    ${body}=    Create Dictionary    day=${DAY}    meal_slot_id=${slot}    estimates=${estimates}
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    201
    Length Should Be    ${answer}[body]    2
    FOR    ${entry}    IN    @{answer}[body]
        Should Be True    ${entry}[estimated]
        Should Not Be True    ${entry}[confirmed]
        Should Start With    ${entry}[estimate_basis]    Photograph;
    END
    Should Be Equal As Numbers    ${answer}[body][0][kcal]    240
    ${after}=    Entries In The Diary    ${DAY}
    ${added}=    Evaluate    len($after) - len($before)
    Should Be Equal As Integers    ${added}    2
    ${day}=    Call The Api    GET    /api/nutrition?day=${DAY}
    Should Be True    ${day}[body][totals][estimated_kcal] >= 249.2

A Matched Food Is Stored With The Product's Figures, Still As An Estimate
    [Documentation]    ADR 0015: a food the person matched to one of their products names the
    ...    product and nothing else. The server reads the name and the figures from the product
    ...    (the seeded product, 250.5 kcal per 100 g, so 60 g is 150.3 kcal), and the row is still
    ...    an estimate to confirm, because the weight is the model's guess: its energy counts as
    ...    estimated in the day.
    [Tags]    smoke
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${slots}=    Call The Api    GET    /api/meal-slots
    ${slot}=    Set Variable    ${slots}[body][0][meal_slot_id]
    ${oats}=    Set Variable    ${1}
    # Not ${day}: Robot's variable names ignore case, so that would overwrite ${DAY}.
    ${diary}=    Call The Api    GET    /api/nutrition?day=${DAY}
    ${guessed_before}=    Set Variable    ${diary}[body][totals][estimated_kcal]
    ${matched}=    Create Dictionary    food_item_id=${oats}    grams=${60}
    ...    basis=Photograph; the model proposed Oatmeal, 60 g; matched to a stored product
    ${eggs}=    Create Dictionary    name=Scrambled eggs    grams=${150}    kcal_100g=${160}
    ...    protein_100g=${12}    carbs_100g=${1}    fat_100g=${11}    basis=Photograph
    ${estimates}=    Create List    ${matched}    ${eggs}
    ${body}=    Create Dictionary    day=${DAY}    meal_slot_id=${slot}    estimates=${estimates}
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    201
    ${entry}=    Set Variable    ${answer}[body][0]
    Should Be Equal As Integers    ${entry}[food_item_id]    ${oats}
    Should Be Equal    ${entry}[name]    Śniadanie "mistrzów", duże
    Should Be Equal As Numbers    ${entry}[kcal]    150.3
    Should Be Equal As Numbers    ${entry}[protein_g]    6
    Should Be Equal As Numbers    ${entry}[fat_g]    5.1
    Should Be True    ${entry}[estimated]
    Should Not Be True    ${entry}[confirmed]
    Should End With    ${entry}[estimate_basis]    matched to a stored product
    Should Be Equal    ${answer}[body][1][food_item_id]    ${None}
    ${diary}=    Call The Api    GET    /api/nutrition?day=${DAY}
    Should Be Equal As Numbers    ${diary}[body][totals][estimated_kcal]
    ...    ${{ ${guessed_before} + 150.3 + 240 }}

A Matched Food Stays An Estimate When Its Weight Changes And When It Is Copied
    [Documentation]    A matched row is a new shape: a product behind it, and still an estimate.
    ...    The diary's other paths must keep it one. A changed weight is recomputed from the
    ...    product (100 g of the seeded product is 250.5 kcal) and stays an estimate to confirm;
    ...    a copied day carries it as an estimate to confirm; accepting it confirms it without
    ...    making it a measurement.
    [Tags]    smoke
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${slots}=    Call The Api    GET    /api/meal-slots
    ${slot}=    Set Variable    ${slots}[body][0][meal_slot_id]
    ${matched}=    Create Dictionary    food_item_id=${1}    grams=${60}
    ...    basis=Photograph; matched to a stored product
    ${estimates}=    Create List    ${matched}
    ${body}=    Create Dictionary    day=${DAY}    meal_slot_id=${slot}    estimates=${estimates}
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    201
    ${id}=    Set Variable    ${answer}[body][0][food_log_id]
    ${change}=    Create Dictionary    grams=${100}
    ${changed}=    Call The Api    PATCH    /api/nutrition/entries/${id}    ${change}
    Should Be Equal As Integers    ${changed}[status]    200
    Should Be Equal As Numbers    ${changed}[body][kcal]    250.5
    Should Be True    ${changed}[body][estimated]
    Should Not Be True    ${changed}[body][confirmed]
    ${copy}=    Create Dictionary    source=${DAY}    target=2026-12-24
    ${copied}=    Call The Api    POST    /api/nutrition/copy    ${copy}
    Should Be Equal As Integers    ${copied}[status]    200
    ${next}=    Call The Api    GET    /api/nutrition?day=2026-12-24
    ${rows}=    Evaluate
    ...    [e for s in $next['body']['slots'] for e in s['entries'] if e['food_item_id'] == 1]
    Length Should Be    ${rows}    1
    Should Be True    ${rows}[0][estimated]    msg=the copy became a measured entry
    Should Not Be True    ${rows}[0][confirmed]
    Should Be Equal As Numbers    ${next}[body][totals][estimated_kcal]    250.5
    ${accept}=    Create Dictionary    confirmed=${True}
    ${accepted}=    Call The Api    PATCH    /api/nutrition/entries/${id}    ${accept}
    Should Be True    ${accepted}[body][confirmed]
    Should Be True    ${accepted}[body][estimated]

A Matched Row Cannot Carry Figures Of Its Own, And An Unknown Product Stores Nothing
    [Documentation]    The figures of a matched row are the product's, read on the server: a row
    ...    that names a product and also sends a figure or a name is refused, so the browser can
    ...    never put other figures in their place. A row with no product needs all four. An
    ...    unknown product refuses the whole meal, as an impossible figure does.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${before}=    Entries In The Diary    ${DAY}
    ${slots}=    Call The Api    GET    /api/meal-slots
    ${slot}=    Set Variable    ${slots}[body][0][meal_slot_id]
    ${oats}=    Set Variable    ${1}
    ${with_figure}=    Create Dictionary    food_item_id=${oats}    grams=${60}    kcal_100g=${1}
    ...    basis=Photograph
    ${with_name}=    Create Dictionary    food_item_id=${oats}    grams=${60}    name=Oats
    ...    basis=Photograph
    ${no_figures}=    Create Dictionary    name=Oatmeal    grams=${60}    basis=Photograph
    FOR    ${row}    IN    ${with_figure}    ${with_name}    ${no_figures}
        ${estimates}=    Create List    ${row}
        ${body}=    Create Dictionary    day=${DAY}    meal_slot_id=${slot}    estimates=${estimates}
        ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
        Should Be Equal As Integers    ${answer}[status]    422    msg=${row} was accepted
    END
    ${eggs}=    Create Dictionary    name=Scrambled eggs    grams=${150}    kcal_100g=${160}
    ...    protein_100g=${12}    carbs_100g=${1}    fat_100g=${11}    basis=Photograph
    ${missing}=    Create Dictionary    food_item_id=${987654}    grams=${60}    basis=Photograph
    ${estimates}=    Create List    ${eggs}    ${missing}
    ${body}=    Create Dictionary    day=${DAY}    meal_slot_id=${slot}    estimates=${estimates}
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    unknown_food_item
    ${heavy}=    Create Dictionary    food_item_id=${oats}    grams=${99999}    basis=Photograph
    ${estimates}=    Create List    ${eggs}    ${heavy}
    Set To Dictionary    ${body}    estimates=${estimates}
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    estimate_out_of_range
    ${after}=    Entries In The Diary    ${DAY}
    Lists Should Be Equal    ${after}    ${before}

One Impossible Row Stores None Of Them
    [Documentation]    A meal is stored whole or not at all: the first row is fine, the second is
    ...    not, and the diary afterwards holds neither.
    Start The Assistant Application    backend=openai_compatible    model=${LOCAL_MODEL}
    ${before}=    Entries In The Diary    ${DAY}
    ${slots}=    Call The Api    GET    /api/meal-slots
    ${slot}=    Set Variable    ${slots}[body][0][meal_slot_id]
    ${eggs}=    Create Dictionary    name=Scrambled eggs    grams=${150}    kcal_100g=${160}
    ...    protein_100g=${12}    carbs_100g=${1}    fat_100g=${11}    basis=Photograph
    ${biscuit}=    Create Dictionary    name=Biscuit    grams=${30}    kcal_100g=${450}
    ...    protein_100g=${8}    carbs_100g=${75}    fat_100g=${20}    basis=Photograph
    ${estimates}=    Create List    ${eggs}    ${biscuit}
    ${body}=    Create Dictionary    day=${DAY}    meal_slot_id=${slot}    estimates=${estimates}
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    estimate_out_of_range
    ${after}=    Entries In The Diary    ${DAY}
    Lists Should Be Equal    ${after}    ${before}
    Set To Dictionary    ${body}    meal_slot_id=${999}
    Remove From List    ${estimates}    1
    ${answer}=    Call The Api    POST    /api/nutrition/estimates    ${body}
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    unknown_meal_slot
    ${after}=    Entries In The Diary    ${DAY}
    Lists Should Be Equal    ${after}    ${before}
