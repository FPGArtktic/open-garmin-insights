*** Settings ***
Documentation       Sleep, heart-rate variability, resting pulse and stress: the figures and the
...                 trends.
...
...                 The point of every test here is the honesty rule rather than the arithmetic:
...                 a line is drawn only when enough days carry a value, one forgotten watch may
...                 not move it, and a window counted from the wrong day would quietly report a
...                 trend over rows that are not in it.
...
...                 Nothing fills these three tables yet, so the rows are inserted before the
...                 application is handed the database -- one process owns it.

Library             OgiRecovery
Library             Collections

Test Teardown       Close Everything

Force Tags          recovery


*** Test Cases ***
A New Installation Answers With Nothing Rather Than An Error
    [Documentation]    The state every user starts in. An empty screen is a state, not a fault,
    ...    and the endpoint must say so with data rather than with a 500.
    [Tags]    smoke    api
    Open A Database With No Recovery Data
    Open An Application
    ${body}=    Recovery Json    90
    Should Be Equal    ${body}[sleep]    ${None}
    Should Be Equal    ${body}[hrv]    ${None}
    Should Be Equal    ${body}[daily]    ${None}
    Length Should Be    ${body}[trends]    5
    ...    msg=every metric must be reported, including the ones with no data
    FOR    ${trend}    IN    @{body}[trends]
        Should Be Equal As Integers    ${trend}[days_with_data]    0
        Should Be Equal    ${trend}[trend]    ${None}
        ...    msg=${trend}[metric] drew a line through no days at all
        Should Be True    ${trend}[days_needed] > 0
        ...    msg=${trend}[metric] does not say how many days a line would need
    END

The Three Streams Are Read Independently
    [Documentation]    Sleep arrives in the morning and the all-day figures fill up as the day
    ...    goes on, so one stream being a day behind must not blank the other two. Demanding a
    ...    shared date would blank the screen on most days.
    [Tags]    api
    Open A Database With No Recovery Data
    Seed Sleep Days    1    first_day=2026-12-20
    Seed Daily Days    1    first_day=2026-12-18
    Open An Application
    ${body}=    Recovery Json    90
    # Checked for presence before the day is read: a stream forced onto a shared date comes back
    # as null, and a subscript error names Robot's rules instead of the behaviour that broke.
    Should Not Be Equal    ${body}[sleep]    ${None}
    ...    msg=the night of 2026-12-20 was dropped, so the streams are not read independently
    Should Not Be Equal    ${body}[daily]    ${None}
    ...    msg=the day of 2026-12-18 was dropped because another stream was further ahead
    Should Be Equal    ${body}[sleep][day]    2026-12-20
    Should Be Equal    ${body}[daily][day]    2026-12-18
    ...    msg=the newest day of each stream is reported, not one shared day
    Should Be Equal    ${body}[hrv]    ${None}
    ...    msg=a stream with no rows is absent, while the other two still report

Below The Minimum The Days Are Shown And No Line Is Drawn
    [Documentation]    Six nights is not a trend. The days measured are still returned, because
    ...    withholding the data as well as the claim would hide what was actually recorded.
    [Tags]    smoke
    Open A Database With No Recovery Data
    Seed Daily Days    6    resting_hr_bpm=52    per_day_bpm=-0.4
    ${trend}=    Trend For    resting_hr_bpm    90
    Should Be Equal As Integers    ${trend}[days_with_data]    6
    Length Should Be    ${trend}[points]    6
    ...    msg=the measured days were withheld along with the line
    Should Be Equal    ${trend}[trend]    ${None}
    ...    msg=a line was drawn through six days, below the stated minimum of ${trend}[days_needed]

At The Minimum A Line Appears
    [Documentation]    The boundary itself, from the other side. Seven days is the stated
    ...    minimum, so seven days must produce a line or the figure the interface shows is a lie.
    [Tags]    smoke
    Open A Database With No Recovery Data
    Seed Daily Days    7    resting_hr_bpm=52    per_day_bpm=-0.5
    ${trend}=    Trend For    resting_hr_bpm    90
    Should Be Equal As Integers    ${trend}[days_with_data]    7
    Should Be Equal As Integers    ${trend}[days_needed]    7
    Should Not Be Equal    ${trend}[trend]    ${None}
    ...    msg=seven days met the stated minimum and still got no line

One Forgotten Watch Does Not Move The Line
    [Documentation]    The whole reason the fit is a median of pairwise slopes rather than least
    ...    squares. A resting pulse of 90 on one day of fourteen is a watch left on the table,
    ...    and a line that chased it would report a rising pulse through a falling fortnight.
    ...
    ...    Planted drift: -0.4 bpm a day over fourteen days, so -5.2 bpm across the window.
    [Tags]    smoke
    Open A Database With No Recovery Data
    Seed Daily Days    14    resting_hr_bpm=55    per_day_bpm=-0.4
    ...    outlier_on_day=6    outlier_resting_hr_bpm=90
    ${trend}=    Trend For    resting_hr_bpm    30
    Should Be Equal As Integers    ${trend}[days_with_data]    14
    ...    msg=the wild day must be reported, not dropped
    ${slope}=    Set Variable    ${trend}[trend][slope_per_day]
    Should Be True    ${slope} < -0.35 and ${slope} > -0.45
    ...    msg=the planted drift was -0.4 bpm a day; the fit returned ${slope}
    ${change}=    Set Variable    ${trend}[trend][change_over_span]
    Should Be True    ${change} < -4.5 and ${change} > -6.0
    ...    msg=the planted change was -5.2 bpm; the fit returned ${change}
    Should Be Equal As Integers    ${trend}[trend][span_days]    13
    ...    msg=fourteen days span thirteen; the fit reported ${trend}[trend][span_days]

The Wild Day Is Still In The Points
    [Documentation]    Robust is not the same as hidden. The athlete decides whether a reading
    ...    was training or a forgotten timer, so every measured day is sent even when the fit
    ...    ignores it.
    Open A Database With No Recovery Data
    Seed Daily Days    14    resting_hr_bpm=55    per_day_bpm=-0.4
    ...    outlier_on_day=6    outlier_resting_hr_bpm=90
    ${trend}=    Trend For    resting_hr_bpm    30
    ${values}=    Evaluate    [point["value"] for point in $trend["points"]]
    Should Contain    ${values}    ${90.0}
    ...    msg=the day the fit ignored was removed from the data as well

A Row Outside The Window Is Outside Every Window
    [Documentation]    A row 400 days old appears in no window, not even the longest the API
    ...    allows. This is about the lower bound only: in this fixture the newest row is today,
    ...    so it says nothing about which end the window is counted from. The test below does
    ...    that, and the two are separate on purpose.
    Open A Database With No Recovery Data
    Seed Daily Days    8    resting_hr_bpm=52
    ${far}=    Seed One Day Far Outside Any Window    resting_hr_bpm
    ${short}=    Trend For    resting_hr_bpm    90
    ${longest}=    Trend For    resting_hr_bpm    365
    Should Be Equal As Integers    ${short}[days_with_data]    8
    ...    msg=${far} was counted in a 90-day window
    Should Be Equal As Integers    ${longest}[days_with_data]    8
    ...    msg=${far} was counted in the longest window the API allows

A Window Ends Today, Not At The Last Row
    [Documentation]    Ten days that ended two hundred days ago. A 90-day window must find none
    ...    of them, because "the last 90 days" has to shrink when the watch has not been worn --
    ...    otherwise a fortnight from last spring is reported as this quarter's trend.
    ...
    ...    This is the fixture the test above cannot be: everywhere else the newest row is
    ...    today, so counting from today and counting from the newest row give the same answer.
    [Tags]    smoke
    Open A Database With No Recovery Data
    ${newest}=    Seed Daily Days Ending Days Ago    10    200
    ${recent}=    Trend For    resting_hr_bpm    90
    Should Be Equal As Integers    ${recent}[days_with_data]    0
    ...    msg=rows ending ${newest} were counted as the last 90 days
    Should Be Equal    ${recent}[trend]    ${None}
    ...    msg=a trend was drawn for a window in which nothing was measured
    ${year}=    Trend For    resting_hr_bpm    365
    Should Be Equal As Integers    ${year}[days_with_data]    10
    ...    msg=the rows are in the table and a year-long window must find them

Every Metric Reads Its Own Column
    [Documentation]    Five metrics across three tables. A metric wired to the wrong column
    ...    would still return a plausible trend, so each is seeded on its own and checked twice:
    ...    the metrics reading the other tables come back empty, and the value this one returns
    ...    is the value its own column was seeded with.
    ...
    ...    Two checks, because neither alone is enough. Sleep's duration and its score share a
    ...    table and the seeder writes both columns on every night, so emptiness can say nothing
    ...    about that pair -- swap the two and both still report nine days. Only the value
    ...    separates them. The earlier version of this test asserted emptiness across all four
    ...    others and said so in its own documentation; it was never true, which is why it only
    ...    logged.
    FOR    ${metric}    IN    @{{ ["sleep_duration_s", "sleep_score", "hrv_last_night_ms", "resting_hr_bpm", "avg_stress"] }}
        Close Everything
        Open A Database With No Recovery Data
        Run Keyword    Seed The Table Behind    ${metric}
        ${trend}=    Trend For    ${metric}    90
        Should Be True    ${trend}[days_with_data] > 0
        ...    msg=${metric} read no rows from the table its own column lives in
        # The value, not only the count. Two columns swapped inside one table -- sleep's duration
        # and its score, say -- would each still return a plausible row count.
        ${seeded}=    Seeded Value For    ${metric}
        ${read}=    Set Variable    ${trend}[points][0][value]
        Should Be Equal As Numbers    ${read}    ${seeded}
        ...    msg=${metric} came back as ${read} where ${seeded} was seeded, so it read another column
        ${mine}=    Table Behind    ${metric}
        FOR    ${other}    IN    @{{ ["sleep_duration_s", "sleep_score", "hrv_last_night_ms", "resting_hr_bpm", "avg_stress"] }}
            ${theirs}=    Table Behind    ${other}
            IF    "${theirs}" != "${mine}"
                ${their}=    Trend For    ${other}    90
                Should Be Equal As Integers    ${their}[days_with_data]    0
                ...    msg=${other} reads ${theirs} and reported days when only ${mine} was seeded
            END
        END
    END

Which Way Is Better Is Not Left To The Interface To Guess
    [Documentation]    A rising resting pulse and a rising variability mean opposite things. The
    ...    direction travels with the metric, so no screen can colour both the same way.
    ${pairs}=    Create Dictionary
    ...    sleep_duration_s=higher    sleep_score=higher    hrv_last_night_ms=higher
    ...    resting_hr_bpm=lower    avg_stress=lower
    FOR    ${metric}    ${expected}    IN    &{pairs}
        ${direction}=    Metric Direction    ${metric}
        Should Be Equal    ${direction}    ${expected}
        ...    msg=${metric} is reported as "${direction}" is better, which is backwards
    END

A Metric That Does Not Exist Is Refused, Not Answered
    [Documentation]    In the analytics it raises; over HTTP the path names a thing and there is
    ...    no such thing, so it is a 404 and not a 400.
    [Tags]    api
    Open A Database With No Recovery Data
    ${refusal}=    Trend Was Rejected    sleep_quality_vibes
    Should Be Equal    ${refusal}[outcome]    rejected
    ...    msg=an unknown metric was answered instead of refused
    Should Contain    ${refusal}[message]    sleep_quality_vibes
    Open An Application
    ${answer}=    Recovery Error    /api/recovery/sleep_quality_vibes
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    unknown_metric

A Window The API Will Not Serve Is Refused Before It Reaches The Query
    [Documentation]    The bounds live on the endpoint, so a window of nought days or of a
    ...    thousand never reaches the database at all.
    [Tags]    api
    Open A Database With No Recovery Data
    Open An Application
    ${none}=    Recovery Status    /api/recovery?days=0
    Should Be Equal As Integers    ${none}    422
    ...    msg=a window of no days was accepted instead of refused
    ${too_long}=    Recovery Status    /api/recovery?days=1000
    Should Be Equal As Integers    ${too_long}    422
    ...    msg=a window of a thousand days was accepted; the cap is 365
    ${allowed}=    Recovery Status    /api/recovery?days=365
    Should Be Equal As Integers    ${allowed}    200
    ...    msg=the longest allowed window was refused

Today Is The Athlete's Day, Not The Server's
    [Documentation]    A window has to be counted from a day, and the machine's date is not it.
    ...    Somebody whose watch records in Auckland and whose computer is in Warsaw would
    ...    otherwise lose or gain a day at the edge of every window.
    ...
    ...    Asserted against a fixed instant. Half past eleven at night in London on the 21st is
    ...    already the 22nd in Warsaw and in Auckland, so each zone has one right answer and a
    ...    zone that was ignored gives a wrong one. Compared as a relationship instead, the test
    ...    would hold just as well if the zone never reached the clock at all.
    ${instant}=    Set Variable    2026-12-21T23:30:00+00:00
    Should Be Equal    ${{ $instant and "Europe/Warsaw" }}    Europe/Warsaw
    ${warsaw}=    Today In At    Europe/Warsaw    ${instant}
    ${auckland}=    Today In At    Pacific/Auckland    ${instant}
    ${utc}=    Today In At    UTC    ${instant}
    Should Be Equal    ${utc}    2026-12-21
    ...    msg=the instant itself is the 21st in UTC
    Should Be Equal    ${warsaw}    2026-12-22
    ...    msg=an hour past midnight in Warsaw is already the next day
    Should Be Equal    ${auckland}    2026-12-22
    ...    msg=Auckland is thirteen hours ahead in December and is also on the next day
    ${nonsense}=    Today In At    Mars/Olympus    ${instant}
    Should Be Equal    ${nonsense}    ${utc}
    ...    msg=an unknown zone must fall back to UTC rather than fail, as the importer does
    # And the zone still reaches the clock when no instant is given, which is how it is called.
    ${live}=    Today In    Europe/Warsaw
    Should Not Be Empty    ${live}

A Night's Stages Are Stored And Returned
    [Documentation]    The screen draws the night as one bar, so the four stages have to arrive
    ...    with it. Their sum is the night, which is what makes the bar readable.
    [Tags]    api
    Open A Database With No Recovery Data
    Seed Sleep Days    1    first_day=2026-12-20    duration_s=28800    stages=${True}
    Open An Application
    ${body}=    Recovery Json    90
    ${night}=    Set Variable    ${body}[sleep]
    ${sum}=    Evaluate
    ...    $night["deep_s"] + $night["light_s"] + $night["rem_s"] + $night["awake_s"]
    Should Be True    abs(${sum} - ${night}[duration_s]) < 1.0
    ...    msg=the stages add up to ${sum} s against a night of ${night}[duration_s] s

One Request Carries Every Trend The Screen Draws
    [Documentation]    Five charts, one round trip. Five requests for a handful of numbers each
    ...    would cost more in latency than the numbers are worth, and the budget says no polling.
    [Tags]    api
    Open A Database With No Recovery Data
    Seed Sleep Days    10
    Seed Hrv Days    10
    Seed Daily Days    10
    Open An Application
    ${body}=    Recovery Json    30
    Should Be Equal As Integers    ${body}[window_days]    30
    Length Should Be    ${body}[trends]    5
    ${metrics}=    Evaluate    [trend["metric"] for trend in $body["trends"]]
    ${known}=    Known Metrics
    Lists Should Be Equal    ${metrics}    ${known}
    ...    msg=the response must carry every metric the analytics knows, in a stable order

One Metric Can Be Asked For On Its Own
    [Documentation]    For a chart the reader has widened: the window changes for one series
    ...    without refetching the other four.
    [Tags]    api
    Open A Database With No Recovery Data
    ${last}=    Seed Daily Days Ending On The Real Today    20    resting_hr_bpm=50
    Open An Application
    ${body}=    Recovery Metric Json    resting_hr_bpm    14
    Should Be Equal    ${body}[metric]    resting_hr_bpm
    Should Be Equal As Integers    ${body}[window_days]    14
    Should Be Equal As Integers    ${body}[days_with_data]    14
    ...    msg=a 14-day window over twenty seeded days must report fourteen
    # The endpoint resolves its own today, so the fixture has to end on the same day. Asserted,
    # because a fixture that ends a day earlier still reports fourteen and the drift would only
    # show up as a window that quietly stops containing the newest day.
    ${newest}=    Set Variable    ${body}[points][-1][day]
    Should Be Equal    ${newest}    ${last}
    ...    msg=the newest day in the window must be the newest day seeded


*** Keywords ***
Seed The Table Behind
    [Documentation]    Put rows in the one table a metric reads, and nowhere else.
    [Arguments]    ${metric}
    IF    "${metric}" in ("sleep_duration_s", "sleep_score")
        Seed Sleep Days    9
    ELSE IF    "${metric}" == "hrv_last_night_ms"
        Seed Hrv Days    9
    ELSE
        Seed Daily Days    9
    END
