*** Settings ***
Documentation       An activity's route, and the privacy radius around its two ends.
...
...                 A route starts and ends at the athlete's front door far more often than not.
...                 Every point within the radius of the first or the last stored position is
...                 taken out before the track is thinned for drawing, and a pass by the front
...                 door halfway round breaks the line instead of being bridged. The distance of
...                 every point sent is measured here against the stored records, not taken from
...                 the module under test.

Library             OgiRoute

Force Tags          route    privacy
Test Teardown       Close Everything


*** Test Cases ***
An Out-And-Back Run Loses Both Ends At The Default Radius
    ${id}=    Open A Database With A Track    out and back
    ${answer}=    Route Of    ${id}
    ${nearest}=    Nearest Point To Either End M    ${answer}
    Should Be True    ${nearest} >= 300    msg=a point ${nearest} m from an end was sent
    Should Be Equal As Numbers    ${answer}[privacy_radius_m]    300
    Should Be True    ${answer}[hidden_records] > 0
    Should Be True    ${answer}[hidden_records] < ${answer}[positioned_records]
    ${lines}=    Lines Drawn    ${answer}
    Should Be Equal As Integers    ${lines}    1
    Should Be Equal As Integers    ${answer}[segments]    1

A Larger Radius Hides More, And Holds To It
    ${id}=    Open A Database With A Track    out and back
    ${default}=    Route Of    ${id}
    ${larger}=    Route Of    ${id}    radius_m=500
    ${nearest}=    Nearest Point To Either End M    ${larger}
    Should Be True    ${nearest} >= 500    msg=a point ${nearest} m from an end was sent
    Should Be True    ${larger}[hidden_records] > ${default}[hidden_records]

A Pass By The Front Door Halfway Round Breaks The Line
    [Documentation]    Home, east, back past home to the west, home again. The stretch past the
    ...    front door in the middle is hidden as well, and the two lobes are drawn as two lines,
    ...    because one line across the gap would point straight at what it hides.
    ${id}=    Open A Database With A Track    through home
    ${answer}=    Route Of    ${id}
    ${nearest}=    Nearest Point To Either End M    ${answer}
    Should Be True    ${nearest} >= 300    msg=a point ${nearest} m from an end was sent
    ${lines}=    Lines Drawn    ${answer}
    Should Be Equal As Integers    ${lines}    2
    Should Be Equal As Integers    ${answer}[segments]    2

A Route Shorter Than The Radius Sends Nothing
    [Documentation]    Every position lies inside the radius, so nothing is sent and there is no
    ...    box to frame: an empty answer, told apart from an activity with no positions.
    ${id}=    Open A Database With A Track    out and back    reach_m=200
    ${answer}=    Route Of    ${id}
    Should Be True    ${answer}[positioned_records] > 0
    Should Be Equal    ${answer}[hidden_records]    ${answer}[positioned_records]
    Should Be Empty    ${answer}[track][latitude_deg]
    Should Be Equal    ${answer}[bounds]    ${None}
    Should Be Equal As Integers    ${answer}[segments]    0

An Activity Without Positions Is Told Apart
    ${id}=    Open A Database With A Track    no positions
    ${answer}=    Route Of    ${id}
    Should Be Equal As Integers    ${answer}[positioned_records]    0
    Should Be Equal As Integers    ${answer}[hidden_records]    0
    Should Be Empty    ${answer}[track][latitude_deg]

An Unknown Activity Has No Route
    Open A Database With A Track    out and back
    ${answer}=    Route Of    no-such-activity
    Should Be Equal    ${answer}    ${None}

Thinning Picks Stored Records, Never An Average
    [Documentation]    A long run thinned to 300 points. Each point sent is one stored record,
    ...    judged on its own against the radius: an average of several records could stand for
    ...    records on both sides of it.
    ${id}=    Open A Database With A Track    out and back    reach_m=12000
    ${answer}=    Route Of    ${id}    points=300
    ${count}=    Get Length    ${answer}[track][latitude_deg]
    Should Be True    0 < ${count} <= 300
    Should Be True    ${answer}[sampled_from] > 300
    ${invented}=    Points That Are Not Stored Records    ${answer}
    Should Be Equal As Integers    ${invented}    0
    ${nearest}=    Nearest Point To Either End M    ${answer}
    Should Be True    ${nearest} >= 300    msg=a point ${nearest} m from an end was sent

The Box Around The Route Leaves The Ends Out
    [Documentation]    The bounds frame the points sent. Framed around every record, a map
    ...    zoomed to them would centre on the hidden front door.
    ${id}=    Open A Database With A Track    out and back
    ${answer}=    Route Of    ${id}
    ${inside}=    Ends Inside The Bounds    ${answer}
    Should Be Equal As Integers    ${inside}    0

Off Means Every Point, Including The Ends
    ${id}=    Open A Database With A Track    out and back
    ${answer}=    Route Of    ${id}    radius_m=0
    Should Be Equal As Integers    ${answer}[hidden_records]    0
    ${nearest}=    Nearest Point To Either End M    ${answer}
    Should Be Equal As Numbers    ${nearest}    0

The Endpoint Uses The Setting And Nothing Else
    [Documentation]    There is no parameter that asks for less: a page cannot get the hidden
    ...    stretch by asking differently.
    [Tags]    api
    ${id}=    Open A Database With A Track    out and back
    Open An Application With The Radius    500
    ${response}=    Route Over Http    ${id}
    Should Be Equal As Integers    ${response}[status]    200
    ${nearest}=    Nearest Point To Either End M    ${response}[body]
    Should Be True    ${nearest} >= 500    msg=a point ${nearest} m from an end was sent
    ${asking}=    Route Over Http    ${id}    privacy_radius_m=0&radius=0
    ${nearest}=    Nearest Point To Either End M    ${asking}[body]
    Should Be True    ${nearest} >= 500    msg=asking for radius 0 got a point ${nearest} m from an end
    ${missing}=    Route Over Http    no-such-activity
    Should Be Equal As Integers    ${missing}[status]    404
    ${too_many}=    Route Over Http    ${id}    points=2001
    Should Be Equal As Integers    ${too_many}[status]    422

The Radius Setting Is Kept And Bounded
    [Tags]    api
    Open A Database With A Track    out and back
    Open An Application With The Radius    300
    ${off}=    Change The Radius Over Http    0
    Should Be Equal As Integers    ${off}[status]    200
    ${now}=    Radius The Settings Report
    Should Be Equal As Integers    ${now}    0
    ${set}=    Change The Radius Over Http    750
    Should Be Equal As Integers    ${set}[status]    200
    ${now}=    Radius The Settings Report
    Should Be Equal As Integers    ${now}    750
    FOR    ${refused}    IN    -1    5001    1.5    "near"
        ${answer}=    Change The Radius Over Http    ${refused}
        Should Be Equal As Integers    ${answer}[status]    422    msg=${refused} was accepted
    END

A Damaged Setting Is Read As The Default, Never As Off
    [Documentation]    The settings file is JSON a person can edit. A value that is not a whole
    ...    number of metres in range stands for the default radius, because off is a choice made
    ...    on the Settings screen and never the result of a typo.
    [Template]    A Stored Value Stands For
    0         0
    5000      5000
    120       120
    -5        300
    5001      300
    3.5       300
    "0"       300
    true      300
    false     300
    null      300
    "off"     300


*** Keywords ***
A Stored Value Stands For
    [Arguments]    ${literal}    ${expected}
    ${radius}=    Radius A Stored Value Stands For    ${literal}
    Should Be Equal As Integers    ${radius}    ${expected}    msg=${literal} stood for ${radius}
