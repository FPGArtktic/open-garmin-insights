# Exporting everything to CSV or JSON

Your data is yours, and it should never be stuck inside this application. This
chapter is about the plain export: one file you can open in a spreadsheet, or
read with a script, holding everything the application knows about you.

> **This is not a backup.** You cannot put the data back from these files. If
> what you want is to be able to restore — after a new computer, or a mistake —
> you want a [backup](backup.md) instead.

## What you get

One **ZIP file**. A ZIP is a single file that holds several files inside it;
Windows and Linux can both open one by double-clicking, and nothing extra needs
installing.

Inside it there is one file per table — one for your activities, one for your
laps, one for your meals, and so on — plus a `README.txt` that lists what is
there and what every number means.

The product catalogue, if you imported one, is not included. It is a public
database you can download again from Open Food Facts, not your own data.

You choose the format:

| Format | Open it with | Good for |
|---|---|---|
| **CSV** | a spreadsheet, such as Excel or LibreOffice Calc | looking at the numbers yourself |
| **JSON** | a program or a script | feeding your data into something else |

If you are not sure, choose CSV.

## Before you do this: the file is not protected

**The file is not encrypted.** That is not an oversight. The whole point of CSV
and JSON is that any program can open them, and a file any program can open is
also a file any *person* can read. There is no password on it, and the
application does not offer one.

What is in it:

- Everything in the database, in readable form.
- **Your exact GPS positions** — including the ones where your activities start
  and finish, which for most people is their own front door.

Once the file is written, it is an ordinary file of yours. Where you keep it, who
you send it to, and what your cloud storage does with it are up to you, and the
application cannot help with any of those.

The application asks you to confirm this before it writes anything, and the same
warning is written inside the ZIP, so it travels with the file if you send it on.

## Step by step

1. Open the **Data** screen from the list on the left.
   *You see the list of tables and how many rows each one holds.*
2. Under **Format**, choose **CSV** or **JSON**.
   *The choice is remembered only for this export; nothing is written yet.*
3. Leave **What to export** set to **Everything**.
   *To export one table on its own, pick it here instead. The warning is the
   same: one table of GPS positions is still GPS positions.*
4. Press **Export everything…**.
   *A window opens and tells you what the file will contain. Nothing has been
   written yet, and pressing Escape or **Cancel** writes nothing at all.*
5. Read it, then press **Write the file**.
   *The window closes and the screen tells you the name of the file it wrote.*
6. The file is in the folder the screen names, inside an `exports` folder under
   `open-garmin-insights` in your Documents folder.
   *The screen prints the full path. It is worth reading rather than guessing:
   the Documents folder has a different name in a Polish Windows, and on Windows
   it is often moved into OneDrive without you ever choosing that.*
7. To see the file, press **Open folder** beside that path. The folder opens in
   your computer's own file manager -- Explorer on Windows.

## Opening the CSV files in a spreadsheet

Double-clicking a `.csv` file usually works. Two things are worth knowing.

**Polish characters.** Each `.csv` begins with a few invisible bytes that tell
Excel the file is in UTF-8. Without them Excel on Windows turns `Śniadanie` into
`Åšniadanie`. They are there on purpose, so the files open correctly by
double-clicking.

**The decimal point.** Numbers in these files use a full stop — `250.5`, not
`250,5` — because that is what the interchange formats expect. A spreadsheet set
to Polish may read `250.5` as a date or as text. If that happens, use the
spreadsheet's **import** command instead of double-clicking, and tell it the
decimal separator is a full stop. The interface itself still shows a decimal
comma in Polish; this applies only to the exported files.

## Reading the JSON files with a script

Each `.json` file is an array of objects, one per row, with the column names as
keys. There is one exception: `activity_record.jsonl` is written with **one
object per line** instead, because that table can hold hundreds of thousands of
rows and a single array would have to be read whole before anything could be
taken from it. Read it a line at a time.

The `.json` files have **no** invisible bytes at the start, unlike the `.csv`
files: they break strict JSON readers.

## What the numbers mean

Every measurement in the files is in the units the watch records: **metres,
seconds, kilograms, degrees Celsius**, with the unit in the column name —
`distance_m`, `duration_s`, `kcal_100g`. This does not change when you switch
the interface to imperial units: miles and pounds are how the application shows
numbers to you, not how it stores them.

`README.txt` inside the ZIP lists the unit behind every numeric column, so you
need not guess.

## Questions you may have

**Can I export just one activity?** Not today. The export works a table at a
time.

**Will exporting change anything?** No. It only reads.

**Can I import these files back?** No, and the application will not offer to.
These formats lose information — they cannot tell an empty text from a missing
value, and they carry nothing to check the file against — so putting them back
would quietly give you a database that is subtly different from the one you
exported. Restoring is what a [backup](backup.md) is for.

**Where did the file go?** The Data screen shows the folder, and the folder is
the same one every time. **Open folder** beside it opens it for you.
