*** Settings ***
Documentation       Progress inside one session type: the metric that suits the type, the basis
...                 stated, and no line below the minimum or where the water moves the boat.
...
...                 Sessions are synthetic, built by the same writer as the classification suite,
...                 with a slope planted in them so the answer can be checked against a number
...                 decided before the code ran. See docs/adr/0025-progress.md.

Library             OgiClassify
Library             Collections

Force Tags          progress
Test Setup          Open An Empty Database
Test Teardown       Close The Database


*** Test Cases ***
A Planted Rise In Efficiency Is Recovered From Easy Runs
    [Documentation]    Twelve runs four days apart at 140 bpm, each 0.02 m/s faster than the one
    ...    before: efficiency rises by 0.02 * 60 / 140 m per beat every four days. The first five
    ...    have no history to be typed against, so seven easy runs carry the line -- exactly the
    ...    minimum.
    [Tags]    smoke
    ${ids}=    Add A Season Of Improving Runs    count=12    every_days=4    gain_per_session=0.02
    Classify
    ${answer}=    Progress Trend    running    easy    efficiency
    Should Be Equal    ${answer}[metric]    efficiency
    Should Be Equal    ${answer}[better]    higher
    Length Should Be    ${answer}[series]    1
    ${series}=    Set Variable    ${answer}[series][0]
    Should Be Equal As Integers    ${series}[sessions]    7
    Should Be Equal    ${series}[unit]    m_per_beat
    Should Be Equal    ${series}[held_constant][measure]    speed
    Should Not Be True    ${series}[held_constant][indoor]
    Should Be Equal    ${series}[withheld]    ${None}
    ${planted}=    Evaluate    0.02 * 60 / 140 / 4
    Should Be True    abs(${series}[trend][slope_per_day] - ${planted}) <= 0.15 * ${planted}
    ...    msg=planted ${planted} per day, recovered ${series}[trend][slope_per_day]
    Should Be Equal As Integers    ${series}[trend][span_days]    24
    ${first}=    Set Variable    ${series}[points][0]
    Should Be True    139 <= ${first}[figures][mean_hr_bpm] <= 141
    Dictionary Should Contain Key    ${first}[confounders]    elevation_gain_per_km_m

Below The Minimum The Sessions Are Shown And No Line Is Drawn
    [Documentation]    Six easy runs are one short of a line. They are all returned, with how many
    ...    there are and how many are needed.
    Add A Season Of Improving Runs    count=11    every_days=4    gain_per_session=0.02
    Classify
    ${answer}=    Progress Trend    running    easy    efficiency
    ${series}=    Set Variable    ${answer}[series][0]
    Should Be Equal As Integers    ${series}[sessions]    6
    Length Should Be    ${series}[points]    6
    Should Be Equal    ${series}[trend]    ${None}
    Should Be Equal    ${series}[withheld]    too_few_sessions
    Should Be Equal As Integers    ${answer}[min_sessions]    7

Two Sessions On One Day Are Both Points, And The Line Still Holds
    [Documentation]    A double day: the twelfth run and another at the same pace six hours
    ...    later. The pair between them has no width, so it gives no slope; every other pair
    ...    still does, and the line is the one the twelve alone would draw.
    Add A Season Of Improving Runs    count=12    every_days=4    gain_per_session=0.02
    Add An Easy Run    days_before=1.75    speed=2.82
    Classify
    ${answer}=    Progress Trend    running    easy    efficiency
    ${series}=    Set Variable    ${answer}[series][0]
    Should Be Equal As Integers    ${series}[sessions]    8
    Should Be Equal    ${series}[withheld]    ${None}
    ${days}=    Evaluate    [p["local_date"] for p in $series["points"]]
    Should Be Equal    ${days}[-1]    ${days}[-2]    msg=the two runs were not on one day
    ${planted}=    Evaluate    0.02 * 60 / 140 / 4
    Should Be True    abs(${series}[trend][slope_per_day] - ${planted}) <= 0.15 * ${planted}
    ...    msg=planted ${planted} per day, recovered ${series}[trend][slope_per_day]
    Should Be Equal As Integers    ${series}[trend][span_days]    24

Every Reason A Session Is Left Out Is Declared, Served And Said In Both Languages
    [Documentation]    A reason the screen has no sentence for would reach the person as a raw
    ...    key. The code, the constant, the API's declared values and both languages must agree.
    ${lists}=    The Four Lists Of Exclusion Reasons
    Should Not Be Empty    ${lists}[given]
    Lists Should Be Equal    ${lists}[given]    ${lists}[declared]
    Lists Should Be Equal    ${lists}[served]    ${lists}[declared]
    Lists Should Be Equal    ${lists}[en]    ${lists}[declared]
    Lists Should Be Equal    ${lists}[pl]    ${lists}[declared]

Indoor And Outdoor Runs Never Share A Line
    Add A Season Of Improving Runs    count=8    every_days=4    gain_per_session=0.0
    Add An Easy Run    days_before=1    sub_sport=treadmill
    Classify
    ${answer}=    Progress Trend    running    easy    efficiency
    Length Should Be    ${answer}[series]    2
    ${indoor}=    Evaluate    [s["held_constant"]["indoor"] for s in $answer["series"]]
    Should Be Equal    ${indoor}    ${{ [False, True] }}

Decoupling Is The Fall In Efficiency From The First Half To The Second
    [Documentation]    Twenty-two minutes at 136 bpm and twenty-two at 144, at one pace: efficiency
    ...    falls by 1 - 136/144, about 5.5%. The mean is the usual 140, so the rules call it easy.
    Add A History Of Easy Runs    count=6
    ${id}=    Add A Drifting Run    days_before=0
    Classify
    ${type}=    Session Type Of    ${id}
    Should Be Equal    ${type}[session_type]    easy
    ${answer}=    Progress Trend    running    easy    decoupling
    Should Be Equal    ${answer}[better]    lower
    ${point}=    Point For    ${answer}    ${id}
    Should Not Be Equal    ${point}    ${None}    msg=the session is in no series: ${answer}[excluded]
    Should Be True    4.5 <= ${point}[value] <= 6.5    msg=decoupling was ${point}[value]%
    Should Be True    ${point}[figures][efficiency_first_half] > ${point}[figures][efficiency_second_half]

On The Water No Line Is Drawn From Speed, However Many Sessions
    [Documentation]    Current and wind move a boat more than form does; on the author's paddles
    ...    the change in efficiency followed the change in speed at r = -0.86. The sessions are
    ...    shown, and the reason is given instead of a line.
    Add A History Of Paddles    count=20    last_days_before=1
    Classify
    ${answer}=    Progress Trend    kayaking    easy    efficiency
    ${series}=    Set Variable    ${answer}[series][0]
    Should Be True    ${series}[sessions] >= 7
    Should Be Equal    ${series}[trend]    ${None}
    Should Be Equal    ${series}[withheld]    water_moves_the_boat

Reps Of Different Lengths Are Different Series
    [Documentation]    8 x 400 m and 5 x 1000 m are not one series: 2:00 reps at 4.2 m/s are about
    ...    500 m, 4:00 reps about 1000 m, and each is matched with its own kind.
    Add A History Of Easy Runs    count=6
    Add An Interval Session    days_before=0    repeats=6    rep_seconds=120
    Add An Interval Session    days_before=1    repeats=4    rep_seconds=240
    Classify
    ${answer}=    Progress Trend    running    intervals    work_rate
    Length Should Be    ${answer}[series]    2
    ${reps}=    Evaluate    sorted(s["held_constant"]["rep_m"] for s in $answer["series"])
    Should Be Equal    ${reps}    ${{ [500.0, 1000.0] }}
    FOR    ${series}    IN    @{answer}[series]
        Should Be Equal    ${series}[unit]    mps
        Should Be True    4.0 <= ${series}[points][0][value] <= 4.4
    END

Heart-Rate Recovery Is The Drop In The Minute After A Rep
    [Documentation]    The heart falls from about 168 towards 135 with a 20 s time constant, so a
    ...    minute after a rep it has dropped about 31 beats; the last rep, followed by easy
    ...    running at 140, drops about 27. The median of the six is about 31. Measured from the
    ...    peak at the rep's end: the single sample at the smoothed boundary, a couple of seconds
    ...    late, reads 29 here and is what this range is narrow enough to refuse.
    Add A History Of Easy Runs    count=6
    ${id}=    Add An Interval Session    days_before=0
    Classify
    ${answer}=    Progress Trend    running    intervals    hr_recovery
    ${point}=    Point For    ${answer}    ${id}
    Should Not Be Equal    ${point}    ${None}    msg=the session is in no series: ${answer}[excluded]
    Should Be True    30.5 <= ${point}[value] <= 34    msg=the drop was ${point}[value] bpm
    Should Be True    ${point}[figures][reps_measured] >= 5
    Should Be Equal    ${answer}[better]    higher

A Sustained Block Is Measured Per Heartbeat
    Add A History Of Easy Runs
    ${id}=    Add A Sustained Block    days_before=0    minutes=25    speed=3.2    hr=150
    Classify
    ${type}=    Session Type Of    ${id}
    ${answer}=    Progress Trend    running    ${type}[session_type]    block_efficiency
    ${point}=    Point For    ${answer}    ${id}
    Should Not Be Equal    ${point}    ${None}    msg=the session is in no series: ${answer}[excluded]
    Should Be True    1300 <= ${point}[figures][block_s] <= 1600
    Should Be True    147 <= ${point}[figures][block_hr_bpm] <= 151
    ${expected}=    Evaluate    3.2 * 60 / ${point}[figures][block_hr_bpm]
    Should Be True    abs(${point}[value] - ${expected}) <= 0.05

A Type The Athlete Chose Is Measured Like Any Other, Or Listed With The Reason
    [Documentation]    An easy run the athlete calls intervals has no work segments: it is listed
    ...    with that reason rather than dropped or given a figure. A run with no history behind
    ...    it has no threshold to find a block against.
    Add A History Of Easy Runs    count=6
    ${easy}=    Add An Easy Run    days_before=0
    Classify
    Set The Override    ${easy}    intervals
    ${answer}=    Progress Trend    running    intervals    work_rate
    Length Should Be    ${answer}[series]    0
    ${excluded}=    Evaluate    {e["activity_id"]: e for e in $answer["excluded"]}
    Should Be Equal    ${excluded}[${easy}][reason]    no_work_segments
    Should Be True    ${excluded}[${easy}][overridden]
    ${oldest}=    Oldest Session
    Set The Override    ${oldest}    tempo
    ${tempo}=    Progress Trend    running    tempo    block_efficiency
    ${reasons}=    Evaluate    {e["activity_id"]: e["reason"] for e in $tempo["excluded"]}
    Should Be Equal    ${reasons}[${oldest}]    no_threshold

A Ride With A Power Meter Is Measured In Watts, Apart From One Without
    FOR    ${n}    IN RANGE    6
        Add A Ride    days_before=${{ 3 + 3 * ${n} }}    seed=${{ 300 + ${n} }}
    END
    ${powered}=    Add A Ride    days_before=0    with_power=${True}    seed=310
    ${plain}=    Add A Ride    days_before=0.5    with_power=${False}    seed=311
    Classify
    Set The Override    ${powered}    easy
    Set The Override    ${plain}    easy
    ${answer}=    Progress Trend    cycling    easy    efficiency
    ${units}=    Evaluate    {p["activity_id"]: s["unit"] for s in $answer["series"] for p in s["points"]}
    Should Be Equal    ${units}[${powered}]    w_per_bpm
    Should Be Equal    ${units}[${plain}]    m_per_beat

A Race Is Timed At Its Matched Distance
    [Documentation]    A race is only ever the athlete's own type. 5.05 km in 25:15 is matched to
    ...    5 km and scaled to it: 25:00.
    Add A History Of Easy Runs    count=6
    ${race}=    Add An Easy Run    days_before=0    minutes=25.25    speed=3.3333
    Classify
    Set The Override    ${race}    race
    ${answer}=    Progress Trend    running    race    race_time
    ${series}=    Set Variable    ${answer}[series][0]
    Should Be Equal As Numbers    ${series}[held_constant][distance_m]    5000
    Should Be Equal    ${series}[unit]    s
    Should Be True    abs(${series}[points][0][value] - 1500) <= 10
    ...    msg=the race was scaled to ${series}[points][0][value] s
    Should Be Equal    ${answer}[better]    lower

Without Dates The Window Is The Year Ending At The Newest Session
    Add A Season Of Improving Runs    count=12    every_days=4    gain_per_session=0.02
    Classify
    ${answer}=    Progress Trend    running    easy    efficiency
    ${newest}=    Evaluate    max(p["local_date"] for p in $answer["series"][0]["points"])
    Should Be Equal    ${answer}[last_day]    ${newest}
    ${span}=    Evaluate    ($answer["last_day"] - $answer["first_day"]).days
    Should Be Equal As Integers    ${span}    364
    ${narrow}=    Progress Trend    running    easy    efficiency    since=${newest}
    Should Be Equal As Integers    ${narrow}[series][0][sessions]    1

A Request That Cannot Be Answered Is Refused With A Code
    Add A History Of Easy Runs    count=6
    Classify
    ${codes}=    Create List
    FOR    ${args}    IN
    ...    ${{ ["walking", "easy", None] }}
    ...    ${{ ["running", "steady", None] }}
    ...    ${{ ["running", "unclassified", None] }}
    ...    ${{ ["running", "easy", "work_rate"] }}
    ...    ${{ ["running", "easy", "decoupling", "2026-06-01", "2026-05-01"] }}
        ${code}=    Progress Refusal    @{args}
        Append To List    ${codes}    ${code}
    END
    Should Be Equal    ${codes}    ${{ ["sport_not_typed", "session_type_unknown", "session_type_not_comparable", "metric_not_for_type", "date_range_invalid"] }}

A Type With No Sessions Answers With No Series
    Add A History Of Easy Runs    count=6
    Classify
    ${answer}=    Progress Trend    running    threshold    block_efficiency
    Length Should Be    ${answer}[series]    0
    Should Be Equal    ${answer}[last_day]    ${None}
