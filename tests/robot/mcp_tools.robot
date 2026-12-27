*** Settings ***
Documentation       The MCP tools, called through the protocol the way an external client calls them.
...
...                 The rules that matter most are in the tool contracts, because a client such as
...                 Claude Desktop never sees the built-in assistant's prompt: ``log_food`` has no
...                 energy argument at all, a guess can only enter through ``log_food_estimate``
...                 and is stored as one, and no tool hands a model a GPS position. The other
...                 half is that a tool and the screen give the same number, which holds because
...                 both call one function; a test compares the two answers anyway.

Library             OgiMcp
Library             Collections

Test Setup          Start The Mcp Application
Test Teardown       Stop The Mcp Application

Force Tags          mcp    mcp-tools


*** Variables ***
@{TOOLS}            list_activities    activity_detail    activity_range    strength_sets    pool_lengths
...                 session_types
...                 progress_trend    weekly_load    recovery_trend
...                 weight_trend    daily_balance    nutrition_day    search_food    lookup_ean
...                 log_food    log_food_estimate    log_weight    log_water    query_sql
# Words that name a food figure. `fat` alone is not one: `body_fat_pct` is a body measurement.
@{ENERGY_WORDS}     kcal    energy    protein    carbs    fat_g    fat_100g    macro


*** Test Cases ***
The Server Offers Exactly The Tools Of The Contract
    [Documentation]    One tool named in the brief is not offered: ``save_training_plan``, which
    ...    has no table and no screen and was decided on 2026-12-27 not to be built.
    ...    A tool offered with nothing behind it would answer with something nobody
    ...    computed. ``query_sql`` has a suite of its own.
    [Tags]    smoke
    ${schemas}=    Tool Schemas
    ${names}=    Get Dictionary Keys    ${schemas}
    Lists Should Be Equal    ${names}    ${TOOLS}    ignore_order=${True}

Every Tool Says Whether It Writes And Whether It Reaches Outside
    [Documentation]    A client may run a read-only, closed-world tool without asking, so the
    ...    hints have to be true. ``lookup_ean`` stores the product it finds and, online,
    ...    asks Open Food Facts: it is neither read-only nor closed.
    ${annotations}=    Tool Annotations
    FOR    ${name}    IN    @{TOOLS}
        ${writes}=    Evaluate    $name.startswith("log_") or $name == "lookup_ean"
        ${outside}=    Evaluate    $name == "lookup_ean"
        Should Be Equal    ${annotations}[${name}][readOnlyHint]    ${{ not $writes }}    msg=${name}
        Should Be Equal    ${annotations}[${name}][openWorldHint]    ${outside}    msg=${name}
    END

log_food Has No Argument That Could Carry An Energy Or Macronutrient Figure
    [Documentation]    The rule is the schema itself, not a sentence in a prompt: a client that
    ...    never read the instructions still cannot hand the diary a number.
    [Tags]    smoke
    ${schemas}=    Tool Schemas
    ${arguments}=    Get Dictionary Keys    ${schemas}[log_food][properties]
    Lists Should Be Equal    ${arguments}
    ...    ${{ ["day", "food_item_id", "grams", "meal_slot_id", "recipe_id"] }}
    ...    ignore_order=${True}
    FOR    ${name}    IN    @{TOOLS}
        IF    $name == "log_food_estimate"    CONTINUE
        ${properties}=    Get From Dictionary    ${schemas}[${name}]    properties    default=${{ {} }}
        FOR    ${argument}    IN    @{properties}
            FOR    ${word}    IN    @{ENERGY_WORDS}
                Should Not Contain    ${argument}    ${word}    msg=${name}.${argument}
            END
        END
    END

log_food Takes The Energy From The Stored Product
    [Tags]    smoke
    ${product}=    A Product    kcal_100g=370
    ${slot}=    The First Meal Slot
    ${today}=    The Athletes Today
    ${answer}=    Call Tool    log_food    day=${today}    meal_slot_id=${slot}
    ...    food_item_id=${product}    grams=50
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    Should Be Equal As Numbers    ${answer}[structured][kcal]    185
    Should Not Be True    ${answer}[structured][estimated]
    Should Be True    ${answer}[structured][confirmed]

log_food Takes A Product Or A Recipe, Never Both And Never Neither
    ${product}=    A Product
    ${slot}=    The First Meal Slot
    ${today}=    The Athletes Today
    ${both}=    Call Tool    log_food    day=${today}    meal_slot_id=${slot}
    ...    food_item_id=${product}    recipe_id=1    grams=50
    Should Be True    ${both}[is_error]
    Should Contain    ${both}[text]    give_a_product_or_a_recipe
    ${neither}=    Call Tool    log_food    day=${today}    meal_slot_id=${slot}    grams=50
    Should Be True    ${neither}[is_error]
    ${recipe}=    Call Tool    log_food    day=${today}    meal_slot_id=${slot}
    ...    recipe_id=1    grams=100
    Should Not Be True    ${recipe}[is_error]    msg=${recipe}[text]
    Should Not Be True    ${recipe}[structured][estimated]

A Guess Enters Only As An Estimate, Unconfirmed, With Its Basis
    [Tags]    smoke
    ${slot}=    The First Meal Slot
    ${today}=    The Athletes Today
    ${answer}=    Call Tool    log_food_estimate    day=${today}    meal_slot_id=${slot}
    ...    name=Pierogi with cheese    grams=300    kcal_100g=200    protein_100g=7
    ...    carbs_100g=30    fat_100g=6    basis=Described as a plate of about ten pierogi
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    ${entry}=    The Entry    ${answer}[structured][food_log_id]
    Should Be Equal As Numbers    ${entry}[kcal]    600
    Should Be Equal As Numbers    ${entry}[protein_g]    21
    Should Be True    ${entry}[estimated]
    Should Not Be True    ${entry}[confirmed]
    Should Be Equal    ${entry}[estimate_basis]    Described as a plate of about ten pierogi
    ${day}=    Call Tool    nutrition_day    day=${today}
    Should Be Equal As Numbers    ${day}[structured][totals][estimated_kcal]    600

A Guess That Food Cannot Hold Is Refused Rather Than Stored
    ${slot}=    The First Meal Slot
    ${today}=    The Athletes Today
    ${dense}=    Call Tool    log_food_estimate    day=${today}    meal_slot_id=${slot}
    ...    name=Something    grams=100    kcal_100g=950    protein_100g=0
    ...    carbs_100g=0    fat_100g=0    basis=a guess
    Should Be True    ${dense}[is_error]
    ${crowded}=    Call Tool    log_food_estimate    day=${today}    meal_slot_id=${slot}
    ...    name=Something    grams=100    kcal_100g=400    protein_100g=60
    ...    carbs_100g=50    fat_100g=0    basis=a guess
    Should Be True    ${crowded}[is_error]
    Should Contain    ${crowded}[text]    estimate_out_of_range
    ${blank}=    Call Tool    log_food_estimate    day=${today}    meal_slot_id=${slot}
    ...    name=Something    grams=100    kcal_100g=100    protein_100g=1
    ...    carbs_100g=1    fat_100g=1    basis=${SPACE * 4}
    Should Be True    ${blank}[is_error]
    ${day}=    Call Tool    nutrition_day    day=${today}
    Should Be Equal As Numbers    ${day}[structured][totals][estimated_kcal]    0

No Tool Hands A Model A Position
    [Documentation]    With the Claude backend a tool result leaves the computer, and a route
    ...    starts and ends at the athlete's door far more often than not. The seeded activity
    ...    has recorded coordinates; none of them, and no key naming one, may appear.
    [Tags]    smoke    privacy
    ${positions}=    The Seeded Positions
    Should Not Be Empty    ${positions}
    ${detail}=    Call Tool    activity_detail    activity_id=a-1
    ${listed}=    Call Tool    list_activities
    ${weeks}=    Call Tool    weekly_load    weeks=53
    ${types}=    Call Tool    session_types
    ${stretch}=    Call Tool    activity_range    activity_id=a-1    start_s=${0}    end_s=${4}
    FOR    ${answer}    IN    ${detail}    ${listed}    ${weeks}    ${types}    ${stretch}
        Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
        Should Not Contain    ${answer}[text]    latitude
        Should Not Contain    ${answer}[text]    longitude
        FOR    ${value}    IN    @{positions}
            Should Not Contain    ${answer}[text]    ${value}
        END
    END
    Should Be True    ${detail}[structured][has_route]
    Length Should Be    ${detail}[structured][laps]    1

An Unknown Activity Is An Error The Model Can Read
    ${answer}=    Call Tool    activity_detail    activity_id=nothing-here
    Should Be True    ${answer}[is_error]
    Should Contain    ${answer}[text]    unknown_activity

weekly_load Lists Every Week And Sums Each Sport, And Nothing Else
    ${today}=    The Athletes Today
    Add An Activity    w-1    ${today}    running    1800    5000
    Add An Activity    w-2    ${today}    running    2400    7000
    Add An Activity    w-3    ${today}    cycling    3600    30000
    ${answer}=    Call Tool    weekly_load    weeks=4
    ${weeks}=    Set Variable    ${answer}[structured][weeks]
    Length Should Be    ${weeks}    4
    ${current}=    Set Variable    ${weeks}[3]
    Should Not Be True    ${current}[complete]
    Should Be Equal As Integers    ${current}[activities]    3
    Should Be Equal As Numbers    ${current}[distance_m]    42000
    ${running}=    Evaluate    [s for s in $current["sports"] if s["sport"] == "running"][0]
    Should Be Equal As Integers    ${running}[activities]    2
    Should Be Equal As Numbers    ${running}[duration_s]    4200
    Should Be Equal As Integers    ${weeks}[0][activities]    0
    Should Not Contain    ${answer}[text]    score

A Week Runs From Monday To Sunday
    [Documentation]    The Sunday before this week's Monday belongs to the week before, by the
    ...    athlete's own calendar date, whatever day of the week the test runs on.
    ${monday}=    The Monday Of This Week
    ${sunday}=    Evaluate    (datetime.date.fromisoformat($monday) - datetime.timedelta(days=1)).isoformat()
    # A sport nothing else in the seed uses, so the sums below are these two sessions alone.
    Add An Activity    m-1    ${monday}    rowing    1800    5000
    Add An Activity    s-1    ${sunday}    rowing    3600    12000
    ${answer}=    Call Tool    weekly_load    weeks=2
    ${weeks}=    Set Variable    ${answer}[structured][weeks]
    Should Be Equal    ${weeks}[1][week_start]    ${monday}
    Should Be Equal    ${weeks}[0][week_end]    ${sunday}
    Should Be True    ${weeks}[0][complete]
    ${this}=    Evaluate    [s for s in $weeks[1]["sports"] if s["sport"] == "rowing"]
    ${last}=    Evaluate    [s for s in $weeks[0]["sports"] if s["sport"] == "rowing"]
    Should Be Equal As Numbers    ${this}[0][distance_m]    5000
    Should Be Equal As Numbers    ${last}[0][distance_m]    12000

A Tool And The Screen Give The Same Numbers
    ${today}=    The Athletes Today
    ${tool}=    Call Tool    daily_balance    days=7
    ${screen}=    Get Json    /api/balance?days=7
    Should Be Equal    ${tool}[structured][days]    ${screen}[days]
    Should Be Equal    ${tool}[structured][summary]    ${screen}[summary]
    ${listed}=    Call Tool    list_activities    limit=5
    ${page}=    Get Json    /api/activities?limit=5
    Should Be Equal    ${listed}[structured][items]    ${page}[items]
    ${weight}=    Call Tool    weight_trend    days=30
    ${screen_weight}=    Get Json    /api/weight?days=30
    Should Be Equal    ${weight}[structured]    ${screen_weight}[trend]

activity_range Gives The Screen's Answer For A Stretch
    [Documentation]    A stretch read through the tool and selected on the activity's charts is
    ...    one function's answer, so an assistant and the screen can never disagree about it.
    ...    The seeded run has three records, at 0, 1 and 4 s.
    [Tags]    smoke    selection
    ${tool}=    Call Tool    activity_range    activity_id=a-1    start_s=${0}    end_s=${4}
    ${screen}=    Get Json    /api/activities/a-1/range?start_s=0&end_s=4
    Should Not Be True    ${tool}[is_error]    msg=${tool}[text]
    Should Be Equal    ${tool}[structured]    ${screen}
    Should Be Equal As Integers    ${tool}[structured][record_count]    3
    ${short}=    Call Tool    activity_range    activity_id=a-1    start_s=${2}    end_s=${3}
    Should Be Equal As Integers    ${short}[structured][record_count]    0
    Should Be Equal    ${short}[structured][avg_hr_bpm]    ${None}
    ${unknown}=    Call Tool    activity_range    activity_id=nothing-here    start_s=${0}    end_s=${4}
    Should Be True    ${unknown}[is_error]
    Should Contain    ${unknown}[text]    unknown_activity
    ${negative}=    Call Tool    activity_range    activity_id=a-1    start_s=${-5}    end_s=${4}
    Should Be True    ${negative}[is_error]    msg=a negative start was accepted

strength_sets And pool_lengths Give The Screen's Answer
    [Documentation]    The seeded activity carries one set, named and loaded by the athlete, and
    ...    one length. The tools and the activity screen read one function, and say the same.
    [Tags]    smoke    sets-and-lengths
    ${tool}=    Call Tool    strength_sets    activity_id=a-1
    ${screen}=    Get Json    /api/activities/a-1/sets
    Should Not Be True    ${tool}[is_error]    msg=${tool}[text]
    Should Be Equal    ${tool}[structured][summary]    ${screen}[summary]
    Should Be Equal    ${tool}[structured][sets]    ${screen}[sets]
    Should Be Equal    ${tool}[structured][sets][0][exercise_label]    Przysiad "ze sztangą"
    Should Be Equal    ${tool}[structured][sets][0][load_source]    athlete
    ${tool}=    Call Tool    pool_lengths    activity_id=a-1
    ${screen}=    Get Json    /api/activities/a-1/lengths
    Should Not Be True    ${tool}[is_error]    msg=${tool}[text]
    Should Be Equal    ${tool}[structured][summary]    ${screen}[summary]
    Should Be Equal    ${tool}[structured][lengths]    ${screen}[lengths]
    Should Be Equal As Numbers    ${tool}[structured][pool_length_m]    22.86
    ${unknown}=    Call Tool    strength_sets    activity_id=nothing-here
    Should Be True    ${unknown}[is_error]
    Should Contain    ${unknown}[text]    unknown_activity

session_types Gives The Screen's Answer, With The Athlete's Type Beside The Rules'
    [Documentation]    The seeded run carries the athlete's own type, ``long``. Reading the types
    ...    brings the rules' answer up to date first -- the seed is three samples long, so the
    ...    rules now say it is too short -- and the athlete's type still wins.
    [Tags]    smoke    classify
    ${tool}=    Call Tool    session_types
    ${screen}=    Get Json    /api/session-types
    Should Not Be True    ${tool}[is_error]    msg=${tool}[text]
    Should Be Equal    ${tool}[structured][items]    ${screen}[items]
    Should Be Equal    ${tool}[structured][counts]    ${screen}[counts]
    ${seeded}=    Set Variable    ${tool}[structured][items][0]
    Should Be Equal    ${seeded}[activity_id]    a-1
    Should Be Equal    ${seeded}[override_type]    long
    Should Be Equal    ${seeded}[session_type]    long
    Should Be Equal    ${seeded}[rules_type]    unclassified
    Should Be Equal    ${seeded}[rule]    too_short
    Should Be Equal As Integers    ${tool}[structured][window_days]    90
    ${detail}=    Call Tool    activity_detail    activity_id=a-1
    Should Be Equal    ${detail}[structured][session_type][session_type]    long
    Should Be Equal    ${detail}[structured][activity][session_type]    long

session_types Reads, And Cannot Change A Type
    [Documentation]    A model may describe a session; it never decides what it was. The type
    ...    argument is a filter, so asking for races finds none and leaves the seeded run as the
    ...    athlete set it.
    [Tags]    classify
    ${races}=    Call Tool    session_types    session_type=race
    Should Be Equal As Integers    ${races}[structured][total]    0
    Should Be Equal As Integers    ${races}[structured][counts][long]    1
    ${after}=    Call Tool    session_types
    Should Be Equal    ${after}[structured][items][0][session_type]    long
    ${refused}=    Call Tool    session_types    session_type=jogging
    Should Be True    ${refused}[is_error]
    Should Contain    ${refused}[text]    session_type_unknown

progress_trend Gives The Progress View's Answer, Basis And All
    [Documentation]    One function behind both. The seeded run is the athlete's own ``long``;
    ...    three samples are too few to measure, so it is listed with its reason rather than
    ...    dropped, and no series is invented around it.
    [Tags]    progress
    ${tool}=    Call Tool    progress_trend    sport=running    session_type=long
    ${screen}=    Get Json    /api/progress?sport=running&session_type=long
    Should Not Be True    ${tool}[is_error]    msg=${tool}[text]
    Should Be Equal    ${tool}[structured]    ${screen}
    Should Be Equal    ${tool}[structured][metric]    efficiency
    Should Be Equal As Integers    ${tool}[structured][min_sessions]    7
    Should Be Equal    ${tool}[structured][excluded][0][activity_id]    a-1
    Should Be True    ${tool}[structured][excluded][0][overridden]

progress_trend Refuses What It Cannot Compare, With A Code
    [Tags]    progress
    FOR    ${arguments}    ${code}    IN
    ...    ${{ {"sport": "walking", "session_type": "easy"} }}    sport_not_typed
    ...    ${{ {"sport": "running", "session_type": "unclassified"} }}    session_type_not_comparable
    ...    ${{ {"sport": "running", "session_type": "easy", "metric": "race_time"} }}    metric_not_for_type
        ${refused}=    Call Tool    progress_trend    &{arguments}
        Should Be True    ${refused}[is_error]
        Should Contain    ${refused}[text]    ${code}
    END

recovery_trend Refuses A Metric It Does Not Know
    ${answer}=    Call Tool    recovery_trend    metric=happiness
    Should Be True    ${answer}[is_error]
    Should Contain    ${answer}[text]    unknown_metric

search_food Separates Products From Catalogue Candidates
    ${answer}=    Call Tool    search_food    query=mistrz
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    Length Should Be    ${answer}[structured][products]    1
    Dictionary Should Contain Key    ${answer}[structured]    catalogue
    Length Should Be    ${answer}[structured][near]    0    msg=a real match leaves no near one

search_food Offers A Product That Shares A Word As A Near Candidate, Not As A Product
    [Documentation]    A product found by some of the words, not all, belongs in `near`, labelled
    ...    as a candidate; in `products` it would read as a match. It still carries its id, so
    ...    only the label and the tool's description keep a model from logging it.
    ${answer}=    Call Tool    search_food    query=owsiane mistrzów
    Should Not Be True    ${answer}[is_error]    msg=${answer}[text]
    Length Should Be    ${answer}[structured][products]    0
    Length Should Be    ${answer}[structured][near]    1
    Should Be Equal    ${answer}[structured][near][0][matched_words]    ${{ ['mistrzów'] }}
    Should Be Equal As Integers    ${answer}[structured][near][0][food_item_id]    1

Offline, lookup_ean Answers From What Is Stored And Never Reaches The Service
    [Documentation]    The seeded product is found by its barcode without a request. A barcode
    ...    nobody stored is refused as offline rather than looked up.
    [Tags]    offline
    Start The Mcp Application    offline=${True}
    ${known}=    Call Tool    lookup_ean    ean=5901234123457
    Should Not Be True    ${known}[is_error]    msg=${known}[text]
    Should Be Equal    ${known}[structured][origin]    database
    ${unknown}=    Call Tool    lookup_ean    ean=4006381333931
    Should Be True    ${unknown}[is_error]
    Should Contain    ${unknown}[text]    off_is_offline

A Changed Setting Is Seen By The Very Next Tool Call
    [Documentation]    The settings object is replaced on every change, so a server that kept
    ...    an earlier one -- the one it was built with, or the first one a tool read --
    ...    would answer with the old setting for ever. UTC-11 and UTC+14 are 25 hours
    ...    apart, so "today" is a different date in each at every moment.
    ${status}=    Change The Time Zone    Pacific/Pago_Pago
    Should Be Equal As Integers    ${status}    200
    ${before}=    Call Tool    nutrition_day
    ${west}=    The Date In    Pacific/Pago_Pago
    Should Be Equal    ${before}[structured][day]    ${west}
    ${status}=    Change The Time Zone    Pacific/Kiritimati
    Should Be Equal As Integers    ${status}    200
    ${after}=    Call Tool    nutrition_day
    ${east}=    The Date In    Pacific/Kiritimati
    Should Be Equal    ${after}[structured][day]    ${east}
    Should Not Be Equal    ${after}[structured][day]    ${before}[structured][day]

Switching Offline Is Seen By The Very Next Tool Call
    [Documentation]    The settings object is replaced on every change, so a server that kept
    ...    the one it was built with would go on looking barcodes up after offline was on.
    [Tags]    offline
    ${status}=    Switch Offline Mode    ${True}
    Should Be Equal As Integers    ${status}    200
    ${unknown}=    Call Tool    lookup_ean    ean=4006381333931
    Should Be True    ${unknown}[is_error]
    Should Contain    ${unknown}[text]    off_is_offline

The Writes Land Where The Screens Read Them
    ${today}=    The Athletes Today
    ${water}=    Call Tool    log_water    day=${today}    ml=330
    Should Not Be True    ${water}[is_error]    msg=${water}[text]
    ${weight}=    Call Tool    log_weight    day=${today}    kg=78.2
    Should Not Be True    ${weight}[is_error]    msg=${weight}[text]
    ${diary}=    Get Json    /api/nutrition?day=${today}
    Should Be Equal As Integers    ${diary}[water_ml]    330
    ${log}=    Get Json    /api/weight?days=7
    ${days}=    Evaluate    [entry["day"] for entry in $log["entries"]]
    Should Contain    ${days}    ${today}
    ${future}=    Call Tool    log_weight    day=2999-01-01    kg=78
    Should Be True    ${future}[is_error]
