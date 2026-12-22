*** Settings ***
Documentation       The energy balance: energy eaten against energy burned, one day at a time.
...
...                 Eaten is the diary's sum for the day; burned is Garmin's ``total_kcal``. The
...                 arithmetic is a subtraction, so almost every test here is about the days
...                 that must not get one: a day nobody logged is not a day nothing was eaten, a
...                 day without Garmin's figure gets no figure made up, and a day that is not
...                 over has no final figure on either side. A wrong zero in any of them would
...                 read as a deficit or a surplus that never happened.
...
...                 The days are counted against a fixed today through the analytics, and
...                 against the real one over HTTP.

Library             OgiBalance
Library             Collections

Test Teardown       Close Everything

Force Tags          balance    nutrition


*** Test Cases ***
A Day With Both Figures Is Eaten Minus Burned, So A Deficit Is Negative
    [Tags]    smoke
    ${day}=    Days Before Today    1
    Eat On    ${day}    1200
    Eat On    ${day}    600
    Garmin Burned On    ${day}    2300    700    1600
    ${answer}=    Balance Ending On    ${day}    days=1
    ${row}=    Balance Day    ${answer}    ${day}
    Should Be Equal As Numbers    ${row}[intake_kcal]    1800
    Should Be Equal As Numbers    ${row}[expenditure_kcal]    2300
    Should Be Equal As Numbers    ${row}[active_kcal]    700
    Should Be Equal As Numbers    ${row}[bmr_kcal]    1600
    Should Be Equal As Numbers    ${row}[balance_kcal]    -500
    Should Be Equal As Numbers    ${row}[intake_estimated_kcal]    0
    Should Be Equal As Integers    ${row}[entries]    2
    Should Be Empty    ${row}[gaps]

A Day With No Diary Entry Is Not Logged, Never A Day Of Nothing Eaten
    [Documentation]    Garmin's figure is there, so a zero for the diary would show a deficit
    ...    of the whole day's energy. Water is not energy: a day of drinks only is unlogged too.
    ${quiet}=    Days Before Today    2
    ${drinks}=    Days Before Today    1
    Garmin Burned On    ${quiet}    2300
    Garmin Burned On    ${drinks}    2400
    Drink On    ${drinks}    750
    ${answer}=    Balance Ending On    ${drinks}    days=2
    FOR    ${day}    IN    ${quiet}    ${drinks}
        ${row}=    Balance Day    ${answer}    ${day}
        Should Be Equal    ${row}[intake_kcal]    ${None}    msg=${day}
        Should Be Equal    ${row}[intake_estimated_kcal]    ${None}    msg=${day}
        Should Be Equal    ${row}[balance_kcal]    ${None}    msg=${day}
        Should Be Equal As Integers    ${row}[entries]    0
        Should Be Equal    ${row}[gaps]    ${{["not_logged"]}}    msg=${day}
        Should Not Be Equal    ${row}[expenditure_kcal]    ${None}
    END

A Day Without Garmin's Figure Has No Expenditure, And None Is Made Up
    [Documentation]    No row at all, and a row whose total is empty. The second keeps its
    ...    resting and active parts, and still gets no total: whether Garmin's total is the sum
    ...    of the two has not been measured, so the application does not rebuild it.
    ${no_row}=    Days Before Today    2
    ${no_total}=    Days Before Today    1
    Eat On    ${no_row}    2000
    Eat On    ${no_total}    2000
    Garmin Burned On    ${no_total}    ${None}    700    1600
    ${answer}=    Balance Ending On    ${no_total}    days=2
    FOR    ${day}    IN    ${no_row}    ${no_total}
        ${row}=    Balance Day    ${answer}    ${day}
        Should Be Equal    ${row}[expenditure_kcal]    ${None}    msg=${day}
        Should Be Equal    ${row}[balance_kcal]    ${None}    msg=${day}
        Should Be Equal    ${row}[gaps]    ${{["no_expenditure"]}}    msg=${day}
        Should Be Equal As Numbers    ${row}[intake_kcal]    2000
    END
    ${parts}=    Balance Day    ${answer}    ${no_total}
    Should Be Equal As Numbers    ${parts}[active_kcal]    700
    Should Be Equal As Numbers    ${parts}[bmr_kcal]    1600

Today And Every Later Day Report Both Figures And No Balance
    [Documentation]    Garmin's figure for today grows until midnight and meals are not spread
    ...    evenly, so a balance at noon would read as a deficit nobody ran.
    ${today}=    Fixed Today
    ${tomorrow}=    Days Before Today    -1
    Eat On    ${today}    900
    Garmin Burned On    ${today}    1400
    Eat On    ${tomorrow}    100
    Garmin Burned On    ${tomorrow}    100
    ${answer}=    Balance Ending On    ${tomorrow}    days=2
    FOR    ${day}    IN    ${today}    ${tomorrow}
        ${row}=    Balance Day    ${answer}    ${day}
        Should Be Equal    ${row}[balance_kcal]    ${None}    msg=${day}
        Should Be Equal    ${row}[gaps]    ${{["day_not_over"]}}    msg=${day}
    END
    ${now}=    Balance Day    ${answer}    ${today}
    Should Be Equal As Numbers    ${now}[intake_kcal]    900
    Should Be Equal As Numbers    ${now}[expenditure_kcal]    1400

The Guessed Part Is Reported Beside The Energy Eaten, Not Taken Out Of It
    [Documentation]    The diary keeps guessed energy apart from measured energy, and the
    ...    balance keeps that difference visible rather than dropping or hiding the guess.
    ${day}=    Days Before Today    1
    Eat On    ${day}    1500
    Guess On    ${day}    400
    Garmin Burned On    ${day}    2000
    ${answer}=    Balance Ending On    ${day}    days=1
    ${row}=    Balance Day    ${answer}    ${day}
    Should Be Equal As Numbers    ${row}[intake_kcal]    1900
    Should Be Equal As Numbers    ${row}[intake_estimated_kcal]    400
    Should Be Equal As Integers    ${row}[unconfirmed]    1
    Should Be Equal As Numbers    ${row}[balance_kcal]    -100
    Should Be Equal As Numbers    ${answer}[summary][intake_estimated_kcal]    400
    Should Be Equal As Integers    ${answer}[summary][unconfirmed]    1

The Summary Covers Only The Days With A Balance And Counts The Rest By Reason
    [Documentation]    Seven days: three with a balance (-500, +200 and -300), one unlogged,
    ...    one without Garmin's figure, one without either, and today. The mean is over three
    ...    days, not seven, and the day without either counts under both of its reasons.
    ${d6}=    Days Before Today    6
    ${d5}=    Days Before Today    5
    ${d4}=    Days Before Today    4
    ${d3}=    Days Before Today    3
    ${d2}=    Days Before Today    2
    ${d1}=    Days Before Today    1
    ${today}=    Fixed Today
    Eat On    ${d6}    1800
    Garmin Burned On    ${d6}    2300
    Eat On    ${d5}    2600
    Garmin Burned On    ${d5}    2400
    Garmin Burned On    ${d4}    2500
    Eat On    ${d3}    2100
    Eat On    ${d1}    1900
    Garmin Burned On    ${d1}    2200
    Eat On    ${today}    700
    Garmin Burned On    ${today}    900
    ${answer}=    Balance Ending On    ${today}    days=7
    Length Should Be    ${answer}[days]    7
    Should Be Equal    ${answer}[first_day]    ${d6}
    Should Be Equal    ${answer}[last_day]    ${today}
    Should Be Equal    ${answer}[days][0][day]    ${d6}
    ${summary}=    Set Variable    ${answer}[summary]
    Should Be Equal As Integers    ${summary}[days]    7
    Should Be Equal As Integers    ${summary}[counted_days]    3
    Should Be Equal As Numbers    ${summary}[total_balance_kcal]    -600
    Should Be Equal As Numbers    ${summary}[mean_balance_kcal]    -200
    Should Be Equal As Numbers    ${summary}[intake_kcal]    6300
    Should Be Equal As Numbers    ${summary}[expenditure_kcal]    6900
    Should Be Equal As Integers    ${summary}[gap_days][not_logged]    2
    Should Be Equal As Integers    ${summary}[gap_days][no_expenditure]    2
    Should Be Equal As Integers    ${summary}[gap_days][day_not_over]    1
    ${both}=    Balance Day    ${answer}    ${d2}
    Should Be Equal    ${both}[gaps]    ${{["not_logged", "no_expenditure"]}}

With No Day To Count, The Summary Has No Mean Rather Than A Zero
    ${day}=    Days Before Today    1
    Eat On    ${day}    2000
    ${answer}=    Balance Ending On    ${day}    days=3
    Should Be Equal As Integers    ${answer}[summary][counted_days]    0
    Should Be Equal    ${answer}[summary][mean_balance_kcal]    ${None}
    Should Be Equal    ${answer}[summary][total_balance_kcal]    ${None}
    Should Be Equal    ${answer}[summary][intake_kcal]    ${None}
    Should Be Equal    ${answer}[summary][expenditure_kcal]    ${None}

Every Reason A Day Can Lack A Balance Has A Sentence And A Short Name In Both Languages
    [Documentation]    The panel names each reason twice: in full under the chosen day and in
    ...    a word in the table. A reason without its text would reach the screen as a code.
    ${missing}=    Balance Texts Missing From The Interface
    Should Be Empty    ${missing}

Over HTTP The Window Is A Week Ending On The Athlete's Today
    [Tags]    smoke    api
    Open An Application
    ${answer}=    Balance Over Http
    Should Be Equal As Integers    ${answer}[status]    200
    ${today}=    The Athletes Today
    ${first}=    Day Before    ${today}    6
    Should Be Equal    ${answer}[body][today]    ${today}
    Should Be Equal    ${answer}[body][last_day]    ${today}
    Should Be Equal    ${answer}[body][first_day]    ${first}
    Length Should Be    ${answer}[body][days]    7
    Should Be Equal    ${answer}[body][days][6][gaps]    ${{["not_logged", "no_expenditure", "day_not_over"]}}

Over HTTP A Chosen Range Is Answered, And One Outside A Day To A Year Is Refused
    [Tags]    api
    ${day}=    Days Before Today    10
    Eat On    ${day}    2000
    Garmin Burned On    ${day}    2250
    Open An Application
    ${answer}=    Balance Over Http    ?last=${day}&days=1
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal As Numbers    ${answer}[body][days][0][balance_kcal]    -250
    FOR    ${query}    IN    ?days=0    ?days=366    ?last=yesterday
        ${refused}=    Balance Over Http    ${query}
        Should Be Equal As Integers    ${refused}[status]    422    msg=${query}
    END

Offline, The Balance Answers From What Is Already Stored
    [Tags]    api    offline
    ${day}=    Days Before Today    3
    Eat On    ${day}    2000
    Garmin Burned On    ${day}    2100
    Open An Application    offline=${True}
    ${answer}=    Balance Over Http    ?last=${day}&days=1
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal As Numbers    ${answer}[body][days][0][balance_kcal]    -100
