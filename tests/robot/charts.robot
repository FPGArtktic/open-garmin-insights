*** Settings ***
Documentation       The chart builder: what a chart may show, what it shows, and saved layouts.
...
...                 Every series is computed by the function a screen already calls, so the
...                 tests that matter most here compare a chart with its screen: a resting pulse
...                 on the Charts screen and on the Recovery screen must be one number. The rest
...                 is the catalogue's restraint -- sums as bars, measurements as points, no line
...                 below the minimum sample -- and layouts that are strict when written and
...                 tolerant when read, so a row this version cannot draw never stops the screen.

Library             OgiCharts
Library             Collections

Test Teardown       Close Everything

Force Tags          charts


*** Test Cases ***
The Catalogue Draws Sums As Bars And Measurements As Points
    [Documentation]    A line between two weigh-ins claims something about the days in between
    ...    that nobody measured, and a weekly sum is a quantity per period, not a reading.
    [Tags]    smoke
    Open An Empty Database
    ${catalogue}=    Catalogue
    FOR    ${metric}    IN    @{catalogue}
        IF    '${metric}[period]' == 'week'
            Should Be Equal    ${metric}[marks]    bars
            Should Not Be True    ${metric}[fit]    msg=a weekly sum carries a fitted line
        ELSE IF    ${metric}[fit]
            Should Be Equal    ${metric}[marks]    points
            ...    msg=${metric}[metric] is a measurement joined by a line
        ELSE
            Should Be Equal    ${metric}[marks]    bars
        END
        Should Contain    ${metric}[ranges]    ${metric}[default_range]
    END

No Cross-Session Pace Or Efficiency Before Sessions Have A Type
    [Documentation]    A line through every run mixes an easy run with intervals. Pace and
    ...    efficiency trends are per session type, and session types are milestone 7's.
    Open An Empty Database
    ${catalogue}=    Catalogue
    FOR    ${metric}    IN    @{catalogue}
        Should Not Contain Any    ${metric}[metric]    pace    speed    efficiency    power
    END

Every Range The Catalogue Offers Fits The Point Budget
    [Documentation]    A chart never receives more than about 2000 points per series. One point
    ...    per week or per day, so the longest range is the most points a chart can get.
    Open An Empty Database
    Open An Application
    ${answer}=    Get Charts    /catalogue
    Should Be Equal As Integers    ${answer}[status]    200
    ${budget}=    Set Variable    ${answer}[body][max_points]
    Should Be True    ${budget} <= 2000
    FOR    ${metric}    IN    @{answer}[body][metrics]
        ${longest}=    Evaluate    max($metric['ranges'])
        Should Be True    ${longest} <= ${budget}
        ...    msg=${metric}[metric] offers ${longest} points against a budget of ${budget}
    END

The Point Budget Is Enforced, Not Merely Respected
    [Documentation]    The catalogue's ranges are far inside the budget, so the check that stops a
    ...    longer one is reachable only by widening a range for one call. It must refuse rather
    ...    than send 2001 points and leave the browser to cope.
    Open An Empty Database
    ${refused}=    Series With An Added Range    intake_kcal    2001
    Should Be Equal    ${refused}[code]    chart_too_many_points
    ${allowed}=    Series With An Added Range    intake_kcal    2000
    Length Should Be    ${allowed}[points]    2000

A Weekly Sum Lists Every Week, And An Empty One Is Zero
    [Documentation]    No activity stored for a week is a fact about the records, and leaving
    ...    the week out would draw two bars side by side that were a month apart.
    [Tags]    smoke
    Open An Empty Database
    ${today}=    Fixed Today
    ${last_week}=    Day Before Today    3
    ${a_month_ago}=    Day Before Today    30
    Seed Activity    ${last_week}    running    distance_m=10000
    Seed Activity    ${last_week}    running    distance_m=5000
    Seed Activity    ${a_month_ago}    cycling    distance_m=40000
    ${chart}=    Series    weekly_distance_m    8
    Length Should Be    ${chart}[points]    8
    Should Be Equal    ${chart}[marks]    bars
    Should Be Equal    ${chart}[fit]    ${None}
    ${values}=    Evaluate    [point['value'] for point in $chart['points']]
    Should Be Equal As Numbers    ${values}[-2]    15000
    Should Be Equal As Numbers    ${values}[-1]    0
    ${total}=    Evaluate    sum($values)
    Should Be Equal As Numbers    ${total}    55000
    ${zeros}=    Evaluate    sum(1 for value in $values if value == 0)
    Should Be Equal As Integers    ${zeros}    6    msg=an empty week was left out or not zero
    Should Not Be True    ${chart}[points][-1][complete]
    ...    msg=the week that is still running was reported as complete
    Should Be True    ${chart}[points][-2][complete]

A Sport Filter Keeps One Sport, And One Never Recorded Is All Zeros
    Open An Empty Database
    ${last_week}=    Day Before Today    3
    Seed Activity    ${last_week}    running    duration_s=1800
    Seed Activity    ${last_week}    cycling    duration_s=3600
    ${all}=    Series    weekly_duration_s    8
    ${runs}=    Series    weekly_duration_s    8    sport=running
    ${swims}=    Series    weekly_duration_s    8    sport=swimming
    Should Be Equal As Numbers    ${all}[points][-2][value]    5400
    Should Be Equal As Numbers    ${runs}[points][-2][value]    1800
    Should Be Equal    ${runs}[sport]    running
    ${swum}=    Evaluate    sum(point['value'] for point in $swims['points'])
    Should Be Equal As Numbers    ${swum}    0

A Resting Pulse On The Charts Screen Is The One On The Recovery Screen
    [Documentation]    The reason every series is computed by the screen's own function. Two
    ...    calculations of one figure drift apart, and nobody notices until they disagree.
    [Tags]    smoke
    Open An Empty Database
    Seed Resting Pulse Days    40
    ${chart}=    Series    resting_hr_bpm    90
    ${screen}=    Resting Pulse Trend    90
    Should Be Equal As Integers    ${chart}[days_with_data]    ${screen}[days_with_data]
    Should Be Equal    ${chart}[fit]    ${screen}[trend]
    ${drawn}=    Evaluate    [(p['day'], p['value']) for p in $chart['points']]
    ${shown}=    Evaluate    [(p['day'], p['value']) for p in $screen['points']]
    Should Be Equal    ${drawn}    ${shown}
    Should Be Equal    ${chart}[marks]    points

A Line Is Drawn Only When Enough Days Carry A Value
    [Documentation]    The same minimum the Recovery and Body weight screens hold to. Below it
    ...    the days are drawn and no claim about direction is drawn through them.
    Open An Empty Database
    Seed Resting Pulse Days    6
    ${few}=    Series    resting_hr_bpm    30
    Length Should Be    ${few}[points]    6
    Should Be Equal    ${few}[fit]    ${None}    msg=a line was drawn through six days
    Should Be True    ${few}[days_needed] > ${few}[days_with_data]
    Seed Resting Pulse Days    1    ending=2026-12-14
    ${enough}=    Series    resting_hr_bpm    30
    Should Not Be Equal    ${enough}[fit]    ${None}

Body Weight On The Charts Screen Is The One On Its Own Screen
    Open An Empty Database
    Seed Weights    20
    ${chart}=    Series    weight_kg    90
    ${screen}=    Weight Trend Now    90
    Should Be Equal    ${chart}[fit]    ${screen}[trend]
    Length Should Be    ${chart}[points]    20

A Day The Diary Was Not Kept Is Empty, Never Zero
    [Documentation]    0 kcal eaten is a claim nobody made. A day without entries has no value,
    ...    and the gap says why, exactly as the balance table does.
    [Tags]    smoke
    Open An Empty Database
    ${eaten}=    Day Before Today    2
    Eat On    ${eaten}    1800
    Eat On    ${eaten}    400    estimated=${True}
    ${chart}=    Series    intake_kcal    30
    Length Should Be    ${chart}[points]    30
    ${day}=    Evaluate    [p for p in $chart['points'] if str(p['day']) == $eaten][0]
    Should Be Equal As Numbers    ${day}[value]    2200
    Should Be Equal As Numbers    ${day}[estimated_kcal]    400
    ...    msg=the guessed part of the energy was hidden in the total
    ${empty}=    Evaluate    [p for p in $chart['points'] if p['value'] is None]
    Length Should Be    ${empty}    29
    Should Contain    ${empty}[0][gaps]    not_logged
    ${zeros}=    Evaluate    [p for p in $chart['points'] if p['value'] == 0]
    Should Be Empty    ${zeros}    msg=a day nobody logged was charted as nothing eaten

Burned Energy Carries No Estimate Of The Athlete's Own
    Open An Empty Database
    ${day}=    Day Before Today    2
    Eat On    ${day}    500    estimated=${True}
    Burned On    ${day}    2500
    ${chart}=    Series    expenditure_kcal    30
    ${row}=    Evaluate    [p for p in $chart['points'] if str(p['day']) == $day][0]
    Should Be Equal As Numbers    ${row}[value]    2500
    Should Be Equal    ${row}[estimated_kcal]    ${None}

A Chart The Catalogue Does Not Offer Is Refused With Its Reason
    [Tags]    api
    Open An Empty Database
    Open An Application
    ${unknown}=    Get Charts    /series?metric=vo2max&range=90
    Should Be Equal As Integers    ${unknown}[status]    400
    Should Be Equal    ${unknown}[body][code]    chart_unknown_metric
    ${range}=    Get Charts    /series?metric=resting_hr_bpm&range=91
    Should Be Equal    ${range}[body][code]    chart_bad_range
    ${sport}=    Get Charts    /series?metric=resting_hr_bpm&range=90&sport=running
    Should Be Equal    ${sport}[body][code]    chart_sport_not_allowed
    ${odd}=    Get Charts    /series?metric=weekly_distance_m&range=12&sport=Run%20ning
    Should Be Equal    ${odd}[body][code]    chart_bad_sport
    ${fine}=    Get Charts    /series?metric=weekly_distance_m&range=12&sport=running
    Should Be Equal As Integers    ${fine}[status]    200
    Length Should Be    ${fine}[body][points]    12

A Layout Is Saved, Read Back, Saved Again And Renamed
    [Documentation]    Saving the same layout twice is the most common thing anybody does with
    ...    it, and renaming it to its own name must not collide with itself.
    [Tags]    smoke    api
    Open An Empty Database
    Open An Application
    ${first}=    A Chart    weekly_distance_m    12    running
    ${second}=    A Chart    resting_hr_bpm    90
    ${saved}=    Save A Layout    Week    ${{[$first, $second]}}
    Should Be Equal As Integers    ${saved}[status]    201
    ${id}=    Set Variable    ${saved}[body][chart_layout_id]
    ${list}=    Get Charts    /layouts
    Length Should Be    ${list}[body][layouts]    1
    ${read}=    Set Variable    ${list}[body][layouts][0]
    Should Be Equal    ${read}[name]    Week
    Should Be Equal    ${read}[problem]    ${None}
    Should Be Equal    ${read}[charts][0][sport]    running
    Should Be Equal    ${read}[charts][1][metric]    resting_hr_bpm
    ${again}=    Change A Layout    ${id}    Week    ${{[$second]}}
    Should Be Equal As Integers    ${again}[status]    200
    Length Should Be    ${again}[body][charts]    1
    ${renamed}=    Change A Layout    ${id}    Month    ${{[$second]}}
    Should Be Equal    ${renamed}[body][name]    Month

Two Layouts Cannot Share A Name
    [Documentation]    Two layouts called "Week" cannot be told apart in a list. A clash is a
    ...    409 with its own code, never the database's constraint error as a 500.
    [Tags]    api
    Open An Empty Database
    Open An Application
    ${chart}=    A Chart    weekly_distance_m    12
    ${week}=    Save A Layout    Week    ${{[$chart]}}
    ${month}=    Save A Layout    Month    ${{[$chart]}}
    ${clash}=    Save A Layout    Week    ${{[$chart]}}
    Should Be Equal As Integers    ${clash}[status]    409
    Should Be Equal    ${clash}[body][code]    chart_layout_name_taken
    ${onto}=    Change A Layout    ${month}[body][chart_layout_id]    Week    ${{[$chart]}}
    Should Be Equal As Integers    ${onto}[status]    409
    Should Be Equal    ${onto}[body][code]    chart_layout_name_taken
    ${spaced}=    Save A Layout    ${SPACE}Week${SPACE}${SPACE}    ${{[$chart]}}
    Should Be Equal    ${spaced}[body][code]    chart_layout_name_taken
    ...    msg=surrounding spaces made a second "Week"
    ${gone}=    Delete A Layout    ${week}[body][chart_layout_id]
    Should Be Equal As Integers    ${gone}[status]    204
    ${free}=    Change A Layout    ${month}[body][chart_layout_id]    Week    ${{[$chart]}}
    Should Be Equal As Integers    ${free}[status]    200
    ${twice}=    Delete A Layout    ${week}[body][chart_layout_id]
    Should Be Equal As Integers    ${twice}[status]    404
    Should Be Equal    ${twice}[body][code]    chart_layout_not_found
    ${nowhere}=    Change A Layout    999    Year    ${{[$chart]}}
    Should Be Equal As Integers    ${nowhere}[status]    404

A Layout Is Strict When Written
    [Tags]    api
    Open An Empty Database
    Open An Application
    ${unknown}=    A Chart    vo2max    90
    ${bad}=    Save A Layout    Week    ${{[$unknown]}}
    Should Be Equal As Integers    ${bad}[status]    400
    Should Be Equal    ${bad}[body][code]    chart_unknown_metric
    ${many}=    Charts Of    13
    ${long}=    Save A Layout    Week    ${many}
    Should Be Equal    ${long}[body][code]    chart_too_many_charts
    ${twelve}=    Charts Of    12
    ${fits}=    Save A Layout    Twelve    ${twelve}
    Should Be Equal As Integers    ${fits}[status]    201
    ${blank}=    Save A Layout    ${SPACE}${SPACE}    ${twelve}
    Should Be Equal    ${blank}[body][code]    chart_layout_name_invalid
    ${control}=    Save A Layout    Week\x07    ${twelve}
    Should Be Equal    ${control}[body][code]    chart_layout_name_invalid
    ${empty}=    Save A Layout    Nothing yet    ${{[]}}
    Should Be Equal As Integers    ${empty}[status]    201
    ...    msg=an empty layout is a layout being started, not an error

A Layout Is Stored As Identifiers, Never As Labels, Units Or Dates
    [Documentation]    A stored unit would be wrong the day the person switches to miles, a
    ...    label the day they switch to Polish, and a date the day after it was saved.
    Open An Empty Database
    Open An Application
    ${chart}=    A Chart    weekly_distance_m    12    running
    ${saved}=    Save A Layout    Week    ${{[$chart]}}
    ${stored}=    Stored Layout Text    ${saved}[body][chart_layout_id]
    ${keys}=    Get Dictionary Keys    ${stored}
    Should Be Equal    ${keys}    ${{['charts', 'version']}}
    Should Be Equal As Integers    ${stored}[version]    1
    ${chart_keys}=    Get Dictionary Keys    ${stored}[charts][0]
    Should Be Equal    ${chart_keys}    ${{['metric', 'range', 'sport']}}

A Stored Layout This Version Cannot Draw Is Shown As Such, Never As An Error
    [Documentation]    Strict on write, tolerant on read. A row from an older seed, a newer
    ...    build restored from a backup, or a hand must not stop the Charts screen opening.
    [Tags]    smoke    api
    Open An Empty Database
    Store A Raw Layout    Old seed    {"charts": ["hr", "pace"]}
    Store A Raw Layout    From the future    {"version": 2, "charts": []}
    Store A Raw Layout    Not an object    [1, 2]
    ${thirteen}=    Evaluate
    ...    json.dumps({"version": 1, "charts": [{"metric": "resting_hr_bpm", "range": 90}] * 13})
    ...    modules=json
    Store A Raw Layout    Thirteen    ${thirteen}
    Store A Raw Layout    Mixed
    ...    {"version": 1, "charts": [{"metric": "vo2max", "range": 30}, {"metric": "weekly_distance_m", "range": 12}, 5, {"metric": "resting_hr_bpm", "range": "90"}, {"metric": "resting_hr_bpm", "range": 91}]}
    Open An Application
    ${answer}=    Get Charts    /layouts
    Should Be Equal As Integers    ${answer}[status]    200
    ${by_name}=    Evaluate    {layout['name']: layout for layout in $answer['body']['layouts']}
    Should Be Equal    ${by_name}[Old seed][problem]    layout_unknown_version
    Should Be Empty    ${by_name}[Old seed][charts]
    Should Be Equal    ${by_name}[From the future][problem]    layout_unknown_version
    Should Be Equal    ${by_name}[Not an object][problem]    layout_unreadable
    Should Be Equal    ${by_name}[Thirteen][problem]    layout_too_many_charts
    ...    msg=a layout over the limit was cut short, so a save would drop charts nobody removed
    Should Be Empty    ${by_name}[Thirteen][charts]
    ${mixed}=    Set Variable    ${by_name}[Mixed]
    Should Be Equal    ${mixed}[problem]    ${None}
    ${problems}=    Evaluate    [chart['problem'] for chart in $mixed['charts']]
    Should Be Equal    ${problems}
    ...    ${{['chart_unknown_metric', None, 'chart_unreadable', 'chart_unreadable', 'chart_unreadable']}}
    Should Be Equal    ${mixed}[charts][0][metric]    vo2max
    ...    msg=a chart that cannot be drawn lost the name that says what it was
