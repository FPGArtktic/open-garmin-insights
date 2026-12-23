*** Settings ***
Documentation       The recipe panel on the Nutrition screen, clicked through in a real browser.
...
...                 `recipes.robot` covers the arithmetic and the endpoints. What it cannot show
...                 is the three things this panel exists to get right, and each of them is a way
...                 of lying with a number.
...
...                 **An empty recipe must not draw a zero.** The server sends null for every
...                 figure of a recipe with no ingredients, and a screen that renders null as `0`
...                 turns "nothing has been entered" into "this dish contains nothing" -- a
...                 measurement nobody made.
...
...                 **The finished weight is not the ingredients' weight.** A cook who enters 600
...                 g of cooked rice built from 200 g of dry rice must see both figures, or the
...                 portion will look three times too heavy for its ingredients and they will not
...                 know why.
...
...                 **A portion must move the day's total by exactly what was logged.** It is the
...                 only end-to-end check that the weight typed, the recipe's figures and the
...                 diary agree.
...
...                 Needs a browser: `uv run rfbrowser init` once per machine. Tagged `ui`.

Library             Browser    timeout=20s
Library             OgiProcess
Library             OgiNutrition
Library             OperatingSystem
Library             Collections

Resource            interface.resource

Force Tags          ui    nutrition    recipes

Suite Setup         Start The Seeded Application
Suite Teardown      Run Keywords    Close Browser    ALL    AND    Stop The Application Process
Test Setup          The Application Is In English And Metric
Test Teardown       Forget The Recipes


*** Variables ***
${SHOTS}            ${CURDIR}/../../build/robot/screenshots


*** Test Cases ***
A Recipe Is Built Through The Screen And Shows What It Holds
    [Documentation]    Name, portions and two ingredients, picked from the user's own products.
    ...    The figures come back from the server, so this also proves the panel reads them.
    [Tags]    smoke
    Open The Diary
    Start A Recipe    Oat porridge    portions=2
    Add An Ingredient    Oats    100
    Add An Ingredient    Rice    50
    Save The Recipe
    ${text}=    Get Text    [data-testid="recipe-list"]
    Should Contain    ${text}    Oat porridge
    # 100 g of oats at 370 and 50 g of cooked rice at 130 is 435 kcal over 150 g: 290 per 100 g.
    ${per100}=    Get Text    [data-testid^="recipe-per100-"] >> nth=0
    Should Contain    ${per100}    290
    ...    msg=the per-100 g figure on screen is not the one the ingredients add up to

An Empty Recipe Says So Instead Of Drawing A Zero
    [Documentation]    The whole point of the null. A recipe saved with nothing in it reports
    ...    that it has no figures, and the panel must not render a `0` anywhere in that row.
    [Tags]    smoke
    Open The Diary
    Start A Recipe    Not written yet
    Save The Recipe
    ${row}=    Get Text    [data-testid="recipe-list"] li >> nth=0
    Should Contain    ${row}    no figures
    ...    msg=an empty recipe did not say it has no figures
    Should Not Match Regexp    ${row}    \\b0\\b
    ...    msg=an empty recipe drew a zero, which reads as a measurement of an empty dish
    ${figures}=    Get Element Count    [data-testid^="recipe-figures-"]
    Should Be Equal As Integers    ${figures}    0

Both Weights Are Shown When Cooking Changed The Weight
    [Documentation]    200 g of ingredients into 600 g of cooked rice. Showing one and not the
    ...    other is how a portion comes to look impossible.
    [Tags]    smoke
    Open The Diary
    Start A Recipe    Rice for three    portions=3    finished=600
    Add An Ingredient    Oats    200
    Save The Recipe
    ${weights}=    Get Text    [data-testid^="recipe-weights-"] >> nth=0
    Should Contain    ${weights}    200
    ...    msg=the ingredients' own weight is not shown
    Should Contain    ${weights}    600
    ...    msg=the finished weight is not shown beside it
    # 200 g of oats is 740 kcal; one of three portions of a 600 g dish is 200 g, so 246.67 -> 247.
    ${portion}=    Get Text    [data-testid^="recipe-portion-"] >> nth=0
    Should Contain    ${portion}    247
    Should Contain    ${portion}    200 g

Equal Weights Are Not Shown Twice
    [Documentation]    A salad is not cooked, so there is no loss to report and the line would
    ...    be noise. The figures are still there; only the comparison is not.
    Open The Diary
    Start A Recipe    Dressing    finished=100
    Add An Ingredient    Oats    100
    Save The Recipe
    ${weights}=    Get Element Count    [data-testid^="recipe-weights-"]
    Should Be Equal As Integers    ${weights}    0
    ...    msg=two identical weights were printed side by side
    ${figures}=    Get Element Count    [data-testid^="recipe-figures-"]
    Should Be Equal As Integers    ${figures}    1

A Portion Moves The Day's Total By Exactly What Was Logged
    [Documentation]    End to end: the weight typed, the recipe's own arithmetic and the day's
    ...    totals have to be one number seen three times.
    [Tags]    smoke
    Open The Diary
    ${before}=    The Day's Energy
    Start A Recipe    Rice for three    portions=3    finished=600
    Add An Ingredient    Oats    200
    Save The Recipe
    Click    [data-testid^="recipe-log-open-"] >> nth=0
    Wait For Elements State    [data-testid^="recipe-log-form-"]    visible
    # The weight is prefilled with one portion, so this logs what the panel itself offered.
    ${grams}=    Get Text    [data-testid="recipe-log-grams"]
    Click    [data-testid="recipe-log-save"]
    Energy Should Reach    ${{ $before + 247 }}
    ...    the day moved by something other than the portion that was logged

The Logged Portion Is Measured, Not A Guess
    [Documentation]    Every figure in it came from a stored product through a weight the user
    ...    typed. If it were flagged as an estimate the day would separate it from food it
    ...    belongs with, and the screen would say part of the day is guessed when none of it is.
    Open The Diary
    ${estimated_before}=    Get Element Count    [data-testid="estimated-part"]
    ${before}=    The Day's Energy
    Start A Recipe    Dressing
    Add An Ingredient    Oats    100
    Save The Recipe
    Click    [data-testid^="recipe-log-open-"] >> nth=0
    Wait For Elements State    [data-testid^="recipe-log-form-"]    visible
    Fill Text    [data-testid="recipe-log-grams"]    100
    Click    [data-testid="recipe-log-save"]
    # 100 g of oats is 370 kcal. Waiting for the figure, not for a stopwatch: a count read
    # before the diary re-reads would agree with the one before it and pass having checked
    # nothing at all.
    Energy Should Reach    ${{ $before + 370 }}
    ...    the portion did not reach the day's total
    ${estimated_after}=    Get Element Count    [data-testid="estimated-part"]
    Should Be Equal As Integers    ${estimated_after}    ${estimated_before}
    ...    msg=logging a recipe made the day report an estimate it did not have before

Editing A Recipe Changes Its Figures
    [Documentation]    The panel holds no figure of its own, so an edit has to come back from
    ...    the server rather than be patched on screen.
    Open The Diary
    Start A Recipe    Dressing
    Add An Ingredient    Oats    100
    Save The Recipe
    ${before}=    Get Text    [data-testid^="recipe-per100-"] >> nth=0
    Click    [data-testid^="recipe-edit-"] >> nth=0
    Wait For Elements State    [data-testid="recipe-editor"]    visible
    Fill Text    [data-testid="recipe-weight"]    50
    Save The Recipe
    ${after}=    Get Text    [data-testid^="recipe-per100-"] >> nth=0
    Should Not Be Equal    ${before}    ${after}
    ...    msg=halving the finished weight did not change the per-100 g figure
    Should Contain    ${after}    740
    ...    msg=100 g of a dish reduced to half its ingredients holds twice as much

An Editor Opened On A Recipe Starts From What Is Stored
    [Documentation]    An edit screen that opens blank is a delete screen with extra steps.
    Open The Diary
    Start A Recipe    Oat porridge    portions=4    finished=250    note=from a book
    Add An Ingredient    Oats    100
    Save The Recipe
    Click    [data-testid^="recipe-edit-"] >> nth=0
    Wait For Elements State    [data-testid="recipe-editor"]    visible
    ${name}=    Get Text    [data-testid="recipe-name"]
    Should Be Equal    ${name}    Oat porridge
    ${portions}=    Get Text    [data-testid="recipe-portions"]
    Should Be Equal As Numbers    ${portions}    4
    ${weight}=    Get Text    [data-testid="recipe-weight"]
    Should Be Equal As Numbers    ${weight}    250
    ${note}=    Get Text    [data-testid="recipe-note"]
    Should Be Equal    ${note}    from a book
    ${lines}=    Get Element Count    [data-testid="ingredient-lines"] li
    Should Be Equal As Integers    ${lines}    1
    Click    [data-testid="cancel-recipe"]

An Ingredient Can Be Taken Out Again
    [Documentation]    A list you can only add to is not a list.
    Open The Diary
    Start A Recipe    Two things
    Add An Ingredient    Oats    100
    Add An Ingredient    Rice    50
    ${before}=    Get Element Count    [data-testid="ingredient-lines"] li
    Should Be Equal As Integers    ${before}    2
    Click    [data-testid="drop-ingredient-0"]
    ${after}=    Get Element Count    [data-testid="ingredient-lines"] li
    Should Be Equal As Integers    ${after}    1
    Click    [data-testid="cancel-recipe"]

Deleting A Recipe Leaves The Portion Already Logged
    [Documentation]    A diary records what was eaten. The recipe may go; Monday's lunch stays,
    ...    with the name it had and the figures it was written with.
    [Tags]    smoke
    Open The Diary
    ${before}=    The Day's Energy
    Start A Recipe    Dressing
    Add An Ingredient    Oats    100
    Save The Recipe
    Click    [data-testid^="recipe-log-open-"] >> nth=0
    Wait For Elements State    [data-testid^="recipe-log-form-"]    visible
    Fill Text    [data-testid="recipe-log-grams"]    100
    Click    [data-testid="recipe-log-save"]
    Energy Should Reach    ${{ $before + 370 }}    the portion did not reach the day's total
    ${with_entry}=    The Day's Energy
    Click    [data-testid^="recipe-delete-"] >> nth=0
    Wait For Elements State    [data-testid="no-recipes"]    visible
    Reload
    Wait For Elements State    [data-testid="diary-totals"]    visible
    ${after}=    The Day's Energy
    Should Be Equal As Integers    ${after}    ${with_entry}
    ...    msg=deleting the recipe changed what the diary says was eaten
    ${entries}=    Get Element Count    [data-testid^="entry-"]
    Should Be True    ${entries} > 0    msg=the entry went with the recipe

A Note Can Be Taken Away Through The Editor
    [Documentation]    `null` means "leave this alone" in this API, so a cleared field has to
    ...    reach the server as an empty string. The panel got this wrong once and nothing would
    ...    have found it: the note simply stayed, and nobody expects a cleared field to persist.
    Open The Diary
    Start A Recipe    Noted    note=from a book
    Save The Recipe
    Click    [data-testid^="recipe-edit-"] >> nth=0
    Wait For Elements State    [data-testid="recipe-editor"]    visible
    ${note}=    Get Text    [data-testid="recipe-note"]
    Should Be Equal    ${note}    from a book
    Clear Text    [data-testid="recipe-note"]
    Save The Recipe
    Click    [data-testid^="recipe-edit-"] >> nth=0
    Wait For Elements State    [data-testid="recipe-editor"]    visible
    ${after}=    Get Text    [data-testid="recipe-note"]
    Should Be Equal    ${after}    ${EMPTY}
    ...    msg=a cleared note came back, so a note cannot be taken away
    Click    [data-testid="cancel-recipe"]

An Ingredient With No Weight Stops The Save Rather Than Being Dropped
    [Documentation]    Filtering a blank row out of the list would delete an ingredient the cook
    ...    was in the middle of retyping, and say nothing. Save is disabled instead, so the
    ...    screen refuses rather than silently obeys.
    [Tags]    smoke
    Open The Diary
    Start A Recipe    Two things
    Add An Ingredient    Oats    100
    Add An Ingredient    Rice    50
    # `Get Attribute` raises when the attribute is absent rather than answering "it is not
    # there", so the state is asked for instead of the attribute.
    Wait For Elements State    [data-testid="save-recipe"]    enabled    timeout=2s
    ...    message=Save was refused with both weights entered
    Clear Text    [data-testid="ingredient-grams-1"]
    Wait For Elements State    [data-testid="save-recipe"]    disabled    timeout=2s
    ...    message=Save stayed available with a blank weight, so that ingredient would be dropped
    Click    [data-testid="cancel-recipe"]

A Recipe Entry's Weight Can Be Changed In The Diary
    [Documentation]    Until recipes existed, the diary made a weight editable only when the
    ...    entry had a product, and a recipe entry has none -- it has a recipe. So this control
    ...    was missing for every entry this panel writes, and the guide said otherwise.
    [Tags]    smoke
    Open The Diary
    ${before}=    The Day's Energy
    Start A Recipe    Dressing
    Add An Ingredient    Oats    100
    Save The Recipe
    Click    [data-testid^="recipe-log-open-"] >> nth=0
    Wait For Elements State    [data-testid^="recipe-log-form-"]    visible
    Fill Text    [data-testid="recipe-log-grams"]    100
    Click    [data-testid="recipe-log-save"]
    Energy Should Reach    ${{ $before + 370 }}    the portion did not reach the day's total
    ${id}=    The Newest Entry Id
    Click    [data-testid="edit-${id}"]
    Wait For Elements State    [data-testid="edit-save-${id}"]    visible
    Fill Text    [data-testid="edit-grams-${id}"]    200
    Click    [data-testid="edit-save-${id}"]
    Energy Should Reach    ${{ $before + 740 }}
    ...    the weight of a recipe entry could not be changed, or was scaled rather than recomputed

A Deleted Recipe Says So When Its Entry Cannot Be Rescaled
    [Documentation]    The one case the browser cannot know in advance: the recipe the figures
    ...    would come from is gone. The server answers with a code of its own and the diary has
    ...    to show that sentence, not the one about an entry that never had a recipe.
    Open The Diary
    ${before}=    The Day's Energy
    Start A Recipe    Dressing
    Add An Ingredient    Oats    100
    Save The Recipe
    Click    [data-testid^="recipe-log-open-"] >> nth=0
    Wait For Elements State    [data-testid^="recipe-log-form-"]    visible
    Fill Text    [data-testid="recipe-log-grams"]    100
    Click    [data-testid="recipe-log-save"]
    Energy Should Reach    ${{ $before + 370 }}    the portion did not reach the day's total
    ${id}=    The Newest Entry Id
    Click    [data-testid^="recipe-delete-"] >> nth=0
    Wait For Elements State    [data-testid="no-recipes"]    visible
    Click    [data-testid="edit-${id}"]
    Wait For Elements State    [data-testid="edit-save-${id}"]    visible
    Fill Text    [data-testid="edit-grams-${id}"]    200
    Click    [data-testid="edit-save-${id}"]
    Wait For Elements State    text=recipe this entry came from    visible
    ${screen}=    Get Text    [data-testid="entry-${id}"]
    Should Not Contain    ${screen}    recipe_was_deleted    ignore_case=${True}
    ...    msg=the code reached the screen instead of a sentence

The Panel Says A Recipe Keeps No Figures Of Its Own
    [Documentation]    It is the reason a recipe behaves the way it does, so it is written where
    ...    someone wondering why can read it.
    Open The Diary
    ${note}=    Get Text    [data-testid="recipes-where-from"]
    Should Contain    ${note}    correcting a product
    ...    msg=the panel does not explain that figures are added up from products on every read

An Installation With No Recipes Says So
    [Documentation]    An empty state, not an empty box: the seeded database has no recipes and
    ...    the panel must say that rather than show nothing at all.
    Open The Diary
    Wait For Elements State    [data-testid="no-recipes"]    visible
    ${text}=    Get Text    [data-testid="no-recipes"]
    Should Contain    ${text}    not saved any recipes

Polish Reads As Polish
    [Documentation]    Every string on this panel comes from the translation files, so a key
    ...    that was missed shows as a bare identifier. The hint is the longest sentence here and
    ...    the first place a missing one would show.
    Open The Diary    pl
    ${note}=    Get Text    [data-testid="recipes-where-from"]
    Should Contain    ${note}    Przepis nie przechowuje
    Should Not Contain    ${note}    nutrition.
    ...    msg=a translation key reached the screen instead of a sentence
    ${empty}=    Get Text    [data-testid="no-recipes"]
    Should Contain    ${empty}    Nie masz jeszcze
    Click    [data-testid="new-recipe"]
    Wait For Elements State    [data-testid="recipe-editor"]    visible
    ${hint}=    Get Text    [data-testid="finished-weight-hint"]
    Should Contain    ${hint}    Ryż nabiera wody
    ...    msg=the Polish hint about cooking weight is missing or untranslated
    Click    [data-testid="cancel-recipe"]

The Panel Fits A 768 Px Window In Both Languages
    [Documentation]    The same measurement the Body weight screen needed after a grid item's
    ...    minimum size widened the whole page. A screenshot is as wide as the page, so only the
    ...    page's own `scrollWidth` can say.
    FOR    ${language}    IN    en    pl
        Open The Diary    ${language}    768
        Click    [data-testid="new-recipe"]
        Wait For Elements State    [data-testid="recipe-editor"]    visible
        ${page}=    Evaluate JavaScript    body    () => document.documentElement.scrollWidth
        Should Be Equal As Integers    ${page}    768
        ...    msg=the page scrolls sideways at a 768 px viewport in ${language}: ${page} px wide
        Click    [data-testid="cancel-recipe"]
    END

Screenshots For Design Review
    [Documentation]    Light and dark, both languages, at the three widths the design section
    ...    names. A recipe with a cooking loss, because that is the row with the most on it.
    Open The Diary
    Start A Recipe    Rice for three    portions=3    finished=600
    Add An Ingredient    Oats    200
    Save The Recipe
    FOR    ${theme}    IN    light    dark
        FOR    ${language}    IN    en    pl
            FOR    ${width}    IN    1366    768
                Open The Diary    ${language}    ${width}
                Wait For Elements State    [data-testid="recipe-list"]    visible
                Run Keyword If    '${theme}' == 'dark'    Click    [data-testid="theme-toggle"]
                Sleep    0.2s
                ${page}=    Evaluate JavaScript    body
                ...    () => document.documentElement.scrollWidth
                Should Be Equal As Integers    ${page}    ${width}
                ...    msg=the page scrolls sideways at ${width} px in ${language}: ${page} px
                Take Screenshot
                ...    ${SHOTS}/recipes-${theme}-${language}-${width}
                ...    selector=[data-testid="recipes"]
                # The editor is the denser half and is where a field would overflow, so it is
                # reviewed as its own picture rather than left to be inferred from the list.
                Click    [data-testid^="recipe-edit-"] >> nth=0
                Wait For Elements State    [data-testid="recipe-editor"]    visible
                ${wide}=    Evaluate JavaScript    body
                ...    () => document.documentElement.scrollWidth
                Should Be Equal As Integers    ${wide}    ${width}
                ...    msg=the editor widens the page at ${width} px in ${language}: ${wide} px
                Take Screenshot
                ...    ${SHOTS}/recipe-editor-${theme}-${language}-${width}
                ...    selector=[data-testid="recipes"]
            END
        END
    END


*** Keywords ***
Start The Seeded Application
    [Documentation]    The same seeded diary the Nutrition suite uses: its products are what a
    ...    recipe is built from, and its day is what a logged portion moves.
    ${dir}=    Join Path    ${TEMPDIR}    ogi-ui-recipes
    Remove Directory    ${dir}    recursive=${True}
    ${seeded}=    Seed A Diary Into    ${dir}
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
    Select Options By    select[data-testid="language-select"]    value    ${language}
    Wait For Elements State    [data-testid="recipes"]    visible

The Day's Energy
    [Documentation]    Read from the progress bar's `aria-valuenow`, not its text: the figure is
    ...    formatted through `Intl` and Polish writes it with a non-breaking space.
    ${value}=    Get Attribute
    ...    [data-testid="diary-totals"] [role="progressbar"] >> nth=0    aria-valuenow
    RETURN    ${{ round(float($value)) }}

Energy Should Reach
    [Documentation]    Wait for the day's figure to become *expected*, rather than sleeping and
    ...    hoping. A `Sleep` here is the same mistake as waiting for an element that is already
    ...    visible: it passes on a fast machine having checked nothing, and fails in CI.
    [Arguments]    ${expected}    ${msg}=the day's energy did not reach the expected figure
    Wait Until Keyword Succeeds    6s    0.2s    Energy Is    ${expected}    ${msg}

Energy Is
    [Arguments]    ${expected}    ${msg}
    ${now}=    The Day's Energy
    Should Be Equal As Integers    ${now}    ${expected}    msg=${msg}: ${now}

The Newest Entry Id
    [Documentation]    The highest `food_log_id` on screen, which is the row just written.
    ${id}=    Evaluate JavaScript    body
    ...    () => Math.max(...[...document.querySelectorAll('[data-testid^="entry-"]')]
    ...    .map((el) => Number(el.dataset.testid.slice('entry-'.length))))
    RETURN    ${id}

Start A Recipe
    [Arguments]    ${name}    ${portions}=1    ${finished}=${EMPTY}    ${note}=${EMPTY}
    Click    [data-testid="new-recipe"]
    Wait For Elements State    [data-testid="recipe-editor"]    visible
    Fill Text    [data-testid="recipe-name"]    ${name}
    Fill Text    [data-testid="recipe-portions"]    ${portions}
    Run Keyword If    '${finished}' != ''    Fill Text    [data-testid="recipe-weight"]    ${finished}
    Run Keyword If    '${note}' != ''    Fill Text    [data-testid="recipe-note"]    ${note}

Save The Recipe
    [Documentation]    Click Save and wait for the **editor** to go, not for the list to appear.
    ...
    ...    The list is visible the whole time -- the editor opens below it, it does not replace
    ...    it -- so waiting for the list returns at once and a figure read straight afterwards is
    ...    the one from before the save. The panel closes the editor only after it has re-read
    ...    the recipes, so the editor's absence is the signal that the list is current.
    Click    [data-testid="save-recipe"]
    Wait For Elements State    [data-testid="recipe-editor"]    detached

Add An Ingredient
    [Arguments]    ${search}    ${grams}
    ${before}=    Get Element Count    [data-testid="ingredient-lines"] li
    Fill Text    [data-testid="ingredient-search"]    ${search}
    Click    [data-testid="ingredient-search-run"]
    Wait For Elements State    [data-testid="ingredient-matches"]    visible
    Click    [data-testid="ingredient-matches"] button >> nth=0
    Wait For Elements State    [data-testid="ingredient-lines"]    visible
    Fill Text    [data-testid="ingredient-grams-${before}"]    ${grams}

Forget The Recipes
    [Documentation]    One application serves the whole suite, so a recipe one test saved is
    ...    still there for the next. Removed through the API rather than the screen: this is
    ...    cleaning up, not the behaviour under test.
    Delete Every Recipe    ${BASE}
