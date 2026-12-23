*** Settings ***
Documentation       Session types: what kind of session an activity was, from its samples alone.
...
...                 Every threshold is the athlete's own, taken from their earlier sessions of the
...                 same sport; every answer stores the rule that fired and the figures it read;
...                 the athlete's own type wins for ever. Sessions are synthetic and shaped after
...                 what the author's files showed: a usual run of 6:00/km at 140 bpm, repeats,
...                 a run-walk block that is structured but slow, a paddle whose speed follows the
...                 current. See docs/adr/0024-session-types.md.

Library             OgiClassify
Library             Collections

Force Tags          classify
Test Setup          Open An Empty Database
Test Teardown       Close The Database


*** Test Cases ***
Repeats Above The Athlete's Own Fast Pace Are Intervals, With The Set Described
    [Tags]    smoke
    Add A History Of Easy Runs
    ${id}=    Add An Interval Session
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[session_type]    intervals
    Should Be Equal    ${answer}[rule]    work_segments
    Should Be Equal As Integers    ${answer}[features][segments]    6
    Should Be True    110 <= ${answer}[features][segment_s] <= 140
    ...    msg=a 2:00 repeat was measured as ${answer}[features][segment_s] s
    Should Be True    450 <= ${answer}[features][segment_m] <= 560
    Should Be True    ${answer}[thresholds][fast] < 3.0
    ...    msg=the fast threshold is not the athlete's own: ${answer}[thresholds]
    Should Be Equal As Integers    ${answer}[window_sessions]    8

Short Flat-Out Repeats Are Sprints
    Add A History Of Easy Runs
    ${id}=    Add A Sprint Session
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[session_type]    sprint
    Should Be True    ${answer}[features][segment_s] <= 30

Structure Without Intensity Is Not Intervals
    [Documentation]    A run-walk block alternates as regularly as any set, but nothing in it is
    ...    faster than the athlete's usual. Laps would have called it intervals.
    [Tags]    smoke
    Add A History Of Easy Runs
    ${id}=    Add A Run Walk Session
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Not Be Equal    ${answer}[session_type]    intervals
    Should Be Equal    ${answer}[session_type]    easy

Fast Downhill Stretches Of Irregular Length Are Not A Set
    Add A History Of Easy Runs
    ${id}=    Add A Hilly Easy Run
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[session_type]    easy

A Sustained Block Is Tempo, Or Threshold When Pace And Heart Rate Are Both Higher
    Add A History Of Easy Runs
    ${tempo}=    Add A Sustained Block    minutes=25    speed=3.2    hr=150
    ${threshold}=    Add A Sustained Block    days_before=0.5    minutes=20    speed=3.4    hr=165
    Classify
    ${answer}=    Session Type Of    ${tempo}
    Should Be Equal    ${answer}[session_type]    tempo
    Should Be True    ${answer}[features][block_s] >= 1200
    ${answer}=    Session Type Of    ${threshold}
    Should Be Equal    ${answer}[session_type]    threshold

A Fast Block At The Athlete's Usual Heart Rate Is Not Tempo
    [Documentation]    A fitter athlete runs faster at the same effort. Against their earlier
    ...    paces every run looks fast; against their heart rate it does not.
    Add A History Of Easy Runs
    ${id}=    Add A Sustained Block    minutes=25    speed=3.2    hr=140
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Not Be Equal    ${answer}[session_type]    tempo
    Should Not Be Equal    ${answer}[session_type]    threshold

Long, Recovery And Easy Come From The Athlete's Own Durations And Effort
    Add A History Of Easy Runs
    ${long}=    Add An Easy Run    minutes=75
    ${recovery}=    Add An Easy Run    days_before=0.5    minutes=25    speed=2.5    hr=128
    ${easy}=    Add An Easy Run    days_before=0.25    minutes=35
    Classify
    ${answer}=    Session Type Of    ${long}
    Should Be Equal    ${answer}[session_type]    long
    ${answer}=    Session Type Of    ${recovery}
    Should Be Equal    ${answer}[session_type]    recovery
    ${answer}=    Session Type Of    ${easy}
    Should Be Equal    ${answer}[session_type]    easy

Without Enough Earlier Sessions The Answer Is Unclassified, With The Count
    [Tags]    smoke
    Add A History Of Easy Runs    count=3
    ${id}=    Add An Interval Session
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[session_type]    unclassified
    Should Be Equal    ${answer}[rule]    no_history
    Should Be Equal As Integers    ${answer}[features][sessions]    3
    Should Be Equal As Integers    ${answer}[features][needed]    5

Earlier Sessions Beyond The Window Are Not The Athlete's Usual
    [Documentation]    Ninety days: a block of runs from before a long break must not set the
    ...    pace every run after it is judged against.
    Add A History Of Easy Runs    last_days_before=100
    ${id}=    Add An Easy Run
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[rule]    no_history
    Should Be Equal As Integers    ${answer}[features][sessions]    0

A Session Too Short To Say Anything Is Unclassified
    Add A History Of Easy Runs
    ${id}=    Add An Easy Run    minutes=8
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[session_type]    unclassified
    Should Be Equal    ${answer}[rule]    too_short

A Stopped Watch Counts No Time
    Add A History Of Easy Runs
    ${id}=    Add A Run With A Stopped Watch
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be True    2300 <= ${answer}[features][moving_s] <= 2450
    ...    msg=a 30-minute pause was counted as moving: ${answer}[features][moving_s] s

A Paddle's Speed Never Decides Its Type
    [Documentation]    Current and wind move a boat far more than form does: on the author's
    ...    paddles the efficiency change followed the speed change at r = -0.86. Two paddles at
    ...    one heart rate get one type, however differently the water carried them.
    [Tags]    smoke
    Add A History Of Paddles
    ${still}=    Add A Paddle
    ${current}=    Add A Paddle    days_before=0.5    second_speed=2.7
    Classify
    ${a}=    Session Type Of    ${still}
    ${b}=    Session Type Of    ${current}
    Should Be Equal    ${a}[features][intensity]    heart_rate
    Should Be Equal    ${a}[session_type]    ${b}[session_type]
    Should Be Equal    ${a}[session_type]    easy

A Heart Rate Above A Paddler's Usual But Low In Their Own Zones Is Not Tempo
    [Documentation]    110 bpm was above the author's usual paddling heart rate and 57% of their
    ...    maximum. Percentiles alone called it threshold.
    Add A History Of Paddles
    ${id}=    Add A Paddle    hr=112    minutes=60
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Not Be Equal    ${answer}[session_type]    tempo
    Should Not Be Equal    ${answer}[session_type]    threshold

A Ride Is Measured In Power Where A Meter Recorded It, And In Speed Where Not
    FOR    ${n}    IN RANGE    6
        Add A Ride    days_before=${{ 3 + 3 * ${n} }}    seed=${{ 300 + ${n} }}
    END
    ${with}=    Add A Ride    with_power=${True}
    ${without}=    Add A Ride    days_before=0.5    with_power=${False}
    Classify
    ${a}=    Session Type Of    ${with}
    ${b}=    Session Type Of    ${without}
    Should Be Equal    ${a}[features][intensity]    power
    Should Be Equal    ${b}[features][intensity]    speed

A Sport The Rules Do Not Know Gets No Type
    ${walk}=    Add A Walk
    Classify
    ${answer}=    Session Type Of    ${walk}
    Should Be Empty    ${answer}
    ${refused}=    Set The Override    ${walk}    easy
    Should Be Equal    ${refused}[code]    session_type_not_for_sport

The Answer Does Not Depend On The Order The Files Arrived In
    [Documentation]    A session's history is the sessions before it, however they arrived. The
    ...    same season typed oldest-first and newest-first, in batches, ends identical.
    [Tags]    smoke
    ${oldest}=    Answers After Writing In Order    oldest first
    ${newest}=    Answers After Writing In Order    newest first
    Length Should Be    ${oldest}    14
    Lists Should Be Equal    ${oldest}    ${newest}

The Athlete's Own Type Survives Reclassification, A Re-Sync And New Rules
    [Tags]    smoke
    Add A History Of Easy Runs
    ${id}=    Add An Easy Run
    Classify
    ${result}=    Set The Override    ${id}    race
    Should Be Equal    ${result}[code]    ${None}
    Mark The Activity Changed    ${id}
    Mark Classified By Older Rules
    ${count}=    Classify
    Should Be True    ${count} > 0    msg=nothing was classified again
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[override_type]    race
    Should Be Equal    ${answer}[effective]    race
    Should Be Equal    ${answer}[session_type]    easy
    ...    msg=the rules' own answer is kept beside the override, not replaced by it
    Set The Override    ${id}    ${EMPTY}
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[override_type]    ${None}
    Should Be Equal    ${answer}[effective]    easy

An Override Before Any Classification Is Kept, And The Rules Fill In Beside It
    Add A History Of Easy Runs
    ${id}=    Add An Interval Session
    Set The Override    ${id}    tempo
    Classify
    ${answer}=    Session Type Of    ${id}
    Should Be Equal    ${answer}[override_type]    tempo
    Should Be Equal    ${answer}[session_type]    intervals

An Unknown Type Or Activity Is Refused With A Code
    Add A History Of Easy Runs    count=1
    ${refused}=    Set The Override    missing    easy
    Should Be Equal    ${refused}[code]    activity_not_found
    Should Be Equal As Integers    ${refused}[status]    404
    ${ids}=    Add A History Of Easy Runs    count=1    last_days_before=1
    ${refused}=    Set The Override    ${ids}[0]    jogging
    Should Be Equal    ${refused}[code]    session_type_unknown

Reading Types Brings Them Up To Date First
    [Documentation]    After an upgrade that changes the rules, the first read reclassifies, so
    ...    the list, an activity and the MCP tool never show an answer from older rules -- and
    ...    nothing has to run at start-up for it.
    FOR    ${how}    IN    the list    one activity    session_types    progress_trend
    ...    the progress catalogue
        Add A History Of Easy Runs    count=6
        Classify
        Mark Classified By Older Rules
        ${versions}=    Versions After Reading    ${how}
        ${expected}=    Evaluate    [__import__("open_garmin_insights.analytics.classify").analytics.classify.CLASSIFIER_VERSION] * len($versions)
        Should Be Equal    ${versions}    ${expected}    msg=reading ${how} served answers from older rules
    END

A Read During Another Thread's Classifying Serves What Is Stored
    [Documentation]    Reclassifying after a change of rules can take half a minute on a long
    ...    history, holding the write lock. A second read must not queue behind it: it comes back
    ...    with the stored answers, and the next read after the lock is free brings them up to date.
    Add A History Of Easy Runs    count=6
    Classify
    Mark Classified By Older Rules
    ${during}=    Reading The List While Another Thread Holds    the classifying lock
    Should Not Be True    ${during}[blocked]    msg=the read queued behind another thread's classifying
    ${old}=    Evaluate    [0] * len($during["versions"])
    Should Be Equal    ${during}[versions]    ${old}    msg=the read classified although another thread held the lock
    ${after}=    Versions After Reading    the list
    ${new}=    Evaluate    [__import__("open_garmin_insights.analytics.classify").analytics.classify.CLASSIFIER_VERSION] * len($after)
    Should Be Equal    ${after}    ${new}

An Ordinary Read Does Not Wait For A Write
    [Documentation]    With nothing to reclassify, reading types takes no lock: a list read while
    ...    an import or a diary entry holds the write lock comes back at once.
    Add A History Of Easy Runs    count=6
    Classify
    ${read}=    Reading The List While Another Thread Holds    the write lock
    Should Not Be True    ${read}[blocked]    msg=reading the list waited for an unrelated write

Typing Again With Nothing New Changes Nothing
    Add A History Of Easy Runs
    ${first}=    Classify
    Should Be Equal As Integers    ${first}    8
    ${second}=    Classify
    Should Be Equal As Integers    ${second}    0

An Upload Types What It Brought In
    [Documentation]    The upload endpoint's own function, end to end: the session gets an
    ...    answer without anyone asking for one.
    ${upload}=    Upload A Run Through The Import
    Should Be Equal    ${upload}[result]    imported
    Should Not Be Empty    ${upload}[type]
    Should Be Equal    ${upload}[type][session_type]    unclassified
