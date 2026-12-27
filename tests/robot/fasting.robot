*** Settings ***
Documentation       The fasting counter's log: a fast is a span, and the log refuses a span it
...                 cannot keep honestly.
...
...                 The table stores when a fast started and when it ended, never a running
...                 count, so most tests here are about the rules a span has to keep: one fast at
...                 a time, no two overlapping, an end after the start, nothing in the future,
...                 and an ended fast staying ended. Each refusal names its rule, because the
...                 screen has to say which one was broken.
...
...                 The other theme is time itself. A fast is the difference of two instants, so
...                 a night when the clocks change lasts the hours that passed, not the hours the
...                 clock showed; and a time without a zone is refused, because which instant it
...                 means cannot be known.
...
...                 See docs/adr/0032-a-fasting-counter.md.

Library             OgiFasting
Library             Collections
Library             String

Test Teardown       Close Everything

Force Tags          fasting


*** Test Cases ***
A New Installation Answers With An Empty Log Rather Than An Error
    [Documentation]    The state every user starts in, and it has to tell "no fast yet" apart
    ...    from "the last fast had no goal", which a null goal alone cannot.
    [Tags]    smoke    api
    Open An Application
    ${answer}=    Get Fasts
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][running]    ${None}
    Should Be Empty    ${answer}[body][ended]
    Should Be Equal As Integers    ${answer}[body][ended_total]    0
    Should Not Be True    ${answer}[body][has_fasted]
    Should Be Equal    ${answer}[body][last_goal_hours]    ${None}

A Fast Runs Until It Is Ended, And Its Length Is The Span Between
    [Tags]    smoke
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    16.5
    ${started}=    Start A Fast    started_at=${start}    goal_hours=16
    Should Be Equal    ${started}[code]    ${None}
    Should Be Equal    ${started}[fast][ended_at]    ${None}
    Should Be Equal    ${started}[fast][duration_s]    ${None}
    ...    msg=a running fast reported a length, which only the screen's clock can know
    ${log}=    The Fasting Log
    Should Be Equal    ${log}[running][fast_id]    ${started}[fast][fast_id]
    Should Be Empty    ${log}[ended]
    ${ended}=    End The Fast    ${started}[fast][fast_id]
    Should Be Equal    ${ended}[code]    ${None}
    Should Be Equal As Numbers    ${ended}[fast][duration_s]    59400
    ${log}=    The Fasting Log
    Should Be Equal    ${log}[running]    ${None}
    Length Should Be    ${log}[ended]    1

A Second Fast Cannot Start While One Runs
    [Documentation]    One person keeps one fast. Two running would give "how long since I ate"
    ...    two answers.
    [Tags]    smoke
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    3
    Start A Fast    started_at=${start}
    ${second}=    Start A Fast
    Should Be Equal    ${second}[code]    fast_running
    ${rows}=    Rows In The Fast Table
    Should Be Equal As Integers    ${rows}    1

A Fast Cannot Start Before The Previous One Ended, But May Start As It Ended
    [Documentation]    Starting inside the last fast would say the person was fasting twice at
    ...    once. Touching is allowed: a fast that ends as the next begins shares no time.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${first_start}=    Hours Before    ${now}    40
    ${first_end}=    Hours Before    ${now}    20
    ${first}=    Start A Fast    started_at=${first_start}
    End The Fast    ${first}[fast][fast_id]    ended_at=${first_end}
    ${inside}=    Hours Before    ${now}    21
    ${refused}=    Start A Fast    started_at=${inside}
    Should Be Equal    ${refused}[code]    fast_overlaps_another
    ${touching}=    Start A Fast    started_at=${first_end}
    Should Be Equal    ${touching}[code]    ${None}

Nothing Is In The Future, Beyond A Minute For Two Clocks That Disagree
    [Documentation]    The browser reads its own clock and the server its own, a moment apart,
    ...    so "now" from the browser may be a few seconds ahead. Two minutes is not that.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${ahead}=    Hours Before    ${now}    -0.0333
    ${refused}=    Start A Fast    started_at=${ahead}
    Should Be Equal    ${refused}[code]    fast_in_the_future
    ${slightly}=    Hours Before    ${now}    -0.0083
    ${taken}=    Start A Fast    started_at=${slightly}
    Should Be Equal    ${taken}[code]    ${None}

An End In The Future Is Refused As Well
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    5
    ${fast}=    Start A Fast    started_at=${start}
    ${later}=    Hours Before    ${now}    -1
    ${refused}=    End The Fast    ${fast}[fast][fast_id]    ended_at=${later}
    Should Be Equal    ${refused}[code]    fast_in_the_future

A Fast Ends After It Starts
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    5
    ${fast}=    Start A Fast    started_at=${start}
    ${same}=    End The Fast    ${fast}[fast][fast_id]    ended_at=${start}
    Should Be Equal    ${same}[code]    fast_ends_before_it_starts
    ${before}=    Hours Before    ${now}    6
    ${earlier}=    End The Fast    ${fast}[fast][fast_id]    ended_at=${before}
    Should Be Equal    ${earlier}[code]    fast_ends_before_it_starts

An Ended Fast Stays Ended, And A Running One Is Ended Only By Ending It
    [Documentation]    Reopening a fast would have to be checked against the next one's start;
    ...    an accidental end is moved or the fast deleted instead. Setting an end through a
    ...    correction would be a second way to end a fast, so it is refused.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    5
    ${fast}=    Start A Fast    started_at=${start}
    ${end}=    Hours Before    ${now}    1
    ${through_a_correction}=    Change The Fast    ${fast}[fast][fast_id]    ended_at=${end}
    Should Be Equal    ${through_a_correction}[code]    fast_running
    End The Fast    ${fast}[fast][fast_id]
    ${again}=    End The Fast    ${fast}[fast][fast_id]
    Should Be Equal    ${again}[code]    fast_already_ended
    ${moved}=    Change The Fast    ${fast}[fast][fast_id]    ended_at=${end}
    Should Be Equal    ${moved}[code]    ${None}
    Should Be Equal As Numbers    ${moved}[fast][duration_s]    14400

A Time Without A Zone Is Refused, Not Guessed
    [Documentation]    "06:00" names a different instant in every zone. The browser always sends
    ...    an offset; anything else is refused rather than read as the server's zone or UTC.
    [Tags]    api
    Open A Database With No Fasts
    ${direct}=    A Start Given Without A Zone
    Should Be Equal    ${direct}[code]    time_without_zone
    Open An Application
    ${body}=    Create Dictionary    started_at=2026-12-27T06:00:00
    ${answer}=    Post Fast    ${body}
    Should Be Equal As Integers    ${answer}[status]    422
    Should Be Equal    ${answer}[body][code]    time_without_zone

A Fast Across The Autumn Clock Change Lasts The Hours That Passed
    [Documentation]    From 20:00 on Saturday to 12:00 on Sunday reads as 16 hours on the wall,
    ...    and on the night the clocks go back it was 17. Computed from instants, as stored.
    Open A Database With No Fasts
    ${fast}=    Start A Fast    started_at=2026-10-24T20:00:00+02:00    goal_hours=16
    ${ended}=    End The Fast    ${fast}[fast][fast_id]    ended_at=2026-10-25T12:00:00+01:00
    Should Be Equal As Numbers    ${ended}[fast][duration_s]    61200
    Should Be Equal    ${ended}[fast][started_at]    2026-10-24T18:00:00+00:00

A Fast Across The Spring Clock Change Lasts The Hours That Passed
    Open A Database With No Fasts
    ${now}=    Set Variable    2027-04-01T00:00:00+00:00
    ${fast}=    Start A Fast    started_at=2027-03-27T20:00:00+01:00    now=${now}
    ${ended}=    End The Fast    ${fast}[fast][fast_id]    ended_at=2027-03-28T12:00:00+02:00
    ...    now=${now}
    Should Be Equal As Numbers    ${ended}[fast][duration_s]    54000

Moving A Start Or An End Into Another Fast Is Refused
    [Documentation]    A correction is held to the same rule as a new fast: it may not make two
    ...    fasts share time, in either direction.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${a_start}=    Hours Before    ${now}    60
    ${a_end}=    Hours Before    ${now}    44
    ${b_start}=    Hours Before    ${now}    30
    ${b_end}=    Hours Before    ${now}    14
    ${a}=    Start A Fast    started_at=${a_start}
    End The Fast    ${a}[fast][fast_id]    ended_at=${a_end}
    ${b}=    Start A Fast    started_at=${b_start}
    End The Fast    ${b}[fast][fast_id]    ended_at=${b_end}
    ${into_a}=    Hours Before    ${now}    50
    ${refused}=    Change The Fast    ${b}[fast][fast_id]    started_at=${into_a}
    Should Be Equal    ${refused}[code]    fast_overlaps_another
    ${into_b}=    Hours Before    ${now}    20
    ${refused}=    Change The Fast    ${a}[fast][fast_id]    ended_at=${into_b}
    Should Be Equal    ${refused}[code]    fast_overlaps_another
    ${still_clear}=    Hours Before    ${now}    35
    ${moved}=    Change The Fast    ${a}[fast][fast_id]    ended_at=${still_clear}
    Should Be Equal    ${moved}[code]    ${None}

A Past Fast Cannot Be Stretched Into The One Still Running
    [Documentation]    A running fast reaches to the present for this rule, so an ended fast
    ...    cannot be given an end later than the running one's start.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${old_start}=    Hours Before    ${now}    40
    ${old_end}=    Hours Before    ${now}    24
    ${old}=    Start A Fast    started_at=${old_start}
    End The Fast    ${old}[fast][fast_id]    ended_at=${old_end}
    ${running_start}=    Hours Before    ${now}    10
    Start A Fast    started_at=${running_start}
    ${inside}=    Hours Before    ${now}    2
    ${refused}=    Change The Fast    ${old}[fast][fast_id]    ended_at=${inside}
    Should Be Equal    ${refused}[code]    fast_overlaps_another

The Goal Is Optional, Bounded, And Can Be Cleared
    [Documentation]    No goal is a real choice (start, stop when you like). The bounds are the
    ...    table's own, so the database and the rule cannot disagree.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    3
    ${fast}=    Start A Fast    started_at=${start}
    Should Be Equal    ${fast}[fast][goal_hours]    ${None}
    ${set}=    Change The Fast    ${fast}[fast][fast_id]    goal_hours=20
    Should Be Equal As Numbers    ${set}[fast][goal_hours]    20
    ${kept}=    Change The Fast    ${fast}[fast][fast_id]    note=kept goal
    Should Be Equal As Numbers    ${kept}[fast][goal_hours]    20
    ...    msg=a change that did not name the goal cleared it
    ${cleared}=    Change The Fast    ${fast}[fast][fast_id]    goal_hours=None
    Should Be Equal    ${cleared}[fast][goal_hours]    ${None}
    ${short}=    Change The Fast    ${fast}[fast][fast_id]    goal_hours=0.5
    Should Be Equal    ${short}[code]    goal_out_of_range
    ${long}=    Change The Fast    ${fast}[fast][fast_id]    goal_hours=169
    Should Be Equal    ${long}[code]    goal_out_of_range
    ${week}=    Change The Fast    ${fast}[fast][fast_id]    goal_hours=168
    Should Be Equal    ${week}[code]    ${None}

A Note Is Trimmed, Kept Short, And Can Be Cleared
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    3
    ${fast}=    Start A Fast    started_at=${start}    note=${SPACE}${SPACE}woda i herbata${SPACE}
    Should Be Equal    ${fast}[fast][note]    woda i herbata
    ${long}=    Generate Random String    501    [LETTERS]
    ${refused}=    Change The Fast    ${fast}[fast][fast_id]    note=${long}
    Should Be Equal    ${refused}[code]    note_too_long
    ${blank}=    Change The Fast    ${fast}[fast][fast_id]    note=${SPACE}${SPACE}
    Should Be Equal    ${blank}[fast][note]    ${None}

A Fast Is Deleted, Running Or Ended, And One That Is Gone Is Reported As Gone
    [Documentation]    Deleting is the one way to undo a fast started by mistake.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${start}=    Hours Before    ${now}    3
    ${fast}=    Start A Fast    started_at=${start}
    ${deleted}=    Delete The Fast    ${fast}[fast][fast_id]
    Should Be Equal    ${deleted}[code]    ${None}
    ${rows}=    Rows In The Fast Table
    Should Be Equal As Integers    ${rows}    0
    ${again}=    Delete The Fast    ${fast}[fast][fast_id]
    Should Be Equal    ${again}[code]    unknown_fast
    ${end}=    End The Fast    ${fast}[fast][fast_id]
    Should Be Equal    ${end}[code]    unknown_fast

The Log Lists Ended Fasts Newest First, One Page At A Time
    Open A Database With No Fasts
    ${now}=    Fixed Now
    FOR    ${back}    IN    100    70    40
        ${start}=    Hours Before    ${now}    ${back}
        ${end}=    Hours Before    ${now}    ${{ ${back} - 16 }}
        ${fast}=    Start A Fast    started_at=${start}    goal_hours=${{ ${back} / 5 }}
        End The Fast    ${fast}[fast][fast_id]    ended_at=${end}
    END
    ${first}=    The Fasting Log    limit=2
    Should Be Equal As Integers    ${first}[ended_total]    3
    Length Should Be    ${first}[ended]    2
    Should Be Equal As Numbers    ${first}[ended][0][goal_hours]    8
    Should Be Equal As Numbers    ${first}[ended][1][goal_hours]    14
    ${second}=    The Fasting Log    limit=2    offset=2
    Length Should Be    ${second}[ended]    1
    Should Be Equal As Numbers    ${second}[ended][0][goal_hours]    20
    Should Be Equal As Numbers    ${first}[last_goal_hours]    8

The Goal Offered Again Is The Person's Own Last One, Even When It Was None
    [Documentation]    The screen preselects the last fast's goal, so "no goal last time" has to
    ...    be told apart from "never fasted": both have a null goal.
    Open A Database With No Fasts
    ${now}=    Fixed Now
    ${a_start}=    Hours Before    ${now}    50
    ${a_end}=    Hours Before    ${now}    34
    ${a}=    Start A Fast    started_at=${a_start}    goal_hours=16
    End The Fast    ${a}[fast][fast_id]    ended_at=${a_end}
    ${b_start}=    Hours Before    ${now}    20
    Start A Fast    started_at=${b_start}
    ${log}=    The Fasting Log
    Should Be True    ${log}[has_fasted]
    Should Be Equal    ${log}[last_goal_hours]    ${None}

Over HTTP A Fast Is Started, Read, Ended, Corrected And Deleted
    [Documentation]    The real clock: the start is sent as a browser sends it, with its own
    ...    offset, 17 hours back.
    [Tags]    smoke    api
    Open An Application
    ${start}=    Hours Ago    17    offset_hours=1
    ${body}=    Create Dictionary    started_at=${start}    goal_hours=${16}
    ${created}=    Post Fast    ${body}
    Should Be Equal As Integers    ${created}[status]    201
    ${id}=    Set Variable    ${created}[body][fast_id]
    ${read}=    Get Fasts
    Should Be Equal    ${read}[body][running][fast_id]    ${id}
    Should Be True    ${read}[body][has_fasted]
    Should Be Equal As Numbers    ${read}[body][last_goal_hours]    16
    ${ended}=    Post End    ${id}
    Should Be Equal As Integers    ${ended}[status]    200
    Should Be True    61190 <= ${ended}[body][duration_s] <= 61230
    ...    msg=17 hours came back as ${ended}[body][duration_s] s
    ${note}=    Create Dictionary    note=bez kawy
    ${corrected}=    Patch Fast    ${id}    ${note}
    Should Be Equal As Integers    ${corrected}[status]    200
    Should Be Equal    ${corrected}[body][note]    bez kawy
    Should Be Equal As Numbers    ${corrected}[body][goal_hours]    16
    ...    msg=a correction that named only the note cleared the goal
    ${clear}=    Create Dictionary    goal_hours=${None}
    ${cleared}=    Patch Fast    ${id}    ${clear}
    Should Be Equal    ${cleared}[body][goal_hours]    ${None}
    ${gone}=    Delete Fast Over Http    ${id}
    Should Be Equal As Integers    ${gone}[status]    204

Over HTTP Each Refusal Has A Status And Names Its Rule
    [Tags]    api
    Open An Application
    ${start}=    Hours Ago    2
    ${body}=    Create Dictionary    started_at=${start}
    Post Fast    ${body}
    ${second}=    Post Fast    ${body}
    Should Be Equal As Integers    ${second}[status]    409
    Should Be Equal    ${second}[body][code]    fast_running
    ${missing}=    Post End    999
    Should Be Equal As Integers    ${missing}[status]    404
    Should Be Equal    ${missing}[body][code]    unknown_fast
    ${ahead}=    Hours Ago    -2
    ${later}=    Create Dictionary    started_at=${ahead}
    ${future}=    Patch Fast    1    ${later}
    Should Be Equal As Integers    ${future}[status]    422
    Should Be Equal    ${future}[body][code]    fast_in_the_future
    ${goal}=    Create Dictionary    goal_hours=${0}
    ${bad_goal}=    Patch Fast    1    ${goal}
    Should Be Equal As Integers    ${bad_goal}[status]    422
    Should Be Equal    ${bad_goal}[body][code]    goal_out_of_range
    ${gone}=    Delete Fast Over Http    999
    Should Be Equal As Integers    ${gone}[status]    404
    Should Be Equal    ${gone}[body][code]    unknown_fast

Every Refusal Is A Declared Code
    [Documentation]    The interface has a sentence for each declared code, checked by the
    ...    contract suite; a code raised but not declared would reach the screen untranslated.
    ${codes}=    Declared Fasting Codes
    FOR    ${code}    IN
    ...    fast_already_ended    fast_ends_before_it_starts    fast_in_the_future
    ...    fast_overlaps_another    fast_running    goal_out_of_range    note_too_long
    ...    time_without_zone    unknown_fast
        List Should Contain Value    ${codes}    ${code}
    END

Offline Mode Changes Nothing
    [Documentation]    A clock needs no network.
    [Tags]    api    offline
    Open A Database With No Fasts
    Open An Application    offline=${True}
    ${start}=    Hours Ago    1
    ${body}=    Create Dictionary    started_at=${start}
    ${created}=    Post Fast    ${body}
    Should Be Equal As Integers    ${created}[status]    201
