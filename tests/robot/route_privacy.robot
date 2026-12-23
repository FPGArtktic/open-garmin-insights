*** Settings ***
Documentation       The privacy circle, attacked the way a viewer of shared routes would attack it.
...
...                 A viewer never sees the stored records, only where each drawn track begins and
...                 ends. With the hidden circle centred on the door, those points all lie one
...                 radius from it, and a circle drawn through them gives the door away. ADR 0030
...                 moves the circle's middle by a secret, place-keyed shift of at most half the
...                 radius and widens it by the same half. Each test here is one way of trying to
...                 get the door back anyway, and states what the attempt must not achieve.
...
...                 The runs are synthetic and leave made-up doors (``OgiRoutePrivacy``). Keys are
...                 made from fixed seeds, so every number here is the same on every run: the
...                 statistics are about the design, never a matter of luck in the test.

Library             Collections
Library             OgiRoutePrivacy

Force Tags          route    privacy
Test Teardown       Close The Database


*** Variables ***
# The furthest the middle may move at the default radius: half of 300 m.
${SHIFT_LIMIT}      150
# Closer than this, a fitted middle has as good as found the door. (Robot reads variable names
# without regard to case, so this one cannot be called FOUND beside a local ${found}.)
${NEAR}             30


*** Test Cases ***
The Middle A Viewer Fits Is Not The Door
    [Documentation]    Twelve runs from one door, a circle fitted through where their drawn tracks
    ...    begin and end, for twenty keys. Spread evenly over the disc of 150 m, the middle lands
    ...    within 30 m of the door one time in twenty-five; the median distance is about 106 m.
    ...    It never lands further than the shift allows, give or take the fit.
    Open An Empty Database
    Plant Runs From    door    count=12
    ${found}=    Middles Found    door    keys=20
    ${near}=    Evaluate    sum(1 for distance in $found if distance < ${NEAR})
    Should Be True    ${near} <= 4    msg=${near} of 20 middles within ${NEAR} m: ${found}
    ${median}=    Evaluate    statistics.median($found)    modules=statistics
    Should Be True    ${median} >= 60    msg=median ${median} m: ${found}
    ${furthest}=    Evaluate    max($found)
    Should Be True    ${furthest} <= ${SHIFT_LIMIT} + 15    msg=a middle ${furthest} m away

Many Runs From One Door Lead Back To The Shifted Middle, Not To The Door
    [Documentation]    The shift belongs to the place, not to the run. A shift drawn afresh for each
    ...    run would scatter the middles round the door, and their average would close in on it
    ...    as the runs pile up; one door's runs must instead agree on one middle, wherever it is.
    [Tags]    slow
    Open An Empty Database
    Plant Runs From    door    count=48
    ${found}=    Middles Found    door    keys=10
    ${median}=    Evaluate    statistics.median($found)    modules=statistics
    Should Be True    ${median} >= 60    msg=median ${median} m after 48 runs: ${found}

A Place The Viewer Knows Does Not Give The Door Away
    [Documentation]    A race start or a club's car park five kilometres away: the viewer knows
    ...    exactly where it is, so its fitted middle tells them the shift there. One shift for the
    ...    whole installation would then be the door's shift too. Subtracting it must not land on
    ...    the door.
    Open An Empty Database
    Plant Runs From    door    count=12
    Plant Runs From    known place    count=12
    ${guesses}=    Doors Guessed From A Known Place    door    known place    keys=20
    ${near}=    Evaluate    sum(1 for distance in $guesses if distance < ${NEAR})
    Should Be True    ${near} <= 4    msg=${near} of 20 guesses within ${NEAR} m: ${guesses}

A Place The Viewer Knows Three Hundred Metres Away Says Little About The Door
    [Documentation]    The shift changes smoothly from place to place, or one door's starts,
    ...    scattered by up to 100 m, would not share one circle. So a known place close enough
    ...    shares part of the door's shift. At 300 m, in four directions, subtracting its shift
    ...    must miss the door by about as much as an unrelated shift would (two independent
    ...    shifts within 150 m are a median of about 130 m apart). Closer than that the known
    ...    place does tell something: at 100 m the guess misses by a median of about 65 m, a
    ...    limit stated in ADR 0030 rather than tested away.
    Open An Empty Database
    Plant Runs From    door    count=12
    ${guesses}=    Doors Guessed From A Place Known At    door    300    keys=20
    ${median}=    Evaluate    statistics.median($guesses)    modules=statistics
    Should Be True    ${median} >= 100    msg=median miss ${median} m: ${guesses}
    ${near}=    Evaluate    sum(1 for distance in $guesses if distance < ${NEAR})
    Should Be True    ${near} <= 4    msg=${near} of ${guesses.__len__()} within ${NEAR} m

The First Counter Of A Video Still Tells How Far Away The Door Is
    [Documentation]    **A known weakness, pinned so that fixing it is a deliberate act.** The
    ...    route answer carries each drawn point's distance from the real start, and a share
    ...    video's counters show it, so the first frame says how far the hidden stretch was. A
    ...    viewer who follows the road back that far from the first drawn point finds the door,
    ...    one video and no circle needed; on these straight runs the miss is a median of about
    ...    20 m. Counting from the first drawn point would close it, and changes what the video
    ...    shows, which is the owner's call (ADR 0030, security.md, T.ROUTE_SHAPE). When it is
    ...    made, this test turns round.
    Open An Empty Database
    Plant Runs From    door    count=12
    ${guesses}=    Doors Guessed From The First Counter    door    keys=10
    ${median}=    Evaluate    statistics.median($guesses)    modules=statistics
    Should Be True    ${median} < 60    msg=median miss ${median} m: the leak is gone, turn this test round

The Totals On An Image Still Tell How Far Away The Door Is
    [Documentation]    **A known weakness, pinned so that fixing it is a deliberate act.** A route
    ...    image, and a video's last frame, show the activity's total distance, and the drawn
    ...    route can be measured on a map. What is missing is both hidden stretches together, and
    ...    on a run out and back along one street each is about half of it, so the image gives
    ...    the door away as the first counter does: on these runs to a median of about 20 m. The
    ...    fix and the owner's call are the same as for the counter (ADR 0030).
    Open An Empty Database
    Plant Runs From    door    count=12
    ${guesses}=    Doors Guessed From The Totals    door    keys=10
    ${median}=    Evaluate    statistics.median($guesses)    modules=statistics
    Should Be True    ${median} < 60    msg=median miss ${median} m: the leak is gone, turn this test round

A Door On A Line Of The Grid Is Drawn Round One Circle
    [Documentation]    The shift is drawn on a grid of 200 m cubes. A shift that jumped somewhere
    ...    -- at the face of a cube, or half way between two corners -- would draw two or more
    ...    circles round a door that happened to sit there, and the door would lie where the
    ...    discs overlap. The shift is blended between the corners instead, so where faces of the
    ...    grid cross the ground and in the middle of a cell alike the drawn ends lie round one
    ...    circle, and its middle is not the door. Measured over 40 keys: nine keys in ten leave
    ...    the ends within 25 to 34 m of one circle (RMS); a shift taken from the nearest node, or
    ...    one per cell, leaves them 57 to 68 m off it.
    FOR    ${door}    IN    door on the grid    door mid-cell
        Open An Empty Database
        Plant Runs From    ${door}    count=12
        ${misses}=    Misses Of The Fit    ${door}    keys=20
        ${worst}=    Evaluate    sorted($misses)[17]
        Should Be True    ${worst} <= 45    msg=${door}: the ends lie ${worst} m off one circle
        ${found}=    Middles Found    ${door}    keys=20
        ${median}=    Evaluate    statistics.median($found)    modules=statistics
        Should Be True    ${median} >= 60    msg=${door}: median ${median} m: ${found}
    END

Two Radii Do Not Solve For The Door
    [Documentation]    Had the shift simply grown with the radius, two videos made at 300 m and
    ...    600 m would put two middles on one line through the door, twice as far out, and the
    ...    door would follow exactly. The radius is part of what the shift is drawn from instead.
    Open An Empty Database
    Plant Runs From    door    count=12    reach_m=1500
    ${guesses}=    Doors Guessed From Two Radii    door    keys=20    first_m=300    second_m=600
    ${near}=    Evaluate    sum(1 for distance in $guesses if distance < ${NEAR})
    Should Be True    ${near} <= 4    msg=${near} of 20 guesses within ${NEAR} m: ${guesses}

Everything Within The Radius Stays Hidden, Wherever And Whatever The Key
    [Documentation]    The promise is unchanged: nothing within the radius of the first or the
    ...    last stored position is drawn. Measured on every drawn point, here and not by the module,
    ...    for ten keys, two radii, and four places, among them the far north, the antimeridian
    ...    (where the runs cross it) and the crossing of the equator and the prime meridian. The
    ...    hidden area also reaches no further than twice the radius from the start, which is all
    ...    the widening allows.
    Open An Empty Database
    @{places}=    Create List    door    far north    antimeridian    null island
    FOR    ${place}    IN    @{places}
        Plant Runs From    ${place}    count=2    reach_m=3000    jitter=${False}
    END
    FOR    ${radius}    IN    300    1000
        ${edge}=    Closest And Farthest Hidden Edge    ${places}    keys=10    radius_m=${radius}
        Should Be True    ${edge}[closest_m] >= ${radius}
        ...    msg=a point ${edge}[closest_m] m from an end at ${radius} m
        Should Be True    ${edge}[farthest_first_m] <= 2 * ${radius} + 3
        ...    msg=the first drawn point is ${edge}[farthest_first_m] m out at ${radius} m
    END

The Key Is Made With The Database, And Kept
    [Documentation]    A new key would move every circle to a new, unrelated place, and a viewer
    ...    with videos from before and after could overlap the two discs. So it is made with the
    ...    database, before any backup can be written without it, and the next start of the
    ...    application finds the same one.
    Open An Empty Database    in_a_file=${True}
    ${made}=    Privacy Keys Stored
    Should Be Equal As Integers    ${made}    1
    ${key}=    The Key In Hex
    Plant Runs From    door    count=3
    ${drawn}=    Routes Drawn    door
    ${again}=    Routes Drawn    door
    Lists Should Be Equal    ${drawn}    ${again}
    Reopen The Database
    ${after}=    Routes Drawn    door
    Lists Should Be Equal    ${drawn}    ${after}
    ${kept}=    The Key In Hex
    Should Be Equal    ${key}    ${kept}

A Backup From Before The Key Keeps The Key In Use
    [Documentation]    A backup written before migration 0005 holds no key. Restoring it must
    ...    not make a new one, or every circle drawn since would move and the old and new videos
    ...    could be overlapped; the key in use is carried over.
    Open An Empty Database    in_a_file=${True}
    Plant Runs From    door    count=3
    ${key}=    The Key In Hex
    Restore A Backup Without A Key
    ${kept}=    The Key In Hex
    Should Be Equal    ${key}    ${kept}
    ${keys}=    Privacy Keys Stored
    Should Be Equal As Integers    ${keys}    1

A Restored Backup Keeps Every Hidden Circle Where It Was
    [Documentation]    The key travels in the backup. Restored without it, the same door would get
    ...    a second, unrelated middle, and two are worth more to a viewer than one.
    [Tags]    backup
    Open An Empty Database
    Plant Runs From    door    count=3
    ${drawn}=    Routes Drawn    door
    Restore A Backup Into A New Database
    ${after}=    Routes Drawn    door
    Lists Should Be Equal    ${drawn}    ${after}

The Key Is In No Plain Export And Out Of Reach Of A Query
    [Documentation]    The plain export is for reading anywhere, and a tool result can leave the
    ...    computer. Neither has any use for the key, and with it a viewer could undo the shift.
    [Tags]    export
    Open An Empty Database
    Plant Runs From    door    count=1
    Routes Drawn    door
    ${key}=    The Key In Hex
    FOR    ${format}    IN    csv    json
        ${export}=    Names And Text In The Plain Export    ${format}
        FOR    ${name}    IN    @{export}[names]
            Should Not Start With    ${name}    privacy_key
        END
        Should Not Contain    ${export}[text]    ${key}
    END
    ${refusal}=    Query The Key
    Should Be Equal    ${refusal}    query_not_allowed

A Route Says Nothing About Its Circle But The Radius
    [Documentation]    No middle, no shift and no widened radius in the answer: the drawn points
    ...    and the radius the person chose are all it carries.
    Open An Empty Database
    ${ids}=    Plant Runs From    door    count=1
    ${answer}=    Route Answer    ${ids}[0]
    ${keys}=    Evaluate    sorted($answer)
    ${expected}=    Create List    activity_id    bounds    hidden_records    positioned_records
    ...    privacy_radius_m    sampled_from    segments    totals    track
    Lists Should Be Equal    ${keys}    ${expected}
    Should Be Equal As Numbers    ${answer}[privacy_radius_m]    300

Off Means Off
    Open An Empty Database
    ${ids}=    Plant Runs From    door    count=1
    ${answer}=    Route Answer    ${ids}[0]    radius_m=0
    Should Be Equal As Integers    ${answer}[hidden_records]    0
