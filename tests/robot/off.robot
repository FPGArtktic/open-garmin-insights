*** Settings ***
Documentation       Open Food Facts: finding a product by barcode and by name.
...
...                 The first feature of this application that contacts anything outside it, so
...                 what it refuses matters as much as what it fetches. No test here reaches the
...                 network: the real client runs over a scripted transport, so its offline guard
...                 and its User-Agent are the real ones.
...
...                 The fixtures are synthetic, in the envelope shape measured against the live
...                 service on 2026-12-22. The two things that measurement settled, and that the
...                 service's own documentation got wrong, each have a test of their own below:
...                 an absent barcode answers 404, and `energy_100g` is kilojoules.

Library             OgiOff
Library             OgiHttp

# One library on purpose. `OgiNutrition` offers `Add A Product` and would clash on three
# keyword names, and -- the part that matters -- it would hold a second database, so a
# product seeded through it would not be the one a lookup here reads.

Test Setup          Open A Database With No Food
Test Teardown       Close Everything

Force Tags          nutrition    off


*** Variables ***
${OATS}         5901234567890
${ABSENT}       4000000000016


*** Test Cases ***
A Barcode The Service Holds Becomes A Product
    [Documentation]    The whole feature in one test: a code in, a row of `food_item` out, with
    ...    `source` saying where it came from.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    ...    brand=Own kitchen    quantity=500 g    serving=40
    ${answer}=    Look Up    ${OATS}
    Should Be Equal    ${answer}[product][name]    Oats
    Should Be Equal    ${answer}[product][brand]    Own kitchen
    Should Be Equal As Numbers    ${answer}[product][kcal_100g]    370
    Should Be Equal As Numbers    ${answer}[product][protein_100g]    13
    Should Be Equal As Numbers    ${answer}[product][carbs_100g]    60
    Should Be Equal As Numbers    ${answer}[product][fat_100g]    7
    Should Be Equal As Numbers    ${answer}[product][serving_g]    40
    Should Be Equal    ${answer}[product][source]    off
    Should Be Equal    ${answer}[product][ean]    ${OATS}
    Should Not Be True    ${answer}[from_cache]

Energy Is Read From The Kilocalorie Field And Never From The Other One
    [Documentation]    The service answers `energy-kcal_100g` beside `energy_100g`, and the second
    ...    is kilojoules: measured on one product, 539 against 2252. Reading the wrong one would
    ...    overstate every meal by about 4.18 times and would look like a plausible number. The
    ...    fixture writes both, exactly as the service does, so this test can only pass by
    ...    reading the right one.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Nut spread    kcal=539    protein=6.3    carbs=57.5
    ...    fat=30.9
    ${answer}=    Look Up    ${OATS}
    Should Be Equal As Numbers    ${answer}[product][kcal_100g]    539
    ${nutriments}=    Create Dictionary    energy-kcal_100g=${539}    energy_100g=${2252}
    ...    energy-kj_100g=${2252}    proteins_100g=${6.3}    carbohydrates_100g=${57.5}
    ...    fat_100g=${30.9}
    ${figures}=    Figures Of    ${nutriments}
    Should Be Equal As Numbers    ${figures}[kcal_100g]    539

The Same Barcode Twice Asks The Service Once
    [Documentation]    A product already in this database costs no request and tells the service
    ...    nothing, which is the point of caching it at all.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    ${first}=    Look Up    ${OATS}
    ${second}=    Look Up    ${OATS}
    Should Not Be True    ${first}[from_cache]
    Should Be True    ${second}[from_cache]
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    1
    Should Be Equal    ${second}[product][food_item_id]    ${first}[product][food_item_id]

A Product The User Added Themselves Wins And Is Never Refetched
    [Documentation]    Their own figures are the ones they checked against the packet. A lookup
    ...    returns their row and sends nothing, whatever the service now says about that barcode.
    Open A Database With No Food
    A Product In The Service    ${OATS}    Service oats    kcal=999    protein=1    carbs=1    fat=1
    Add A Product    Oats from the packet    kcal_100g=370    protein_100g=13
    ...    carbs_100g=60    fat_100g=7    ean=${OATS}
    ${answer}=    Look Up    ${OATS}
    Should Be True    ${answer}[from_cache]
    Should Be Equal    ${answer}[product][name]    Oats from the packet
    Should Be Equal    ${answer}[product][source]    manual
    Should Be Equal As Numbers    ${answer}[product][kcal_100g]    370
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0

A Barcode In The Catalogue Is Copied From It And Sends Nothing
    [Documentation]    The imported catalogue comes before the service, online as well as
    ...    offline: it holds the same data and asking it tells nobody anything. The product is
    ...    copied into `food_item` under the barcode as typed -- 12 digits here, where the dump
    ...    wrote 13 -- and the next lookup finds that copy.
    [Tags]    smoke    catalogue
    A Product In The Service    737628064502    Service version    kcal=999    protein=1
    ...    carbs=1    fat=1
    A Product In The Catalogue    0737628064502    Peanut butter    kcal=588    protein=25
    ...    carbs=20    fat=50
    ${answer}=    Look Up    737628064502
    Should Be Equal    ${answer}[origin]    catalogue
    Should Be True    ${answer}[from_cache]
    Should Be Equal    ${answer}[product][name]    Peanut butter
    Should Be Equal    ${answer}[product][ean]    737628064502
    Should Be Equal    ${answer}[product][source]    off
    Should Be Equal As Numbers    ${answer}[product][kcal_100g]    588
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0
    ${again}=    Look Up    0737628064502
    Should Be Equal    ${again}[origin]    database
    Should Be Equal    ${again}[product][food_item_id]    ${answer}[product][food_item_id]
    ...    msg=the dump's spelling of the barcode made a second row for the same packet

Offline, A Barcode Is Looked For Here And In The Catalogue, And Nowhere Else
    [Tags]    smoke    catalogue    offline
    A Product In The Catalogue    5901234567890    Oats from the catalogue
    ${answer}=    Look Up Offline    5901234567890
    Should Be Equal    ${answer}[origin]    catalogue
    ${again}=    Look Up Offline    5901234567890
    Should Be Equal    ${again}[origin]    database
    ${code}=    Looking Up Offline Fails With    ${ABSENT}
    Should Be Equal    ${code}    off_is_offline

A Barcode Typed Short Finds The Product Stored Under Its Long Spelling
    [Documentation]    A product the user chose from the catalogue carries the dump's spelling,
    ...    zero-padded to 13. Scanning the same UPC-A packet later types 12. Equality would miss
    ...    it and store a second row the unique index cannot see, because the strings differ.
    [Tags]    catalogue
    Add A Product    Peanut butter    kcal_100g=588    protein_100g=25    carbs_100g=20
    ...    fat_100g=50    ean=0737628064502
    A Product In The Service    737628064502    Service version    kcal=999    protein=1
    ...    carbs=1    fat=1
    ${answer}=    Look Up    737628064502
    Should Be Equal    ${answer}[origin]    database
    Should Be Equal    ${answer}[product][name]    Peanut butter
    ${products}=    Every Product
    Length Should Be    ${products}    1
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0

A Barcode The Service Does Not Have Says So
    [Documentation]    Measured: an absent barcode answers **404**, although the documentation
    ...    says 200. The status code is a hint and `result.id` is the answer, so this must come
    ...    back as "not in Open Food Facts" and not as a failure to reach it.
    [Tags]    smoke
    Run Keyword And Expect Error    *off_product_not_found*    Look Up    ${ABSENT}
    ${food}=    Every Product
    Should Be Empty    ${food}

A Product Missing One Macronutrient Is Not Stored
    [Documentation]    `food_item` stores the three macronutrients as `NOT NULL DEFAULT 0`, so an
    ...    absent protein figure would be written as zero grams -- a number nobody measured. The
    ...    product is refused instead, and the user can add it from the packet.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Half a product    kcal=370    carbs=60    fat=7
    Run Keyword And Expect Error    *off_product_incomplete*    Look Up    ${OATS}
    ${food}=    Every Product
    Should Be Empty    ${food}

A Product With No Figures At All Is Not Stored
    A Product In The Service    ${OATS}    Nothing known
    Run Keyword And Expect Error    *off_product_incomplete*    Look Up    ${OATS}

A Figure That Cannot Be True Is Refused
    [Documentation]    Measured in the published dump: 7 of 2858 complete products claimed more
    ...    than 900 kcal per 100 g, the worst 4590, and 22 claimed over 100 g of a macronutrient
    ...    in 100 g, the worst 510 g of fat. That is a serving size the service could not parse,
    ...    not a measurement.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Impossible energy    kcal=4590    protein=10    carbs=10
    ...    fat=510
    Run Keyword And Expect Error    *off_product_incomplete*    Look Up    ${OATS}
    ${food}=    Every Product
    Should Be Empty    ${food}

A Macronutrient Over A Hundred Grams In A Hundred Grams Is Refused
    A Product In The Service    ${OATS}    Impossible fat    kcal=800    protein=10    carbs=10
    ...    fat=115
    Run Keyword And Expect Error    *off_product_incomplete*    Look Up    ${OATS}

A Product With No Name Is Refused By Its Own Code
    [Documentation]    A different failure from an incomplete one, and fixed differently: there is
    ...    nothing to show in a list, so there is nothing to add.
    A Product In The Service    ${OATS}    ${EMPTY}    kcal=370    protein=13    carbs=60    fat=7
    Run Keyword And Expect Error    *off_product_has_no_name*    Look Up    ${OATS}

A Name That Exists Only In The Interface Language Is Found
    [Documentation]    The service carries a name per language. A Polish interface asks for the
    ...    Polish one and falls back to the plain name, so neither is missed.
    A Product Named Only In    ${OATS}    pl    Płatki owsiane    kcal=370    protein=13
    ...    carbs=60    fat=7
    ${answer}=    Look Up    ${OATS}    language=pl
    Should Be Equal    ${answer}[product][name]    Płatki owsiane
    ${asked}=    The Fields Asked For
    Should Contain    ${asked}    product_name_pl

Only The Fields This Application Needs Are Asked For
    [Documentation]    A whole product is about fifty kilobytes and the six fields needed are
    ...    about three, which is politeness towards a service that gives its data away.
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Look Up    ${OATS}
    ${asked}=    The Fields Asked For
    Should Contain    ${asked}    nutriments
    Should Contain    ${asked}    product_name
    Should Not Contain    ${asked}    ingredients

The Barcode Asked For Is The Barcode Stored
    [Documentation]    The service normalises a code: asked for `0000000000017` it answered
    ...    `00000017`. Storing its answer would mean the next scan of the same packet missed the
    ...    cached row and asked again.
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    The Product Also Carries    ${OATS}    code    7890
    ${answer}=    Look Up    ${OATS}
    Should Be Equal    ${answer}[product][ean]    ${OATS}
    ${again}=    Look Up    ${OATS}
    Should Be True    ${again}[from_cache]

The User Agent Identifies The Application And Nothing About Its User
    [Documentation]    Open Food Facts asks for `AppName/Version (ContactEmail)`. What reaches
    ...    the service is the application's one constant, carrying the project's address, not
    ...    anything about the person running the copy.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Look Up    ${OATS}
    ${agent}=    The User Agent Sent
    ${expected}=    Get User Agent
    Should Be Equal    ${agent}    ${expected}

# -- when the service will not answer -------------------------------------

Offline Mode Refuses Before Anything Leaves
    [Documentation]    The guard in `http.py` is the real one here, so this proves the request was
    ...    stopped rather than merely failed: nothing reached the transport.
    [Tags]    smoke
    A Client    offline=${True}
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Run Keyword And Expect Error    *off_is_offline*    Look Up    ${OATS}
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0

An Answer That Is Not JSON Is Never Read As "Not Found"
    [Documentation]    Measured: the legacy search endpoint answered 503 with an HTML page about
    ...    needing an account. Reading a body like that as an empty result would tell the user
    ...    their product does not exist, which is the worst available answer.
    [Tags]    smoke
    The Service Is    account_wall
    Run Keyword And Expect Error    *off_unreachable*    Look Up    ${OATS}
    Run Keyword And Expect Error    *off_unreachable*    Search For    owsiane

A Refused Connection Says The Service Could Not Be Reached
    The Service Is    refused
    Run Keyword And Expect Error    *off_unreachable*    Look Up    ${OATS}

A Timeout Says The Same
    The Service Is    timeout
    Run Keyword And Expect Error    *off_unreachable*    Look Up    ${OATS}

The Service Asking Us To Slow Down Is Its Own Answer
    [Documentation]    A 429 is not a failure to reach the service and not a missing product.
    The Service Is    too_many
    Run Keyword And Expect Error    *off_rate_limited*    Look Up    ${OATS}

# -- staying inside the service's limits ----------------------------------

Fifteen Product Reads A Minute, Then A Clear Refusal
    [Documentation]    The service publishes 15 product reads and 10 searches a minute per
    ...    address, and this application is one address. The limiter **refuses rather than
    ...    sleeps**: one process owns the database, so a request that slept four seconds would
    ...    hold a worker for four seconds, and a person told to wait knows what happened.
    [Tags]    smoke
    Take A Slot    product    15
    ${waiting}=    Seconds To Wait For    product
    Should Be True    ${waiting} > 0
    Run Keyword And Expect Error    *off_rate_limited*    Look Up    ${OATS}
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0

The Allowance Comes Back After A Minute
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Take A Slot    product    15
    Run Keyword And Expect Error    *off_rate_limited*    Look Up    ${OATS}
    Advance The Clock    61
    ${waiting}=    Seconds To Wait For    product
    Should Be Equal As Numbers    ${waiting}    0
    ${answer}=    Look Up    ${OATS}
    Should Be Equal    ${answer}[product][name]    Oats

Searching Has Its Own Smaller Allowance
    [Documentation]    Ten a minute, counted separately: a search and a barcode read are
    ...    different endpoints with different limits, so one must not spend the other's.
    Take A Slot    search    10
    Run Keyword And Expect Error    *off_rate_limited*    Search For    owsiane
    ${product_wait}=    Seconds To Wait For    product
    Should Be Equal As Numbers    ${product_wait}    0

# -- searching by name -----------------------------------------------------

A Search Returns Candidates And Stores Nothing
    [Documentation]    A hit is a product that might be the one. Nothing is written until a
    ...    barcode is confirmed, so a search leaves the database exactly as it was.
    [Tags]    smoke
    A Search Hit    5901549936940    Płatki owsiane    kcal=276    protein=11.6    carbs=59.6
    ...    fat=6.8    brand=Młyn Kopytowa    quantity=500 g
    ${found}=    Search For    owsiane
    Length Should Be    ${found}    1
    Should Be Equal    ${found}[0][name]    Płatki owsiane
    Should Be Equal    ${found}[0][ean]    5901549936940
    Should Be Equal    ${found}[0][quantity]    500 g
    Should Be True    ${found}[0][complete]
    ${food}=    Every Product
    Should Be Empty    ${food}

A Brand Is Read From Either Shape The Two Services Use
    [Documentation]    One field name, two types: the product endpoint answers a comma-joined
    ...    string and the search service answers a list with a language prefix on each entry.
    [Tags]    smoke
    A Search Hit    5901549936940    Płatki owsiane    kcal=276    protein=11.6    carbs=59.6
    ...    fat=6.8    brand=Młyn Kopytowa
    ${found}=    Search For    owsiane
    Should Be Equal    ${found}[0][brand]    Młyn Kopytowa
    A Product In The Service    ${OATS}    Nut spread    kcal=539    protein=6.3    carbs=57.5
    ...    fat=30.9    brand=Ferrero, Nutella
    ${answer}=    Look Up    ${OATS}
    Should Be Equal    ${answer}[product][brand]    Ferrero, Nutella

A Hit With No Figures Is Still A Candidate, Marked As One
    [Documentation]    Measured: some hits carry no nutriments at all. Hiding them would hide a
    ...    product that exists; offering them as complete would promise figures that are not
    ...    there. So it is offered and said to be incomplete.
    A Search Hit    05656565    Płatki owsiane
    ${found}=    Search For    owsiane
    Length Should Be    ${found}    1
    Should Not Be True    ${found}[0][complete]
    Should Be Equal    ${found}[0][kcal_100g]    ${None}

A Hit With No Name Is Dropped
    [Documentation]    Nothing distinguishes one nameless hit from another in a pick list.
    A Search Hit    ${EMPTY}    ${EMPTY}
    A Search Hit    05656565    ${EMPTY}
    A Search Hit    5901549936940    Płatki owsiane    kcal=276    protein=11.6    carbs=59.6
    ...    fat=6.8
    ${found}=    Search For    owsiane
    Length Should Be    ${found}    1
    Should Be Equal    ${found}[0][ean]    5901549936940

An Empty Search Asks Nothing
    ${found}=    Search For    ${SPACE}
    Should Be Empty    ${found}
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0

# -- over HTTP, which is what the screen talks to ---------------------------

Over HTTP: A Barcode Returns The Product And Says Where It Came From
    [Tags]    smoke
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Open An Application
    ${body}=    Create Dictionary    ean=${OATS}
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][product][name]    Oats
    Should Not Be True    ${answer}[body][from_cache]
    ${again}=    Post Json    /api/off/lookup    ${body}
    Should Be True    ${again}[body][from_cache]

Over HTTP: Another Site Cannot Make The Application Look A Barcode Up
    [Documentation]    A lookup is the one request that reaches outside the computer, so a page
    ...    elsewhere that could trigger it could also make this application contact Open
    ...    Food Facts on its behalf. The guard refuses it before anything is fetched or
    ...    stored (ADR 0029).
    [Tags]    security
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Open An Application
    ${body}=    Create Dictionary    ean=${OATS}
    ${headers}=    Create Dictionary    Origin=http://evil.example    Sec-Fetch-Site=cross-site
    ${answer}=    Post Json    /api/off/lookup    ${body}    ${headers}
    Should Be Equal As Integers    ${answer}[status]    403
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0    msg=A refused lookup still reached the service
    ${stored}=    Every Product
    Should Be Empty    ${stored}

Over HTTP: An Absent Barcode Is A 404 With Its Own Code
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Open An Application
    ${body}=    Create Dictionary    ean=${ABSENT}
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    404
    Should Be Equal    ${answer}[body][code]    off_product_not_found

Over HTTP: An Incomplete Product Is A 422
    A Product In The Service    ${OATS}    Half a product    kcal=370    carbs=60    fat=7
    Open An Application
    ${body}=    Create Dictionary    ean=${OATS}
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    422
    Should Be Equal    ${answer}[body][code]    off_product_incomplete

Over HTTP: Offline Mode Is Refused Without Spending An Allowance
    [Documentation]    Offline, a barcode is still looked for in the user's own products and in
    ...    the imported catalogue, both of which are on this computer. One that is in neither is
    ...    refused with `off_is_offline`, and before the limiter is touched: a request that never
    ...    leaves must not consume one of the minute's fifteen.
    [Tags]    smoke
    A Product In The Service    ${OATS}    Oats    kcal=370    protein=13    carbs=60    fat=7
    Open An Application    offline=${True}
    ${body}=    Create Dictionary    ean=${OATS}
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    off_is_offline
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0
    ${spent}=    Slots Used    product
    Should Be Equal As Integers    ${spent}    0
    ...    msg=offline was refused, but the request was counted against the minute's fifteen

Over HTTP: Offline, The Catalogue Still Answers A Barcode
    [Documentation]    The catalogue exists for offline mode, so offline is exactly where a
    ...    lookup must reach it. The answer says where the product came from.
    [Tags]    smoke    catalogue
    A Product In The Catalogue    0737628064502    Peanut butter    kcal=588
    Open An Application    offline=${True}
    ${body}=    Create Dictionary    ean=737628064502
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    200
    Should Be Equal    ${answer}[body][origin]    catalogue
    Should Be True    ${answer}[body][from_cache]
    Should Be Equal    ${answer}[body][product][ean]    737628064502
    ${made}=    How Many Requests
    Should Be Equal As Integers    ${made}    0

Over HTTP: A Search Returns Candidates
    [Tags]    smoke
    A Search Hit    5901549936940    Płatki owsiane    kcal=276    protein=11.6    carbs=59.6
    ...    fat=6.8    brand=Młyn Kopytowa
    Open An Application
    ${body}=    Create Dictionary    query=owsiane
    ${answer}=    Post Json    /api/off/search    ${body}
    Should Be Equal As Integers    ${answer}[status]    200
    Length Should Be    ${answer}[body]    1
    Should Be Equal    ${answer}[body][0][brand]    Młyn Kopytowa

Over HTTP: Being Over The Limit Is A 429
    Open An Application
    Take A Slot    product    15
    ${body}=    Create Dictionary    ean=${OATS}
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    429
    Should Be Equal    ${answer}[body][code]    off_rate_limited

Over HTTP: An Empty Barcode Is Refused By The Schema
    Open An Application
    ${body}=    Create Dictionary    ean=${EMPTY}
    ${answer}=    Post Json    /api/off/lookup    ${body}
    Should Be Equal As Integers    ${answer}[status]    422

Every Code This Module Raises Is Declared
    [Documentation]    `OFF_CODES` is what the sentence-parity test reads, so a code raised and
    ...    not declared there is a failure shown to the user as its own key.
    [Tags]    smoke
    ${declared}=    Off Codes
    ${raised}=    Off Codes In The Source
    FOR    ${code}    IN    @{raised}
        Should Contain    ${declared}    ${code}
        ...    msg=${code} is raised but not declared in OFF_CODES
    END
    FOR    ${code}    IN    @{declared}
        Should Contain    ${raised}    ${code}
        ...    msg=${code} is declared in OFF_CODES but nothing raises it
    END
