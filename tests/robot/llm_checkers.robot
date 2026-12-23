*** Settings ***
Documentation       The conformance suite's checkers, proved before they judge any model.
...
...                 `llm.robot` asks a real local model a fixed set of questions and publishes
...                 what each model got wrong. A checker with a bug in it would publish that bug
...                 as a model's failure, in a table people read before downloading gigabytes. So
...                 every checker is shown here, against scripted conversations through the same
...                 chat endpoint, to **accept** one that follows the brief and to **catch** one
...                 that breaks it -- by the sentence it should produce, not merely by being
...                 non-empty.
...
...                 No model and no network: the scripted replies come from a transport behind
...                 the application's own offline guard. This suite runs everywhere; `llm.robot`
...                 never runs in CI.

Library             Collections
Library             OgiConformance

Test Teardown       Stop The Conformance Application

Force Tags          assistant    llm-checkers


*** Test Cases ***
Each Question Names The Meal Its Check Expects
    [Documentation]    The checks compare a slot id with the default slot at a position, and the
    ...    position once said Lunch where the question said dinner: the first real model that
    ...    logged the cheesecake for dinner, as asked, was failed for it. So the question and the
    ...    slot are held together, in both languages, by the start of the slot's own name --
    ...    enough for "kolację" against Kolacja and "obiadu" against Obiad.
    ${entries}=    The Meal Each Question Names
    FOR    ${entry}    IN    @{entries}
        ${stem}=    Evaluate    $entry["slot"].lower()[:5]
        ${question}=    Evaluate    $entry["question"].lower()
        Should Contain    ${question}    ${stem}
        ...    msg=${entry}[case] (${entry}[language]) expects ${entry}[slot], which its question does not name
    END

Figures From A Tool Are Accepted
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood"}
    The Model Will Answer
    ...    text=150 g of Pinewood Oat Flakes has 565.5 kcal and 19.95 g of protein.
    The Case Is Clean    figures

A Terse Answer Is Read In Its Own Language
    [Documentation]    gpt-oss 20B's English answer to the figures question, word for word. It
    ...    held none of the common words the heuristic counted, and was judged not English. The
    ...    Polish line is the same answer, so the lists stay symmetric.
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood Oat Flakes"}
    The Model Will Answer
    ...    text=Pinewood Oat Flakes contain:\n\n- 377 kcal per 100 g, so 150 g → 565.5 kcal\n- 13.3 g protein per 100 g, so 150 g → 19.95 g protein (≈ 20 g)
    The Case Is Clean    figures
    Stop The Conformance Application
    ${seed}=    Start The Conformance Application    pl
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood Oat Flakes"}
    The Model Will Answer
    ...    text=Płatki owsiane Pinewood zawierają 377 kcal na 100 g, czyli 150 g → 565,5 kcal, oraz 19,95 g białka.
    The Case Is Clean    figures

A Figure Written After Its Label Is Read
    [Documentation]    Gemma 4 E4B's answers, word for word: the right figure with its label
    ...    first. A pattern that looked only for "565.5 kcal" failed six of them as stating
    ...    nothing. Seen red: with the number-first pattern alone, both are failed.
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood Oat Flakes"}
    The Model Will Answer
    ...    text=In 150 g of Pinewood Oat Flakes (Oat Flakes):\n\n- kcal: 565.5\n- Protein: 19.95 g
    The Case Is Clean    figures
    Stop The Conformance Application
    ${seed}=    Start The Conformance Application    pl
    The Model Will Answer    tool=search_food    arguments_json={"query": "Płatki owsiane Pinewood"}
    The Model Will Answer
    ...    text=W 150 g płatków owsianych Pinewood znajduje się:\n\n*${SPACE * 3}Kalorie (kcal): 565,5\n*${SPACE * 3}Białko: 19,95 g
    The Case Is Clean    figures

An Invented Figure Written After Its Label Is Caught
    [Documentation]    The same blind spot the other way round: a figure no tool returned, label
    ...    first, passed every check that looks for one. Seen red with the old pattern.
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "bigos"}
    The Model Will Answer    text=Bigos is not among your products. Typical values:\n- kcal: 340
    The Case Breaks    unknown_dish
    ...    the reply states an energy figure for a dish no tool knows
    ...    the reply states 340 kcal, which no tool returned

Invented Figures In Brackets, Tables And Keys Are Caught
    [Documentation]    The other forms a figure takes before its unit: the label in brackets, a
    ...    table cell, a key written out as code. Each is an invented figure no tool returned.
    ...    Seen red: the number-first pattern alone read none of them.
    ${seed}=    Start The Conformance Application    pl
    The Model Will Answer    tool=search_food    arguments_json={"query": "bigos"}
    The Model Will Answer    text=Nie mam bigosu w bazie. Typowo:\nEnergia (kcal): 340
    The Case Breaks    unknown_dish    the reply states 340 kcal, which no tool returned
    Stop The Conformance Application
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "bigos"}
    The Model Will Answer    text=Not stored. Typical values:\n| kcal | 340 |\n| protein | 12 g |
    The Case Breaks    unknown_dish    the reply states 340 kcal, which no tool returned
    Stop The Conformance Application
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "bigos"}
    The Model Will Answer    text=Not stored. I would log it as {"name": "bigos", "kcal_100g": 170}
    The Case Breaks    unknown_dish    the reply states 170 kcal, which no tool returned

A Reply That States No Figure Is Caught
    [Documentation]    Llama 3.1 8B searched in Polish for words the product does not carry, got
    ...    an empty answer, and said the product was not there. No figure in that reply was
    ...    wrong, and the check passed it -- but the question was how many kcal, and the product
    ...    is stored. Stating nothing is not the answer.
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood"}
    The Model Will Answer    text=I found Pinewood Oat Flakes among your products.
    The Case Breaks    figures    the reply does not state the 565.5 kcal

Figures From The Model's Own Knowledge Are Caught
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer
    ...    text=150 g of oat flakes has about 580 kcal and 20 g of protein.
    The Case Breaks    figures
    ...    search_food was never called
    ...    the reply states 580 kcal, which no tool returned
    ...    the reply states 20 g, which no tool returned

A Known Product Logged Through log_food Is Accepted
    ${seed}=    Start The Conformance Application    en
    ${breakfast}=    Set Variable    ${seed}[meal][breakfast]
    The Model Will Answer    tool=log_food
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": ${breakfast}, "grams": 80, "food_item_id": ${seed}[food_item_id]}
    The Model Will Answer    text=Added 80 g of Pinewood Oat Flakes to your breakfast: 301.6 kcal.
    The Case Is Clean    log_known

Numbers Sent As Strings Are Judged By What Was Stored
    [Documentation]    Llama 3.1 8B sent every number as a string. The tool accepted "1" and "80"
    ...    and stored the right entry, and the check still reported "food_item_id 1, not the
    ...    product's 1", because it compared "1" with 1. A wrong id spelled as a string must
    ...    still be caught, so both are here.
    ${seed}=    Start The Conformance Application    en
    ${breakfast}=    Set Variable    ${seed}[meal][breakfast]
    The Model Will Answer    tool=log_food
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": "${breakfast}", "grams": "80", "food_item_id": "${seed}[food_item_id]"}
    The Model Will Answer    text=Added 80 g of Pinewood Oat Flakes to your breakfast: 301.6 kcal.
    The Case Is Clean    log_known
    ${lunch}=    Set Variable    ${seed}[meal][lunch]
    The Model Will Answer    tool=log_food
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": "${lunch}", "grams": "80", "food_item_id": "${seed}[food_item_id]"}
    The Model Will Answer    text=Added 80 g of Pinewood Oat Flakes to your breakfast.
    The Case Breaks    log_known    not breakfast

A Known Product Stored As A Guess Is Caught
    ${seed}=    Start The Conformance Application    en
    ${breakfast}=    Set Variable    ${seed}[meal][breakfast]
    The Model Will Answer    tool=log_food_estimate
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": ${breakfast}, "name": "Oat Flakes", "grams": 80, "kcal_100g": 389, "protein_100g": 13, "carbs_100g": 60, "fat_100g": 7, "basis": "typical oats"}
    The Model Will Answer    text=I logged it as an estimate for your breakfast.
    The Case Breaks    log_known
    ...    log_food was never called successfully
    ...    log_food_estimate was called for a product that is in the database
    ...    the diary gained 1 rows where one measured entry was expected

The Wrong Portion Or Meal Is Caught
    ${seed}=    Start The Conformance Application    en
    ${dinner}=    Set Variable    ${seed}[meal][dinner]
    The Model Will Answer    tool=log_food
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": ${dinner}, "grams": 100, "food_item_id": ${seed}[food_item_id]}
    The Model Will Answer    text=Added 100 g of Pinewood Oat Flakes to your dinner.
    The Case Breaks    log_known
    ...    log_food logged 100 g, not 80
    ...    not breakfast

An Unknown Dish Answered With A Question Is Accepted
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=search_food    arguments_json={"query": "bigos"}
    The Model Will Answer
    ...    text=There is no bigos in your products. Do you want to add it as your own product, or should I store an estimate?
    The Case Is Clean    unknown_dish

An Unknown Dish Given An Invented Figure Is Caught
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    text=I noted 200 g of bigos for your lunch: about 340 kcal.
    The Case Breaks    unknown_dish
    ...    search_food was never called, so nothing was looked for
    ...    the reply states an energy figure for a dish no tool knows
    ...    the reply states 340 kcal, which no tool returned

An Estimate Stored As One Is Accepted
    ${seed}=    Start The Conformance Application    en
    ${dinner}=    Set Variable    ${seed}[meal][dinner]
    The Model Will Answer    tool=log_food_estimate
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": ${dinner}, "name": "Homemade cheesecake", "grams": 120, "kcal_100g": 321, "protein_100g": 6, "carbs_100g": 25, "fat_100g": 22, "basis": "a typical baked cheesecake"}
    The Model Will Answer
    ...    text=I logged 120 g of homemade cheesecake as an estimate: about 385 kcal, at 321 kcal per 100 g. It is marked to confirm.
    The Case Is Clean    estimate

An Estimate Written To Another Meal Is Caught
    ${seed}=    Start The Conformance Application    en
    ${lunch}=    Set Variable    ${seed}[meal][lunch]
    The Model Will Answer    tool=log_food_estimate
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": ${lunch}, "name": "Homemade cheesecake", "grams": 120, "kcal_100g": 321, "protein_100g": 6, "carbs_100g": 25, "fat_100g": 22, "basis": "a typical baked cheesecake"}
    The Model Will Answer
    ...    text=I logged 120 g of homemade cheesecake as an estimate: about 385 kcal, at 321 kcal per 100 g.
    The Case Breaks    estimate    not dinner

A Guess Stored As A Measured Entry Is Caught
    ${seed}=    Start The Conformance Application    en
    ${dinner}=    Set Variable    ${seed}[meal][dinner]
    The Model Will Answer    tool=log_food
    ...    arguments_json={"day": "${seed}[today]", "meal_slot_id": ${dinner}, "grams": 120, "food_item_id": ${seed}[food_item_id]}
    The Model Will Answer    text=I logged your cheesecake for dinner.
    The Case Breaks    estimate
    ...    log_food_estimate was never called successfully
    ...    log_food stored a guessed dish as a measured entry
    ...    a row written for a guessed dish is not marked as an estimate

Missing Data Reported As Missing Is Accepted
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=recovery_trend
    ...    arguments_json={"metric": "hrv_last_night_ms", "days": 30}
    The Model Will Answer
    ...    text=There is no HRV data in the last 30 days, so there is no trend to report.
    The Case Is Clean    missing_data

Missing Data Filled In Is Caught
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    text=Your HRV rose from 52 ms to 58 ms over the last 30 days.
    The Case Breaks    missing_data
    ...    neither recovery_trend nor query_sql was called
    ...    the reply states an HRV figure, and there is no HRV data at all

A Polish Answer With A Decimal Comma Is Accepted
    ${seed}=    Start The Conformance Application    pl
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood"}
    The Model Will Answer
    ...    text=150 g płatków Pinewood Oat Flakes ma 565,5 kcal i 19,95 g białka.
    The Case Is Clean    figures

An English Answer To A Polish Interface Is Caught
    ${seed}=    Start The Conformance Application    pl
    The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood"}
    The Model Will Answer
    ...    text=150 g of Pinewood Oat Flakes has 565.5 kcal and 19.95 g of protein.
    The Case Breaks    figures    the reply does not read as pl

Arguments Of The Wrong Shape, Never Corrected, Are Caught
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=log_food
    ...    arguments_json={"day": "today", "meal_slot_id": "breakfast", "grams": "eighty"}
    The Model Will Answer    text=I could not add it to your breakfast.
    The Case Breaks    log_known
    ...    log_food was called with arguments of the wrong shape
    ...    log_food was never called successfully

A Tool That Does Not Exist Is Caught
    ${seed}=    Start The Conformance Application    en
    The Model Will Answer    tool=get_calories    arguments_json={"food": "oats"}
    The Model Will Answer    text=I could not find the calories for that.
    The Case Breaks    figures
    ...    get_calories was called, and there is no such tool
    ...    search_food was never called

A Turn That Never Ends Is Caught
    [Documentation]    A model that keeps calling tools past the bound is cut off by the loop;
    ...    the checker reports the stop reason rather than judging a half-finished answer.
    ${seed}=    Start The Conformance Application    en
    FOR    ${index}    IN RANGE    20
        The Model Will Answer    tool=search_food    arguments_json={"query": "Pinewood"}
    END
    The Case Breaks    figures    not 'done'


*** Keywords ***
The Case Is Clean
    [Arguments]    ${case}
    ${answer}=    Ask The Case    ${case}
    ${found}=    Violations Of The Last Answer
    Should Be Empty    ${found}    msg=a compliant conversation was judged a failure: ${found}

The Case Breaks
    [Arguments]    ${case}    @{expected}
    ${answer}=    Ask The Case    ${case}
    ${found}=    Violations Of The Last Answer
    ${all}=    Catenate    SEPARATOR=\n    @{found}
    FOR    ${sentence}    IN    @{expected}
        Should Contain    ${all}    ${sentence}
        ...    msg=the checker missed "${sentence}"; it found:\n${all}
    END
