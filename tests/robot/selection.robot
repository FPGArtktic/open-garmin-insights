*** Settings ***
Documentation       Selecting a range on a chart: what a stretch of an activity was, computed over
...                 the stored records and never over the points a chart drew.
...
...                 Each activity is planted so the answer is known before the code runs, and each
...                 test also computes the tempting wrong answer, so a test that passes says the
...                 module did not take the shortcut. See src/open_garmin_insights/analytics/
...                 selection.py and docs/adr/0031-selecting-a-range-on-a-chart.md.

Library             OgiSelection
Library             Collections

Force Tags          selection    charts
Test Setup          Open An Empty Database
Test Teardown       Close The Database


*** Test Cases ***
Every Mean Is Weighted By Time, Not By How Densely The Watch Sampled
    [Documentation]    Half the run sampled every second, half every three seconds. A plain mean
    ...    of the samples leans three to one toward the dense half.
    [Tags]    smoke
    ${id}=    Write An Unevenly Sampled Run
    ${answer}=    Summarise    ${id}    0    600
    Should Be True    $answer['record_count'] == 401
    Should Be True    ${answer}[elapsed_s] == 600
    Should Be True    ${answer}[moving_s] == 600
    Should Be True    ${answer}[distance_m] == 1500
    Should Be True    ${{ $answer['avg_hr_bpm'] == 140 }}
    ${plain}=    Plain Mean Of Samples    ${id}    hr_bpm
    Should Be True    abs(${plain} - 130) < 0.1    msg=the plain mean should differ: ${plain}
    Should Be True    ${answer}[avg_cadence_rpm] == 85
    Should Be True    ${answer}[avg_temperature_c] == 22
    # A power of nought is the pedals standing still while the bike rolls: it counts.
    Should Be True    ${answer}[avg_power_w] == 125

Speed Is Distance Over Time, Not A Mean Of The Speed Samples
    [Tags]    smoke
    ${id}=    Write An Unevenly Sampled Run
    ${answer}=    Summarise    ${id}    0    600
    ${close}=    Is Close    ${answer}[avg_speed_mps]    2.5
    Should Be True    ${close}    msg=speed was ${answer}[avg_speed_mps]
    ${plain}=    Plain Mean Of Samples    ${id}    speed_mps
    Should Be True    ${plain} > 2.7    msg=the mean of the samples should be the wrong 2.75

A Stopped Watch Counts For Nothing, Above The Line Or Below It
    [Documentation]    Ten minutes stopped, and fifty metres walked meanwhile. Elapsed time still
    ...    runs across the gap and the distance covered includes the walk; moving time leaves
    ...    the gap out and so does the speed, whose distance and time come from the same
    ...    intervals.
    ${id}=    Write A Run With A Stopped Watch
    ${answer}=    Summarise    ${id}    0    1200
    Should Be True    ${answer}[elapsed_s] == 1200
    Should Be True    ${answer}[moving_s] == 600
    Should Be True    ${answer}[distance_m] == 1850
    Should Be True    ${answer}[moving_distance_m] == 1800
    ${close}=    Is Close    ${answer}[avg_speed_mps]    3.0
    Should Be True    ${close}    msg=speed was ${answer}[avg_speed_mps], not 3.0

A Standstill Is Not Moving, And Its Heart Rate Is Not The Run's
    ${id}=    Write A Run With A Standstill
    ${answer}=    Summarise    ${id}    0    720
    Should Be True    ${answer}[elapsed_s] == 720
    Should Be True    ${answer}[moving_s] == 600
    Should Be True    ${answer}[avg_hr_bpm] == 150
    ${close}=    Is Close    ${answer}[avg_speed_mps]    3.0
    Should Be True    ${close}

A Pool Length Slower Than A Walk Is Still Swimming
    [Documentation]    0.3 m/s is below the floor every other sport stops at. In a swim only a
    ...    speed of nought is the wall; the same records labelled as a run are a standstill.
    ${swim}=    Write A Slow Length    swimming
    ${answer}=    Summarise    ${swim}    0    130
    Should Be True    ${answer}[moving_s] == 100
    ${close}=    Is Close    ${answer}[avg_speed_mps]    0.3
    Should Be True    ${close}
    ${run}=    Write A Slow Length    running
    ${walked}=    Summarise    ${run}    0    130
    Should Be True    ${walked}[moving_s] == 0
    Should Be Equal    ${walked}[avg_speed_mps]    ${None}
    Should Be Equal    ${walked}[avg_hr_bpm]    ${None}

The Climb Is Counted Through The Barometer's Noise, Not Added Up From It
    [Documentation]    100 m up and 60 m down, every reading off by up to 0.4 m. A sum of
    ...    every rise counts the noise many times over; the hysteresis the route uses does not.
    ${id}=    Write A Climb Under A Noisy Barometer
    ${answer}=    Summarise    ${id}    0    1600
    Should Be True    98.5 <= ${answer}[elevation_gain_m] <= 101.5
    Should Be True    58.5 <= ${answer}[elevation_loss_m] <= 61.5
    Should Be True    abs(${answer}[start_altitude_m] - 500) <= 0.4
    Should Be True    abs(${answer}[end_altitude_m] - 540) <= 0.4
    ${noise}=    Sum Of Every Rise    ${id}
    Should Be True    ${noise} > 2 * ${answer}[elevation_gain_m]
    ...    msg=the plain sum should be mostly noise: ${noise}

The Whole Activity Climbs What The Watch Said It Climbed
    [Documentation]    Scaled by the factor that brings the activity's own climb to the watch's
    ...    figure, so the whole stretch agrees with the header above the chart.
    ${id}=    Write A Climb Under A Noisy Barometer    gain=50
    ${answer}=    Summarise    ${id}    0    1600
    ${close}=    Is Close    ${answer}[elevation_gain_m]    50
    Should Be True    ${close}    msg=gain was ${answer}[elevation_gain_m]
    Should Be True    28 <= ${answer}[elevation_loss_m] <= 32

A Watch That Climbed Nothing Is Trusted, And The Descent Is Kept
    [Documentation]    Nought is the watch's own figure, so the stretch climbs nothing, as the
    ...    route's counter says. But nought is no factor to scale by: a walk down a hill keeps
    ...    its descent, and a climb the watch denies still shows what it went down.
    ${down}=    Write A Descent Under A Noisy Barometer
    ${answer}=    Summarise    ${down}    0    1000
    Should Be True    ${answer}[elevation_gain_m] == 0
    Should Be True    98.5 <= ${answer}[elevation_loss_m] <= 101.5
    ...    msg=the descent was ${answer}[elevation_loss_m]
    ${climb}=    Write A Climb Under A Noisy Barometer    gain=0
    ${denied}=    Summarise    ${climb}    0    1600
    Should Be True    ${denied}[elevation_gain_m] == 0
    Should Be True    58.5 <= ${denied}[elevation_loss_m] <= 61.5

Two Adjacent Stretches Add Up To The One That Spans Both
    [Documentation]    A record stands for the interval that ends at it, so the record on the
    ...    border belongs to the stretch before it and is counted once.
    [Tags]    smoke
    ${id}=    Write An Unevenly Sampled Run
    ${whole}=    Summarise    ${id}    0    600
    ${left}=    Summarise    ${id}    0    300
    ${right}=    Summarise    ${id}    300    600
    FOR    ${key}    IN    elapsed_s    moving_s    moving_distance_m    distance_m
        ${sum}=    Evaluate    $left[$key] + $right[$key]
        ${close}=    Is Close    ${sum}    ${whole}[${key}]
        Should Be True    ${close}    msg=${key} does not add up
    END
    ${climb}=    Write A Climb Under A Noisy Barometer    gain=50
    ${whole}=    Summarise    ${climb}    0    1600
    ${left}=    Summarise    ${climb}    0    777
    ${right}=    Summarise    ${climb}    777    1600
    FOR    ${key}    IN    elevation_gain_m    elevation_loss_m
        ${sum}=    Evaluate    $left[$key] + $right[$key]
        ${close}=    Is Close    ${sum}    ${whole}[${key}]
        Should Be True    ${close}    msg=${key} does not add up
    END

The Range Snaps To The Records Inside It, And Says So
    ${id}=    Write An Unevenly Sampled Run
    ${answer}=    Summarise    ${id}    0.5    10.4
    Should Be True    ${answer}[requested_start_s] == 0.5
    Should Be True    ${answer}[start_s] == 1
    Should Be True    ${answer}[end_s] == 10
    Should Be True    ${answer}[record_count] == 10
    Should Be True    ${answer}[elapsed_s] == 9
    ${reversed}=    Summarise    ${id}    10.4    0.5
    Should Be Equal    ${reversed}    ${answer}

A Single Record Is No Stretch, And The Answer Does Not Pretend Otherwise
    ${id}=    Write An Unevenly Sampled Run
    ${one}=    Summarise    ${id}    5    5
    Should Be True    ${one}[record_count] == 1
    FOR    ${key}    IN    elapsed_s    moving_s    distance_m    avg_hr_bpm    avg_speed_mps
        Should Be Equal    ${one}[${key}]    ${None}    msg=${key} should be empty
    END
    # Not ${none}: Robot's variable names ignore case, and that one would replace ${None}.
    ${outside}=    Summarise    ${id}    1000    2000
    Should Be True    ${outside}[record_count] == 0
    Should Be Equal    ${outside}[start_s]    ${None}

A Heart Rate On A Boundary Belongs To The Zone Below It
    [Documentation]    The file names each boundary a zone's high boundary, so 100 bpm is the
    ...    top of the first zone, not the bottom of the second.
    ${id}=    Write Heart Rates On The Boundaries
    ${answer}=    Summarise    ${id}    0    70
    ${seconds}=    Zone Seconds    ${answer}
    ${expected}=    Create List    ${20.0}    ${20.0}    ${20.0}    ${10.0}
    Should Be Equal    ${seconds}    ${expected}
    ${part}=    Summarise    ${id}    25    45
    ${seconds}=    Zone Seconds    ${part}
    ${expected}=    Create List    ${0.0}    ${15.0}    ${5.0}    ${0.0}
    Should Be Equal    ${seconds}    ${expected}

The Laps A Stretch Shares Time With Are Named, And Not One It Only Meets
    ${id}=    Write Three Laps
    ${both}=    Summarise    ${id}    150    250
    ${expected}=    Create List    ${0}    ${1}
    Should Be Equal    ${both}[lap_indexes]    ${expected}
    ${edge}=    Summarise    ${id}    150    200
    ${expected}=    Create List    ${0}
    Should Be Equal    ${edge}[lap_indexes]    ${expected}
    ${last}=    Summarise    ${id}    450    600
    ${expected}=    Create List    ${2}
    Should Be Equal    ${last}[lap_indexes]    ${expected}

The Endpoint Answers With The Same Figures
    [Tags]    smoke    api
    ${id}=    Write An Unevenly Sampled Run
    ${response}=    Ask The Server For    /api/activities/${id}/range?start_s=0&end_s=600
    Should Be Equal As Integers    ${response}[status]    200
    Should Be True    ${response}[body][avg_hr_bpm] == 140
    Should Be True    ${response}[body][record_count] == 401

The Endpoint Refuses What Is Not A Range
    [Tags]    api
    ${id}=    Write An Unevenly Sampled Run
    ${missing}=    Ask The Server For    /api/activities/no-such-thing/range?start_s=0&end_s=10
    Should Be Equal As Integers    ${missing}[status]    404
    Should Be Equal    ${missing}[body][code]    not_found
    FOR    ${query}    IN    start_s=-1&end_s=10    start_s=0&end_s=nan    start_s=0&end_s=inf
    ...    start_s=0&end_s=1e12    start_s=0    end_s=5
        ${response}=    Ask The Server For    /api/activities/${id}/range?${query}
        Should Be Equal As Integers    ${response}[status]    422    msg=${query} was accepted
    END

The Chart Series Says Where The Last Record Is
    [Documentation]    Each drawn point is the first time in its bucket, so the last one can
    ...    stop short of the end. A selection dragged to the edge reaches the last record.
    [Tags]    api
    ${id}=    Write An Unevenly Sampled Run
    ${response}=    Ask The Server For    /api/activities/${id}?points=10
    Should Be True    ${response}[body][series][last_elapsed_s] == 600
    Should Be True    ${response}[body][series][elapsed_s][-1] < 600
