*** Settings ***
Documentation       The Nutrition screen, clicked through in a real browser against real rows.
...
...                 A diary is the one screen a user touches every day, several times, so what
...                 is tested here is the clicking: can a portion be found, added, corrected and
...                 removed, does the day total move by exactly what was added, and does the
...                 screen still say which part of a total was a guess.
...
...                 The seeded database holds today and yesterday. Yesterday carries the one
...                 state the application cannot yet produce for itself -- an estimate waiting to
...                 be accepted -- because a state nothing can reach is a state nobody has seen.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiNutrition
Library             OperatingSystem
Library             Collections
Library             String

Resource            interface.resource

Force Tags          ui    nutrition

Suite Setup         Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots
# Yesterday starts with three guesses and one measured portion.
${YESTERDAY_ENTRIES}    ${4}


*** Keywords ***
Start The Seeded Application
    [Documentation]    A day's diary written into a database file, then the real application
    ...    started over it. One process owns the file, so the rows go in first.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-nutrition
    Remove Directory    ${dir}    recursive=${True}
    ${seeded}=    Seed A Diary Into    ${dir}    garmin_day=${True}
    Set Suite Variable    ${SEEDED}    ${seeded}
    Start The Application As A Process    ${dir}
    ${url}=    Get Base Url
    Set Suite Variable    ${BASE}    ${url}
    New Browser    ${BROWSER}    headless=${True}

Open The Diary
    [Arguments]    ${language}=en    ${width}=1366    ${height}=1000
    New Context    viewport={'width': ${width}, 'height': ${height}}
    New Page    ${BASE}/nutrition
    Wait For Elements State    nav    visible
    # Always chosen, never only when it differs from the default: the language is stored on the
    # server now, so whatever the previous test left is what this one opens in. A screenshot loop
    # that ended in Polish produced two files named `en` with a Polish interface in them.
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="diary-totals"]    visible
    Watch For What The Console Does Not Show

The Day's Energy
    [Documentation]    The energy the screen is showing, read from the progress bar's own
    ...    `aria-valuenow` rather than from its text.
    ...
    ...    The text was tried first and does not work. Two reasons, both found by running it: the
    ...    figure is formatted through `Intl`, so Polish writes it with a non-breaking space for
    ...    thousands and a comma for the decimal mark, and Robot itself splits a pattern on two
    ...    consecutive spaces -- a character class written as `[0-9  ]` arrived at the regular
    ...    expression engine cut in half. The accessible value is the same number in both
    ...    languages and needs no pattern, which is the point of its being there.
    ${value}=    Get Attribute
    ...    [data-testid="diary-totals"] [role="progressbar"] >> nth=0    aria-valuenow
    RETURN    ${{ round(float($value)) }}

Ask The Server
    [Documentation]    A plain request to the running application, which owns the database file
    ...    and so is the only way to read or change a row while it runs. JSON in, JSON out.
    [Arguments]    ${method}    ${path}    ${body}=${None}
    ${response}=    Evaluate
    ...    (lambda r: (lambda raw: __import__('json').loads(raw) if raw else None)(__import__('urllib.request', fromlist=['x']).urlopen(r).read()))(__import__('urllib.request', fromlist=['x']).Request('${BASE}${path}', method=$method, data=None if $body is None else __import__('json').dumps($body).encode(), headers={'Content-Type': 'application/json'}))
    RETURN    ${response}

Put The Seeded Targets Back
    [Documentation]    Teardown: this suite shares one application, and another test reads the
    ...    seeded everyday target. A weekday's own row is removed; removing one that is not there
    ...    is harmless.
    [Arguments]    ${weekday}
    Ask The Server    DELETE    /api/nutrition/targets/${weekday}
    ${seeded}=    Set Variable    ${SEEDED}[target]
    ${body}=    Create Dictionary    weekday=${-1}    kcal=${seeded}[kcal]
    ...    protein_g=${seeded}[protein_g]    carbs_g=${seeded}[carbs_g]    fat_g=${seeded}[fat_g]
    ...    water_ml=${seeded}[water_ml]
    Ask The Server    PUT    /api/nutrition/targets    ${body}

The Day's Target
    ${value}=    Get Attribute
    ...    [data-testid="diary-totals"] [role="progressbar"] >> nth=0    aria-valuemax
    RETURN    ${{ round(float($value)) }}

Entries Now
    ${count}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelectorAll('[data-testid^="entry-"]').length
    RETURN    ${count}

Set Offline Mode To
    [Documentation]    Through the Settings screen, which is how a person does it: the mode takes
    ...    effect without a restart, and that is the path that has to work.
    ...
    ...    `input[role="switch"]` is the selector `ui_settings.robot` uses, and offline is the
    ...    only switch on that screen. The count is asserted rather than assumed, so a second
    ...    switch added later fails this loudly instead of quietly toggling the wrong thing.
    [Arguments]    ${wanted}
    New Page    ${BASE}/settings
    Wait For Elements State    input[role="switch"]    visible
    ${switches}=    Get Element Count    input[role="switch"]
    Should Be Equal As Integers    ${switches}    1
    ...    msg=Settings has more than one switch now, so this keyword is toggling a guess
    ${state}=    Get Checkbox State    input[role="switch"]
    IF    ${state} != ${wanted}
        Click    input[role="switch"]
        Wait Until Keyword Succeeds    5x    0.4s    The Application Reports Offline As    ${wanted}
    END

The Application Reports Offline As
    [Documentation]    Asked of the server, not of the screen: the mode is what the one HTTP
    ...    client was told, and a toggle that painted itself and failed to save would otherwise
    ...    pass this.
    [Arguments]    ${wanted}
    ${meta}=    Evaluate
    ...    __import__('json').loads(__import__('urllib.request', fromlist=['x']).urlopen('${BASE}/api/meta').read())
    Should Be Equal    ${meta}[offline]    ${wanted}

Turn Offline Mode On
    Set Offline Mode To    ${True}

Turn Offline Mode Off
    Set Offline Mode To    ${False}

Add A Portion Through The Screen
    [Arguments]    ${slot}    ${search}    ${grams}
    Click    [data-testid="add-to-${slot}"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Fill Text    [data-testid="food-search"]    ${search}
    Click    [data-testid="search-run"]
    Wait For Elements State    [data-testid="search-results"]    visible
    Click    [data-testid="search-results"] button >> nth=0
    Fill Text    [data-testid="add-grams"]    ${grams}
    Click    [data-testid="add-confirm"]
Entry Count Should Be
    [Arguments]    ${expected}    ${msg}=the number of entries on screen did not settle
    ${now}=    Entries Now
    Should Be Equal As Integers    ${now}    ${expected}    msg=${msg}

Energy Should Be
    [Arguments]    ${expected}
    ${now}=    The Day's Energy
    Should Be Equal As Integers    ${now}    ${expected}

Day Should Not Read
    [Arguments]    ${before}
    ${now}=    Get Text    [data-testid="diary-day"]
    Should Not Be Equal    ${now}    ${before}

The Day On Screen Should Be
    [Documentation]    By the ISO day the heading carries, not by the words it prints: those are
    ...    formatted for the language and read "December 20, 2026" in English.
    [Arguments]    ${expected}
    ${now}=    Get Attribute    [data-testid="diary-day"]    data-day
    Should Be Equal    ${now}    ${expected}

Day Should Read
    [Arguments]    ${expected}
    ${now}=    Get Text    [data-testid="diary-day"]
    Should Be Equal    ${now}    ${expected}

Water Should Not Read
    [Arguments]    ${before}
    ${now}=    Get Text    [data-testid="water"]
    Should Not Be Equal    ${now}    ${before}

Watch For What The Console Does Not Show
    [Documentation]    An exception thrown out of an async click handler is an **unhandled
    ...    rejection**, not a console message. `Get Console Log` came back empty while a TypeError
    ...    was killing every click on the Add button, so the console half of this check could not
    ...    have caught the one defect it was written for. The page collects both kinds itself.
    Evaluate JavaScript    ${None}
    ...    () => {
    ...        window.__thrown = []
    ...        addEventListener('error', (event) => window.__thrown.push(String(event.message)))
    ...        addEventListener('unhandledrejection',
    ...            (event) => window.__thrown.push(String(event.reason)))
    ...    }

What Was Thrown
    ${thrown}=    Evaluate JavaScript    ${None}    () => window.__thrown || []
    RETURN    ${thrown}

Energy Should Not Be
    [Arguments]    ${before}
    ${now}=    The Day's Energy
    Should Not Be Equal As Integers    ${now}    ${before}

Rows In Meal
    [Arguments]    ${slot}
    ${count}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelectorAll(
    ...        '[data-testid="meal-${slot}"] [data-testid^="entry-"]').length
    RETURN    ${count}

Rows In Meal Should Be
    [Arguments]    ${slot}    ${expected}
    ${now}=    Rows In Meal    ${slot}
    Should Be Equal As Integers    ${now}    ${expected}

Remove What This Test Added
    [Documentation]    One application serves the whole suite, so a row left behind would shift
    ...    every count a later test reads. Removed through the screen, as a user would.
    ${last}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const panel = document.querySelector('[data-testid="meal-${SEEDED}[breakfast_slot]"]')
    ...        const bins = [...panel.querySelectorAll('[data-testid^="remove-"]')]
    ...        const last = bins[bins.length - 1]
    ...        if (last) last.click()
    ...        return bins.length
    ...    }
    Should Be True    ${last} > 0    msg=nothing was there to remove
    Click    [data-testid="day-today"]

Diary Requests So Far
    [Documentation]    How many times this page has asked the server for a day, counted from the
    ...    browser's own resource timings.
    ${count}=    Evaluate JavaScript    ${None}
    ...    () => performance.getEntriesByType('resource')
    ...        .filter((entry) => entry.name.includes('/api/nutrition?') ||
    ...                           entry.name.endsWith('/api/nutrition')).length
    RETURN    ${count}

Diary Requests Should Be
    [Arguments]    ${expected}
    ${now}=    Diary Requests So Far
    Should Be Equal As Integers    ${now}    ${expected}

Unconfirmed Should Not Read
    [Arguments]    ${before}
    ${now}=    Get Text    [data-testid="unconfirmed-count"]
    Should Not Be Equal    ${now}    ${before}


*** Test Cases ***
The Diary Opens On Today And Shows What Was Logged
    [Documentation]    The figure on screen is the figure the database holds, not a rounding of
    ...    a rounding: the seeder reports what it wrote and the test reads it back.
    [Tags]    smoke
    Open The Diary
    ${shown}=    Get Text    [data-testid="diary-day"]
    Should Not Be Empty    ${shown}
    ${energy}=    The Day's Energy
    Should Be Equal As Integers    ${energy}    ${{ round($SEEDED['totals']['kcal']) }}
    ${entries}=    Entries Now
    Should Be Equal As Integers    ${entries}    3

The Balance Has None For Today, And Eaten Minus Burned For A Day That Is Over
    [Documentation]    Today has no figure from Garmin and is not over, so the panel says both
    ...    and shows no balance. Yesterday has Garmin's figure and more burned than eaten: a
    ...    deficit, written with its sign and its word, and the summary says that one day of the
    ...    seven counts. Yesterday's diary holds guesses, so the panel says how much was guessed.
    [Tags]    balance
    Open The Diary
    Wait For Elements State    [data-testid="balance-days"]    visible
    Get Element Count    [data-testid="balance-days"] tbody tr    ==    7
    Wait For Elements State    [data-testid="balance-gap-day_not_over"]    visible
    Wait For Elements State    [data-testid="balance-gap-no_expenditure"]    visible
    Get Text    [data-testid="balance-summary"]    contains    1 of these 7 days has both figures
    Get Element Count    [data-testid="balance-wherefrom"]    ==    0
    # Today's row names the reason that would hold whatever else were true: it is not over.
    Get Text    [data-testid="balance-days"] tbody tr >> nth=0    contains    not over
    Get Text    [data-testid="balance-burned-note"]    contains    not a measurement
    Take Screenshot    filename=${SHOTS}/balance-today-en-1366
    ...    selector=[data-testid="balance"]
    Click    [data-testid="day-back"]
    Wait For Elements State    [data-testid="balance-gap-day_not_over"]    detached
    ${burned}=    Evaluate    f"{${SEEDED}[burned_yesterday_kcal]:,}"
    Get Text    [data-testid="balance-day"]    contains    ${burned}
    # The label is set in capitals by the stylesheet, and the browser reports it that way.
    Get Text    [data-testid="balance-day"]    contains    DEFICIT
    Get Text    [data-testid="balance-day"]    contains    −
    Get Element Count    [data-testid^="balance-gap-"]    ==    0
    Wait For Elements State    [data-testid="balance-estimated"]    visible
    # Most of what was eaten yesterday is a guess, and the day's own figure says so, not only
    # the footer: a deficit built on guesses must not read like a measured one.
    Get Text    [data-testid="balance-day"]    contains    PARTLY GUESSED
    Get Text    [data-testid="balance-day-estimated"]    contains    is an estimate
    Get Text    [data-testid="balance-days"] tbody tr >> nth=0    contains    guessed
    Take Screenshot    filename=${SHOTS}/balance-yesterday-en-1366
    ...    selector=[data-testid="balance"]
    FOR    ${language}    ${width}    IN    pl    1366    en    768
        Open The Diary    language=${language}    width=${width}
        Wait For Elements State    [data-testid="balance-days"]    visible
        Click    [data-testid="day-back"]
        Wait For Elements State    [data-testid="balance-estimated"]    visible
        Take Screenshot    filename=${SHOTS}/balance-yesterday-${language}-${width}
        ...    selector=[data-testid="balance"]
    END

A Week Without Garmin's Figure Says Where It Comes From, Online And Offline
    [Documentation]    What every new user and every offline user sees: eight days back, the
    ...    week has no figure from Garmin at all, so the panel says where one would come from,
    ...    in the words that fit the mode, and counts no day.
    [Tags]    balance    offline
    Open The Diary
    FOR    ${step}    IN RANGE    8
        Click    [data-testid="day-back"]
    END
    Wait For Elements State    [data-testid="balance-wherefrom"]    visible
    Get Text    [data-testid="balance-wherefrom"]    contains    Sign in on the Data screen
    Get Text    [data-testid="balance-summary"]    contains    None of these 7 days
    Turn Offline Mode On
    TRY
        Open The Diary
        FOR    ${step}    IN RANGE    8
            Click    [data-testid="day-back"]
        END
        Wait For Elements State    [data-testid="balance-wherefrom"]    visible
        Get Text    [data-testid="balance-wherefrom"]    contains    offline mode
    FINALLY
        Turn Offline Mode Off
    END

Adding A Portion Moves The Day Total By What The Product Says
    [Documentation]    The one rule, seen from the outside: 100 g of a 130 kcal product adds 130
    ...    kcal and not a figure the browser worked out for itself. The difference is asserted
    ...    rather than the end state, so a screen that recomputed the whole day from its own
    ...    arithmetic would have to get every other entry right too.
    [Tags]    smoke    honesty
    Open The Diary
    ${before}=    The Day's Energy
    ${entries_before}=    Entries Now
    Add A Portion Through The Screen    ${SEEDED}[lunch_slot]    rice    100
    Wait Until Keyword Succeeds    5x    300ms    Entry Count Should Be    ${{ $entries_before + 1 }}
    ${after}=    The Day's Energy
    Should Be Equal As Integers    ${after}    ${{ $before + 130 }}
    ...    msg=adding 100 g of a 130 kcal product did not move the day by 130 kcal

An Entry Can Be Removed And The Total Follows
    [Tags]    smoke
    Open The Diary
    ${before}=    The Day's Energy
    ${entries_before}=    Entries Now
    ${id}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelector('[data-testid^="remove-"]').dataset.testid.slice(7)
    Click    [data-testid="remove-${id}"]
    Wait Until Keyword Succeeds    5x    300ms    Entry Count Should Be    ${{ $entries_before - 1 }}
    ${after}=    The Day's Energy
    Should Be True    ${after} < ${before}    msg=removing an entry did not reduce the day total

A Guess Is Marked As One And Accepting It Does Not Make It A Measurement
    [Documentation]    Yesterday carries the estimate. The screen must say how much of the day
    ...    was guessed and how many entries are still waiting -- and after accepting one, the
    ...    waiting stops while the guess stays a guess.
    [Tags]    smoke    honesty
    Open The Diary
    Click    [data-testid="day-back"]
    Wait For Elements State    [data-testid="estimated-part"]    visible
    Get Element States    [data-testid="unconfirmed-count"]    contains    visible
    ${before}=    Get Text    [data-testid="unconfirmed-count"]
    Click    [data-testid="confirm-${SEEDED}[estimated_entry_id]"]
    Wait Until Keyword Succeeds    10x    300ms    Unconfirmed Should Not Read    ${before}
    Get Element States    [data-testid="estimated-part"]    contains    visible
    ...    message=accepting the estimate stopped the day admitting it was estimated
    Get Element States    [data-testid="entry-${SEEDED}[estimated_entry_id]"]    contains    visible
    ...    message=accepting an estimate removed the entry instead of accepting it

A Weight Can Be Changed From The Row, And An Estimate's Cannot
    [Documentation]    Correcting a portion is the commonest thing anyone does in a diary, so it
    ...    happens where the portion is rather than on another screen. An estimate has no product
    ...    to recompute from and the server refuses a new weight for one, so the control is not
    ...    offered: offering it and then refusing would be worse than not offering it.
    [Tags]    smoke
    Open The Diary
    ${id}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelector('[data-testid^="edit-"]').dataset.testid.slice(5)
    Click    [data-testid="edit-${id}"]
    Fill Text    [data-testid="edit-grams-${id}"]    ${EMPTY}
    Get Element States    [data-testid="edit-save-${id}"]    contains    disabled
    ...    message=an empty weight left the save button usable
    Fill Text    [data-testid="edit-grams-${id}"]    50
    ${before}=    The Day's Energy
    Click    [data-testid="edit-save-${id}"]
    Wait Until Keyword Succeeds    10x    300ms    Energy Should Not Be    ${before}
    Get Element States    [data-testid="edit-grams-${id}"]    contains    detached
    ...    message=the field stayed open after the weight was saved
    # Yesterday's estimates have no product behind them.
    Click    [data-testid="day-back"]
    Wait For Elements State    [data-testid="unconfirmed-count"]    visible
    # By id, not by counting: yesterday also holds a measured portion, which may be changed.
    FOR    ${estimate}    IN    @{SEEDED}[estimated_entry_ids]
        Get Element States    [data-testid="edit-${estimate}"]    contains    detached
        ...    message=estimate ${estimate} offered a weight the server would refuse to change
        Get Element States    [data-testid="entry-${estimate}"]    contains    visible
        ...    message=estimate ${estimate} was not on the day at all, so the check proved nothing
    END

A New Product Cannot Be Saved Without Its Energy
    [Documentation]    An empty field is not zero. `Number('')` is 0, so a guard written as
    ...    "0 or more" stored a product whose energy nobody typed as one whose energy is zero --
    ...    a measurement, in the one place this application refuses to invent one.
    [Tags]    smoke    honesty
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[breakfast_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Click    [data-testid="new-product"]
    Fill Text    [data-testid="new-name"]    Something with no label
    Get Element States    [data-testid="new-save"]    contains    disabled
    ...    message=a product with no energy could be saved
    Fill Text    [data-testid="new-kcal"]    0
    Get Element States    [data-testid="new-save"]    contains    enabled
    ...    message=a product whose energy really is zero must still be savable

The Figures Line Up Within A Meal, Confirm Button Or Not
    [Documentation]    Tabular figures are pointless if the columns move. Each meal is its own
    ...    list and sizes its own columns, so the promise is alignment **within** a meal, never
    ...    across the screen: one meal with longer product names would otherwise drag every other
    ...    meal's figures sideways.
    ...
    ...    The mix is made here rather than taken from the seed. Yesterday's first meal holds
    ...    three estimates and nothing else, and its second holds one measured portion and
    ...    nothing else, so neither meal on its own proves anything: it takes a measured portion
    ...    added *beside* the estimates for the action column to differ between two rows of one
    ...    list. Adding it here also makes the test independent of how many estimates an earlier
    ...    test has already accepted.
    [Tags]    smoke
    Open The Diary
    Click    [data-testid="day-back"]
    Wait Until Keyword Succeeds    10x    300ms    The Day On Screen Should Be    ${SEEDED}[yesterday]
    # Waiting on the heading is not enough: the day is set the moment the arrow is clicked, so the
    # date changes before the entries it stands over do. Three is yesterday's seeded breakfast --
    # the three estimates -- and waiting for it is what tells us the day's own rows have arrived.
    Wait Until Keyword Succeeds    10x    300ms    Rows In Meal Should Be
    ...    ${SEEDED}[breakfast_slot]    3
    ${rows}=    Rows In Meal    ${SEEDED}[breakfast_slot]
    Add A Portion Through The Screen    ${SEEDED}[breakfast_slot]    oats    40
    Wait Until Keyword Succeeds    10x    300ms    Rows In Meal Should Be
    ...    ${SEEDED}[breakfast_slot]    ${rows + 1}
    ${meal}=    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const panel = document.querySelector('[data-testid="meal-${SEEDED}[breakfast_slot]"]')
    ...        const list = panel.querySelector('ul.entries')
    ...        return {
    ...            rows: list.querySelectorAll('li').length,
    ...            confirms: list.querySelectorAll('[data-testid^="confirm-"]').length,
    ...            edges: [...list.querySelectorAll('.kcal')].map((cell) =>
    ...                Math.round(cell.getBoundingClientRect().left)),
    ...        }
    ...    }
    Should Be True    0 < ${meal}[confirms] < ${meal}[rows]
    ...    msg=this meal holds only one kind of entry, so it would prove only the easy half: ${meal}
    ${distinct}=    Evaluate    sorted(set($meal['edges']))
    Length Should Be    ${distinct}    1
    ...    msg=within one meal the energy column sits at different places: ${meal}
    [Teardown]    Remove What This Test Added

The Screen Asks Once, Then Once Per Day And Per Change
    [Documentation]    The Recovery screen shipped a refetch loop that asked 118 times in two
    ...    seconds and showed nothing wrong: the figures were right and no test could see it.
    ...    This screen reloads after every write, so it is the same shape and gets the same test.
    [Tags]    smoke
    Open The Diary
    Sleep    2s
    ${settled}=    Diary Requests So Far
    Should Be Equal As Integers    ${settled}    1
    ...    msg=the diary asked ${settled} times for one day
    Click    [data-testid="day-back"]
    Wait Until Keyword Succeeds    10x    300ms    Diary Requests Should Be    2
    Sleep    1s
    ${after}=    Diary Requests So Far
    Should Be Equal As Integers    ${after}    2
    ...    msg=the screen kept asking after it had the day: ${after}

A Refused Copy Says So And Leaves The Screen Usable
    [Documentation]    Copying a day onto itself is refused by the server. The screen has to show
    ...    that and still be a diary afterwards -- an error state that replaces everything and
    ...    stays there is how a recoverable refusal becomes a dead screen.
    [Tags]    smoke
    Open The Diary
    ${today}=    Get Text    [data-testid="diary-day"]
    Click    [data-testid="copy-open"]
    Wait For Elements State    [data-testid="copy-panel"]    visible
    ${iso}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelector('[data-testid="diary-day"]').dataset.day
    Fill Text    [data-testid="copy-to"]    ${iso}
    Click    [data-testid="copy-panel"] button
    Wait For Elements State    [data-testid="copy-failure"]    visible
    ${message}=    Get Text    [data-testid="copy-failure"]
    Should Not Contain    ${message}    error.    ignore_case=${True}
    ...    msg=the refusal reached the screen as a bare code: ${message}
    Get Element States    [data-testid="diary-totals"]    contains    visible
    ...    message=a refused copy replaced the diary instead of reporting itself
    Day Should Read    ${today}

Water Adds Up And The Last Drink Can Be Undone
    [Tags]    smoke    water
    Open The Diary
    ${before}=    Get Text    [data-testid="water"]
    Click    [data-testid="drink-250"]
    Wait Until Keyword Succeeds    5x    300ms    Water Should Not Read    ${before}
    ${after}=    Get Text    [data-testid="water"]
    Click    [data-testid="undo-drink"]
    Wait Until Keyword Succeeds    5x    300ms    Water Should Not Read    ${after}
    ${back}=    Get Text    [data-testid="water"]
    Should Be Equal    ${back}    ${before}    msg=undoing a drink did not restore the figure

The Day Navigator Moves A Day At A Time And Back To Today
    [Documentation]    A diary is read backwards far more often than forwards, so stepping back
    ...    and returning to today has to be one click each.
    [Tags]    smoke
    Open The Diary
    ${today}=    Get Text    [data-testid="diary-day"]
    Click    [data-testid="day-back"]
    Wait Until Keyword Succeeds    5x    300ms    Day Should Not Read    ${today}
    Get Element States    [data-testid="day-today"]    contains    visible
    Click    [data-testid="day-today"]
    Wait Until Keyword Succeeds    5x    300ms    Day Should Read    ${today}

Copying Yesterday Adds To Today Instead Of Replacing It
    [Documentation]    The count the screen reports is what was written, and today keeps what it
    ...    already had. Replacing would destroy rows nobody can get back.
    [Tags]    copy
    Open The Diary
    ${before}=    Entries Now
    Click    [data-testid="copy-open"]
    Wait For Elements State    [data-testid="copy-panel"]    visible
    Fill Text    [data-testid="copy-to"]    ${SEEDED}[yesterday]
    Click    [data-testid="copy-panel"] button
    Wait For Elements State    [data-testid="copy-result"]    visible
    ${result}=    Get Text    [data-testid="copy-result"]
    Should Contain    ${result}    ${{ str($before) }}
    ...    msg=the copy reported a count that was not what today held: ${result}
    ${yesterday_before}=    Set Variable    ${YESTERDAY_ENTRIES}
    Click    [data-testid="day-back"]
    Wait Until Keyword Succeeds    10x    300ms    Entry Count Should Be
    ...    ${{ $yesterday_before + $before }}
    ...    msg=yesterday should hold what it had plus what was copied onto it

A Product Can Be Created And Used Straight Away
    [Documentation]    Own products are the only food database this version has, so adding one
    ...    has to be part of logging a meal rather than a trip to another screen.
    [Tags]    food
    Open The Diary
    ${before}=    The Day's Energy
    Click    [data-testid="add-to-${SEEDED}[breakfast_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Click    [data-testid="new-product"]
    Fill Text    [data-testid="new-name"]    Kefir
    Fill Text    [data-testid="new-kcal"]    50
    Fill Text    [data-testid="new-protein"]    3
    Click    [data-testid="new-save"]
    Fill Text    [data-testid="add-grams"]    200
    Click    [data-testid="add-confirm"]
    Wait Until Keyword Succeeds    10x    300ms    Energy Should Be    ${{ $before + 100 }}

A Search With No Match Says So, And Says It Differently From An Empty Database
    [Documentation]    "Nothing matched" and "you have no products yet" send a user to different
    ...    places: one to a different word, the other to the button beside it.
    [Tags]    food
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[breakfast_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Get Element States    [data-testid="recent-list"]    contains    visible
    ...    message=a diary with entries should offer what it already uses
    Fill Text    [data-testid="food-search"]    zzzznothing
    Click    [data-testid="search-run"]
    Wait For Elements State    [data-testid="no-matches"]    visible
    ${matched}=    Get Text    [data-testid="no-matches"]
    Should Not Be Empty    ${matched}

The Target Is Shown As Progress Towards It, Not As A Verdict
    [Tags]    targets
    Open The Diary
    ${target}=    The Day's Target
    Should Be Equal As Integers    ${target}    ${{ round($SEEDED['target']['kcal']) }}
    ${totals}=    Get Text    [data-testid="diary-totals"]
    Should Not Contain    ${totals}    g g
    ...    msg=a unit was printed twice: ${totals}
    Should Not Contain    ${totals}    kcal kcal
    ...    msg=a unit was printed twice: ${totals}
    ${bars}=    Evaluate JavaScript    ${None}
    ...    () => document.querySelectorAll('[data-testid="diary-totals"] [role="progressbar"]').length
    Should Be True    ${bars} >= 4
    ...    msg=energy and the three macronutrients should each be shown against their target

The Diary's Target Form Changes The Everyday Target, Even On A Day With Its Own
    [Documentation]    The form writes the everyday row and was filled in from the target the
    ...    day *uses*. On a day with a target of its own, saving it untouched copied that day's
    ...    figures over the everyday ones, and it rounded 140.5 g to 141 on the way. Opened and
    ...    saved without a change, the form must change nothing, and it must say which target
    ...    it edits.
    [Tags]    targets
    ${diary}=    Ask The Server    GET    /api/nutrition
    ${weekday}=    Evaluate    __import__('datetime').date.fromisoformat($diary['day']).weekday()
    ${everyday}=    Create Dictionary    weekday=${-1}    kcal=${2400}    protein_g=${140.5}
    ...    carbs_g=${280}    fat_g=${80}    water_ml=${2500}
    Ask The Server    PUT    /api/nutrition/targets    ${everyday}
    ${own}=    Create Dictionary    weekday=${weekday}    kcal=${1800}    protein_g=${120}
    Ask The Server    PUT    /api/nutrition/targets    ${own}
    Open The Diary
    Click    [data-testid="set-target"]
    Wait For Elements State    [data-testid="target-form"]    visible
    ${form}=    Get Text    [data-testid="target-form"]
    Should Contain    ${form}    everyday target
    ...    msg=on a day with its own target the form does not say which one it changes
    Click    [data-testid="target-save"]
    Wait For Elements State    [data-testid="target-form"]    detached    10s
    ${all}=    Ask The Server    GET    /api/nutrition/targets
    ${rows}=    Evaluate    {row['weekday']: row for row in $all}
    Should Be Equal As Numbers    ${rows}[${-1}][kcal]    2400
    ...    msg=the everyday target took the day's own figures
    Should Be Equal As Numbers    ${rows}[${-1}][protein_g]    140.5
    ...    msg=opening the form rounded the everyday protein
    Should Be Equal As Numbers    ${rows}[${weekday}][kcal]    1800
    Should Be Equal As Numbers    ${rows}[${weekday}][protein_g]    120
    [Teardown]    Put The Seeded Targets Back    ${weekday}

Polish Reads As Polish, Down To The Plural Of A Count
    [Documentation]    Polish has one, few and many, so a count beside a noun is not a matter of
    ...    appending an "s". The unconfirmed count is the one place on this screen where a number
    ...    and a noun meet, and yesterday is where it can be seen.
    [Tags]    smoke    i18n
    Open The Diary    pl
    Click    [data-testid="day-back"]
    Wait For Elements State    [data-testid="unconfirmed-count"]    visible
    ${count}=    Get Text    [data-testid="unconfirmed-count"]
    Should Match Regexp    ${count}    \\d
    ...    msg=the count was not filled in: ${count}
    Should Not Contain    ${count}    {count}
    ...    msg=the Polish sentence was shown with its placeholder unfilled
    Should Match Regexp    ${count}    (?i)(wpis|wpisy|wpisu|wpisów)
    ...    msg=the sentence was not in Polish: ${count}
    ${totals}=    Get Text    [data-testid="diary-totals"]
    Should Not Contain    ${totals}    nutrition.    ignore_case=${True}
    ...    msg=an untranslated key reached the screen

The Diary Throws Nothing, In The Console Or Out Of A Handler
    [Documentation]    Opening a panel was not enough: the defect this suite found threw on the
    ...    way from a typed figure to the server, which only a path that types one reaches.
    [Tags]    smoke
    Open The Diary
    Add A Portion Through The Screen    ${SEEDED}[lunch_slot]    rice    100
    Sleep    500ms
    Click    [data-testid="drink-250"]
    Sleep    500ms
    # Deliberately no wait on the panel closing: when a handler throws, nothing on screen moves
    # at all, so waiting for a state would fail on the symptom and never reach the assertion this
    # test is named for. Other tests already assert that the panel closes.
    ${thrown}=    What Was Thrown
    Should Be Empty    ${thrown}    msg=something was thrown and nobody caught it: ${thrown}
    ${log}=    Get Console Log    full=${True}
    ${errors}=    Evaluate    [e.get("text", "") for e in $log if e.get("type") == "error"]
    Should Be Empty    ${errors}    msg=the diary logged a console error

A Product Can Carry A Barcode, And Only One Product Can Carry It
    [Documentation]    `/api/food/ean` and the `ean` column existed from the first migration, and
    ...    the screen had no field for either, so a barcode could not be entered at all. The
    ...    refusal has to reach the screen too: a dead Save button is not an answer.
    [Tags]    smoke
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Click    [data-testid="new-product"]
    Wait For Elements State    [data-testid="new-ean"]    visible
    Fill Text    [data-testid="new-name"]    Something else
    Fill Text    [data-testid="new-ean"]    ${SEEDED}[products][oats][ean]
    Fill Text    [data-testid="new-kcal"]    120
    Click    [data-testid="new-save"]
    Sleep    600ms
    # The refusal is checked second on purpose. If the barcode never reaches the server the
    # product is simply stored, and a test that waited for an error message first would fail on a
    # timeout rather than on the thing that went wrong.
    ${stored}=    Evaluate JavaScript    ${None}
    # `query`, not `q`: with the wrong name the parameter defaults to empty, an empty search
    # returns nothing by design, and this assertion could never have failed.
    ...    () => fetch('/api/food?query=Something').then((r) => r.json())
    ...        .then((rows) => rows.length)
    Should Be Equal As Integers    ${stored}    0
    ...    msg=a second product took the barcode of the first and was stored anyway
    ${said}=    Get Element Count    [data-testid="add-failure"]
    Should Be Equal As Integers    ${said}    1
    ...    msg=the duplicate barcode was refused without the screen saying so
    ${text}=    Get Text    [data-testid="add-failure"]
    Should Not Contain    ${text}    error.    msg=the refusal is an untranslated key: ${text}    ignore_case=${True}

The Form Says What A Blank Macronutrient Becomes
    [Documentation]    A blank field is stored as zero, because the column is `NOT NULL DEFAULT
    ...    0`, and is then printed as "0.0" beside every portion of that product for ever. That is
    ...    a figure nobody measured, so the form says so before it happens.
    [Tags]    smoke
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Click    [data-testid="new-product"]
    Wait For Elements State    [data-testid="new-kcal"]    visible
    ${present}=    Get Element Count    [data-testid="blank-is-zero"]
    Should Be Equal As Integers    ${present}    1
    ...    msg=the form takes three figures it will silently turn into zeros and says nothing about it
    ${note}=    Get Text    [data-testid="blank-is-zero"]
    Should Not Be Empty    ${note}
    Should Not Contain    ${note}    nutrition.    msg=the note is an untranslated key: ${note}    ignore_case=${True}

The Barcode Box And The Open Food Facts Search Are On The Add Panel
    [Documentation]    Presence and the disabled states only: **this suite must never press
    ...    either**, because the application under test here is the real one and pressing would
    ...    send a request to somebody else's service. What happens when they are pressed is
    ...    `off.robot`, over a scripted transport.
    ...
    ...    The disabled state is the part worth clicking for: an empty barcode and an empty
    ...    search must not be sendable, and nothing below the field proves that.
    [Tags]    smoke
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Wait For Elements State    [data-testid="barcode-row"]    visible
    Wait For Elements State    [data-testid="barcode-look-up"]    disabled
    Wait For Elements State    [data-testid="off-search"]    disabled
    Fill Text    [data-testid="barcode"]    5901234567890
    Wait For Elements State    [data-testid="barcode-look-up"]    enabled
    Fill Text    [data-testid="barcode"]    ${EMPTY}
    Wait For Elements State    [data-testid="barcode-look-up"]    disabled
    Fill Text    [data-testid="food-search"]    owsiane
    Wait For Elements State    [data-testid="off-search"]    enabled

Offline Mode Hides Everything That Would Reach The Service
    [Documentation]    Hidden, not disabled and not left to fail: a control whose only possible
    ...    answer is "not in this mode" should not be on screen at all, which is the rule the
    ...    whole application follows. Switched through Settings, as a person would, because the
    ...    mode takes effect without a restart and that is the path that has to work.
    [Tags]    smoke
    [Teardown]    Turn Offline Mode Off
    Open The Diary
    Turn Offline Mode On
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Wait For Elements State    [data-testid="barcode-row"]    detached
    Wait For Elements State    [data-testid="off-search"]    detached
    # The sentence under the panel changes with it: it must not keep promising a lookup.
    ${note}=    Get Text    [data-testid="add-panel"]
    Should Contain    ${note}    Offline mode is on
    # The user's own products are untouched, which is the whole point of the mode.
    Wait For Elements State    [data-testid="food-search"]    visible
    Wait For Elements State    [data-testid="search-run"]    enabled

Screenshots For Design Review
    [Documentation]    Light and dark, English and Polish, at the reference laptop's 1366 px and
    ...    at 768. Produced by a script so they can be regenerated after a UI change.
    [Tags]    screenshots
    FOR    ${width}    IN    1366    768
        FOR    ${language}    IN    en    pl
            FOR    ${theme}    IN    light    dark
                Open The Diary    ${language}    ${width}
                ${current}=    Get Attribute    html    data-theme
                IF    "${current}" != "${theme}"
                    Click    button[data-testid="theme-toggle"]
                END
                Sleep    200ms
                Take Screenshot
                ...    ${SHOTS}/nutrition-${theme}-${language}-${width}
                ...    fullPage=${True}
            END
        END
    END
    Open The Diary
    Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
    Wait For Elements State    [data-testid="add-panel"]    visible
    Sleep    200ms
    Take Screenshot    ${SHOTS}/nutrition-adding-light-en-1366    fullPage=${True}
    # The panel with the Open Food Facts controls on it, at the narrow width in both languages.
    # Polish is where the labels are longest -- "Szukaj w Open Food Facts" beside "Szukaj" and
    # "Nowy produkt" on one row -- so that is where the row wraps first.
    # Dark as well as light for this panel, unlike the others: it carries a **disabled** button,
    # which is the control whose contrast is likeliest to fail against a dark background.
    FOR    ${language}    IN    en    pl
        FOR    ${width}    IN    1366    768
            FOR    ${theme}    IN    light    dark
            Open The Diary    ${language}    ${width}
            ${current}=    Get Attribute    html    data-theme
            IF    "${current}" != "${theme}"
                Click    button[data-testid="theme-toggle"]
            END
            Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
            Wait For Elements State    [data-testid="barcode-row"]    visible
            Sleep    200ms
            Take Screenshot
            ...    ${SHOTS}/nutrition-barcode-${theme}-${language}-${width}
            ...    fullPage=${True}
            ${overflow}=    Evaluate JavaScript    ${None}
            ...    body=document.documentElement.scrollWidth - document.documentElement.clientWidth
            Should Be True    ${overflow} <= 1
            ...    msg=the add panel overflows sideways at ${width} px in ${language}: ${overflow} px
            END
        END
    END
    Open The Diary
    Click    [data-testid="day-back"]
    Wait For Elements State    [data-testid="unconfirmed-count"]    visible
    Sleep    200ms
    Take Screenshot    ${SHOTS}/nutrition-estimate-light-en-1366    fullPage=${True}
    # The form for a product the diary does not have yet: seven fields including the barcode, and
    # the sentence about what a blank macronutrient becomes. Reviewed in Polish too, where the
    # labels are longest and the note is a full two lines.
    FOR    ${language}    IN    en    pl
        Open The Diary    ${language}
        Click    [data-testid="add-to-${SEEDED}[lunch_slot]"]
        Wait For Elements State    [data-testid="add-panel"]    visible
        Click    [data-testid="new-product"]
        Wait For Elements State    [data-testid="blank-is-zero"]    visible
        Sleep    200ms
        Take Screenshot
        ...    ${SHOTS}/nutrition-new-product-light-${language}-1366
        ...    fullPage=${True}
    END
