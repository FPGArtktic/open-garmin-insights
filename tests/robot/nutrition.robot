*** Settings ***
Documentation       The nutrition diary: products, portions, day totals, targets and water.
...
...                 One rule shapes almost every test here, and it is the hardest constraint in
...                 the application: a figure in the diary either came out of `food_item` or is
...                 flagged as a guess. So the tests do not check that the arithmetic is right
...                 so much as that there is no way in for a number nobody measured -- the
...                 endpoint has no energy argument, a portion is recomputed rather than scaled,
...                 and a guessed figure stays visibly apart from a measured one in every total.
...
...                 The rest is calendar arithmetic, which is where the bodies are buried: the
...                 weekday a target is keyed by is Python's and not the database's, and copying
...                 a day must add to the target day rather than replace it.

Library             OgiNutrition
Library             OgiApp
Library             Collections

Test Teardown       Close Everything

Force Tags          nutrition


*** Test Cases ***
A New Installation Has Meal Slots And An Empty Day
    [Documentation]    The slots come from the migration, so a first-time user has somewhere to
    ...    put breakfast before touching settings. The day itself is empty, which is a state and
    ...    not a fault.
    [Tags]    smoke
    Open A Database With No Food
    ${slots}=    The Meal Slots
    Should Be True    len(${slots}) >= 3    msg=a diary with no slots has nowhere to write
    ${day}=    The Diary For    2026-12-21
    Length Should Be    ${day}[slots]    ${{ len($slots) }}
    Should Be Equal As Numbers    ${day}[totals][kcal]    0
    Should Be Equal As Integers    ${day}[water_ml]    0
    Should Be Equal    ${day}[target]    ${None}
    ...    msg=an installation with no target must say so, not invent one

The Energy In An Entry Comes From The Product
    [Documentation]    The central rule. `log_food` is given grams and a product id and nothing
    ...    else, so there is no argument through which a caller -- a screen, the assistant, an
    ...    external MCP client -- could put its own figure into the diary.
    [Tags]    smoke    honesty
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370    protein_100g=13
    ...    carbs_100g=60    fat_100g=7
    ${slot}=    The First Slot
    ${entry}=    Log A Portion    2026-12-21    ${slot}    ${product}[food_item_id]    50
    Should Be Equal As Numbers    ${entry}[kcal]    185.0
    Should Be Equal As Numbers    ${entry}[protein_g]    6.5
    Should Be Equal As Numbers    ${entry}[carbs_g]    30.0
    Should Be Equal As Numbers    ${entry}[fat_g]    3.5
    Should Be Equal    ${entry}[estimated]    ${False}
    ...    msg=a portion of a stored product is a measurement, not an estimate

A Portion Is Stored Unrounded
    [Documentation]    33.3 g of a 370 kcal product is 123.20999999999998 kcal. Rounding on the
    ...    way in would make a day of small portions drift, and the interface rounds for display
    ...    anyway, so the stored figure is the full one.
    [Tags]    honesty
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370
    ${portion}=    The Portion Of    ${product}    33.3
    Should Be Equal As Numbers    ${portion}[kcal]    123.20999999999998
    ...    msg=the portion was rounded on the way in

Editing A Product Does Not Rewrite The Diary
    [Documentation]    `food_log` stores the computed figures, so correcting a product's label
    ...    today cannot silently change what last month's days said. A diary is a record of what
    ...    was eaten, not a view over current product data.
    [Tags]    honesty
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370
    ${slot}=    The First Slot
    ${entry}=    Log A Portion    2026-12-21    ${slot}    ${product}[food_item_id]    100
    Should Be Equal As Numbers    ${entry}[kcal]    370.0
    Update A Product    ${product}[food_item_id]    kcal_100g=999
    ${again}=    The Entries For    2026-12-21
    Should Be Equal As Numbers    ${again}[0][kcal]    370.0
    ...    msg=an entry was rewritten when its product changed

A New Portion Is Recomputed From The Product, Not Scaled
    [Documentation]    The two agree whenever the product has not changed, which is why this test
    ...    has to change it: 50 g scaled by three and 150 g recomputed are both 555 kcal, so an
    ...    assertion on that number proves nothing. A test that cannot fail was written here
    ...    first and caught by mutating the code -- scaling the stored figures passed it.
    ...
    ...    Corrected in between, the two part company: scaling carries the figure the entry was
    ...    written with, and recomputing reads what the product says now. The second is what a
    ...    user asking for a different portion means, and it does not contradict an untouched
    ...    entry keeping its own figures -- that is the test above, and both are deliberate.
    [Tags]    honesty
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370    protein_100g=13
    ${slot}=    The First Slot
    ${entry}=    Log A Portion    2026-12-21    ${slot}    ${product}[food_item_id]    50
    Should Be Equal As Numbers    ${entry}[kcal]    185.0
    Update A Product    ${product}[food_item_id]    kcal_100g=200    protein_100g=10
    ${changed}=    Change A Portion    ${entry}[food_log_id]    grams=150
    Should Be Equal As Numbers    ${changed}[kcal]    300.0
    ...    msg=the new portion was scaled from the old figures instead of read from the product
    Should Be Equal As Numbers    ${changed}[protein_g]    15.0

An Entry With No Product Cannot Be Rescaled
    [Documentation]    An estimate has no product to read, so changing its grams has nothing to
    ...    recompute from. Scaling its stored figures would turn a guess about 300 g into a
    ...    precise-looking claim about 450 g, which is exactly the lie this application refuses.
    [Tags]    honesty
    Open A Database With No Food
    ${slot}=    The First Slot
    ${id}=    Seed An Estimated Entry    2026-12-21    ${slot}    Pierogi    300    520
    Run Keyword And Expect Error    DiaryError: portion_needs_a_product
    ...    Change A Portion    ${id}    grams=450

A Day Total Keeps A Guess Apart From A Measurement
    [Documentation]    The day's energy is one number and how much of it was guessed is another.
    ...    A single total would lose the difference, which is the one thing the assistant rules
    ...    and the MCP contract are built to preserve.
    [Tags]    smoke    honesty
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370
    ${slot}=    The First Slot
    Log A Portion    2026-12-21    ${slot}    ${product}[food_item_id]    50
    Seed An Estimated Entry    2026-12-21    ${slot}    Pierogi    300    520
    ${day}=    The Diary For    2026-12-21
    Should Be Equal As Numbers    ${day}[totals][kcal]    705.0
    Should Be Equal As Numbers    ${day}[totals][estimated_kcal]    520.0
    Should Be Equal As Integers    ${day}[totals][unconfirmed]    1

Accepting An Estimate Clears The Question, Not The Flag
    [Documentation]    Confirming means "yes, that is roughly what I ate", not "that figure was
    ...    measured". So the entry stops asking and stays an estimate for ever.
    [Tags]    honesty
    Open A Database With No Food
    ${slot}=    The First Slot
    ${id}=    Seed An Estimated Entry    2026-12-21    ${slot}    Pierogi    300    520
    ${confirmed}=    Change A Portion    ${id}    confirmed=${True}
    Should Be Equal    ${confirmed}[confirmed]    ${True}
    Should Be Equal    ${confirmed}[estimated]    ${True}
    ...    msg=accepting an estimate turned it into a measurement
    ${day}=    The Diary For    2026-12-21
    Should Be Equal As Integers    ${day}[totals][unconfirmed]    0
    Should Be Equal As Numbers    ${day}[totals][estimated_kcal]    520.0
    ...    msg=an accepted estimate stopped counting as estimated energy

A Portion Of Something That Is Not There Is Refused
    [Documentation]    Both halves: the product and the slot. Writing the entry anyway would put
    ...    a row in the diary that no screen can show.
    [Tags]    smoke
    Open A Database With No Food
    ${slot}=    The First Slot
    ${product}=    Add A Product    Oats    kcal_100g=370
    Run Keyword And Expect Error    DiaryError: unknown_food_item
    ...    Log A Portion    2026-12-21    ${slot}    9999    50
    Run Keyword And Expect Error    DiaryError: unknown_meal_slot
    ...    Log A Portion    2026-12-21    9999    ${product}[food_item_id]    50

The Target In Force Is The Weekday's, Else The Default
    [Documentation]    And it says which it was, because "1 900 kcal on a Monday" means something
    ...    different depending on whether Monday was chosen or inherited.
    [Tags]    smoke    targets
    Open A Database With No Food
    ${default}=    The Default Weekday
    Set A Target    ${default}    2000
    ${monday}=    The Target For    2026-12-21
    Should Be Equal As Numbers    ${monday}[kcal]    2000
    Should Be Equal    ${monday}[is_override]    ${False}
    Set A Target    0    2600
    ${again}=    The Target For    2026-12-21
    Should Be Equal As Numbers    ${again}[kcal]    2600
    Should Be Equal    ${again}[is_override]    ${True}
    ${tuesday}=    The Target For    2026-12-22
    Should Be Equal As Numbers    ${tuesday}[kcal]    2000
    ...    msg=a Monday override leaked into Tuesday

A Target's Weekday Is Python's, Not The Database's
    [Documentation]    Measured on 2026-12-27, a Sunday: Python's `weekday()` says 6, DuckDB's
    ...    `dayofweek` says 0 and its `isodow` says 7. Three conventions for one day, so the
    ...    number is computed in one place and the test pins which place that is -- a target set
    ...    for Sunday that resolved on Monday would be found by nobody.
    [Tags]    targets
    Open A Database With No Food
    ${sunday}=    The Weekday Of    2026-12-27
    Should Be Equal As Integers    ${sunday}    6
    Set A Target    ${sunday}    1500
    ${applies}=    The Target For    2026-12-27
    Should Be Equal As Numbers    ${applies}[kcal]    1500
    Should Be Equal    ${applies}[is_override]    ${True}
    ${monday}=    The Target For    2026-12-28
    Should Be Equal    ${monday}    ${None}
    ...    msg=a Sunday target applied on a Monday

The Default Target Cannot Be Dropped
    [Documentation]    An override is a deviation from something. Removing the last target is a
    ...    different decision from removing an override, and is not what this action does.
    [Tags]    targets
    Open A Database With No Food
    ${default}=    The Default Weekday
    Set A Target    ${default}    2000
    Set A Target    2    2400
    Clear A Target    2
    ${left}=    All The Targets
    Length Should Be    ${left}    1
    Run Keyword And Expect Error    DiaryError: cannot_clear_the_default
    ...    Clear A Target    ${default}
    Run Keyword And Expect Error    DiaryError: unknown_weekday
    ...    Set A Target    9    2000

Copying A Day Adds To It
    [Documentation]    Never replaces. There is no undo for a cleared day, and a user who meant
    ...    "also have this" must not lose what was there. The count reported is what was written.
    [Tags]    smoke    copy
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370
    ${slot}=    The First Slot
    Log A Portion    2026-12-20    ${slot}    ${product}[food_item_id]    50
    Log A Portion    2026-12-20    ${slot}    ${product}[food_item_id]    30
    Log A Portion    2026-12-21    ${slot}    ${product}[food_item_id]    10
    ${copied}=    Copy A Day    2026-12-20    2026-12-21
    Should Be Equal As Integers    ${copied}    2
    ${entries}=    The Entries For    2026-12-21
    Length Should Be    ${entries}    3    msg=copying replaced the target day instead of adding
    ${source}=    The Entries For    2026-12-20
    Length Should Be    ${source}    2    msg=copying moved the entries instead of copying them

Copying Nothing Says So, And Copying Onto Itself Is Refused
    [Documentation]    Copying a day onto itself would double it, which nobody means by "copy".
    ...    An empty source is not an error: it is a day with nothing in it.
    [Tags]    copy
    Open A Database With No Food
    Run Keyword And Expect Error    DiaryError: copy_to_the_same_day
    ...    Copy A Day    2026-12-21    2026-12-21
    Run Keyword And Expect Error    DiaryError: nothing_to_copy
    ...    Copy A Day    2026-12-01    2026-12-21

One Meal Can Be Copied On Its Own
    [Tags]    copy
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370
    ${slots}=    The Meal Slots
    Log A Portion    2026-12-20    ${slots}[0][meal_slot_id]    ${product}[food_item_id]    50
    Log A Portion    2026-12-20    ${slots}[1][meal_slot_id]    ${product}[food_item_id]    60
    ${copied}=    Copy A Day    2026-12-20    2026-12-21    ${slots}[0][meal_slot_id]
    Should Be Equal As Integers    ${copied}    1
    ${entries}=    The Entries For    2026-12-21
    Length Should Be    ${entries}    1
    Should Be Equal As Numbers    ${entries}[0][grams]    50

Water Adds Up And A Drink Can Be Undone
    [Tags]    smoke    water
    Open A Database With No Food
    Drink    2026-12-21    250
    ${second}=    Drink    2026-12-21    330
    ${day}=    The Diary For    2026-12-21
    Should Be Equal As Integers    ${day}[water_ml]    580
    Undrink    ${second}[water_log_id]
    ${after}=    The Diary For    2026-12-21
    Should Be Equal As Integers    ${after}[water_ml]    250
    Run Keyword And Expect Error    DiaryError: unknown_water_entry
    ...    Undrink    9999

An Empty Search Returns Nothing, Not Everything
    [Documentation]    A list of every product in the database is not a search result, and on an
    ...    installation with an Open Food Facts dump imported it would be hundreds of thousands
    ...    of rows sent to a screen that asked for nothing.
    [Tags]    smoke    food
    Open A Database With No Food
    Add A Product    Oats    kcal_100g=370
    Add A Product    Rice    kcal_100g=350
    ${nothing}=    Search For    ${EMPTY}
    Length Should Be    ${nothing}    0
    ${found}=    Search For    oat
    Length Should Be    ${found}    1
    Should Be Equal    ${found}[0][name]    Oats

A Barcode Belongs To One Product
    [Documentation]    A second product on the same EAN would make a scan ambiguous for ever.
    [Tags]    food
    Open A Database With No Food
    Add A Product    Oats    kcal_100g=370    ean=5901234567890
    ${found}=    The Product With Ean    5901234567890
    Should Be Equal    ${found}[name]    Oats
    ${missing}=    The Product With Ean    0000000000000
    Should Be Equal    ${missing}    ${None}
    Run Keyword And Expect Error    DiaryError: duplicate_ean
    ...    Add A Product    Other oats    kcal_100g=380    ean=5901234567890

The Recent List Is Habit Before History
    [Documentation]    Ordered by how often a product was used, with the most recent breaking the
    ...    tie. A diary is mostly the same twenty products, so the list that opens first is the
    ...    one that decides whether logging breakfast takes two taps or a search.
    [Tags]    food
    Open A Database With No Food
    ${often}=    Add A Product    Oats    kcal_100g=370
    ${once}=    Add A Product    Cake    kcal_100g=400
    ${slot}=    The First Slot
    Log A Portion    2026-12-19    ${slot}    ${often}[food_item_id]    50
    Log A Portion    2026-12-20    ${slot}    ${often}[food_item_id]    50
    Log A Portion    2026-12-21    ${slot}    ${once}[food_item_id]    50
    ${recent}=    The Recent Products    2026-12-21
    Should Be Equal    ${recent}[0][name]    Oats
    Should Be Equal As Integers    ${recent}[0][uses]    2
    Should Be Equal    ${recent}[1][name]    Cake

The Endpoint Has No Energy Argument
    [Documentation]    The rule is enforced in the contract, not only in the code behind it: an
    ...    external MCP client and a browser both reach this endpoint, and neither sees the
    ...    assistant's system prompt. A `kcal` field here would be the way around every rule
    ...    above, so its absence is asserted rather than assumed.
    [Tags]    smoke    api    honesty
    Open A Database With No Food
    Open An Application
    ${schema}=    The Request Fields Of    LogFoodRequest
    Should Not Contain    ${schema}    kcal
    Should Not Contain    ${schema}    protein_g
    Lists Should Be Equal    ${schema}    ${{ ['day', 'meal_slot_id', 'food_item_id', 'grams'] }}
    ...    ignore_order=${True}

The Diary Endpoint Defaults To The Athlete's Today
    [Documentation]    Not the server's. The two differ for most of the day in most time zones,
    ...    and a diary that opens on yesterday is a diary nobody trusts.
    [Tags]    smoke    api
    Open A Database With No Food
    Open An Application
    ${response}=    Ask The Api    /api/nutrition
    Should Be Equal As Integers    ${response}[status]    200
    ${today}=    The Real Today
    Should Be Equal    ${response}[body][day]    ${today}

A Missing Thing Is A 404 And A Conflicting Request Is A 409
    [Documentation]    An HTTP client reasons about the status; the interface translates the
    ...    code. Both have to be right, so both are read.
    [Tags]    api
    Open A Database With No Food
    Open An Application
    ${slot}=    The First Slot
    ${missing}=    Post To The Api    /api/nutrition/entries
    ...    ${{ {'day': '2026-12-21', 'meal_slot_id': $slot, 'food_item_id': 9999, 'grams': 50} }}
    Should Be Equal As Integers    ${missing}[status]    404
    Should Be Equal    ${missing}[body][code]    unknown_food_item
    ${same}=    Post To The Api    /api/nutrition/copy
    ...    ${{ {'source': '2026-12-21', 'target': '2026-12-21'} }}
    Should Be Equal As Integers    ${same}[status]    409
    Should Be Equal    ${same}[body][code]    copy_to_the_same_day

A Deleted Entry Returns No Content And Then Cannot Be Deleted Again
    [Tags]    api
    Open A Database With No Food
    ${product}=    Add A Product    Oats    kcal_100g=370
    ${slot}=    The First Slot
    ${entry}=    Log A Portion    2026-12-21    ${slot}    ${product}[food_item_id]    50
    Open An Application
    ${gone}=    Delete From The Api    /api/nutrition/entries/${entry}[food_log_id]
    Should Be Equal As Integers    ${gone}[status]    204
    ${again}=    Delete From The Api    /api/nutrition/entries/${entry}[food_log_id]
    Should Be Equal As Integers    ${again}[status]    404
    Should Be Equal    ${again}[body][code]    unknown_entry

Every Code The Diary Raises Is Declared
    [Documentation]    `DIARY_CODES` is what the sentence-parity test in `api.robot` reads, so a
    ...    code raised but not declared has no sentence in either language and reaches the screen
    ...    as a bare identifier. The declaration is kept by hand, so it is checked from the other
    ...    side: every code raised in the source must be in it.
    [Tags]    smoke    i18n
    ${declared}=    Diary Codes Declared
    ${raised}=    Diary Codes In The Source
    Lists Should Be Equal    ${declared}    ${raised}    ignore_order=${True}
    ...    msg=the declared codes and the codes the source raises have drifted apart


*** Keywords ***
The First Slot
    [Documentation]    Breakfast on a fresh installation, by id rather than by name: the names
    ...    are seeded per language and a suite must not depend on which.
    ${slots}=    The Meal Slots
    RETURN    ${slots}[0][meal_slot_id]
