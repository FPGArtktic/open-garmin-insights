*** Settings ***
Documentation       Recipes: a dish assembled from stored products, and what a portion of it holds.
...
...                 A recipe is a rule, not a record. Its figures are recomputed from the
...                 ingredients every time they are asked for, so correcting a product corrects
...                 every recipe that uses it -- which is the whole reason to keep a recipe
...                 instead of a copy of its numbers. The tests below hold that line and two
...                 others that are easy to get wrong:
...
...                 *The divisor is the finished weight.* Two hundred grams of dry rice become
...                 six hundred of cooked rice, so a per-100 g figure divided by the ingredients'
...                 own weight would be three times too large. Both weights are returned and the
...                 one used is named.
...
...                 *An empty recipe has no figures, not figures of zero.* Zero kilocalories is a
...                 measurement of an empty dish; "nothing has been entered" is not a measurement
...                 at all, and the two must not read alike.

Library             OgiNutrition
Library             OgiApp
Library             Collections

Test Setup          Open A Database With No Food
Test Teardown       Close Everything

Force Tags          nutrition    recipes


*** Variables ***
${DAY}      2026-12-21


*** Test Cases ***
A Recipe Holds What Its Ingredients Hold
    [Documentation]    Four figures, summed from the products, unrounded. Nothing is stored:
    ...    the recipe table keeps a name, a weight and a portion count, and the energy is
    ...    arithmetic over `food_item` performed on every read.
    [Tags]    smoke
    ${rice}=    Add A Product    Rice, dry    kcal_100g=360    protein_100g=7    carbs_100g=79
    ...    fat_100g=1
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${rice}[food_item_id]    200
    ${i1}=    An Ingredient    ${oil}[food_item_id]    10
    ${ingredients}=    Create List    ${i0}    ${i1}
    ${recipe}=    Add A Recipe    Rice with oil    ingredients=${ingredients}
    Should Be Equal As Numbers    ${recipe}[kcal]    808.4
    Should Be Equal As Numbers    ${recipe}[protein_g]    14
    Should Be Equal As Numbers    ${recipe}[carbs_g]    158
    Should Be Equal As Numbers    ${recipe}[fat_g]    12
    Should Be Equal As Numbers    ${recipe}[ingredient_weight_g]    210

A Recipe With No Ingredients Has No Figures At All
    [Documentation]    Not zero. A cook writes the name before the list, and an empty dish
    ...    reading "0 kcal" would be a figure nobody measured -- the same rule that forbids a
    ...    volume in kilograms for a strength session with no load entered.
    [Tags]    smoke
    ${recipe}=    Add A Recipe    Not written yet
    FOR    ${key}    IN    kcal    protein_g    carbs_g    fat_g    weight_g    portion_g
    ...    ingredient_weight_g    kcal_100g    protein_100g    carbs_100g    fat_100g
        Should Be Equal    ${recipe}[${key}]    ${None}
        ...    msg=an empty recipe reported a figure for ${key} instead of saying it has none
    END

The Per-100 G Figures Are Divided By The Finished Weight
    [Documentation]    The load-bearing arithmetic. Water leaves a bake and is taken up by rice,
    ...    so what is on the plate is not what went into the pot. `total_weight_g` is what the
    ...    cook weighed when it came out, and that is the divisor whenever it is known.
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Reduced to half    total_weight_g=50    ingredients=${ingredients}
    Should Be Equal As Numbers    ${recipe}[ingredient_weight_g]    100
    Should Be Equal As Numbers    ${recipe}[total_weight_g]    50
    Should Be Equal As Numbers    ${recipe}[weight_g]    50
    ...    msg=the finished weight was known and was not the divisor
    Should Be Equal As Numbers    ${recipe}[kcal]    884
    ...    msg=the total energy must not change with the weight: nothing was thrown away
    Should Be Equal As Numbers    ${recipe}[kcal_100g]    1768
    ...    msg=100 g of the reduced dish holds twice what 100 g of the ingredients did

Without A Finished Weight The Ingredients' Own Weight Stands In
    [Documentation]    A salad is not cooked, so nothing evaporates and the sum is the answer.
    ...    The recipe says which it used by returning `total_weight_g` as null.
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    50
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    Should Be Equal    ${recipe}[total_weight_g]    ${None}
    Should Be Equal As Numbers    ${recipe}[weight_g]    50
    Should Be Equal As Numbers    ${recipe}[kcal_100g]    884

Both Weights Are Reported, So A Screen Can Show The Difference
    [Documentation]    Presenting one as the other would hide the cooking loss, which is the one
    ...    number a cook needs to understand why a portion is heavier than the ingredients
    ...    suggest. Three keys: what went in, what came out, and which was divided by.
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    300
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Bake    total_weight_g=250    ingredients=${ingredients}
    Should Be Equal As Numbers    ${recipe}[ingredient_weight_g]    300
    Should Be Equal As Numbers    ${recipe}[total_weight_g]    250
    Should Be Equal As Numbers    ${recipe}[weight_g]    250

A Portion Is The Finished Weight Divided By The Portion Count
    [Documentation]    Six hundred grams in three portions is two hundred grams, and the
    ...    interface needs that figure to offer "one portion" without inventing a weight.
    ${rice}=    Add A Product    Rice, dry    kcal_100g=360    carbs_100g=79
    ${i0}=    An Ingredient    ${rice}[food_item_id]    200
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Rice for three    portions=3    total_weight_g=600
    ...    ingredients=${ingredients}
    Should Be Equal As Numbers    ${recipe}[portion_g]    200

An Ingredient Carries Its Product, So Nothing Is Looked Up Twice
    [Documentation]    The screen shows what each ingredient contributes, so the row arrives
    ...    with the product's name and its per-100 g figures beside the weight.
    ${rice}=    Add A Product    Rice, dry    kcal_100g=360    carbs_100g=79
    ${i0}=    An Ingredient    ${rice}[food_item_id]    200
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    One thing    ingredients=${ingredients}
    Length Should Be    ${recipe}[ingredients]    1
    ${row}=    Set Variable    ${recipe}[ingredients][0]
    Should Be Equal As Integers    ${row}[position]    0
    Should Be Equal    ${row}[name]    Rice, dry
    Should Be Equal As Numbers    ${row}[kcal_100g]    360
    Should Be Equal As Numbers    ${row}[grams]    200

Ingredients Keep The Order The Cook Entered Them
    [Documentation]    A recipe is read as a method, so flour before water is not the same page
    ...    as water before flour. Position is the order given, not an alphabetical one.
    ${a}=    Add A Product    Zucchini    kcal_100g=17
    ${b}=    Add A Product    Almond    kcal_100g=579    fat_100g=50
    ${i0}=    An Ingredient    ${b}[food_item_id]    10
    ${i1}=    An Ingredient    ${a}[food_item_id]    20
    ${ingredients}=    Create List    ${i0}    ${i1}
    ${recipe}=    Add A Recipe    Order matters    ingredients=${ingredients}
    ${names}=    Create List    Almond    Zucchini
    ${seen}=    Evaluate    [row["name"] for row in $recipe["ingredients"]]
    Should Be Equal    ${seen}    ${names}
    ...    msg=the ingredients came back in a different order from the one entered

The Same Product Twice Is Two Ingredients
    [Documentation]    Salt at the start and salt at the end are two steps of one method, so the
    ...    list holds both rather than merging them into one weight.
    ${salt}=    Add A Product    Salt    kcal_100g=0    salt_100g=100
    ${i0}=    An Ingredient    ${salt}[food_item_id]    5
    ${i1}=    An Ingredient    ${salt}[food_item_id]    2
    ${ingredients}=    Create List    ${i0}    ${i1}
    ${recipe}=    Add A Recipe    Twice salted    ingredients=${ingredients}
    Length Should Be    ${recipe}[ingredients]    2
    Should Be Equal As Numbers    ${recipe}[ingredient_weight_g]    7

An Ingredient Must Name A Product That Exists
    [Documentation]    Checked before anything is written, so a bad list leaves no half-built
    ...    recipe behind.
    ${i0}=    An Ingredient    9999    100
    ${ingredients}=    Create List    ${i0}
    ${code}=    Run Keyword And Expect Error    DiaryError: unknown_food_item
    ...    Add A Recipe    Nonsense    ingredients=${ingredients}
    ${recipes}=    All The Recipes
    Should Be Empty    ${recipes}
    ...    msg=a recipe was written even though one of its ingredients does not exist

A Recipe Needs A Name
    [Documentation]    A blank one, or one that is only spaces, is not a name. Checked in the
    ...    module as well as the schema, because the MCP tools call the module directly.
    Run Keyword And Expect Error    DiaryError: recipe_needs_a_name    Add A Recipe    ${SPACE}

Correcting A Product Corrects Every Recipe That Uses It
    [Documentation]    This is why a recipe stores no figures. The product was wrong, the recipe
    ...    reads right the moment it is fixed, and no recipe had to be touched.
    [Tags]    smoke
    ${oil}=    Add A Product    Olive oil    kcal_100g=800    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Just oil    ingredients=${ingredients}
    Should Be Equal As Numbers    ${recipe}[kcal]    800
    Update A Product    ${oil}[food_item_id]    kcal_100g=884
    ${again}=    The Recipe    ${recipe}[recipe_id]
    Should Be Equal As Numbers    ${again}[kcal]    884
    ...    msg=the recipe kept a figure of its own instead of reading the corrected product

An Entry Made From A Recipe Is Measured, Not Estimated
    [Documentation]    Every figure in it came from a stored product through a weight the user
    ...    typed, which is exactly what makes an entry measured. It must not be flagged as a
    ...    guess, or the day's totals would separate it from food it belongs with.
    [Tags]    smoke
    ${slots}=    The Meal Slots
    ${rice}=    Add A Product    Rice, dry    kcal_100g=360    carbs_100g=79
    ${i0}=    An Ingredient    ${rice}[food_item_id]    200
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Rice for three    portions=3    total_weight_g=600
    ...    ingredients=${ingredients}
    ${entry}=    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    200
    Should Be Equal    ${entry}[estimated]    ${False}
    Should Be Equal    ${entry}[confirmed]    ${True}
    Should Be Equal    ${entry}[food_item_id]    ${None}
    Should Be Equal As Integers    ${entry}[recipe_id]    ${recipe}[recipe_id]
    Should Be Equal    ${entry}[name]    Rice for three
    Should Be Equal As Numbers    ${entry}[kcal]    240
    ...    msg=one portion of 720 kcal across three portions is 240, from the finished weight

The Entry Copies The Name, So Deleting The Recipe Leaves It Readable
    [Documentation]    A diary records what was eaten. The recipe may be renamed or thrown away
    ...    later; the line in Monday's breakfast still has to say what it was.
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    50
    Remove A Recipe    ${recipe}[recipe_id]
    ${entries}=    The Entries For    ${DAY}
    Length Should Be    ${entries}    1
    Should Be Equal    ${entries}[0][name]    Dressing
    Should Be Equal As Numbers    ${entries}[0][kcal]    442
    ...    msg=deleting the recipe changed what the diary says was eaten

Editing A Recipe Leaves Entries Already Written Alone
    [Documentation]    The same rule a corrected product is held to: yesterday's figure was
    ...    written when the food was eaten and stays. Only what is logged from now on changes.
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    100
    ${h0}=    An Ingredient    ${oil}[food_item_id]    50
    ${halved}=    Create List    ${h0}
    Change A Recipe    ${recipe}[recipe_id]    ingredients=${halved}
    ${entries}=    The Entries For    ${DAY}
    Should Be Equal As Numbers    ${entries}[0][kcal]    884
    ...    msg=editing the recipe rewrote a diary entry that was already true

A Portion Of A Recipe Entry Is Rescaled From The Recipe
    [Documentation]    The bug recipes exposed. `change_entry` refused anything with no product
    ...    behind it, and every recipe entry has none -- it has a recipe. A recipe can say what
    ...    a different weight holds, so a recipe entry can be rescaled.
    [Tags]    smoke
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    ${entry}=    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    50
    Should Be Equal As Numbers    ${entry}[kcal]    442
    ${changed}=    Change A Portion    ${entry}[food_log_id]    grams=100
    Should Be Equal As Numbers    ${changed}[grams]    100
    Should Be Equal As Numbers    ${changed}[kcal]    884
    ...    msg=a recipe entry could not be rescaled, or was scaled from its own stored figures

A Rescale Reads The Recipe As It Is Now
    [Documentation]    Changing the portion is a decision taken now, so it uses the current best
    ...    account of the dish -- exactly as a product entry does.
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    ${entry}=    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    100
    ${d0}=    An Ingredient    ${oil}[food_item_id]    200
    ${doubled}=    Create List    ${d0}
    Change A Recipe    ${recipe}[recipe_id]    ingredients=${doubled}
    ${changed}=    Change A Portion    ${entry}[food_log_id]    grams=200
    Should Be Equal As Numbers    ${changed}[kcal]    1768
    ...    msg=the rescale used the recipe as it was when the entry was written

A Recipe That Is Gone Cannot Rescale, And Says So In Its Own Words
    [Documentation]    Reporting this as "this entry has no product" would be a lie by omission:
    ...    it had a recipe, and the recipe was deleted. The two are different situations and the
    ...    interface has a sentence for each.
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    ${entry}=    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    50
    Remove A Recipe    ${recipe}[recipe_id]
    Run Keyword And Expect Error    DiaryError: recipe_was_deleted
    ...    Change A Portion    ${entry}[food_log_id]    grams=100

An Empty Recipe Cannot Be Logged
    [Documentation]    There is no figure to write, so there is nothing to store. Saying so is
    ...    the honest answer; a zero-kilocalorie entry would not be.
    ${slots}=    The Meal Slots
    ${recipe}=    Add A Recipe    Not written yet
    Run Keyword And Expect Error    DiaryError: recipe_has_no_ingredients
    ...    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    100

A Recipe Entry Counts In The Day's Totals Like Any Other
    [Documentation]    The point of logging a dish is that the day adds up. A recipe entry is
    ...    measured, so it belongs in the measured half of the totals.
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    100
    ${day}=    The Diary For    ${DAY}
    Should Be Equal As Numbers    ${day}[totals][kcal]    884
    Should Be Equal As Numbers    ${day}[totals][estimated_kcal]    0
    ...    msg=a recipe entry was counted as a guess

Copying A Day Carries The Recipe It Came From
    [Documentation]    Copying Monday's breakfast onto Tuesday must put Monday's breakfast on
    ...    Tuesday, which includes what each line was made from.
    ${slots}=    The Meal Slots
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Dressing    ingredients=${ingredients}
    Log A Dish    ${DAY}    ${slots}[0][meal_slot_id]    ${recipe}[recipe_id]    100
    Copy A Day    ${DAY}    2026-12-22
    ${copied}=    The Entries For    2026-12-22
    Length Should Be    ${copied}    1
    Should Be Equal As Integers    ${copied}[0][recipe_id]    ${recipe}[recipe_id]
    Should Be Equal    ${copied}[0][food_item_id]    ${None}

Changing One Field Leaves The Others Alone
    [Documentation]    An edit screen sends what the cook touched. Everything else has to survive
    ...    it, or renaming a recipe would quietly empty it.
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Old name    portions=4    total_weight_g=80    note=from a book
    ...    ingredients=${ingredients}
    ${changed}=    Change A Recipe    ${recipe}[recipe_id]    name=New name
    Should Be Equal    ${changed}[name]    New name
    Should Be Equal As Numbers    ${changed}[portions]    4
    Should Be Equal As Numbers    ${changed}[total_weight_g]    80
    Should Be Equal    ${changed}[note]    from a book
    Length Should Be    ${changed}[ingredients]    1

A Note Can Be Taken Away Again
    [Documentation]    The same trap the finished weight has, one field along. `None` means
    ...    "leave this alone", so a cleared field has to arrive as an empty string or the note
    ...    becomes unremovable -- and nobody would find that until they tried.
    ${recipe}=    Add A Recipe    Noted    note=from a book
    Should Be Equal    ${recipe}[note]    from a book
    ${cleared}=    Change A Recipe    ${recipe}[recipe_id]    note=${EMPTY}
    Should Be Equal    ${cleared}[note]    ${None}
    ...    msg=an empty note left the old one in place, so a note cannot be taken away
    ${untouched}=    Change A Recipe    ${recipe}[recipe_id]    name=Still noted
    Should Be Equal    ${untouched}[note]    ${None}

A Note Of Only Spaces Is No Note
    [Documentation]    The same rule the name is held to, and the reason a blank field and a
    ...    field holding two spaces must not be stored differently.
    ${recipe}=    Add A Recipe    Spaced    note=${SPACE}${SPACE}
    Should Be Equal    ${recipe}[note]    ${None}

A Finished Weight Can Be Taken Away Again
    [Documentation]    `None` already means "leave this as it is", so a cook who typed the
    ...    cooked weight by mistake needs a way to say it is unknown. Without one the figure
    ...    would be unremovable.
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Mistyped    total_weight_g=5    ingredients=${ingredients}
    Should Be Equal As Numbers    ${recipe}[weight_g]    5
    ${cleared}=    Change A Recipe    ${recipe}[recipe_id]    clear_total_weight=${True}
    Should Be Equal    ${cleared}[total_weight_g]    ${None}
    Should Be Equal As Numbers    ${cleared}[weight_g]    100
    ...    msg=clearing the finished weight did not fall back to the ingredients' own weight

Replacing The Ingredient List Reuses The Same Positions
    [Documentation]    An edit rewrites the whole list, which deletes and re-inserts rows with
    ...    the same `(recipe_id, position)` keys inside one transaction. That was measured
    ...    against the installed DuckDB before the code was written, because a database that
    ...    refused it would need a different shape entirely.
    ${a}=    Add A Product    Zucchini    kcal_100g=17
    ${b}=    Add A Product    Almond    kcal_100g=579    fat_100g=50
    ${f0}=    An Ingredient    ${a}[food_item_id]    100
    ${f1}=    An Ingredient    ${b}[food_item_id]    10
    ${first}=    Create List    ${f0}    ${f1}
    ${recipe}=    Add A Recipe    Edited    ingredients=${first}
    ${s0}=    An Ingredient    ${b}[food_item_id]    20
    ${s1}=    An Ingredient    ${a}[food_item_id]    200
    ${s2}=    An Ingredient    ${b}[food_item_id]    5
    ${second}=    Create List    ${s0}    ${s1}    ${s2}
    ${changed}=    Change A Recipe    ${recipe}[recipe_id]    ingredients=${second}
    Length Should Be    ${changed}[ingredients]    3
    ${positions}=    Evaluate    [row["position"] for row in $changed["ingredients"]]
    ${expected}=    Create List    ${0}    ${1}    ${2}
    Should Be Equal    ${positions}    ${expected}
    Should Be Equal As Numbers    ${changed}[ingredient_weight_g]    225

Deleting A Recipe Takes Its Ingredients With It
    [Documentation]    Otherwise the rows would outlive the recipe and the next one to take that
    ...    id would inherit somebody else's list.
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    ${i0}=    An Ingredient    ${oil}[food_item_id]    100
    ${ingredients}=    Create List    ${i0}
    ${recipe}=    Add A Recipe    Doomed    ingredients=${ingredients}
    Remove A Recipe    ${recipe}[recipe_id]
    ${left}=    The Ingredients Of    ${recipe}[recipe_id]
    Should Be Empty    ${left}

A Missing Recipe Is An Error, Not An Empty One
    [Documentation]    Reading, changing or deleting one that does not exist says so, rather
    ...    than returning a recipe with nothing in it -- which is a real state a real recipe can
    ...    be in and must not be confused with absence.
    Run Keyword And Expect Error    DiaryError: unknown_recipe    The Recipe    9999
    Run Keyword And Expect Error    DiaryError: unknown_recipe    Remove A Recipe    9999
    Run Keyword And Expect Error    DiaryError: unknown_recipe    Change A Recipe    9999
    ...    name=Nothing

The Recipe List Is Alphabetical
    [Documentation]    A cook looks a recipe up by its name, so the pick list is ordered by one.
    Add A Recipe    Zupa
    Add A Recipe    Bigos
    Add A Recipe    Makaron
    ${recipes}=    All The Recipes
    ${names}=    Evaluate    [r["name"] for r in $recipes]
    ${expected}=    Create List    Bigos    Makaron    Zupa
    Should Be Equal    ${names}    ${expected}


Over HTTP: A Recipe Is Created, Read, Changed And Deleted
    [Documentation]    The screen talks to these five endpoints and to nothing else, so the
    ...    whole life of a recipe is exercised through them.
    [Tags]    smoke
    ${oil}=    Add A Product    Olive oil    kcal_100g=884    fat_100g=100
    Open An Application
    ${ingredient}=    Create Dictionary    food_item_id=${oil}[food_item_id]    grams=${100}
    ${payload}=    Create Dictionary    name=Dressing    ingredients=${{ [$ingredient] }}
    ${made}=    Post To The Api    /api/recipes    ${payload}
    Should Be Equal As Integers    ${made}[status]    201
    Should Be Equal As Numbers    ${made}[body][kcal]    884
    ${id}=    Set Variable    ${made}[body][recipe_id]
    ${read}=    Ask The Api    /api/recipes/${id}
    Should Be Equal As Integers    ${read}[status]    200
    Should Be Equal    ${read}[body][name]    Dressing
    ${listed}=    Ask The Api    /api/recipes
    Should Be Equal As Integers    ${listed}[status]    200
    Length Should Be    ${listed}[body]    1
    ${rename}=    Create Dictionary    name=Vinaigrette
    ${patched}=    Patch The Api    /api/recipes/${id}    ${rename}
    Should Be Equal As Integers    ${patched}[status]    200
    Should Be Equal    ${patched}[body][name]    Vinaigrette
    ${gone}=    Delete From The Api    /api/recipes/${id}
    Should Be Equal As Integers    ${gone}[status]    204
    ${after}=    Ask The Api    /api/recipes/${id}
    Should Be Equal As Integers    ${after}[status]    404
    Should Be Equal    ${after}[body][code]    unknown_recipe

Neither Recipe Request Has An Energy Argument
    [Documentation]    Hard constraint 6, on these routes as on the others: nothing outside this
    ...    process can put a figure into the diary that the database did not produce. A recipe is
    ...    built from product ids and weights, and a portion of it from a recipe id and a weight.
    ...
    ...    The exact field sets are pinned rather than only checked for `kcal`, because pydantic
    ...    ignores a field it does not know: a body carrying energy is dropped, not refused, so
    ...    the guarantee is that the model has no such field at all. A field added later would
    ...    otherwise pass a `Should Not Contain` test in silence.
    [Tags]    honesty
    ${logging}=    The Request Fields Of    LogRecipeRequest
    Lists Should Be Equal    ${logging}
    ...    ${{ ['day', 'meal_slot_id', 'recipe_id', 'grams'] }}    ignore_order=${True}
    ${writing}=    The Request Fields Of    CreateRecipeRequest
    Lists Should Be Equal    ${writing}
    ...    ${{ ['name', 'portions', 'total_weight_g', 'note', 'ingredients'] }}
    ...    ignore_order=${True}
    ${ingredient}=    The Request Fields Of    RecipeIngredientWrite
    Lists Should Be Equal    ${ingredient}    ${{ ['food_item_id', 'grams'] }}
    ...    ignore_order=${True}
    ...    msg=an ingredient must be a product and a weight, and nothing else

Over HTTP: A Portion Of A Dish Is Logged And Appears In The Day
    [Documentation]    End to end on the one path the Nutrition screen will use.
    ${rice}=    Add A Product    Rice, dry    kcal_100g=360    carbs_100g=79
    Open An Application
    ${slots}=    The Meal Slots
    ${ingredient}=    Create Dictionary    food_item_id=${rice}[food_item_id]    grams=${200}
    ${payload}=    Create Dictionary    name=Rice for three    portions=${3}
    ...    total_weight_g=${600}    ingredients=${{ [$ingredient] }}
    ${made}=    Post To The Api    /api/recipes    ${payload}
    Should Be Equal As Numbers    ${made}[body][portion_g]    200
    ${entry}=    Create Dictionary    day=${DAY}    meal_slot_id=${slots}[0][meal_slot_id]
    ...    recipe_id=${made}[body][recipe_id]    grams=${200}
    ${written}=    Post To The Api    /api/nutrition/recipe-entries    ${entry}
    Should Be Equal As Integers    ${written}[status]    201
    Should Be Equal As Numbers    ${written}[body][kcal]    240
    ${day}=    Ask The Api    /api/nutrition?day=${DAY}
    Should Be Equal As Numbers    ${day}[body][totals][kcal]    240

Over HTTP: An Empty Recipe Is Refused With Its Own Code
    [Documentation]    409, because the recipe exists and the request conflicts with what it is;
    ...    404 would say the recipe is missing, which it is not.
    Open An Application
    ${slots}=    The Meal Slots
    ${payload}=    Create Dictionary    name=Not written yet
    ${made}=    Post To The Api    /api/recipes    ${payload}
    ${entry}=    Create Dictionary    day=${DAY}    meal_slot_id=${slots}[0][meal_slot_id]
    ...    recipe_id=${made}[body][recipe_id]    grams=${100}
    ${answer}=    Post To The Api    /api/nutrition/recipe-entries    ${entry}
    Should Be Equal As Integers    ${answer}[status]    409
    Should Be Equal    ${answer}[body][code]    recipe_has_no_ingredients

Every Code A Recipe Can Fail With Has A Sentence In Both Languages
    [Documentation]    The contract the interface depends on. A code with no sentence reaches a
    ...    user as a bare identifier, which is the same as no message at all.
    [Tags]    smoke
    ${codes}=    Create List    recipe_has_no_ingredients    recipe_needs_a_name
    ...    recipe_was_deleted    unknown_recipe
    ${declared}=    Diary Codes Declared
    ${raised}=    Diary Codes In The Source
    FOR    ${code}    IN    @{codes}
        Should Contain    ${declared}    ${code}
        ...    msg=${code} is raised but not declared in DIARY_CODES
        Should Contain    ${raised}    ${code}
        ...    msg=${code} is declared but nothing raises it
    END
    FOR    ${language}    IN    en    pl
        ${missing}=    Error Codes Without A Sentence    ${language}
        Should Be Empty    ${missing}
        ...    msg=${language} has no sentence for: ${missing}
    END
