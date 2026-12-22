# 0018 — Importing the Open Food Facts dump, and where five million products may not go

Status: Accepted
Date: 2026-12-22

Accepted by the owner on 2026-12-22, who was asked one question: may the
catalogue stay out of the backup and the plain export, so that a restore leaves
it empty and the dump has to be imported again? The answer was yes. Everything
in "The table, and what the importer guarantees" below was decided by the agent
that wrote this, on measurements taken the same day, and was not put to the
owner separately.

Supersedes nothing. Builds on [0017](0017-open-food-facts.md), which covers the
online lookup, and is the offline half of the same feature.

## Context

Offline mode has no Open Food Facts. The brief's answer is a dump the user
downloaded elsewhere: "own products plus an optional import of an Open Food
Facts Parquet dump the user downloaded elsewhere (DuckDB reads Parquet directly;
import only the needed columns)."

That sentence hides three decisions, and the measurements below decide all
three: **where the rows go**, **how they get there**, and **which rows are
refused**. Getting the first one wrong is the expensive mistake, because it is
the one that quietly multiplies the size of every backup the user ever writes.

## What was measured

On 2026-12-22, against the real dump
(`hf://datasets/openfoodfacts/product-database/food.parquet`, 7.88 GB) and a
3 000-row slice of it saved locally.

| Question | Measured |
|---|---|
| Rows in the dump | **4 872 059** |
| Row groups | **4 862**, so a reader can skip through it |
| Compressed size of the four columns the importer reads | **543 MB of 7 415 MB, 7.3%** (`nutriments` 349, `product_name` 107, `code` 57, `brands` 31) |
| The largest column, which it never reads | `environmental_score_data`, **3 941 MB** |
| Columns | 111, with a `schema_version` column holding 999 and 1001–1004 **within one file** |
| `product_name` | `STRUCT(lang VARCHAR, "text" VARCHAR)[]`, including a pseudo-language `'main'` (2 958 of 3 000 rows) |
| `nutriments` | `STRUCT(name, value, "100g", serving, unit, prepared_*)[]`, names matching the API's (`energy-kcal`, `proteins`, …) |
| Is `100g` per 100 g when `nutrition_data_per = 'serving'`? | **Yes.** 80 kcal per a 15 ml serving came back as `100g = 533` |
| Rows carrying all four required nutrients | **2 858 of 3 000**; of the other 142, 128 carry none of the four, and 130 lack kcal |
| Of those, implausible | **25 rows**: 7 over 900 kcal/100 g (worst 4 590, quantity `"1 Serving(s) (14 G"`), 22 over 100 g of a macronutrient (worst 510 g of fat), **4 of them both at once**; none negative |
| Rows with no readable name at all | **40**, of which 37 already lack a nutrient |
| **Accepted by the rule as a whole** | **2 830 of 3 000, 94.3%** (2 858 − 25 implausible − 3 nameless) |
| Mean string lengths | name 26.3, brand 16.1, barcode 12.4 |

**The slice is the head of the file, not a sample of it.** Its 3 000 rows are
the first 3 000, which is why 2 999 of them have a leading zero: the file is in
barcode order and the head is all low codes. So 94.3% and everything scaled from
it are extrapolations from one end of the file, and are marked as such below.

**Reading the whole column to settle it was attempted and refused.** A query
over `nutriments` and `product_name` alone -- 456 MB, not the whole file -- was
stopped partway by `HTTP 429 Too Many Requests` from the host, whose own message
says: "We had to rate limit your IP. To continue using our service, create a HF
account or login to your existing account, and make sure you pass a HF_TOKEN".
No account was created and no token obtained: that is a credential and an
account in the project's name, which is the owner's decision and not an agent's.

So the acceptance rate stays an extrapolation, and the design does not rest on
its exact value -- 94.3% against 90% or 99% changes nothing about where the rows
go. What it does mean is that the user guide must not print a figure for how
many products an import will yield.

And then the question the brief does not ask, measured on a table of 4.6 M rows
(the dump after the 94.3% rule, so itself an extrapolation) holding only the
columns `food_item` has:

| | Synthetic strings | **Real strings from the slice** |
|---|---|---|
| Parquet, which is what a backup holds | 34 MB | **113 MB** |
| CSV, which is what a plain export holds | 346 MB | **341 MB** |
| DuckDB file | 76 MB | — |
| One `ILIKE` scan over the names | 19 ms | — |

The DuckDB file was measured a second time with the table as it will be built,
4.6 M synthetic rows of `barcode`, name, brand and the four required figures,
sorted by barcode: **114 MB without a key and 325 MB with a primary key on
`barcode`**, the insert taking 1.8 s against 4.0 s, for a barcode lookup of
0.48 ms against 0.29 ms and an `ILIKE` scan of 24 ms either way. That is the
measurement behind the missing primary key below.

The synthetic figures are a floor: generated names repeat and so compress far
better than real ones. The right column is the one that decides -- **and it is a
floor too**, because its four nutrient columns were constant and no optional
nutrient (sugars, saturated fat, fibre, salt) was present at all. The real figure
is larger than 113 MB, which only strengthens the conclusion drawn from it.

## Decision

### The dump does not go into `food_item`

It goes into a table of its own, `off_product`, and **nothing else changes about
`food_item`**: it stays what it is today, the products this user has actually
used — their own, and the ones a barcode lookup fetched.

Choosing a dump product copies it into `food_item`, exactly as
`off_client._store` already does for a barcode lookup. So `food_log` keeps its
simple foreign key, a logged product is a real row the user owns, and the
catalogue behind it stays a catalogue.

Three measurements force this, and the third is the one that settles it.

- **113 MB in every backup.** The scheduled cloud backup rewrites
  `open-garmin-insights-latest.ogibackup` on every run and keeps a
  `last-week` copy beside it, so a user whose backup folder is inside OneDrive
  or Drive would be re-uploading about 226 MB on a schedule — for a public
  database they downloaded themselves and can download again. The encrypted
  cloud path makes it worse, not better: encryption runs over every byte.
- **341 MB in a plain export.** "Export everything" is meant to hand the user
  their own data in a form any program can open. A 341 MB CSV of somebody
  else's product catalogue is not their data, and it would dwarf everything
  that is.
- **Search is not the constraint.** A name scan over 4.6 M rows took 19 ms, so
  performance argues for neither layout. That is worth saying plainly, because
  it removes the usual reason to denormalise and leaves only the size argument.

`off_product` is therefore excluded from the backup and from the plain export.
**Both read the same list**, `export.exportable_tables`, so the exclusion is one
entry -- but not in `INTERNAL_TABLES`, whose comment says "the application's
bookkeeping, not the user's data" and which holds only `schema_migration`. A
re-downloadable public catalogue is a third thing, so it gets a constant of its
own beside it.

One wrinkle, which is why this was read rather than assumed: the backup writes
with `EXPORT DATABASE ... (FORMAT PARQUET)`, which writes **every** table in the
database and cannot be told to skip one. The archive is then assembled from the
table list, so an excluded table is written to the staging directory and simply
never added. The cost is a temporary write of about 113 MB per backup, inside a
`TemporaryDirectory` that is removed either way. Accepted rather than rewriting
a well-tested path: it is disk, not network, and it is not what the user's sync
client uploads. Losing it costs the user one
re-import of a file they still have; losing their own products would cost them
data that exists nowhere else, and that distinction is the whole point of the
split.

### The importer takes a local path, and cannot be given a URL

`read_parquet` accepts an `https://` or `hf://` URL as readily as a path, and
DuckDB will install `httpfs` from the internet to serve one. That is an outbound
connection through neither `http.py` nor the offline guard.

Two defences, because one of them is a check somebody could forget:

1. `db.py` turns `autoinstall_known_extensions` and `autoload_known_extensions`
   off on every connection and cursor, so a URL is **unreachable**, not merely
   refused. Measured: the unguarded connection spent 0.97 s on an HTTP HEAD
   against a closed port; the guarded one answers in 0.00 s naming the missing
   extension. This landed before this ADR, because it is not specific to the
   importer.
2. The importer resolves the path in Python, requires an existing file, and
   binds it as a parameter. Not string interpolation: a path is user input and
   this one reaches SQL.

**The import works in offline mode**, and must, because that is the mode it
exists for. A file on disk is not a network resource.

### The acceptance rule is the one already written, expressed twice

`off_client.figures_from` and `_plausible` decide what a product must carry:
energy and all three macronutrients, each a number, energy under
`MAX_KCAL_100G` and each macronutrient under `MAX_GRAMS_100G`. A dump of five
million rows cannot pass through Python row by row, so the importer re-expresses
that rule as set-based SQL with the two limits **bound as parameters from the
same constants**.

Two implementations of one rule is a thing to be nervous about, so it is tested
as one: the same rows go through both paths and the accept/reject decision must
match, and the slice's own figures must reconcile — **2 830 accepted of 3 000**,
which is 2 858 carrying all four nutrients, less the 25 implausible among them,
less 3 more that carry four figures and no readable name.

The slice is Open Food Facts data under the ODbL, and the brief keeps food
databases out of the repository, so it is **never committed**. The equivalence
test runs on a synthetic fixture built with the dump's measured column types;
the reconciliation against the real slice is a test that runs where the slice
has been saved locally and is skipped, saying so, where it has not.

An earlier draft of this ADR said 2 858 accepted "with 7 and 22 refused", and
both halves were wrong: 2 858 is how many rows carry the four nutrients, before
plausibility and the name are looked at, and 7 + 22 counts four rows twice,
because four of them break both ceilings at once. The figures above were
re-derived with ``figures_from`` itself as the oracle over the slice, which is
the only way the two numbers can be made to reconcile at all. The same draft
said 36 rows lack kcal; no reading of the slice gives 36, and the row above now
holds what was counted.

### What is read, and what is ignored

- **`code`**, matched against a fetched product by a canonical form rather than
  by equality, because the two spell the same barcode differently. Measured in
  the slice: every code is zero-padded to 8 or 13 characters (380 of 3 000 to
  8, 2 620 to 13), while ADR 0017 decided that a lookup stores **the barcode the
  user typed** -- which for a UPC-A packet is 12 characters with no padding. So
  the dump's `0737628064502` and the lookup's `737628064502` are one product
  under two keys.

  The canonical form is the digits **left-padded to 14**, which is how GS1 makes
  GTIN-8, GTIN-12 and GTIN-13 comparable. `off_product` is keyed on it -- by
  the importer rather than by a constraint, as below -- while `food_item.ean` is
  left exactly as 0017 decided, because changing what a user's own row holds to
  serve a catalogue would be the wrong way round. What changes instead is the
  comparison: a barcode lookup in `food_item` matches on the canonical form, so
  a product chosen from the catalogue under `0737628064502` and the same packet
  scanned later as `737628064502` are one row, not two the unique index cannot
  tell apart.
- **`product_name`**, preferring the UI language's entry, then `'main'`, then
  the first non-empty one. A row with no usable name is refused: a product
  nobody can read is not a product.
- **`brands`**, which in the dump is a plain string.
- **`nutriments`**, read by `name`, taking the **`100g`** field and ignoring
  `nutrition_data_per` entirely, because that field is already per 100 g when
  the column says `serving`.
- Everything else of the 111 columns.

`schema_version` varies **inside one file**, so the importer validates that the
columns and struct fields it needs are present before any INSERT, and reports a
declared error code rather than letting a binder exception reach the user.

### The table, and what the importer guarantees

- **`off_product` has no primary key.** The measurement above prices one at
  211 MB of disk for a fifth of a millisecond per lookup. One row per barcode is
  therefore the importer's job, and a test holds it to that.
- **The canonical barcode is the code's digits with leading zeros removed, then
  left-padded to 14.** A code that is not all digits, is all zeros, or is longer
  than 14 digits once its leading zeros are gone is refused with a reason of its
  own: DuckDB's `lpad` **truncates** a longer string to the width asked for
  (`lpad('123456789012345', 14, '0')` answers `12345678901234`), so padding
  without that check would fold two products into one key without a word. Every
  code in the slice was 8 or 13 digits, so this refuses nothing that was
  measured; it is there for the rest of the file, which was not.
- **The same barcode twice in one file keeps the row nearer the end of the
  file.** A second import keeps every product the first one had and the second
  does not, and replaces the ones both have.
- **An import is one transaction.** It is read in slices of the file by row
  number -- DuckDB skips the row groups outside each slice, measured at 6 of
  2 442 read for a slice of 10 000 rows -- so progress can be reported between
  them, but nothing is committed until the last one. A failed or cancelled
  import leaves the catalogue exactly as it was.
- **A figure is read as the shortest decimal that its 32-bit value stands for.**
  `nutriments` stores `FLOAT`, and 6.8 g read straight into a `DOUBLE` becomes
  6.800000190734863 -- the very noise ADR 0017 keeps out of `food_item` when it
  refuses the search index's figures. Both the import and the test's reference
  path convert through text, which gives 6.8.
- **A name is readable when something is left after stripping whitespace, and
  whitespace means exactly what Python's `str.strip()` strips**, spelled out as
  a character class in the SQL, because `trim()` removes only spaces and the
  reference path is Python.
- **Not-a-number and infinity are missing, not implausible**, as `_number`
  already treats them, so the two paths agree on the reason as well as on the
  verdict.

## Consequences

- **A new table and therefore a migration**, plus a change to the backup and
  export table lists and to the documents that enumerate what a backup holds.
- **A restore empties `off_product`**, because it is not in the backup and a
  restore replaces the whole database. The restore dialog, which already shows
  what the file contains before the user confirms, says so: the catalogue is
  gone and the dump has to be imported again. It is the one thing in the
  database a restore loses, and the user still has the file it came from.
- **A re-import is a refresh, not a duplicate.** The same barcode twice in one
  file keeps one row; a second import over the first updates it. A row the user
  edited in `food_item` is untouched, because it is not in this table at all —
  which is the split paying for itself.
- **The user guide gains an offline chapter section** saying where to get a
  dump, that it is optional, that it is not in the backup, and roughly what it
  costs on disk.
- **The dump is not shipped and never will be.** It is 7.88 GB, it is ODbL, and
  hard constraint 8 and the brief's "no shipping a food database in the
  repository" both already say so.
- **An import reads about 543 MB, not 7.88 GB.** The file has 4 862 row groups
  and Parquet is columnar, so reading four columns of 111 costs 7.3% of it --
  `environmental_score_data` alone is 3 941 MB and is never touched. Still long
  enough to need the progress stream rather than a request that appears to hang,
  but an order of magnitude cheaper than the file size suggests.

## Alternatives considered

- **Everything in `food_item`, with a `source` of `off`.** One table, one search
  path, no copy step. Rejected on the three measurements above: a backup is not
  the place for a public catalogue.
- **Importing a filtered subset — one country, one language.** Smaller, and
  wrong for the user it is aimed at: a Polish shopper buys German chocolate.
  The all-four rule already removes 5.7%, which is a rule about usefulness
  rather than about taste.
- **Reading the Parquet file in place on every search, importing nothing.**
  Tempting — DuckDB can query a local Parquet directly, and the columnar read
  makes it cheaper than it sounds: a name search touches `product_name`, 107 MB.
  Rejected anyway, for two reasons that are not about speed. Parquet has no
  index, so that 107 MB is read *per search* rather than once; and the file would
  have to stay where the user left it for ever, which turns a 7.88 GB download
  into a permanent dependency of the nutrition screen. An import is a one-time
  cost the user can then delete the file after.
- **Importing from a URL with a confirmation.** Rejected: it puts an outbound
  connection outside `http.py`, which is the one rule the architecture is built
  on, and the user has to download the file anyway.
