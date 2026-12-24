*** Settings ***
Documentation       An activity's route, and the privacy radius around its two ends.
...
...                 A route starts and ends at the athlete's front door far more often than not.
...                 Every point within the radius of the first or the last stored position is
...                 taken out before the track is thinned for drawing (and more besides, round a
...                 shifted middle: ``route_privacy.robot`` attacks that part), and a pass by the front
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
    [Documentation]    The hidden circle is moved off the end and widened (ADR 0030), so how much a
    ...    radius hides along one straight road depends on which way it moved: 300 m hides
    ...    between 300 and 600 m of it. 1000 m hides at least 1000 m, so more, whichever way.
    ${id}=    Open A Database With A Track    out and back
    ${default}=    Route Of    ${id}
    ${larger}=    Route Of    ${id}    radius_m=1000
    ${nearest}=    Nearest Point To Either End M    ${larger}
    Should Be True    ${nearest} >= 1000    msg=a point ${nearest} m from an end was sent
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

The Counters Count Only What Is Drawn
    [Documentation]    The owner's decision of 2026-12-24 (ADR 0030): a counter that started at the
    ...    real start would tell how long the hidden stretch was, and a total over the whole
    ...    activity, less the drawn length, would tell the same of both ends together. So with
    ...    anything hidden, every counter and the elapsed time start at zero on the first drawn
    ...    point, none ever goes down, and the totals are the drawn route's: the last point's
    ...    counters, and less than the activity's own distance.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    ${whole}=    Route Of    ${id}    radius_m=0
    ${answer}=    Route Of    ${id}
    ${first}=    Counters At    ${answer}    0
    Should Be Equal As Numbers    ${first}[distance_m]    0
    Should Be Equal As Numbers    ${first}[moving_s]    0
    Should Be Equal As Numbers    ${first}[elapsed_s]    0
    ${falling}=    Counters That Fall    ${answer}
    Should Be Empty    ${falling}
    ${last}=    Counters At    ${answer}    -1
    Should Be Equal As Numbers    ${last}[distance_m]    ${answer}[totals][distance_m]    precision=6
    Should Be Equal As Numbers    ${last}[moving_s]    ${answer}[totals][moving_s]    precision=6
    Should Be True    ${answer}[totals][distance_m] < ${whole}[totals][distance_m] - 600
    ...    msg=the totals still cover the hidden stretches
    Should Be Equal As Numbers    ${answer}[totals][avg_speed_mps]
    ...    ${{ ${answer}[totals][distance_m] / ${answer}[totals][moving_s] }}    precision=6

A Climb Inside The Radius Is Not Counted
    [Documentation]    Twenty metres climbed in the hidden stretch by the door and twenty more
    ...    halfway, an activity gain of forty. The climb counter starts at zero on the first
    ...    drawn point and the total is the drawn twenty, not the forty: a climb counted in the
    ...    hidden stretch would say how far up the street the door is.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    Climb Inside The Start And Halfway    20
    Give The Activity Its Own Figures    moving_s=1000    ascent_m=40
    ${answer}=    Route Of    ${id}
    ${first}=    Counters At    ${answer}    0
    Should Be Equal As Numbers    ${first}[ascent_m]    0
    Should Be Equal As Numbers    ${answer}[totals][ascent_m]    20    precision=6
    ${last}=    Counters At    ${answer}    -1
    Should Be Equal As Numbers    ${last}[ascent_m]    20    precision=6
    ${falling}=    Counters That Fall    ${answer}
    Should Be Empty    ${falling}

A Hidden Pass Mid-Run Adds Nothing To The Counters
    [Documentation]    Home, east, back past home to the west, home again. The stretch past the
    ...    front door in the middle is hidden, and a counter that jumped across it would say how
    ...    long it was, which on a street through the door says where the door is. Across the
    ...    gap every counter stands still, and so does the elapsed time. Asked for every point, because a thinned answer can
    ...    leave out the last record of a drawn stretch, and the step to the next point sent then
    ...    carries that record's few drawn metres, which is right but not what is tested here.
    [Tags]    video
    ${id}=    Open A Database With A Track    through home
    Give The Activity Its Own Figures    moving_s=1000    ascent_m=50
    Jitter The Altitude Around One Climb    20
    ${answer}=    Route Of    ${id}    points=100000
    Should Be Equal As Integers    ${answer}[segments]    2
    ${moves}=    Counters Across The Gaps    ${answer}
    Should Not Be Empty    ${moves}
    Should Be True    all(abs(move) < 1e-6 for move in $moves)    msg=across the gap: ${moves}

Moving Time Leaves Out A Pause And Standing Still
    [Documentation]    With nothing hidden, the counter at the last point is exactly the moving
    ...    time the records add up to, added up again here in Python: the ten-minute pause halfway
    ...    and the hundred seconds spent at 0.2 m/s both count as no moving time at all.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    Stand Still Between    100    200
    Pause The Track Halfway    600
    ${answer}=    Route Of    ${id}    radius_m=0
    ${last}=    Counters At    ${answer}    -1
    ${here}=    Counted Here Up To    ${last}[elapsed_s]
    Should Be Equal As Numbers    ${last}[moving_s]    ${here}    precision=6
    Should Be True    ${last}[elapsed_s] - ${last}[moving_s] >= 700
    ...    msg=the pause or the standing still was counted as moving

Barometer Noise Is Not Climbing
    [Documentation]    The altitude wobbles by 0.4 m from record to record and climbs 20 m once,
    ...    halfway. A plain sum of every rise would put most of the climb into the wobble before
    ...    it; the counter stays under a metre until the real climb and finishes on the activity's
    ...    own 20 m.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    ${before}=    Jitter The Altitude Around One Climb    20
    Give The Activity Its Own Figures    moving_s=1000    ascent_m=20
    ${answer}=    Route Of    ${id}    radius_m=0
    ${early}=    Counter Where    ${answer}    ascent_m    ${before}
    Should Be True    ${early} < 1    msg=the wobble before the climb counted as ${early} m
    ${last}=    Counters At    ${answer}    -1
    Should Be Equal As Numbers    ${last}[ascent_m]    20    precision=6

No Gain Of Its Own, No Climb Counter
    [Documentation]    The records alone are not trusted to say how much was climbed, so an
    ...    activity that carries no elevation gain gets no climb counter and no climb total.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    ${answer}=    Route Of    ${id}    radius_m=0
    ${values}=    Counter Values    ${answer}    ascent_m
    Should Not Be Empty    ${values}
    Should Be True    all(value is None for value in $values)
    Should Be Equal    ${answer}[totals][ascent_m]    ${None}

A Gain Of Zero Counts Zero
    [Documentation]    A run the watch measured as flat stays flat on the counter, whatever the
    ...    barometer wobbled.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    Give The Activity Its Own Figures    moving_s=1000    ascent_m=0
    ${answer}=    Route Of    ${id}    radius_m=0
    ${values}=    Counter Values    ${answer}    ascent_m
    Should Not Be Empty    ${values}
    Should Be True    all(value == 0 for value in $values)

The Counters Finish On The Activity's Own Figures
    [Documentation]    Where the activity carries its own moving time and climb, the counters
    ...    are scaled to finish on them, the figures the activity screen shows, while the shape
    ...    in between stays the records': halfway, the share is the records' share.
    [Tags]    video
    ${id}=    Open A Database With A Track    out and back
    ${records}=    Route Of    ${id}    radius_m=0
    Give The Activity Its Own Figures    moving_s=1000    ascent_m=50
    ${answer}=    Route Of    ${id}    radius_m=0
    ${last}=    Counters At    ${answer}    -1
    Should Be Equal As Numbers    ${last}[moving_s]    1000    precision=6
    Should Be Equal As Numbers    ${last}[ascent_m]    50    precision=6
    Should Be Equal As Numbers    ${answer}[totals][moving_s]    1000
    Should Be Equal As Numbers    ${answer}[totals][ascent_m]    50
    ${half}=    Evaluate    len($answer['track']['moving_s']) // 2
    ${scaled}=    Counters At    ${answer}    ${half}
    ${raw}=    Counters At    ${records}    ${half}
    ${raw_last}=    Counters At    ${records}    -1
    Should Be Equal As Numbers    ${scaled}[moving_s]
    ...    ${{ ${raw}[moving_s] / ${raw_last}[moving_s] * 1000 }}    precision=6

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

A Video Lands In The Exports Folder Under The Activity's Date
    [Documentation]    The page sends the finished file; the server writes it byte for byte to
    ...    the exports folder, named for the activity's date and the size, and answers with where
    ...    it landed. No partial file is left beside it.
    [Tags]    api    video
    ${id}=    Open A Database With A Track    out and back
    ${folder}=    Use A Throwaway Documents Folder
    Open An Application With The Radius    300
    ${answer}=    Send A Route Export    ${id}    portrait    mp4
    Should Be Equal As Integers    ${answer}[status]    200    msg=${answer}
    Should Be Equal    ${answer}[body][filename]    route-20261220-portrait.mp4
    Should Be Equal    ${answer}[body][directory]    ${folder}
    Should Be Equal    ${answer}[body][kind]    mp4
    ${files}=    Files In The Exports Folder
    Should Be Equal    ${files}    ${{ ['route-20261220-portrait.mp4'] }}
    ${same}=    Export Holds What Was Sent    route-20261220-portrait.mp4
    Should Be True    ${same}

The Kind Is Read From The First Bytes, Never From The Request
    [Documentation]    A PNG declared as a video is still a PNG, and a WebM gets its own suffix.
    ...    A second file of the same day and size never replaces the first.
    [Tags]    api    video
    ${id}=    Open A Database With A Track    out and back
    Use A Throwaway Documents Folder
    Open An Application With The Radius    300
    ${image}=    Send A Route Export    ${id}    square    png    content_type=video/mp4
    Should Be Equal    ${image}[body][filename]    route-20261220-square.png
    ${webm}=    Send A Route Export    ${id}    landscape    webm
    Should Be Equal    ${webm}[body][filename]    route-20261220-landscape.webm
    ${again}=    Send A Route Export    ${id}    square    png
    Should Not Be Equal    ${again}[body][filename]    route-20261220-square.png
    ${files}=    Files In The Exports Folder
    Length Should Be    ${files}    3

Anything Else Is Refused And Leaves Nothing Behind
    [Documentation]    A page, a script or an empty body is not a route export. Each is refused
    ...    with its reason and the folder holds no trace of it, not even a partial file.
    [Tags]    api    video
    ${id}=    Open A Database With A Track    out and back
    Use A Throwaway Documents Folder
    Open An Application With The Radius    300
    FOR    ${kind}    IN    text    empty
        ${answer}=    Send A Route Export    ${id}    portrait    ${kind}
        Should Be Equal As Integers    ${answer}[status]    400    msg=${kind}: ${answer}
        Should Be Equal    ${answer}[body][code]    not_a_route_export
    END
    Limit Route Exports To    10000
    ${large}=    Send A Route Export    ${id}    portrait    mp4    repeat=4
    Should Be Equal As Integers    ${large}[status]    413
    Should Be Equal    ${large}[body][code]    too_large
    ${files}=    Files In The Exports Folder
    Should Be Empty    ${files}

No File Is Written For A Route The Radius Hides Whole
    [Documentation]    With every position inside the radius there is no route to show, so a
    ...    file the page made anyway could only come from positions this server never sent.
    [Tags]    api    video    privacy
    ${id}=    Open A Database With A Track    out and back    reach_m=200
    Use A Throwaway Documents Folder
    Open An Application With The Radius    300
    ${answer}=    Send A Route Export    ${id}    portrait    mp4
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    nothing_visible
    ${missing}=    Send A Route Export    no-such-activity    portrait    mp4
    Should Be Equal As Integers    ${missing}[status]    404
    ${files}=    Files In The Exports Folder
    Should Be Empty    ${files}

A Form On Another Site Cannot Send One
    [Documentation]    A form can only send the three content types a browser lets any site send
    ...    without asking. Each is refused, as is a request that declares nothing, so another site
    ...    open in the same browser cannot write a file here; the page itself declares the file.
    [Tags]    api    video    security
    ${id}=    Open A Database With A Track    out and back
    Use A Throwaway Documents Folder
    Open An Application With The Radius    300
    FOR    ${declared}    IN    text/plain    multipart/form-data; boundary=x
    ...    application/x-www-form-urlencoded    ${EMPTY}
        ${answer}=    Send A Route Export    ${id}    portrait    mp4    content_type=${declared}
        Should Be Equal As Integers    ${answer}[status]    415    msg=${declared}: ${answer}
        Should Be Equal    ${answer}[body][code]    unsupported_media_type
    END
    ${files}=    Files In The Exports Folder
    Should Be Empty    ${files}

A Page That Goes Away Mid-File Leaves Nothing Behind
    [Documentation]    The browser closed the connection after the first part of a video. What
    ...    was written so far is a partial file, and it is removed rather than left to look like
    ...    an export.
    [Tags]    video
    Use A Throwaway Documents Folder
    ${answer}=    Send A Route Export That Breaks Off
    Should Be Equal    ${answer}[code]    write_failed
    ${files}=    Files In The Exports Folder
    Should Be Empty    ${files}

A Size That Is Not One Of The Three Is Refused
    [Tags]    api    video
    ${id}=    Open A Database With A Track    out and back
    Use A Throwaway Documents Folder
    Open An Application With The Radius    300
    ${answer}=    Send A Route Export    ${id}    poster    mp4
    Should Be Equal As Integers    ${answer}[status]    422
    ${files}=    Files In The Exports Folder
    Should Be Empty    ${files}


*** Keywords ***
A Stored Value Stands For
    [Arguments]    ${literal}    ${expected}
    ${radius}=    Radius A Stored Value Stands For    ${literal}
    Should Be Equal As Integers    ${radius}    ${expected}    msg=${literal} stood for ${radius}
