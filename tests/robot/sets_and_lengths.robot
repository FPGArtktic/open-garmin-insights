*** Settings ***
Documentation       A gym session's sets and a pool session's lengths (ADR 0010).
...
...                 What the file says is stored as it said it; what the athlete says is stored
...                 beside it and survives every re-import; a load the watch did not record is no
...                 load, never zero; an impossible recording is flagged with its reason rather
...                 than averaged in silence; and an idle length is rest, never part of a pace.
...
...                 The files are synthetic, modelled on the measured ones in `fit_fixtures`:
...                 a set of 20 reps in 3.471 s, one left running for 8 392 s, one set carrying
...                 40 kg, freestyle lengths of about 20 strokes beside one of 9 and one of 40,
...                 and an idle length of 714.6 s.

Library             OgiSetsAndLengths
Library             Collections

Test Setup          Open A Database For Sets And Lengths
Test Teardown       Close The Database For Sets And Lengths

Force Tags          sets-and-lengths


*** Test Cases ***
A Strength File Keeps Every Set As The Watch Wrote It
    [Documentation]    Active and rest sets alike, in order, with the reps, the seconds and the
    ...    watch's `category` array verbatim, gaps and `unknown` included.
    [Tags]    smoke    fit
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    Should Be Equal    ${outcome}[result]    imported
    ${sets}=    Stored Sets    ${outcome}[activity_id]
    Length Should Be    ${sets}    7
    Should Be Equal    ${sets}[0][set_type]    active
    Should Be Equal    ${sets}[1][set_type]    rest
    Should Be Equal As Integers    ${sets}[0][repetitions]    20
    Should Be Equal As Numbers    ${sets}[0][duration_s]    3.471
    ${category}=    Create List    unknown    curl    bench_press
    Lists Should Be Equal    ${sets}[0][watch_category]    ${category}
    ${subtype}=    Create List    ${2}    ${None}    ${None}
    Lists Should Be Equal    ${sets}[0][watch_category_subtype]    ${subtype}
    Should Be Equal    ${sets}[1][watch_category]    ${None}
    ${activity}=    Stored Activity    ${outcome}[activity_id]
    Should Be Equal    ${activity}[sub_sport]    strength_training
    Should Be Equal As Integers    ${activity}[total_reps]    50

A Load Of Zero Or No Load Is Stored As No Load, And A Real One As Given
    [Documentation]    `weight` 0.0 is what every measured set carried, because nobody told the
    ...    watch a load. Stored as 0 it would make a volume of nothing lifted look measured.
    [Tags]    smoke    fit
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${sets}=    Stored Sets    ${outcome}[activity_id]
    Should Be Equal    ${sets}[0][weight_kg]    ${None}    msg=a 0.0 weight was stored as a load
    Should Be Equal    ${sets}[6][weight_kg]    ${None}    msg=an absent weight became a load
    Should Be Equal As Numbers    ${sets}[4][weight_kg]    40.0
    Should Be Equal    ${sets}[4][exercise_label]    ${None}
    Should Be Equal    ${sets}[4][load_kg]    ${None}

Two Sets That Share A Number Are Both Kept, In The File's Order
    [Documentation]    Laps that share a number fail the import; sets would not, because a row
    ...    already there is ignored, so the second would vanish without a word. Seen red:
    ...    without the renumbering, two sets of three are stored.
    [Tags]    fit
    Build A Strength File Whose Sets Share A Number
    ${outcome}=    Import The File    clash.fit
    Should Be Equal    ${outcome}[result]    imported
    ${sets}=    Stored Sets    ${outcome}[activity_id]
    Length Should Be    ${sets}    3
    Should Be Equal As Integers    ${sets}[2][set_index]    2
    Should Be Equal As Integers    ${sets}[2][repetitions]    12

A Pool File Keeps Every Length And Computes SWOLF For The Active Ones
    [Documentation]    SWOLF is the length's seconds plus its strokes, computed at import rather
    ...    than trusted from the session. An idle length is rest and has none.
    [Tags]    smoke    fit
    Build A Pool File
    ${outcome}=    Import The File    pool.fit
    ${lengths}=    Stored Lengths    ${outcome}[activity_id]
    Length Should Be    ${lengths}    8
    Should Be Equal As Numbers    ${lengths}[0][swolf]    60.0
    Should Be Equal As Numbers    ${lengths}[4][swolf]    26.1
    Should Be Equal    ${lengths}[2][length_type]    idle
    Should Be Equal    ${lengths}[2][swolf]    ${None}
    Should Be Equal As Numbers    ${lengths}[2][duration_s]    714.6
    Should Be Equal    ${lengths}[6][swim_stroke]    breaststroke
    ${activity}=    Stored Activity    ${outcome}[activity_id]
    Should Be Equal As Numbers    ${activity}[pool_length_m]    25.0
    Should Be Equal    ${activity}[pool_length_unit]    metric
    Should Be Equal As Integers    ${activity}[num_lengths]    10

A Yard Pool Is Stored In Metres And Keeps The Unit It Was Built In
    [Documentation]    A 25-yard pool is 22.86 m. The unit is kept because a pool length is a
    ...    property of the pool, not of the display setting.
    [Tags]    fit
    Build A Pool File    pool_length_m=22.86    pool_length_unit=statute
    ${outcome}=    Import The File    pool.fit
    ${activity}=    Stored Activity    ${outcome}[activity_id]
    Should Be Equal As Numbers    ${activity}[pool_length_m]    22.86
    Should Be Equal    ${activity}[pool_length_unit]    statute
    ${answer}=    Pool Lengths Of    ${outcome}[activity_id]
    Should Be Equal As Numbers    ${answer}[summary][distance_m]    160.02

Storing A File Again Never Touches What The Athlete Said
    [Documentation]    The athlete's label, load and exclusion exist nowhere else, so the path
    ...    that replaces laps and records on a re-import must leave them alone. Seen red: with
    ...    `store()` deleting sets and lengths like it deletes laps, all four are lost.
    [Tags]    smoke    fit
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    The Athlete Edits A Set    ${id}    2    label=Przysiad "ze sztangą"    load_kg=62.5
    The Athlete Edits A Set    ${id}    6    excluded=${True}
    Store The File Again    gym.fit
    ${sets}=    Stored Sets    ${id}
    Length Should Be    ${sets}    7
    Should Be Equal    ${sets}[2][exercise_label]    Przysiad "ze sztangą"
    Should Be Equal As Numbers    ${sets}[2][load_kg]    62.5
    Should Be True    ${sets}[6][excluded]
    Build A Pool File
    ${pool}=    Import The File    pool.fit
    The Athlete Excludes A Length    ${pool}[activity_id]    4
    Store The File Again    pool.fit
    ${lengths}=    Stored Lengths    ${pool}[activity_id]
    Should Be True    ${lengths}[4][excluded]

A Duplicate Upload Fills In The Sets And Lengths An Older Import Lacks
    [Documentation]    The application keeps no copy of an uploaded file, so an activity imported
    ...    before sets and lengths were stored can only get them from the same file again. It is
    ...    still a duplicate, and it says what it added. Seen red: with the fill-in skipped,
    ...    the second upload reports a plain duplicate and the sets stay missing.
    [Tags]    smoke    fit
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    Forget The Sets And Lengths    ${id}
    ${again}=    Import The File    gym.fit
    Should Be Equal    ${again}[result]    duplicate
    Should Be Equal    ${again}[detail]    sets_and_lengths_added
    Should Be Equal    ${again}[activity_id]    ${id}
    ${sets}=    Stored Sets    ${id}
    Length Should Be    ${sets}    7
    ${activity}=    Stored Activity    ${id}
    Should Be Equal As Integers    ${activity}[total_reps]    50
    ${third}=    Import The File    gym.fit
    Should Be Equal    ${third}[result]    duplicate
    Should Be Equal    ${third}[detail]    ${None}    msg=nothing was missing, so nothing was added

A Session The Garmin Sync Stored Is Filled In By The Watch's Own File
    [Documentation]    The guide tells an athlete whose old gym sessions came from Garmin Connect
    ...    to bring in the watch's file, because the sync will not fetch them again. Both
    ...    halves are held here: the sync's record stops a second download, and the same
    ...    bytes uploaded as a file are recognised and add the missing sets.
    [Tags]    fit
    Build A Strength File
    ${synced}=    Import The File As The Garmin Sync Does    gym.fit    20000001
    Should Be Equal    ${synced}[result]    imported
    ${id}=    Set Variable    ${synced}[activity_id]
    Forget The Sets And Lengths    ${id}
    ${again}=    The Garmin Sync Would Fetch It Again    20000001
    Should Not Be True    ${again}    msg=the sync would download the activity again
    ${upload}=    Import The File    gym.fit
    Should Be Equal    ${upload}[result]    duplicate
    Should Be Equal    ${upload}[detail]    sets_and_lengths_added
    Should Be Equal    ${upload}[activity_id]    ${id}
    ${sets}=    Stored Sets    ${id}
    Length Should Be    ${sets}    7

A Duplicate Upload Adds A Missing Set And Leaves Every Stored One As It Is
    [Tags]    fit
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    The Athlete Edits A Set    ${id}    0    label=Pompki    load_kg=10
    Forget One Set    ${id}    2
    ${again}=    Import The File    gym.fit
    Should Be Equal    ${again}[detail]    sets_and_lengths_added
    ${sets}=    Stored Sets    ${id}
    Length Should Be    ${sets}    7
    Should Be Equal    ${sets}[0][exercise_label]    Pompki
    Should Be Equal As Numbers    ${sets}[0][load_kg]    10

A Pool Fills In Too, Pool Length Included
    [Tags]    fit
    Build A Pool File
    ${outcome}=    Import The File    pool.fit
    Forget The Sets And Lengths    ${outcome}[activity_id]
    ${again}=    Import The File    pool.fit
    Should Be Equal    ${again}[detail]    sets_and_lengths_added
    ${activity}=    Stored Activity    ${outcome}[activity_id]
    Should Be Equal As Numbers    ${activity}[pool_length_m]    25.0
    ${lengths}=    Stored Lengths    ${outcome}[activity_id]
    Length Should Be    ${lengths}    8

A Run Has No Sets, No Lengths And No Pool
    [Tags]    fit
    Build A Run File
    ${outcome}=    Import The File    run.fit
    ${sets}=    Stored Sets    ${outcome}[activity_id]
    ${lengths}=    Stored Lengths    ${outcome}[activity_id]
    Should Be Empty    ${sets}
    Should Be Empty    ${lengths}
    ${activity}=    Stored Activity    ${outcome}[activity_id]
    Should Be Equal    ${activity}[pool_length_m]    ${None}
    ${again}=    Import The File    run.fit
    Should Be Equal    ${again}[detail]    ${None}    msg=a run has nothing to fill in

The Summary Counts What The Watch Recorded
    [Documentation]    Reps, time under load and rest are the watch's own figures, summed over
    ...    the sets the athlete has not excluded. The session's `total_reps` is shown beside
    ...    the sum, as the check it is.
    [Tags]    smoke    analytics
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${answer}=    Strength Sets Of    ${outcome}[activity_id]
    Should Be Equal As Integers    ${answer}[summary][active_sets]    4
    Should Be Equal As Integers    ${answer}[summary][repetitions]    50
    Should Be Equal As Integers    ${answer}[summary][total_reps_reported]    50
    Should Be Equal As Numbers    ${answer}[summary][time_under_load_s]    8460.608
    Should Be Equal As Numbers    ${answer}[summary][rest_s]    90.7
    Should Be Equal As Numbers    ${answer}[summary][work_to_rest_ratio]    93.281

A Session With No Load Has No Volume, Not A Volume Of Zero
    [Documentation]    Seen red: with the volume summed from an empty list, it reads 0 kg.
    [Tags]    smoke    analytics
    Build A Strength File    loads=${False}
    ${outcome}=    Import The File    gym.fit
    ${answer}=    Strength Sets Of    ${outcome}[activity_id]
    Should Be Equal    ${answer}[summary][volume_kg]    ${None}
    Should Be Equal As Integers    ${answer}[summary][loaded_sets]    0
    Should Be Equal As Integers    ${answer}[summary][unloaded_sets]    4

A Volume Comes Only From Loaded Sets, And Says Whose Load It Is
    [Documentation]    The file's 40 kg set makes 320 kg. A load the athlete types for another
    ...    set adds to it and is marked as theirs; the sets with no load add nothing and are
    ...    counted as unloaded rather than as zero.
    [Tags]    smoke    analytics
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    ${answer}=    Strength Sets Of    ${id}
    Should Be Equal As Numbers    ${answer}[summary][volume_kg]    320
    Should Be Equal    ${answer}[sets][4][load_source]    watch
    Should Be Equal    ${answer}[sets][0][load_source]    ${None}
    The Athlete Edits A Set    ${id}    0    load_kg=60
    ${answer}=    Strength Sets Of    ${id}
    Should Be Equal As Numbers    ${answer}[summary][volume_kg]    1520
    Should Be Equal    ${answer}[sets][0][load_source]    athlete
    Should Be Equal As Integers    ${answer}[summary][loaded_sets]    2
    Should Be Equal As Integers    ${answer}[summary][unloaded_sets]    2

The Athlete's Load Wins Over The Watch's
    [Tags]    analytics
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    The Athlete Edits A Set    ${outcome}[activity_id]    4    load_kg=42.5
    ${answer}=    Strength Sets Of    ${outcome}[activity_id]
    Should Be Equal As Numbers    ${answer}[sets][4][weight_kg]    40.0
    Should Be Equal As Numbers    ${answer}[sets][4][effective_load_kg]    42.5
    Should Be Equal    ${answer}[sets][4][load_source]    athlete

An Impossible Set Is Flagged With Its Reason And Counted Until Excluded
    [Documentation]    20 reps in 3.471 s is 5.76 a second; 4 reps in 8 392 s is a timer left
    ...    running. Both are flagged with the figure and the limit, both still count, and the
    ...    summary says how many flagged sets it holds until the athlete excludes one.
    [Tags]    smoke    analytics
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    ${limits}=    The Thresholds
    ${answer}=    Strength Sets Of    ${id}
    Should Be Equal    ${answer}[sets][0][flags][0][code]    reps_too_fast
    Should Be Equal As Numbers    ${answer}[sets][0][flags][0][value]    5.76
    Should Be Equal As Numbers    ${answer}[sets][0][flags][0][limit]    ${limits}[max_reps_per_s]
    Should Be Equal    ${answer}[sets][6][flags][0][code]    reps_too_slow
    Should Be Empty    ${answer}[sets][2][flags]
    Should Be Equal As Integers    ${answer}[summary][flagged_sets]    2
    The Athlete Edits A Set    ${id}    6    excluded=${True}
    ${answer}=    Strength Sets Of    ${id}
    Should Be Equal As Integers    ${answer}[summary][repetitions]    46
    Should Be Equal As Numbers    ${answer}[summary][time_under_load_s]    68.471
    Should Be Equal As Integers    ${answer}[summary][flagged_sets]    1
    Should Be Equal As Integers    ${answer}[summary][excluded_sets]    1
    Length Should Be    ${answer}[sets]    7    msg=an excluded set is still listed

The Watch's Category Is Offered As A Guess, Never As The Exercise
    [Documentation]    The array's order changes between sets and `unknown` sits in most of it,
    ...    so the hint is its meaningful entries, in order, and the exercise stays unnamed until
    ...    the athlete names it.
    [Tags]    analytics
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${answer}=    Strength Sets Of    ${outcome}[activity_id]
    ${hint}=    Create List    curl    bench_press
    Lists Should Be Equal    ${answer}[sets][0][watch_suggestion]    ${hint}
    Should Be Empty    ${answer}[sets][4][watch_suggestion]
    Should Be Equal    ${answer}[sets][0][exercise_label]    ${None}

An Idle Length Is Rest And Never Enters A Pace
    [Documentation]    The 714.6 s idle length counts as rest. Seen red: averaged into the pace,
    ...    it makes the swim read about 2.4 times slower than it was.
    [Tags]    smoke    analytics
    Build A Pool File
    ${outcome}=    Import The File    pool.fit
    ${answer}=    Pool Lengths Of    ${outcome}[activity_id]
    Should Be Equal As Integers    ${answer}[summary][lengths]    7
    Should Be Equal As Integers    ${answer}[summary][idle_lengths]    1
    Should Be Equal As Numbers    ${answer}[summary][rest_s]    714.6
    Should Be Equal As Numbers    ${answer}[summary][duration_s]    400.1
    Should Be Equal As Numbers    ${answer}[summary][distance_m]    175.0
    Should Be Equal As Numbers    ${answer}[summary][speed_mps]    0.4374
    Should Be Equal As Numbers    ${answer}[summary][avg_swolf]    86.2
    Should Be Equal As Integers    ${answer}[summary][length_messages]    8
    Should Be Equal As Integers    ${answer}[summary][num_lengths_reported]    10
    Should Be Equal    ${answer}[basis][distance]    counted_lengths_times_pool_length

Each Stroke Is Summed On Its Own
    [Documentation]    Freestyle and breaststroke in one swim are two activities; one pace for
    ...    both would average them into neither.
    [Tags]    analytics
    Build A Pool File
    ${outcome}=    Import The File    pool.fit
    ${answer}=    Pool Lengths Of    ${outcome}[activity_id]
    Length Should Be    ${answer}[by_stroke]    2
    Should Be Equal    ${answer}[by_stroke][0][swim_stroke]    freestyle
    Should Be Equal As Integers    ${answer}[by_stroke][0][lengths]    5
    Should Be Equal As Numbers    ${answer}[by_stroke][0][distance_m]    125.0
    Should Be Equal    ${answer}[by_stroke][1][swim_stroke]    breaststroke
    Should Be Equal As Numbers    ${answer}[by_stroke][1][duration_s]    180.0

A Length Far From The Session's Typical Stroke Count Is Flagged
    [Documentation]    Freestyle lengths took a median of 20 strokes; one of 9 is a turn the
    ...    watch saw that was not there, one of 40 a turn it missed. Excluding one takes its
    ...    25 m out of the distance.
    [Tags]    smoke    analytics
    Build A Pool File
    ${outcome}=    Import The File    pool.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    ${answer}=    Pool Lengths Of    ${id}
    Should Be Equal    ${answer}[lengths][4][flags][0][code]    strokes_far_below_session
    Should Be Equal As Numbers    ${answer}[lengths][4][flags][0][median]    20
    Should Be Equal    ${answer}[lengths][5][flags][0][code]    strokes_far_above_session
    Should Be Empty    ${answer}[lengths][0][flags]
    Should Be Empty    ${answer}[lengths][6][flags]    msg=two breaststroke lengths have no typical one
    Should Be Equal As Integers    ${answer}[summary][flagged_lengths]    2
    The Athlete Excludes A Length    ${id}    5
    ${answer}=    Pool Lengths Of    ${id}
    Should Be Equal As Numbers    ${answer}[summary][distance_m]    150.0
    Should Be Equal As Integers    ${answer}[summary][excluded_lengths]    1
    Should Be Equal As Integers    ${answer}[summary][flagged_lengths]    1

Too Few Lengths Of A Stroke Are Never Compared
    [Tags]    analytics
    ${lengths}=    Evaluate
    ...    [["active", 40.0, 20, "freestyle", 30], ["active", 17.1, 9, "freestyle", 32], ["active", 80.0, 40, "freestyle", 30]]
    Build A Pool File    lengths=${lengths}
    ${outcome}=    Import The File    pool.fit
    ${answer}=    Pool Lengths Of    ${outcome}[activity_id]
    Should Be Equal As Integers    ${answer}[summary][flagged_lengths]    0

The Activity Detail Carries Sets Or Lengths Only When The File Did
    [Tags]    smoke    api
    Build A Strength File
    Build A Run File
    ${gym}=    Import The File    gym.fit
    ${run}=    Import The File    run.fit
    ${detail}=    Api Get    /api/activities/${gym}[activity_id]
    Should Be Equal As Integers    ${detail}[status]    200
    Length Should Be    ${detail}[body][strength][sets]    7
    Should Be Equal    ${detail}[body][pool]    ${None}
    ${detail}=    Api Get    /api/activities/${run}[activity_id]
    Should Be Equal    ${detail}[body][strength]    ${None}
    Should Be Equal    ${detail}[body][pool]    ${None}

The Athlete Names A Set And Gives Its Load Through The API
    [Tags]    smoke    api
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    ${body}=    Create Dictionary    exercise_label=${SPACE}Wyciskanie${SPACE * 2}leżąc${SPACE}
    ...    load_kg=${60}    excluded=${False}
    ${answer}=    Api Put    /api/activities/${id}/sets/0    ${body}
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][sets][0][exercise_label]    Wyciskanie leżąc
    Should Be Equal    ${answer}[body][sets][0][load_source]    athlete
    ${read}=    Api Get    /api/activities/${id}/sets
    Should Be Equal    ${read}[body][sets][0][exercise_label]    Wyciskanie leżąc
    ${blank}=    Create Dictionary    exercise_label=${SPACE * 3}    load_kg=${None}
    ${answer}=    Api Put    /api/activities/${id}/sets/0    ${blank}
    Should Be Equal    ${answer}[body][sets][0][exercise_label]    ${None}
    Should Be Equal    ${answer}[body][sets][0][load_kg]    ${None}

A Load Out Of Range, A Long Label Or An Unknown Set Is Refused
    [Tags]    api
    Build A Strength File
    ${outcome}=    Import The File    gym.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    ${zero}=    Create Dictionary    load_kg=${0}
    ${answer}=    Api Put    /api/activities/${id}/sets/0    ${zero}
    Should Be Equal As Integers    ${answer}[status]    422
    ${heavy}=    Create Dictionary    load_kg=${1001}
    ${answer}=    Api Put    /api/activities/${id}/sets/0    ${heavy}
    Should Be Equal As Integers    ${answer}[status]    422
    ${long}=    Evaluate    {"exercise_label": "x" * 81}
    ${answer}=    Api Put    /api/activities/${id}/sets/0    ${long}
    Should Be Equal As Integers    ${answer}[status]    400
    Should Be Equal    ${answer}[body][code]    label_too_long
    ${empty}=    Create Dictionary
    ${answer}=    Api Put    /api/activities/${id}/sets/99    ${empty}
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    set_not_found
    ${answer}=    Api Get    /api/activities/nothing-here/sets
    Should Be Equal As Integers    ${answer}[status]    404

A Length Can Be Left Out And Put Back Through The API
    [Tags]    api
    Build A Pool File
    ${outcome}=    Import The File    pool.fit
    ${id}=    Set Variable    ${outcome}[activity_id]
    ${out}=    Create Dictionary    excluded=${True}
    ${answer}=    Api Put    /api/activities/${id}/lengths/5    ${out}
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal As Integers    ${answer}[body][summary][excluded_lengths]    1
    ${back}=    Create Dictionary    excluded=${False}
    ${answer}=    Api Put    /api/activities/${id}/lengths/5    ${back}
    Should Be Equal As Integers    ${answer}[body][summary][excluded_lengths]    0
    ${answer}=    Api Put    /api/activities/${id}/lengths/99    ${out}
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    length_not_found
