*** Settings ***
Documentation       Importing an Open Food Facts dump into the catalogue, `off_product`.
...
...                 The importer decides in SQL which rows become products, because a dump of
...                 five million rows cannot go through Python row by row; the service path
...                 decides the same thing in Python, in `off_client.product_from`. Two
...                 implementations of one rule, so the first tests send the same rows through
...                 both and require the same verdict, the same reason and the same figures.
...
...                 Every dump here is synthetic, built in the column types measured on the real
...                 one. The real dump is ODbL data and is never committed: the one test that reads
...                 a slice of it runs only where that slice was saved locally. See
...                 docs/adr/0018-the-open-food-facts-dump.md.

Library             OgiOffImport
Library             Collections

Test Setup          Open A Database With No Catalogue
Test Teardown       Close Everything

Force Tags          nutrition    catalogue


*** Test Cases ***
# -- one rule, two implementations ----------------------------------------------

The Sql Rule And The Python Rule Agree On Every Row
    [Documentation]    Each row of the fixture is one case the rule has to get right: a figure
    ...    that is not a number, one at a ceiling and one just over, a nutrient listed twice, a
    ...    name that is only whitespace, a barcode longer than 14 digits. Both paths must give the
    ...    same barcode and the same reason for every one.
    [Tags]    smoke
    ${dump}=    A Dump Of Every Case
    ${differences}=    Compare The Two Paths    ${dump}
    Should Be Empty    ${differences}

The Fixture Reaches Every Reason, So The Agreement Means Something
    [Documentation]    Two paths agreeing over rows that are all accepted would prove nothing
    ...    about refusing. Every reason must occur at least once.
    ${dump}=    A Dump Of Every Case
    ${reasons}=    The Reasons By Case    ${dump}
    ${seen}=    Get Dictionary Values    ${reasons}
    FOR    ${reason}    IN    accepted    no_barcode    no_name    implausible    incomplete
        List Should Contain Value    ${seen}    ${reason}
    END

Every Stored Figure Is The Figure Python Would Have Stored
    [Documentation]    Not only the verdict: the name, the brand and all eight figures of every
    ...    stored product must equal what `product_from` makes of the row the import keeps, with
    ...    a missing optional figure stored as nothing on both sides.
    [Tags]    smoke
    ${dump}=    A Dump Of Every Case
    ${differences}=    Compare The Stored Figures    ${dump}
    Should Be Empty    ${differences}

# -- the rule, case by case ----------------------------------------------------------

A 32-bit Figure Is Stored As The Decimal It Stands For
    [Documentation]    The dump stores per-100 g figures as FLOAT. Read straight into a DOUBLE,
    ...    6.8 g becomes 6.800000190734863 -- the noise ADR 0017 keeps out of `food_item` when it
    ...    refuses the search index's figures. Read through text, it is 6.8.
    [Tags]    smoke
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${product}=    The Catalogue Product For    5900000000024
    Should Be Equal    ${product}[fat_100g]    ${6.8}
    Should Be Equal    ${product}[carbs_100g]    ${0.1}

Not A Number And Infinity Are Missing Figures, Not Impossible Ones
    [Documentation]    As `_number` already treats them. The verdict would be the same either
    ...    way; the reason shown to the user would not.
    ${dump}=    A Dump Of Every Case
    ${reasons}=    The Reasons By Case    ${dump}
    Should Be Equal    ${reasons}[energy nan]    incomplete
    Should Be Equal    ${reasons}[protein infinite]    incomplete

Both Ceilings Include Their Own Value
    [Documentation]    900 kcal is pure fat and 100 g is the whole 100 g. Exactly at the ceiling
    ...    is possible; anything over it, or below zero, is not.
    ${dump}=    A Dump Of Every Case
    ${reasons}=    The Reasons By Case    ${dump}
    Should Be Equal    ${reasons}[at both ceilings]    accepted
    Should Be Equal    ${reasons}[zero energy]    accepted
    Should Be Equal    ${reasons}[energy over]    implausible
    Should Be Equal    ${reasons}[carbs over]    implausible
    Should Be Equal    ${reasons}[protein negative]    implausible

An Impossible Figure Outranks A Missing One, Whichever Comes First
    [Documentation]    `figures_from` refuses at the first impossible figure and reports missing
    ...    ones only after reading all four, so a product with both is impossible, whatever the
    ...    order of its nutrients.
    ${dump}=    A Dump Of Every Case
    ${reasons}=    The Reasons By Case    ${dump}
    Should Be Equal    ${reasons}[over and missing]    implausible
    Should Be Equal    ${reasons}[missing then over]    implausible

The Barcode Is Decided First, Then The Name, Then The Figures
    ${dump}=    A Dump Of Every Case
    ${reasons}=    The Reasons By Case    ${dump}
    Should Be Equal    ${reasons}[no code and no name]    no_barcode
    Should Be Equal    ${reasons}[no name and over]    no_name
    Should Be Equal    ${reasons}[no nutriments]    incomplete
    Should Be Equal    ${reasons}[empty nutriments]    incomplete

A Nutrient Is Read From Its First Entry That Has A Figure
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${listed_twice}=    The Catalogue Product For    5900000000130
    Should Be Equal    ${listed_twice}[fat_100g]    ${5.0}
    ${empty_first}=    The Catalogue Product For    5900000000123
    Should Be Equal    ${empty_first}[fat_100g]    ${8.5}

An Optional Figure That Cannot Be True Is Dropped, Not The Product
    [Documentation]    A sugar figure of 150 g in 100 g is refused, as `figures_from` refuses
    ...    it, but the product keeps its energy and macronutrients: an optional figure that is
    ...    wrong is not a reason to lose the four that are right.
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${product}=    The Catalogue Product For    5900000000260
    Should Be Equal    ${product}[sugars_100g]    ${None}
    Should Be Equal    ${product}[salt_100g]    ${None}
    Should Be Equal    ${product}[fiber_100g]    ${None}
    Should Be Equal    ${product}[saturated_fat_100g]    ${3.2}

# -- names and whitespace ----------------------------------------------------------------

The Name Is In The Interface Language, Else The Main One, Else The First Readable
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}    language=pl
    ${polish}=    The Catalogue Product For    5900000000208
    Should Be Equal    ${polish}[name]    Jogurt
    ${main}=    The Catalogue Product For    5900000000215
    Should Be Equal    ${main}[name]    Twaróg
    ${first}=    The Catalogue Product For    5900000000222
    Should Be Equal    ${first}[name]    Brot
    ${padded}=    The Catalogue Product For    5900000000192
    Should Be Equal    ${padded}[name]    Jogurt naturalny
    ${brand}=    The Catalogue Product For    5900000000284
    Should Be Equal    ${brand}[brand]    Ferrero
    ${blank_brand}=    The Catalogue Product For    5900000000277
    Should Be Equal    ${blank_brand}[brand]    ${None}

The Same Dump Imported In English Names Its Products In English
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}    language=en
    ${english}=    The Catalogue Product For    5900000000208
    Should Be Equal    ${english}[name]    Yoghurt

Whitespace Means Exactly What Python Strips
    [Documentation]    SQL's `trim()` removes spaces only, and a name of a tab and a non-breaking
    ...    space would then be a readable name in SQL and none in Python. Every character Python
    ...    calls whitespace is checked, and some it does not, such as the zero-width space.
    ${differences}=    Compare Whitespace Stripping
    Should Be Empty    ${differences}

# -- barcodes ------------------------------------------------------------------------

The Canonical Barcode Is The Same In Python And In SQL
    ${differences}=    Compare Canonical Barcodes    737628064502    ${SPACE}0737628064502\t
    ...    123456789012345    0001234567890128    12345678901234    00000000    ${EMPTY}
    ...    ABC123    1 2    ١٢٣    590123412345.7    -5901234123457    00000000000000000001
    Should Be Empty    ${differences}

A Code Longer Than 14 Digits Is Refused, Because Padding It Would Cut It
    [Documentation]    DuckDB's `lpad` truncates a longer string to the width asked for, so a
    ...    15-digit code padded to 14 loses its last digit and lands on another product's key.
    ${cut}=    Lpad Of    123456789012345    14
    Should Be Equal    ${cut}    12345678901234
    ${canonical}=    Canonical Barcode Of    123456789012345
    Should Be Equal    ${canonical}    ${EMPTY}
    ${leading_zeros}=    Canonical Barcode Of    0001234567890128
    Should Be Equal    ${leading_zeros}    01234567890128
    ${dump}=    A Dump Of Every Case
    ${reasons}=    The Reasons By Case    ${dump}
    Should Be Equal    ${reasons}[fifteen digits]    no_barcode
    ...    msg=the importer's SQL padded a 15-digit code instead of refusing it
    Should Be Equal    ${reasons}[long but zeros]    accepted

A Barcode Spelled Two Ways Is One Product, And The Later Row Wins
    [Documentation]    The dump writes some codes zero-padded and a file can list a product
    ...    twice. One barcode is one row, and the row nearer the end of the file is the one kept.
    [Tags]    smoke
    ${dump}=    A Dump Of Every Case
    ${result}=    Import The Dump    ${dump}
    ${twice}=    The Catalogue Product For    5900000000246
    Should Be Equal    ${twice}[name]    Drugi
    Should Be Equal    ${twice}[kcal_100g]    ${200.0}
    ${two_ways}=    The Catalogue Product For    05900000000253
    Should Be Equal    ${two_ways}[name]    Krótki
    Should Be Equal As Integers    ${result}[duplicates]    2
    ${rows}=    Products In The Catalogue
    ${distinct}=    Distinct Barcodes In The Catalogue
    Should Be Equal As Integers    ${rows}    ${distinct}
    ...    msg=the table has no primary key, so one row per barcode is the importer's job
    Should Be Equal As Integers    ${rows}    ${result}[products]

A Twelve-Digit Code Finds The Product The Dump Spelled With Thirteen
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${typed}=    The Catalogue Product For    737628064502
    Should Be Equal    ${typed}[name]    Twelve digits
    ${padded}=    The Catalogue Product For    737628064519
    Should Be Equal    ${padded}[name]    Spaces round

# -- importing ------------------------------------------------------------------------

What An Import Reports Adds Up To The File
    [Tags]    smoke
    ${dump}=    A Dump Of Every Case
    ${result}=    Import The Dump    ${dump}
    ${cases}=    The Case Names
    ${count}=    Get Length    ${cases}
    Should Be Equal As Integers    ${result}[rows_in_file]    ${count}
    ${read}=    Evaluate    $result['accepted'] + sum($result['refused'].values())
    Should Be Equal As Integers    ${read}    ${count}
    ${kept}=    Evaluate    $result['products'] + $result['duplicates']
    Should Be Equal As Integers    ${kept}    ${result}[accepted]
    Should Be Equal As Integers    ${result}[catalogue_products]    ${result}[products]

Progress Is Reported After Every Slice, Ending At The Whole File
    ${dump}=    A Dump Of Every Case
    ${result}=    Import The Dump    ${dump}    chunk_rows=5
    ${total}=    Set Variable    ${result}[rows_in_file]
    ${expected}=    Evaluate    -(-${total} // 5)
    Length Should Be    ${result}[progress]    ${expected}
    ${last}=    Get From List    ${result}[progress]    -1
    Should Be Equal As Integers    ${last}[0]    ${total}
    Should Be Equal As Integers    ${last}[1]    ${total}

The Catalogue Is Written Back In Barcode Order
    [Documentation]    It has no index, so a lookup narrows its search through each block's
    ...    smallest and largest barcode, which only works when neighbours hold neighbours.
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${ordered}=    The Catalogue Is In Barcode Order
    Should Be True    ${ordered}

A Second File Replaces What Both Hold And Keeps What Only The First Did
    [Tags]    smoke
    ${first}=    A Dump Of    first.parquet    5900000000017=100    5900000000024=200
    ${second}=    A Dump Of    second.parquet    5900000000024=250    5900000000031=300
    Import The Dump    ${first}
    ${result}=    Import The Dump    ${second}
    Should Be Equal As Integers    ${result}[replaced]    1
    Should Be Equal As Integers    ${result}[catalogue_products]    3
    ${kept}=    The Catalogue Product For    5900000000017
    Should Be Equal    ${kept}[kcal_100g]    ${100.0}
    ${replaced}=    The Catalogue Product For    5900000000024
    Should Be Equal    ${replaced}[kcal_100g]    ${250.0}
    ${ordered}=    The Catalogue Is In Barcode Order
    Should Be True    ${ordered}

The Same File Twice Changes Nothing
    ${dump}=    A Dump Of Every Case
    ${once}=    Import The Dump    ${dump}
    ${before}=    The Catalogue
    ${twice}=    Import The Dump    ${dump}
    ${after}=    The Catalogue
    Should Be Equal As Integers    ${twice}[replaced]    ${once}[products]
    Should Be Equal As Integers    ${twice}[catalogue_products]    ${once}[catalogue_products]
    Dictionaries Should Be Equal    ${before}    ${after}

A Cancelled Import Leaves The Catalogue Exactly As It Was
    [Documentation]    The import reads the whole file before it touches the catalogue, and then
    ...    replaces it in one transaction, so stopping it halfway changes nothing.
    [Tags]    smoke
    ${first}=    A Dump Of    first.parquet    5900000000017=100    5900000000024=200
    Import The Dump    ${first}
    ${before}=    The Catalogue
    ${dump}=    A Dump Of Every Case
    ${stopped}=    Cancel An Import After Slices    ${dump}    2
    Should Be Equal    ${stopped}[code]    catalogue_import_cancelled
    Should Be Equal As Integers    ${stopped}[slices]    2
    ...    msg=the import read on after it was cancelled instead of stopping at once
    ${after}=    The Catalogue
    Dictionaries Should Be Equal    ${before}    ${after}

A Statement Stopped From Another Thread Is A Cancel, Not A Failure
    [Documentation]    A cancel interrupts the statement running now, and DuckDB then raises
    ...    `InterruptException` -- which is a kind of `duckdb.Error`, so without its own branch it
    ...    would be reported as `catalogue_import_failed`, telling the user something broke when
    ...    they had pressed Cancel.
    ${first}=    A Dump Of    first.parquet    5900000000017=100    5900000000024=200
    Import The Dump    ${first}
    ${dump}=    A Dump Of Every Case
    ${stopped}=    Interrupt An Import In Slice    ${dump}    3
    Should Be Equal    ${stopped}[code]    catalogue_import_cancelled
    Should Be True    ${stopped}[unchanged]

A Second Catalogue Operation During An Import Is Refused, Not Queued
    [Documentation]    An import builds its replacement from the catalogue as it stood when
    ...    reading finished, so a removal or another import in between would be silently undone.
    ${dump}=    A Dump Of Every Case
    ${second_import}=    Start A Second Operation During An Import    ${dump}    import
    Should Be Equal    ${second_import}    catalogue_busy
    ${clearing}=    Start A Second Operation During An Import    ${dump}    clear
    Should Be Equal    ${clearing}    catalogue_busy

Reading The File Does Not Hold Up The Rest Of The Application
    [Documentation]    The file is read into a temporary table on the import's own cursor, and
    ...    only the final swap takes the application's write lock. A diary entry written while a
    ...    large dump is read must not wait for the whole of it.
    ${dump}=    A Dump Of Every Case
    ${outcome}=    Write A Diary Row From Another Thread During An Import    ${dump}
    Should Be Equal    ${outcome}[error]    ${EMPTY}
    Should Be True    ${outcome}[finished]
    ...    msg=a write from another thread waited for the import to finish reading

Clearing The Catalogue Removes Only The Catalogue
    ${dump}=    A Dump Of Every Case
    ${result}=    Import The Dump    ${dump}
    ${removed}=    Clear The Catalogue
    Should Be Equal As Integers    ${removed}    ${result}[products]
    ${status}=    The Catalogue Status
    Should Be Equal As Integers    ${status}[products]    0
    Should Not Be True    ${status}[imported]

Searching The Catalogue Returns Candidates That Are Always Complete
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${found}=    Search The Catalogue    jogurt
    Should Not Be Empty    ${found}
    FOR    ${candidate}    IN    @{found}
        Should Be True    ${candidate}[complete]
    END
    ${nothing}=    Search The Catalogue    ${SPACE}
    Should Be Empty    ${nothing}
    # Words in any order, as the product search reads them.
    ${reordered}=    Search The Catalogue    naturalny jogurt
    ${names}=    Evaluate    [c["name"] for c in $reordered]
    Should Contain    ${names}    Jogurt naturalny

The Search Of Own Products Never Answers From The Catalogue
    [Documentation]    A food read from a photograph is matched through the search of the
    ...    person's own products (ADR 0015), and the row is stored with the id it returns. A
    ...    catalogue product found there would send an id from another table, so the search must
    ...    not reach the catalogue: with "jogurt" imported, it still finds none.
    [Tags]    smoke
    ${dump}=    A Dump Of Every Case
    Import The Dump    ${dump}
    ${catalogue}=    Search The Catalogue    jogurt
    Should Not Be Empty    ${catalogue}
    ${own}=    Search Own Products    jogurt
    Should Be Empty    ${own}

# -- the path -----------------------------------------------------------------------

An Address Is Refused Before DuckDB Sees It
    [Documentation]    `read_parquet` accepts a URL as readily as a path. `db.py` already makes a
    ...    URL unreachable; this is the second defence, which never lets one reach SQL at all.
    [Tags]    smoke    offline
    FOR    ${address}    IN
    ...    https://example.org/food.parquet
    ...    hf://datasets/openfoodfacts/product-database/food.parquet
    ...    s3://bucket/food.parquet
        ${code}=    Checking Fails With    ${address}
        Should Be Equal    ${code}    catalogue_path_not_local
    END

A Path That Is Not A File Says What It Is Instead
    ${folder}=    A Folder
    ${code}=    Checking Fails With    ${folder}
    Should Be Equal    ${code}    catalogue_path_is_folder
    ${code}=    Checking Fails With    ${folder}/food.parquet
    Should Be Equal    ${code}    catalogue_file_missing
    ${code}=    Checking Fails With    ${EMPTY}
    Should Be Equal    ${code}    catalogue_file_missing
    ${code}=    Checking Fails With    food.parquet
    Should Be Equal    ${code}    catalogue_path_relative
    ${code}=    Checking Fails With    ${folder}/*.parquet
    Should Be Equal    ${code}    catalogue_path_unusable

A Path Pasted In Quotes Is Read As The Path
    [Documentation]    Windows' "Copy as path" puts double quotes round it.
    ${dump}=    A Dump Of Every Case
    ${code}=    Checking Fails With    "${dump}"
    Should Be Equal    ${code}    none

A File That Is Not A Dump Is Refused With A Code, Never A Binder Error
    ${not_parquet}=    A File That Is Not Parquet
    ${code}=    Importing Fails With    ${not_parquet}
    Should Be Equal    ${code}    catalogue_file_unreadable
    FOR    ${column}    IN    code    product_name    brands    nutriments
        ${without}=    A Dump Without    ${column}
        ${code}=    Importing Fails With    ${without}
        Should Be Equal    ${code}    catalogue_file_unexpected
    END
    ${text_names}=    A Dump Whose Names Are Text
    ${code}=    Importing Fails With    ${text_names}
    Should Be Equal    ${code}    catalogue_file_unexpected

# -- the real dump, where a local copy exists ----------------------------------------

The First 3000 Rows Of The Real Dump Reconcile With The ADR
    [Documentation]    ADR 0018 counts 2 830 accepted of the dump's first 3 000 rows. The slice
    ...    is Open Food Facts data under the ODbL and is never committed, so this runs only where
    ...    it was saved as data/off/head3000.parquet, and says so when it is skipped. Both paths
    ...    must also agree on every one of the 3 000 real rows.
    [Tags]    local-data
    ${slice}=    The Real Slice
    Skip If    '${slice}' == ''    no local copy of the real dump at data/off/head3000.parquet
    ${differences}=    Compare The Two Paths    ${slice}
    Should Be Empty    ${differences}
    ${result}=    Import The Dump    ${slice}    chunk_rows=1000
    Should Be Equal As Integers    ${result}[rows_in_file]    3000
    Should Be Equal As Integers    ${result}[accepted]    2830
    Should Be Equal As Integers    ${result}[refused][no_barcode]    0
    Should Be Equal As Integers    ${result}[refused][no_name]    40
    Should Be Equal As Integers    ${result}[refused][implausible]    25
    Should Be Equal As Integers    ${result}[refused][incomplete]    105
