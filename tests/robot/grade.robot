*** Settings ***
Documentation       Grade-adjusted pace: what a run would have covered on the level for the same
...                 energy, by Minetti and colleagues' curve (J Appl Physiol 93:1039-1046, 2002).
...
...                 The curve is checked against the paper's own measurements, not against the
...                 module's constants: the coefficients are typed into this suite from the paper,
...                 and the measured means and deviations from its Table 2. Runs are synthetic,
...                 with the ground under them planted so the answer is known before the code runs.
...                 See src/open_garmin_insights/analytics/grade.py and docs/adr/0025-progress.md.

Library             OgiClassify
Library             Collections

Force Tags          progress    grade
Test Setup          Open An Empty Database
Test Teardown       Close The Database


*** Variables ***
# Minetti et al. 2002, legend of Fig. 1, p. 1041, running: i^5 down to i^0, J/kg/m.
@{PAPER}            155.4    -30.4    -43.3    46.3    19.5    3.6
# Table 2, p. 1042: the gradient, then the measured mean and SD of the cost of running.
@{MEASURED}
...                 -0.45 3.92 0.81    -0.40 3.49 0.47    -0.35 2.81 0.54    -0.30 2.43 0.50
...                 -0.20 1.73 0.36    -0.10 1.93 0.45    0 3.40 0.24    0.10 5.77 0.60
...                 0.20 8.92 0.84    0.30 12.52 0.62    0.35 14.43 1.08    0.40 16.83 0.88
...                 0.45 18.93 1.74


*** Test Cases ***
The Curve Is The Paper's, And Lies Within Its Own Measurements
    [Documentation]    The polynomial against the coefficients as printed, and against what the
    ...    paper measured on the treadmill: every fitted value lies within one standard
    ...    deviation of the mean measured at that gradient. A coefficient typed with the wrong
    ...    sign would fail both.
    [Tags]    smoke
    FOR    ${entry}    IN    @{MEASURED}
        ${gradient}    ${mean}    ${sd}=    Evaluate    [float(x) for x in $entry.split()]
        ${expected}=    Evaluate    sum(float(c) * (${gradient}) ** (5 - k) for k, c in enumerate($PAPER))
        ${cost}=    Minetti Running Cost    ${gradient}
        Should Be True    abs(${cost} - ${expected}) < 1e-9
        ...    msg=at ${gradient} the module gives ${cost}, the paper's polynomial ${expected}
        Should Be True    abs(${cost} - ${mean}) <= ${sd}
        ...    msg=at ${gradient} the curve gives ${cost}, the paper measured ${mean} +/- ${sd}
    END

The Level Is The Level, Downhill Is Cheaper Down To A Point, And The Edges Hold
    [Documentation]    A metre on the level is worth exactly one level metre. The cheapest
    ...    running is on a moderate descent -- the paper measured it at -0.20 -- and steeper
    ...    than that it costs more again. Beyond the measured -0.45 to +0.45 the curve is held
    ...    at its edge, never extrapolated.
    ${level}=    Level Ratio    0
    Should Be Equal As Numbers    ${level}    1.0
    ${cheapest}=    The Cheapest Gradient
    Should Be True    -0.25 <= ${cheapest} <= -0.15
    ...    msg=the cheapest gradient came out at ${cheapest}, the paper measured -0.20
    ${steep_down}=    Level Ratio    -0.45
    ${steeper_down}=    Level Ratio    -0.70
    Should Be Equal As Numbers    ${steep_down}    ${steeper_down}
    ${steep_up}=    Level Ratio    0.45
    ${steeper_up}=    Level Ratio    0.70
    Should Be Equal As Numbers    ${steep_up}    ${steeper_up}

A Run Up A Steady Gradient Is Worth More Level Metres Than It Covered
    [Documentation]    Forty minutes at 5% throughout: every stretch is at exactly 0.05, so the
    ...    grade-adjusted speed is the moving speed times Cr(0.05) / Cr(0), computed here from
    ...    the paper's coefficients.
    ${run}=    Add An Easy Run    minutes=40
    Give The Run A Gradient    ${run}    0.05
    ${graded}=    Grade Adjusted    ${run}
    ${ratio}=    Evaluate
    ...    sum(float(c) * 0.05 ** (5 - k) for k, c in enumerate($PAPER)) / float($PAPER[5])
    ${expected}=    Evaluate    ${graded}[speed_mps] * ${ratio}
    Should Be True    abs(${graded}[grade_adjusted_speed_mps] - ${expected}) < 1e-6
    ...    msg=expected ${expected} m/s, got ${graded}[grade_adjusted_speed_mps]
    Should Be True    ${graded}[grade_adjusted_speed_mps] > ${graded}[speed_mps]
    Should Be Equal As Numbers    ${graded}[coverage]    1.0

An Out-And-Back Is Not Free: The Climb Costs More Than The Descent Gives Back
    [Documentation]    Up at 5% to the turn and back down at 5%, finishing where it began. The
    ...    climb gained back on the descent is the same, but the curve is not symmetric, so the
    ...    round trip is worth more level metres than its length: the mean of Cr(+0.05) and
    ...    Cr(-0.05) over Cr(0). One stretch straddles the turn, hence the tolerance.
    ${run}=    Add An Easy Run    minutes=40
    Give The Run An Out And Back    ${run}    0.05
    ${graded}=    Grade Adjusted    ${run}
    ${up}=    Evaluate    sum(float(c) * 0.05 ** (5 - k) for k, c in enumerate($PAPER))
    ${down}=    Evaluate    sum(float(c) * (-0.05) ** (5 - k) for k, c in enumerate($PAPER))
    ${expected}=    Evaluate    ${graded}[speed_mps] * (${up} + ${down}) / 2 / float($PAPER[5])
    Should Be True
    ...    abs(${graded}[grade_adjusted_speed_mps] - ${expected}) <= 0.005 * ${expected}
    ...    msg=expected about ${expected} m/s, got ${graded}[grade_adjusted_speed_mps]
    Should Be True    ${graded}[grade_adjusted_speed_mps] > ${graded}[speed_mps]

A Jittering Altitude Sensor On Level Ground Is Still Level Ground
    [Documentation]    A metre up and down again on alternate samples, two seconds and about six
    ...    metres apart, on ground that is level. Taken sample by sample that is a gradient of
    ...    about +-0.18, and because the curve is convex the climbs would cost far more than the
    ...    descents give back -- some forty per cent on top of the real speed. Over a stretch of
    ...    a hundred metres the jitter is a gradient of 0.01 at most, and the run stays level.
    ${run}=    Add An Easy Run    minutes=40
    Give The Run A Jittering Level    ${run}    1.0
    ${graded}=    Grade Adjusted    ${run}
    Should Be True
    ...    abs(${graded}[grade_adjusted_speed_mps] - ${graded}[speed_mps]) <= 0.01 * ${graded}[speed_mps]
    ...    msg=level ground came out at ${graded}[grade_adjusted_speed_mps] m/s against ${graded}[speed_mps]

A Climb While The Watch Was Stopped Is Not A Climb
    [Documentation]    Level ground, but fifty metres higher after a thirty-minute stop than
    ...    before it -- a car ride, or a barometer drifting while the watch slept. The stop is
    ...    a pause, and a pause counts for nothing: not its time, and not its climb.
    ${run}=    Add A Run With A Stopped Watch
    Give The Run A Climb While Stopped    ${run}    50
    ${graded}=    Grade Adjusted    ${run}
    Should Be Equal As Numbers    ${graded}[grade_adjusted_speed_mps]    ${graded}[speed_mps]
    ...    precision=9    msg=the climb across the stop was counted

Without Enough Altitude There Is No Grade-Adjusted Figure
    [Documentation]    Altitude on the first 70% of the distance only. An adjustment over part
    ...    of a run is not the run's, so there is none -- not the moving speed under another
    ...    name. A run with no altitude at all has none either.
    ${partial}=    Add An Easy Run    minutes=40
    Give The Run Altitude On Only    ${partial}    0.7
    ${graded}=    Grade Adjusted    ${partial}
    Should Be Equal    ${graded}    ${None}
    ${bare}=    Add An Easy Run    minutes=30    days_before=1
    ${none}=    Grade Adjusted    ${bare}
    Should Be Equal    ${none}    ${None}

A Running Trend Carries It Beside The Speed, And Only Outdoors
    [Documentation]    Through the trend itself: an outdoor run's point carries its moving speed
    ...    and its grade-adjusted speed as confounders; a treadmill run's carries neither, and
    ...    neither does a ride, whose curve this is not. The trend's own value is untouched.
    ${runs}=    Add A Season Of Improving Runs    count=8    every_days=4    gain_per_session=0.0
    FOR    ${run}    IN    @{runs}
        Give The Run A Gradient    ${run}    0.03
    END
    ${treadmill}=    Add An Easy Run    days_before=1    sub_sport=treadmill
    Give The Run A Gradient    ${treadmill}    0.03
    Classify
    ${answer}=    Progress Trend    running    easy    efficiency
    ${outdoor}=    Evaluate    [s for s in $answer["series"] if not s["held_constant"]["indoor"]][0]
    ${point}=    Set Variable    ${outdoor}[points][-1]
    ${graded}=    Grade Adjusted    ${point}[activity_id]
    Should Be Equal As Numbers    ${point}[confounders][grade_adjusted_speed_mps]
    ...    ${graded}[grade_adjusted_speed_mps]    precision=3
    Should Be Equal As Numbers    ${point}[confounders][speed_mps]    ${graded}[speed_mps]
    ...    precision=3
    ${indoor}=    Evaluate    [s for s in $answer["series"] if s["held_constant"]["indoor"]][0]
    Should Be Equal    ${indoor}[points][0][confounders][grade_adjusted_speed_mps]    ${None}
    Should Be Equal    ${indoor}[points][0][confounders][speed_mps]    ${None}
