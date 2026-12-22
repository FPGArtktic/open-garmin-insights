*** Settings ***
Documentation       The body-weight log: which figure a day *is*, and what happens to the rest.
...
...                 One table keyed on ``(day, source)``, so a day can hold more than one weight:
...                 a smart scale syncing through Garmin and the athlete typing a figure both
...                 write the same day. Almost every test here is about that collision, because
...                 a day with one source proves nothing about how two are settled.
...
...                 The second theme is the unit system. Kilograms go in and kilograms come out
...                 of every request; pounds exist in the browser and nowhere else, so a figure
...                 that round-trips through the API has to come back unrounded.
...
...                 Nothing writes a ``garmin`` or ``fit`` row yet -- no sync, and an activity
...                 file carries no body weight -- so a test inserts one before the application
...                 is handed the database. One process owns it.

Library             OgiWeight
Library             Collections

Test Teardown       Close Everything

Force Tags          weight


*** Test Cases ***
A New Installation Answers With An Empty Log Rather Than An Error
    [Documentation]    The state every user starts in. An empty screen is a state, not a fault.
    [Tags]    smoke    api
    Open A Database With No Weights
    Open An Application
    ${body}=    Weight Json    90
    Should Be Empty    ${body}[entries]
    Should Be Equal As Integers    ${body}[window_days]    90
    Should Be Equal As Integers    ${body}[trend][days_with_data]    0
    Should Be Equal    ${body}[trend][trend]    ${None}
    ...    msg=a line was drawn through no days at all
    Should Be True    ${body}[trend][days_needed] > 0
    ...    msg=the answer does not say how many days a line would need

The Athlete's Own Figure Wins A Day The Scale Also Wrote
    [Documentation]    The whole reason this module exists. A day holding both a synced figure
    ...    and a typed one reports the typed one, because somebody meant it.
    [Tags]    smoke
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin
    Seed Weight    2026-12-20    79.0    source=manual
    ${log}=    Weight Log Now    90
    Length Should Be    ${log}[entries]    1
    ...    msg=a day with two sources was reported as two days
    Should Be Equal As Numbers    ${log}[entries][0][kg]    79.0
    Should Be Equal    ${log}[entries][0][source]    manual

The Row That Lost Is Reported Beside The One That Won
    [Documentation]    Choosing one figure must not hide the other: the screen says a figure was
    ...    set aside, and this is where it gets it from.
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin
    Seed Weight    2026-12-20    79.0    source=manual
    ${log}=    Weight Log Now    90
    Length Should Be    ${log}[entries][0][others]    1
    ...    msg=the figure that lost was dropped silently
    Should Be Equal    ${log}[entries][0][others][0][source]    garmin
    Should Be Equal As Numbers    ${log}[entries][0][others][0][kg]    79.4

The Winning Row Is Taken Whole, Never Field By Field
    [Documentation]    The scale recorded 79.4 kg with 18% fat; the athlete typed 79.0 and no
    ...    fat figure. The answer is 79.0 and *no* fat figure. Borrowing the scale's 18% would
    ...    report a row nobody ever measured -- a body composition at a weight it was not taken
    ...    at -- which is the same fault as inventing a nutrition value.
    [Tags]    smoke
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin    body_fat_pct=18.0
    Seed Weight    2026-12-20    79.0    source=manual
    ${log}=    Weight Log Now    90
    Should Be Equal As Numbers    ${log}[entries][0][kg]    79.0
    Should Be Equal    ${log}[entries][0][body_fat_pct]    ${None}
    ...    msg=the typed figure borrowed the scale's body fat, describing a measurement nobody made

A Synced Day With No Typed Figure Keeps Everything The Scale Measured
    [Documentation]    The other half of the rule above: when nothing contests the day, the
    ...    scale's own composition figures are reported in full.
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin    body_fat_pct=18.0    muscle_mass_kg=61.2
    ...    bmi=23.1
    ${log}=    Weight Log Now    90
    Should Be Equal As Numbers    ${log}[entries][0][body_fat_pct]    18.0
    Should Be Equal As Numbers    ${log}[entries][0][muscle_mass_kg]    61.2
    Should Be Equal As Numbers    ${log}[entries][0][bmi]    23.1
    Should Be Equal    ${log}[entries][0][editable]    ${False}
    ...    msg=a synced row was offered for editing, and the next sync would undo the edit

A FIT Row Loses To Both Of The Others
    [Documentation]    Three sources on one day, settled in the stated order. A file is the
    ...    least deliberate of the three, so it comes last.
    Open A Database With No Weights
    Seed Weight    2026-12-20    77.0    source=fit
    Seed Weight    2026-12-20    79.4    source=garmin
    ${log}=    Weight Log Now    90
    Should Be Equal    ${log}[entries][0][source]    garmin
    Seed Weight    2026-12-20    79.0    source=manual
    ${log}=    Weight Log Now    90
    Should Be Equal    ${log}[entries][0][source]    manual
    Length Should Be    ${log}[entries][0][others]    2
    ...    msg=both losing figures should still be reported
    ${order}=    Source Order
    Should Be Equal    ${order}[0]    manual
    Should Be Equal    ${order}[2]    fit

The Newest Day Comes First
    [Documentation]    A log is read newest first. An ascending list would show the user their
    ...    oldest weight at the top of the screen.
    Open A Database With No Weights
    Seed Weight Days    5    kg=80.0    per_day_kg=0.5
    ${log}=    Weight Log Now    90
    Length Should Be    ${log}[entries]    5
    Should Be Equal    ${log}[entries][0][day]    2026-12-21
    Should Be Equal    ${log}[entries][-1][day]    2026-12-17
    Should Be True    ${log}[entries][0][kg] > ${log}[entries][-1][kg]
    ...    msg=the entries are not newest first

A Day Outside The Window Is Not Reported
    [Documentation]    The window is counted back from today, and a row before it is left out --
    ...    not clamped into the first day, which would draw a figure on a day it was not measured.
    Open A Database With No Weights
    Seed Weight    2026-12-21    80.0    source=manual
    Seed Weight    2026-11-01    95.0    source=manual
    ${log}=    Weight Log Now    7
    Length Should Be    ${log}[entries]    1
    Should Be Equal    ${log}[entries][0][day]    2026-12-21
    Should Be Equal As Integers    ${log}[window_days]    7

A Window Of One Day Reports Today And Nothing Else
    [Documentation]    The narrowest window there is. Off by one here would report yesterday.
    Open A Database With No Weights
    Seed Weight    2026-12-21    80.0    source=manual
    Seed Weight    2026-12-20    81.0    source=manual
    ${log}=    Weight Log Now    1
    Length Should Be    ${log}[entries]    1
    Should Be Equal    ${log}[entries][0][day]    2026-12-21

No Line Is Drawn Through Too Few Days
    [Documentation]    The statistical-honesty rule, on a measurement that needs it more than
    ...    most: day-to-day body weight moves with water far more than with anything the athlete
    ...    did, so a line through four days is a drawing of the last four showers.
    [Tags]    smoke
    Open A Database With No Weights
    ${needed}=    Days Needed For A Trend
    ${short}=    Evaluate    ${needed} - 1
    Seed Weight Days    ${short}    kg=80.0    per_day_kg=-0.1
    ${trend}=    Weight Trend Now    90
    Should Be Equal    ${trend}[trend]    ${None}
    ...    msg=a line was drawn through ${short} days when ${needed} are needed
    Should Be Equal As Integers    ${trend}[days_with_data]    ${short}
    Should Be Equal As Integers    ${trend}[days_needed]    ${needed}
    Length Should Be    ${trend}[points]    ${short}
    ...    msg=the days themselves must still be plotted, line or no line

A Line Appears On The Day The Minimum Is Met
    [Documentation]    One day more than the test above, so the boundary itself is checked
    ...    rather than only the two sides of it.
    Open A Database With No Weights
    ${needed}=    Days Needed For A Trend
    Seed Weight Days    ${needed}    kg=80.0    per_day_kg=-0.1
    ${trend}=    Weight Trend Now    90
    Should Not Be Equal    ${trend}[trend]    ${None}
    ...    msg=no line at exactly the stated minimum of ${needed} days
    Should Be True    ${trend}[trend][slope_per_day] < 0
    ...    msg=the planted downward drift was not recovered

One Wild Day Does Not Swing The Line
    [Documentation]    A forgotten scale, a different person on it, a figure in pounds typed as
    ...    kilograms: one impossible day must not become the trend. The fit is robust on
    ...    purpose, and planting an outlier is the only way to show it.
    Open A Database With No Weights
    Seed Weight Days    30    kg=80.0    per_day_kg=-0.05    outlier_on_day=12    outlier_kg=120.0
    ${trend}=    Weight Trend Now    90
    Should Be True    ${trend}[trend][slope_per_day] < 0
    ...    msg=a single 120 kg day turned a falling weight into a rising one
    Should Be True    -0.1 < ${trend}[trend][slope_per_day] < 0
    ...    msg=slope ${trend}[trend][slope_per_day] is nothing like the planted -0.05 kg a day

Neither Direction Is Called Better
    [Documentation]    The same half-kilogram is a win to one person and a loss to another, and
    ...    this application does not decide which. Every other trend says which way is better;
    ...    this one must say nothing, or the interface will colour it.
    [Tags]    smoke
    Open A Database With No Weights
    Seed Weight Days    30    kg=80.0
    ${trend}=    Weight Trend Now    90
    Should Be Equal    ${trend}[better]    ${None}
    ...    msg=the application decided for the athlete which way their weight should go
    Should Be Equal    ${trend}[unit]    kg
    Should Be Equal    ${trend}[metric]    weight_kg

The Trend Plots One Point Per Day, Not One Per Row
    [Documentation]    A day holding two sources is one measurement of one body. Two points on
    ...    one date would make the line jump between the scale and the athlete.
    Open A Database With No Weights
    Seed Weight Days    10    kg=80.0    source=garmin
    Seed Weight    2026-12-20    79.0    source=manual
    ${trend}=    Weight Trend Now    90
    Length Should Be    ${trend}[points]    10
    ...    msg=a day with two sources was plotted twice
    Should Be Equal As Integers    ${trend}[days_with_data]    10

A Typed Figure Replaces The One Typed Before It
    [Documentation]    What makes a correction possible. Writing the same day twice leaves one
    ...    row, so the write is idempotent and a mistyped figure can be fixed rather than
    ...    accumulating beside its replacement.
    [Tags]    smoke
    Open A Database With No Weights
    ${first}=    Log A Weight    2026-12-20    79.0
    Should Be Equal    ${first}[outcome]    written
    ${second}=    Log A Weight    2026-12-20    78.5
    Should Be Equal    ${second}[outcome]    written
    ${rows}=    Rows For Day    2026-12-20
    Length Should Be    ${rows}    1
    ...    msg=writing a day twice left two rows, so a correction became a second entry
    Should Be Equal As Numbers    ${rows}[0][kg]    78.5

A Typed Figure Never Overwrites What A Sync Brought In
    [Documentation]    This application writes ``manual`` and nothing else, so the two figures
    ...    sit side by side and the sync's own row survives. Overwriting it would be undone by
    ...    the next sync anyway, and would read as the application losing data.
    [Tags]    smoke
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin
    Log A Weight    2026-12-20    79.0
    ${rows}=    Rows For Day    2026-12-20
    Length Should Be    ${rows}    2
    ...    msg=the typed figure replaced the synced one instead of standing beside it
    Should Be Equal    ${rows}[0][source]    garmin
    Should Be Equal As Numbers    ${rows}[0][kg]    79.4

A Day After Today Is Refused
    [Documentation]    The windows all end at today, so a figure for tomorrow would save and
    ...    then be invisible -- which reads as the save having failed.
    ${tomorrow}=    Set Variable    2026-12-22
    Open A Database With No Weights
    ${answer}=    Log A Weight    ${tomorrow}    80.0
    Should Be Equal    ${answer}[outcome]    refused
    Should Be Equal    ${answer}[code]    day_in_the_future
    ${rows}=    Rows For Day    ${tomorrow}
    Should Be Empty    ${rows}    msg=a refused figure was written anyway

Today Itself Is Accepted
    [Documentation]    The boundary beside the test above. Refusing today would make the
    ...    commonest entry of all impossible.
    Open A Database With No Weights
    ${answer}=    Log A Weight    2026-12-21    80.0
    Should Be Equal    ${answer}[outcome]    written

A Figure Outside The Column's Own Range Is Refused With A Reason
    [Documentation]    The table declares ``kg > 0 AND kg < 500``. Catching it here names which
    ...    figure and why, instead of letting a constraint violation arrive as "invalid".
    [Template]    A Weight Is Refused As
    0        weight_out_of_range
    -5       weight_out_of_range
    500      weight_out_of_range
    1000     weight_out_of_range

A Body Fat Figure Outside Its Range Is Refused Too
    [Documentation]    0 to 100 per cent, as the column says.
    Open A Database With No Weights
    ${answer}=    Log A Weight    2026-12-20    80.0    body_fat_pct=120
    Should Be Equal    ${answer}[outcome]    refused
    Should Be Equal    ${answer}[code]    body_fat_out_of_range
    ${again}=    Log A Weight    2026-12-20    80.0    body_fat_pct=-1
    Should Be Equal    ${again}[code]    body_fat_out_of_range

A Weight The Table Would Take Is Not Refused Here
    [Documentation]    The bounds are the database's own, mirrored rather than tightened. A
    ...    narrower rule would let a sync store a row this screen then refuses to accept, and
    ...    the log would hold a figure the user cannot edit.
    [Template]    A Weight Is Accepted
    0.1
    30
    250
    499.9

Deleting The Athlete's Own Figure Reveals What The Scale Recorded
    [Documentation]    Nothing is lost by choosing: removing the typed figure leaves the synced
    ...    one, and the day reports it again.
    [Tags]    smoke
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin
    Log A Weight    2026-12-20    79.0
    ${log}=    Weight Log Now    90
    Should Be Equal As Numbers    ${log}[entries][0][kg]    79.0
    ${gone}=    Delete A Weight    2026-12-20
    Should Be Equal    ${gone}[outcome]    deleted
    ${log}=    Weight Log Now    90
    Length Should Be    ${log}[entries]    1
    ...    msg=deleting the typed figure took the whole day with it
    Should Be Equal As Numbers    ${log}[entries][0][kg]    79.4
    Should Be Equal    ${log}[entries][0][source]    garmin

A Synced Figure Cannot Be Deleted From Here
    [Documentation]    It would come back on the next sync, so the refusal is honest rather than
    ...    a limitation. The figure to change is the one this application owns.
    Open A Database With No Weights
    Seed Weight    2026-12-20    79.4    source=garmin
    ${answer}=    Delete A Weight    2026-12-20
    Should Be Equal    ${answer}[outcome]    refused
    Should Be Equal    ${answer}[code]    unknown_weight_entry
    ${rows}=    Rows For Day    2026-12-20
    Length Should Be    ${rows}    1    msg=the synced row was deleted anyway

Deleting A Day That Holds Nothing Says So
    Open A Database With No Weights
    ${answer}=    Delete A Weight    2026-12-20
    Should Be Equal    ${answer}[outcome]    refused
    Should Be Equal    ${answer}[code]    unknown_weight_entry

The Endpoint Answers In Kilograms, Unrounded
    [Documentation]    The unit system is a display setting, so a figure must survive the round
    ...    trip exactly: 74.8 kg is what 165 lb is, and the browser is the only place that may
    ...    turn one into the other. Rounding here would make a pound-reading athlete watch their
    ...    weight drift every time they saved it.
    [Tags]    smoke    api
    Open A Database With No Weights
    Open An Application
    ${today}=    Today Over Http
    ${written}=    Put Weight    {"day": "${today}", "kg": 74.84274}
    Should Be Equal As Integers    ${written}[status]    200
    Should Be Equal As Numbers    ${written}[body][kg]    74.84274
    ${body}=    Weight Json    90
    Should Be Equal As Numbers    ${body}[entries][0][kg]    74.84274
    ...    msg=the figure came back rounded, so a weight in pounds would drift on every save

The Endpoint Refuses A Figure Out Of Range With Its Own Code
    [Documentation]    422, because the request is well formed and its content is not
    ...    acceptable, and the code is the one the analytics raised -- the backend returns codes
    ...    and data, never translated sentences.
    [Tags]    api
    Open A Database With No Weights
    Open An Application
    ${today}=    Today Over Http
    ${answer}=    Put Weight    {"day": "${today}", "kg": 900}
    Should Be Equal As Integers    ${answer}[status]    422
    Should Be Equal    ${answer}[body][code]    weight_out_of_range

The Endpoint Refuses Tomorrow
    [Tags]    api
    Open A Database With No Weights
    Open An Application
    ${today}=    Today Over Http
    ${tomorrow}=    Evaluate
    ...    (__import__("datetime").date.fromisoformat("${today}") + __import__("datetime").timedelta(days=1)).isoformat()
    ${answer}=    Put Weight    {"day": "${tomorrow}", "kg": 80}
    Should Be Equal As Integers    ${answer}[status]    422
    Should Be Equal    ${answer}[body][code]    day_in_the_future

Deleting Over HTTP Answers 204, And 404 When There Was Nothing
    [Tags]    api
    Open A Database With No Weights
    Open An Application
    ${today}=    Today Over Http
    Put Weight    {"day": "${today}", "kg": 80}
    ${gone}=    Delete Weight Over Http    ${today}
    Should Be Equal As Integers    ${gone}[status]    204
    ${again}=    Delete Weight Over Http    ${today}
    Should Be Equal As Integers    ${again}[status]    404
    Should Be Equal    ${again}[body][code]    unknown_weight_entry

A Window The Endpoint Will Not Take Is Refused Before Any Query Runs
    [Documentation]    The query parameter is bounded, so an absurd window is a 422 rather than
    ...    a scan of the whole table.
    [Tags]    api
    Open A Database With No Weights
    Open An Application
    ${status}=    Weight Status    /api/weight?days=0
    Should Be Equal As Integers    ${status}    422
    ${status}=    Weight Status    /api/weight?days=99999
    Should Be Equal As Integers    ${status}    422

The Answer Carries The Athlete's Today, Not The Browser's
    [Documentation]    The screen defaults the entry to today and refuses to step past it, and
    ...    it needs the day *before* it writes anything. The browser's clock is the computer's,
    ...    which is a different date from the athlete's for anyone whose machine sits in another
    ...    zone, so the day has to come from the server that resolved it from their time zone.
    [Tags]    smoke    api
    Open A Database With No Weights
    Open An Application
    ${body}=    Weight Json    90
    ${today}=    Today Over Http
    Should Be Equal    ${body}[today]    ${today}
    ...    msg=the answer does not say which day the athlete is on

The Log And The Trend Arrive In One Request
    [Documentation]    One round trip per screen. Two would make the table and the chart
    ...    disagree for as long as the second was in flight.
    [Tags]    api
    Open A Database With No Weights
    Seed Weight Days Ending On The Real Today    30    kg=80.0    per_day_kg=-0.05
    Open An Application
    ${body}=    Weight Json    90
    Length Should Be    ${body}[entries]    30
    Should Be Equal As Integers    ${body}[trend][days_with_data]    30
    Should Not Be Equal    ${body}[trend][trend]    ${None}
    Should Be Equal    ${body}[trend][better]    ${None}

The Log Is Available In Offline Mode
    [Documentation]    A scale and a keyboard need no network, so this screen is identical in
    ...    both modes. Nothing here may be hidden when the application is offline.
    [Tags]    api    offline
    Open A Database With No Weights
    Seed Weight Days Ending On The Real Today    10    kg=80.0
    Open An Application    offline=${True}
    ${body}=    Weight Json    90
    Length Should Be    ${body}[entries]    10
    ${today}=    Today Over Http
    ${written}=    Put Weight    {"day": "${today}", "kg": 79.5}
    Should Be Equal As Integers    ${written}[status]    200


*** Keywords ***
A Weight Is Refused As
    [Documentation]    One figure the column would not hold, and the code it must come back as.
    [Arguments]    ${kg}    ${code}
    Open A Database With No Weights
    ${answer}=    Log A Weight    2026-12-20    ${kg}
    Should Be Equal    ${answer}[outcome]    refused
    ...    msg=${kg} kg was accepted, and the column declares kg > 0 AND kg < 500
    Should Be Equal    ${answer}[code]    ${code}
    Close Everything

A Weight Is Accepted
    [Documentation]    A figure inside the column's range, however unlikely a body it describes.
    [Arguments]    ${kg}
    Open A Database With No Weights
    ${answer}=    Log A Weight    2026-12-20    ${kg}
    Should Be Equal    ${answer}[outcome]    written
    ...    msg=${kg} kg was refused, though the database itself would store it
    Close Everything
