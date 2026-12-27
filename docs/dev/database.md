# Database

One DuckDB file holds everything the application knows. One process owns it, one
module reaches it, and the schema is moved forward only by migrations that are
never edited once committed.

Describes: `src/open_garmin_insights/db.py`, `src/open_garmin_insights/migrations/`,
`src/open_garmin_insights/backup.py`, `src/open_garmin_insights/crypto.py`,
`src/open_garmin_insights/garmin/sync.py` (its use of `sync_state`).

## Where the file lives

`<data>/open-garmin-insights.duckdb`, where `<data>` is the per-user application
data directory from `platformdirs` (the local, non-roaming variant on Windows).
`OGI_DATA_DIR` overrides it, which is how the test suite keeps away from real
data. The file is never placed under Documents and never inside a folder a cloud
client synchronises: a sync client can upload it mid-write or lock it.

Backups are the opposite case: they are *meant* to be findable, so they default
to `<documents>/open-garmin-insights/backups/`. On Windows that folder is often
redirected into OneDrive without the user choosing it, which means the default
target is already a cloud folder on a typical machine.

So the application works out, on a best-effort basis, whether a folder is inside
a synchronised location — OneDrive's environment variables, Dropbox's own
`info.json`, and the known Google Drive, Nextcloud and Syncthing folder names.
How it decides is [below](#deciding-that-a-folder-is-one-a-sync-client-mirrors).
If the backup folder is one, a password stops being optional and the screen is
told which service was found and why. *The two-file rotation is written but
nothing turns it yet, so that half of "cloud target" is not in use.*

This is a guess from a path, and **what a wrong guess costs is not the same in
both places**. A backup folder wrongly detected costs a password the user did
not strictly need, which is why the detection is allowed to lean towards yes. A
*data* folder wrongly detected costs the whole application: it refuses to start.
Nothing overrides that — the recourse is to point `OGI_DATA_DIR` somewhere else
— so it is worth knowing that the default data directory cannot trip a folder-name
guess, because it is never directly under the home directory. Only a user who set
`OGI_DATA_DIR` themselves can land there, and they can unset it.

## One connection, one cursor per thread

DuckDB allows a single read-write process, so `db.py` owns one connection for the
lifetime of the application and hands out a cursor per thread. Every cursor is
pinned to UTC on creation:

```sql
SET TimeZone = 'UTC';
SET autoinstall_known_extensions = false;
SET autoload_known_extensions = false;
```

The first line is not decoration. **A DuckDB cursor does not inherit the
connection's time zone**, so without it `now()` and every `TIMESTAMPTZ`
comparison render in whatever zone the session happened to start with, and two
threads disagree. This was measured, not assumed.

The other two close a hole in hard constraint 5. DuckDB loads an extension by
itself when a query needs one, installing it from the extension repository
first, so `read_parquet('https://...')` would fetch `httpfs` and then the file
-- around `http.py`, which is supposed to be the only way out of this process,
and therefore around offline mode. Measured against a closed port, the
unguarded connection spent 0.97 s on an HTTP HEAD; with these two it answers in
0.00 s with `requires the extension httpfs to be loaded`, having opened no
socket.

Nothing is lost by it. `core_functions`, `icu`, `json` and `parquet` are all
STATICALLY_LINKED in the wheel's DuckDB, and they cover every query this
application makes, the backup and both export formats included.
**`enable_external_access` stays on**: it governs local files as well, so
turning it off would break the backup, the plain export and the Parquet import.

A dump importer therefore takes a **local path**, checked in Python before any
SQL reaches DuckDB. A URL is not merely refused, it is unreachable.

Writes take a lock held by `db.py`. Readers do not block.

## Migrations

Files in `src/open_garmin_insights/migrations/`, named `NNNN_description.sql`,
applied in order and recorded in `schema_migration`. They are loaded with
`importlib.resources`, so they are found the same way inside a wheel and inside
a one-file executable.

Rules:

- **An applied migration is never edited.** Correct it with a new one.
- `SCHEMA_VERSION` in `src/open_garmin_insights/__init__.py` is the version this
  build expects. A database from a newer version is refused rather than guessed
  at.
- **Before a migration that changes an existing schema, a backup is written
  first**, named `-before-migration-<version>` for the version it was taken at.
  Three conditions, each deliberate: nothing pending means nothing written, so a
  folder does not fill with copies of a database nobody changed; a database at
  version 0 is brand new, so there is nothing to lose and the first start does
  not put a file in the user's documents folder; and **a backup that cannot be
  written refuses the migration**, because a migration cannot be undone and
  going ahead without the undo is the one case this exists to prevent. The
  refusal leaves the database at its old version, which an older build still
  opens, and `main()` reports it and exits 2 rather than raising a traceback at
  a user who, on Windows, has no console to read one in.

  `db.initialise()` takes the settings that turn this on. The argument is
  optional and a test or script opening a throwaway database leaves it out: it
  has nothing to protect, and writing a backup for one would put a file in a
  real documents folder for no reason.

## The two files in a synchronised folder

`rotate_cloud_backup()` keeps exactly `open-garmin-insights-latest.ogibackup`
and `open-garmin-insights-last-week.ogibackup`, overwritten in place, so a sync
client mirrors two files rather than one per night. The procedure is
[ADR 0012](../adr/0012-the-backup-file.md); this is what the code does.

1. Write the new backup under a name of its own in the same folder.
2. **Verify it** — reopen, decrypt, check every manifest checksum.
3. Only then promote: if `last-week` is missing, or `latest` is at least seven
   days newer **than `last-week`**, rename `latest` to `last-week`.
4. Rename the new file to `latest`.

Three things are easy to get wrong here and are therefore spelled out:

- **The seven days are between the two files**, not between the new backup and
  either of them. With a daily backup that makes `last-week` one day old just
  after a promotion and eight just before the next.
- **A missing `last-week` promotes.** The second backup ever written already
  gives the user two files instead of one.
- **Promotion reads the creation time out of each file's own header.** A sync
  client rewrites modification times when it downloads, so a `last-week` that
  arrived from another computer this morning would look newer than the `latest`
  beside it.

A password is required, not optional: a folder whose contents leave the computer
holds an encrypted backup or none. **Nothing calls the rotation yet** — the
schedule that would turn it is not written. The detection below is.

## Deciding that a folder is one a sync client mirrors

`src/open_garmin_insights/cloud.py`. No client offers an interface for asking, so
this is three signals, strongest first, and `synchronised_folder()` returns the
first that matches along with the evidence for it:

1. **An environment variable the client set.** `OneDrive`,
   `OneDriveConsumer`, `OneDriveCommercial`. OneDrive's own installer writes
   these, so this is not a guess — but it is absent whenever the application does
   not inherit the session's environment.
2. **A file the client wrote.** Dropbox publishes `~/.dropbox/info.json` for
   exactly this purpose, so the folder can be anywhere and can be renamed. An
   unreadable or half-written `info.json` is skipped, never fatal.
3. **A folder name directly under the home directory**, matched
   case-insensitively: OneDrive, Dropbox, Nextcloud, ownCloud, Google Drive,
   pCloud, MEGA, Yandex.Disk, Syncthing's `Sync`. A name is a guess, and this is
   where a wrong one comes from.

Two details that decide whether it works at all:

- **A name matches exactly, or with a `" - "` suffix.** `OneDrive - Contoso` is
  what a work account produces, so an exact match alone would miss every business
  user. `Dropbox-old` is deliberately *not* a match: a substring test would make
  the detection always true and therefore useless.
- **Both paths are resolved before comparing**, so a symlink that points into a
  synchronised folder counts as being inside it.

**The largest known miss is Google Drive on Windows.** Drive for desktop defaults
to *streaming* mode, which mounts a virtual drive letter rather than a folder under
the home directory, so no folder name is anywhere near it; only its *mirroring*
mode produces a folder, and the user picks where that goes. Telling a virtual drive
from a real one needs the Windows volume API and cannot be tested on this project's
machines, so it is not attempted. **pCloud Drive mounts a letter too** — `P:` by
default, and its own help says the letter cannot be chosen — so it is missed the same
way, and its `pclouddrive` entry above only catches an installation that does not.
**MEGA is not in that group**: its desktop client syncs folders, the default being
`MEGA` under the user profile, which the name list does catch. The user guide names
Google Drive and pCloud rather than implying the detection is complete.

**The bias is towards saying yes, deliberately.** A false positive costs the user
a password they did not strictly need. A false negative puts an unencrypted copy
of every GPS position they own, among them the ones at their front door, into a
folder that uploads it, without asking. The two mistakes are not the same size.

Two things act on the answer:

- **The live database refuses to run from one.** DuckDB's file has a single
  writer and a sync client is a second: it can upload the file mid-write or hold
  a lock on it. `main()` checks the data directory before opening anything and
  exits 2 with a message naming the service, the evidence and the folder. It
  refuses rather than warns, because a warning is read once and the cost lands
  weeks later on the only copy of the data. The message reaches the log file as
  well as the console, since the Windows build has no console window.
- **An unencrypted backup into one is refused** with `cloud_needs_password`. The
  folder stays usable; only the unencrypted write stops being possible.
- **A copy the application takes by itself moves instead of being refused.**

### Where an automatic copy lands

`automatic_copy_target()` in `backup.py`. The copy taken before a restore and the
copy taken before a migration do not pass through `POST /api/backup`, so the
refusal above does not reach them — and refusing *them* is not an option: the
migration copy is written at start-up with nobody present to type a password, so
a refusal would lock the user out of their own application.

So the target moves rather than the write failing:

| Copy would be | Folder is | Lands in |
|---|---|---|
| encrypted | anything | the backup folder |
| unencrypted | ordinary | the backup folder |
| unencrypted | synchronised | `<data>/backups/` |

The data directory is the fallback for one reason: `main()` refuses to start when
*it* is mirrored, so it is the one folder the application knows is not. It also
suits what this is — an undo, not an archive.

The restore copy's password is decided inside `restore_backup()`, where
`inherited` is worked out, so the relocation is decided there too; an endpoint
cannot know whether the copy will be encrypted before that. `POST
/api/backup/restore` then reports `safety_backup_directory`, **but only when it
differs from the backup folder**, because repeating the folder already on screen
is noise and noise is what hides the one case that matters.

If both folders look synchronised the copy is written to the preferred one anyway
and a warning is logged. That is unreachable through `main()`, and an undo the
user cannot find is worse than one that is uploaded.

**Moving the file is only half of it.** A copy written where the application will
not then look for it is not a backup but a dead end, and the file in question is
the undo for a restore — the worst one to mislay. So `_folders()` in
`backup_folders()` in `backup.py` is an allow-list of **exactly two** folders, this
fallback second, `api/backup.py` resolves every request against it, and `GET
/api/backup` lists both with a per-file `directory` that a request can give back as
`elsewhere`. Everything
that names a backup — inspect, restore — finds it in either. An uploaded backup is
routed into the second folder for the same reason the automatic copies are, which
is also why it has to be listed from there. The one edge worth knowing: if the
backup folder stops looking synchronised, the second folder drops out of the list
and files already relocated into it stop being visible to the screen. They are
still on disk, under `<data>/backups/`, but **nothing on screen points at them**:
`data_dir` is served in `/api/meta` and no component renders it, and the two places
that do name that folder — `backups-elsewhere` under the table and
`backup-safety-elsewhere` after a restore — are exactly the ones that disappear.

### Which backups this computer has already seen

`backup-seen.json` under the data directory, holding two separate things:

| Field | What it records |
| --- | --- |
| `dismissed_through` | The creation time of the newest backup the user has dismissed or restored. Forward-only. Covers that backup **and everything older**, because the name of a rotated cloud file is reused and dismissing a name would say nothing about the next file to carry it. |
| `written` | The creation times of the backups this installation wrote, newest first, pruned to those past `dismissed_through` and capped at `WRITTEN_REMEMBERED`. |

`written` has **three readers**, and the second two are why it is a list rather
than a mark: the offer skips the backups we wrote, the schedule reads the newest
of them as "when this computer last backed up", and keep-last-N deletes only
files that appear in it. A glob over the folder would serve none of the three —
it cannot tell our scheduled copy from the undo written before a restore, or from
a backup a sync client brought from another computer.

**Two fields rather than one watermark, and that distinction is the whole point.**
The first version held a single "seen through" timestamp advanced by both. Measured
before it was committed: a backup that had arrived from another computer an hour
earlier, and had never been dismissed, stopped being offered the moment this computer
wrote a backup of its own — including the safety copy a migration writes without being
asked. The user guide tells a user meeting a backup from a newer build to update and
come back; the update's own migration would have silenced it. Remembering **which
backups were written here**, rather than a line under everything older, is what makes
that impossible.

Three choices in it are load-bearing:

- **It is not in the database.** A restore replaces every row, so a marker kept
  there would arrive from whichever computer wrote the backup and would then
  describe that machine's history. The marker belongs to the installation, not to
  the data.
- **`write_backup` updates it, not the callers.** Four writers put backups in these
  folders, and a copy this application made is by definition one it has seen. Doing
  it per writer means the fifth one forgets and the user is offered their own backup
  as though it had come from elsewhere.
- **Failing to write it is not fatal.** The cost is an offer dismissed twice. The
  cost of the alternative is refusing to write a backup because a marker could not
  be updated.

`backup_from_elsewhere()` searches **only the configured folder** — the fallback
holds nothing but what this application put there — and walks it **newest first,
past the files this installation wrote**, rather than looking at the newest file
alone: a backup written here a minute ago sits on top of one that arrived yesterday,
and the one underneath is the one worth mentioning. Each file's age comes from its
own header, never from the file system, and for an encrypted backup that header is
the plaintext one, read without a password. A sync client rewrites a file's
modification time when it downloads it, so a backup made last month and pulled down
this morning is the newest file on disk and the oldest by its own account.

**The folder two computers share is mirrored, so what actually arrives is encrypted**
— an unencrypted backup is refused there. The start-up check therefore has no
password and must not need one, which is why the creation time and the schema version
live in the plaintext header.

**What this answers is "the folder holds a backup this computer did not write", which
is not "a backup newer than this computer's data".** A database changed since the last
backup here would still be offered a replacement. That is deliberate: tracking data
changes would mean a stamp every future write path has to remember to bump, and one
forgotten path turns a prompt into silence. So the offer is worded for what it knows,
the summary names the row counts before anything happens, and a restore writes its own
undo first.

The answer is computed at start-up and held in application state, because `/api/meta`
is on the path to the first paint of every screen and must not scan a folder. It is
**recomputed, not cleared**, after a restore and after a dismissal: a folder can hold
more than one backup from elsewhere, and clearing would swallow the next one.

## What a backup file is

Written and checked by `src/open_garmin_insights/backup.py`. The format is
[ADR 0012](../adr/0012-the-backup-file.md); this is what the code does.

A `.ogibackup` is a ZIP holding exactly three kinds of thing:

| Member | What it is |
|---|---|
| `manifest.json` | format name and version, application version, schema version, creation time, a row count per table, and a SHA-256 for every other member |
| `settings.json` | the non-secret settings, as `Settings.to_json_dict()` writes them |
| `tables/<name>.parquet` | one file per table, from DuckDB's own `EXPORT DATABASE ... (FORMAT PARQUET)` |

Three things about that list are decisions, not accidents:

- **The migration log is the one table a backup does not carry.** Restoring
  applies the migrations itself, which writes `schema_migration` as it goes, so
  shipping those rows would collide on the primary key. The schema version is in
  the manifest instead, which is what a restore reads.
- **No SQL is shipped.** DuckDB's export also writes `schema.sql` and
  `load.sql`, and `load.sql` spells out the absolute path of every Parquet file
  on the machine that wrote it. Both are dropped: the archive would carry a local
  path for no reason, and SQL that arrived inside an uploaded file is never
  executed here.
- **The table list comes from the database, not from a list in the code**, so a
  migration that adds a table cannot quietly leave it out of the backup. Leaving
  one out takes an entry in `export.INTERNAL_TABLES` (the migration log) or
  `export.CATALOGUE_TABLES` (the Open Food Facts catalogue, below), and both the
  backup and the plain export read the same `exportable_tables()`. The backup
  reads it through `backed_up_tables()`, which adds the one table the plain
  export leaves out on its own account: `privacy_key` (`export.KEY_TABLES`,
  below).

The Parquet files and the row counts in the manifest come from one transaction,
so every figure describes the same snapshot.

### What verification proves, and what it does not

`verify_backup()` checks three things: every file the manifest names is present
with the right SHA-256; the archive holds nothing the manifest does not name, so
a file cannot travel inside a verified archive unexamined; and no member name
escapes the archive.

It does **not** prove the archive's own bytes are untouched. The manifest covers
the files inside, not the ZIP structure around them, so a byte changed in the
central directory's trailing fields can leave every member intact and
verification passing. An encrypted backup is tamper-evident as a whole, because
the cipher authenticates the byte stream; a plain one is checked file by file,
which is what it can honestly offer.

A flipped bit inside a member does not come back as a different hash either —
the decompressor fails first — so that failure is reported as
`checksum_mismatch` too. Either way the file in the archive is not the file that
was written, which is what the caller needs to know.

### Restoring, step by step

`restore_backup()` does this and in this order, because every step is there
because the one before it can fail:

1. **Verify the archive**, every checksum, before anything is touched. A
   damaged backup therefore costs the user nothing at all.
2. **Back up the database that is about to be destroyed**, into the backup
   folder. A restore from a file that turns out to be the wrong one is
   otherwise irreversible.
3. **Unpack the Parquet files** into a staging area under the data directory,
   by the names the manifest gives, each checked for a path that would escape
   the archive and for being a plain identifier.
4. **Build a new database file**: migrate it to the backup's *own* schema
   version and no further, load every table inside one transaction, advance the
   sequences, and only then migrate forward to this build's version.
5. **Swap the file in.**

Two details of the loading are load-bearing:

- **Tables are loaded by column name, never by `SELECT *`.** A backup written
  before a column existed has fewer columns than the table does, and positional
  loading would either fail outright or put values in the wrong columns. A
  column in the backup that this schema does not have is refused as
  `column_mismatch` rather than dropped.
- **The row count is checked against the manifest after each table.** A load
  that silently put back a different number of rows would otherwise be
  indistinguishable from one that worked.

### The swap happens inside the `Database` object

`Database.replace_file()` closes the connection, renames the new file over the
old one and reopens — keeping the same object. That matters because
`create_mcp_server()` was handed this instance when the process started and
holds it for the life of the process: a restore that produced a *different*
`Database` would leave the MCP tools answering from a closed one.

A cursor dies with the connection it came from, which is measured, so closing
invalidates every thread's cursor at once and the thread-local is replaced so no
thread can keep one. Reads do not take the write lock, so a query already in
flight during a swap fails with a closed connection rather than quietly reading
a file that is no longer there. For a single-user application performing a
restore it has just confirmed, that is the right trade; the alternative is a
quiesce protocol around every read in the application.

### Encrypted or not, the name is the same

Whether a backup is encrypted is read from the **magic bytes at the front of the
file**, never from its name. Both kinds carry `.ogibackup`, because encryption is
offered per file and a name can be changed by anybody, which would make it a lie.
`looks_encrypted()` answers the question in six bytes.

What follows from that:

- `read_manifest()` and `verify_backup()` take an optional password and refuse
  with `password_required` when the file needs one.
- `backup_created_at()` works on either kind **without** a password, because an
  encrypted backup carries its creation time in the plaintext header. That is
  what lets a cloud folder be rotated by an application holding no password.
- Restoring an encrypted backup encrypts the safety copy it takes first, with
  the same password, unless told otherwise. Writing a plaintext copy of a
  database the user chose to encrypt — into the folder their sync client watches
  — would undo that choice without mentioning it.

How a backup is encrypted is [ADR 0011](../adr/0011-backup-encryption.md), and
`crypto.py` implements that and nothing else.

### Which backup is the newest

`backups_in()` sorts a folder's backups by the creation time each file carries —
from the manifest, or for an encrypted file from its plaintext header — never by the
file's modification time; `newest_backup_in()` is the first of that list. A sync client rewrites modification times when it
downloads, so a copy that arrived from another computer this morning would
otherwise look like the newest backup there is.

## Restoring replaces everything

A restore is the one operation that destroys data on purpose, and for a
single-user application the data it destroys exists nowhere else. The procedure
is therefore fixed. `restore_backup()` implements the first four points; the
fifth, offering a newer backup found on start, is not built.

- **Validate before touching anything**: the manifest and the per-file
  checksums first — `verify_backup()`, which is built — then show a summary — the backup's date and its row counts —
  and require an explicit confirmation. The summary is what lets a user notice
  they are about to restore the wrong file.
- **Write an automatic backup first**, as before a migration, but of the
  database that is about to be replaced. Without it a restore from a file that
  turns out to be wrong is irreversible.
- **Restore into a fresh database file inside a transaction**, and replace the
  live file only once it has succeeded. A restore that writes over the live
  database in place leaves nothing at all behind when it fails halfway: not the
  new data and not the old.
- **Advance every sequence afterwards.** Seven tables take their primary key
  from a DuckDB sequence and a fresh file starts each one at 1, so without this
  the first insert after a restore asks for a key a restored row already holds.
  See [the pitfalls](../ai/PITFALLS.md) for what DuckDB does and does not allow
  here.
- **A newer backup found in the backup folder on start is only ever offered,
  never applied.** Two computers sharing a cloud folder is last-backup-wins, so
  restoring without being asked would silently discard whatever was logged on
  this computer since the other one wrote its backup.
- A backup from an older schema version is loaded and then migrated forward. One
  from a newer version is refused with a clear message rather than guessed at.
- **The catalogue does not come back.** `off_product` is not in any backup, and a
  restore replaces the whole file, so after a restore it is empty and the user
  imports the dump again. It is the one table a restore loses, by decision.

What a backup file holds, and how a cloud folder is rotated, is
[ADR 0012](../adr/0012-the-backup-file.md); the plain CSV and JSON export, which
is a dump and never a restore path, is
[ADR 0013](../adr/0013-the-plain-export.md); how a backup is encrypted is
[ADR 0011](../adr/0011-backup-encryption.md).

## Conventions

- `DATE` for a day, `TIMESTAMPTZ` in UTC for an instant. The user's time zone is
  a setting, applied for display and for deciding which day an activity belongs
  to; it is never stored inside the timestamp.
- Units are in the column name: `distance_m`, `duration_s`, `kcal`, `kg`.
- Writes are idempotent, with `INSERT ... ON CONFLICT DO UPDATE`, so a re-sync or
  a re-upload changes nothing.
- `food_log` stores the computed energy and macronutrients at write time. Editing
  a product later must not silently rewrite history.
- `weight` is keyed on `(day, source)` and can hold **more than one row per
  day**, because a sync and the user writing by hand are two sources and neither
  may overwrite the other. Which row a day *is* is decided when it is read, never
  by deleting the loser: see `analytics/weight.py` for the one place that
  decision is written down, and [api.md](api.md#body-weight) for what the reader
  does with the rest.
- `daily_summary`, `sleep` and `hrv` are keyed on `day` alone, with `source`
  beside it. Garmin sync is the only thing that writes them, so one row per day
  is all there is; a second source would need a migration that widens the key,
  exactly as `weight` has it, and not a second meaning for the same row.

## No foreign keys

There are none, deliberately, and this is the one surprise in the schema. DuckDB
rewrites an `UPDATE` of a row referenced by a foreign key as a delete followed by
an insert, and then refuses it. That breaks ordinary upserts: updating an
activity that has laps, renaming a product that appears in the diary, reordering
a meal slot. All three were reproduced failing with the constraints and passing
without them.

Referential integrity is therefore enforced in the code that writes, and the
reasoning is in [ADR 0003](../adr/0003-no-foreign-keys-in-duckdb.md).

One consequence is load-bearing rather than merely tolerated. Deleting a recipe
leaves `food_log.recipe_id` pointing at a row that is gone, and that is the
intended behaviour: the entry copied the recipe's name and its figures when the
food was eaten, so it is still readable and still correct about that day, and
`CHECK (estimated OR food_item_id IS NOT NULL OR recipe_id IS NOT NULL)` would
refuse the row if the id were cleared. A later attempt to change that entry's
portion is what reports the recipe is missing, with a code of its own.

## A recipe keeps no figures

`recipe` stores a name, a portion count, an optional **finished** weight and a
note; `recipe_ingredient` stores a product and a weight per row. Neither holds an
energy or a macronutrient, because those are recomputed from the ingredients'
`food_item` rows on every read -- so correcting a product corrects every recipe
that uses it, which is the whole reason to keep a recipe rather than a copy of
its numbers.

`total_weight_g` is what the dish weighed when it came out of the pot, which is
**not** the sum of the ingredients: water leaves a bake and is taken up by rice.
It is therefore what a per-100 g figure is divided by whenever it is known, and
the sum of the ingredients' weights stands in only when it is not. The reasoning
and the refusal codes are in [the API's recipe section](api.md#recipes).

## A product fetched from Open Food Facts

`food_item.source` is `off` or `manual`, and `off_updated_at` records when a
fetched row was written. Four rules decide what may be written with `source =
'off'`, and all four exist because of the three `NOT NULL DEFAULT 0`
macronutrient columns above them:

- **Energy comes from the service's `energy-kcal_100g` field and no other.**
  `energy_100g` is kilojoules -- 539 against 2252 on one measured product -- so
  reading it would store a figure 4.18 times too large that still looks
  plausible.
- **Energy and all three macronutrients must be present.** A missing protein
  figure would be stored as zero grams by the column default, which is a number
  nobody measured. The product is refused instead.
- **A figure that cannot be true is refused**: above 900 kcal per 100 g (pure
  fat) or above 100 g of one macronutrient in 100 g. Measured over 3000 sampled
  rows of the published dump, 7 of the 2858 complete products broke the first
  bound and 22 broke the second, each traceable to a serving size the service
  could not parse.
- **The barcode asked for is the barcode stored**, not the one the service
  normalised it to, because `food_item_ean_idx` is what makes the next scan of
  the same packet free.

**A row already here is never refreshed.** Recipes recompute their figures from
`food_item` on every read, so rewriting a product would rewrite the energy of
every recipe holding it, and a figure the user corrected would be lost. A
`manual` row with the same barcode therefore wins over anything the service
says, and no request is made at all. Reasoning: [ADR 0017](../adr/0017-open-food-facts.md).

## The privacy key

`privacy_key` holds one row: 32 random bytes that decide how far, and which
way, the circle hidden round each end of a route is moved off it
([ADR 0030](../adr/0030-the-hidden-circle-is-shifted-by-a-secret.md)). It is
made with the database (`db.initialise` calls `Database.seed_privacy_key`) and
never replaced, because a new key would give the same front door a second,
unrelated middle.

- **It is in every backup**, so a restore keeps every route's hidden circle
  where it was. A backup from before migration 0005 has none; restoring it
  keeps the key already in use.
- **It is not in a plain export** (`export.KEY_TABLES`), and `query_sql` cannot
  name it (`query.HIDDEN_TABLES`, with an empty view in its place).
- **It is not a credential.** It opens nothing, and every file that holds it
  already holds every position it protects. Hard constraint 7 keeps secrets out
  of the database; the owner accepted the key as an exception on 2026-12-24
  (ADR 0030, decision 5).

## The Open Food Facts catalogue

`off_product` holds the products of an Open Food Facts dump the user imported
from a file on disk, for offline mode. It is a catalogue, not the user's data,
and three decisions follow from that. The reasoning and every measurement are in
[ADR 0018](../adr/0018-the-open-food-facts-dump.md).

- **Nothing refers to it.** Choosing a catalogue product copies it into
  `food_item`, as a barcode lookup does, and the diary refers to that row. A
  re-import can therefore rewrite the catalogue without touching a single entry
  or recipe, and a product the user corrected stays corrected.
- **It is not in a backup or a plain export** (`export.CATALOGUE_TABLES`), so a
  restore leaves it empty.
- **It has no primary key, and one row per barcode is the importer's job.**
  Measured on 4.6 M rows, a key on `barcode` made the file 325 MB instead of
  114 MB and the insert twice as slow, to make a lookup 0.29 ms instead of
  0.48 ms. The importer deduplicates every import, and a test holds it to that.

`barcode` is the code reduced to digits and left-padded to 14, which is how GS1
makes GTIN-8, GTIN-12 and GTIN-13 comparable: the dump writes `0737628064502`
where a person scanning the packet types `737628064502`. `code` keeps the dump's
own spelling.

**The file holds up to two catalogues.** An import replaces every row in one
transaction, and DuckDB reuses the freed blocks on the next import rather than
shrinking the file: three imports of the same 4.6 million synthetic rows left it
at 102, 203 and 102 MB. Removing the catalogue frees its blocks for reuse in the
same way. The real dump of 2026-12-23 left 3 339 600 products in a 187 MB file,
so a re-import can briefly need about twice that. The import runs in the background; see
[ADR 0019](../adr/0019-background-jobs-and-the-progress-stream.md).

## What Garmin sync keeps in `sync_state`

One row per stream -- `activities`, `daily_summary`, `sleep`, `hrv` -- and one
for the account, `account`. Written only by `garmin/sync.py`; the decision is
[ADR 0020](../adr/0020-garmin-connect-sync.md).

- **`last_synced_through`** is the newest day a stream has stored **for good**.
  It never passes yesterday, because today's figures are still changing, and it
  is written in the same transaction as that day's row, so a sync stopped by a
  cancel, a rate limit or a closed application resumes at the first day it had
  not committed. A later sync fetches the last three stored days again, to
  catch what the watch delivered late, then everything after them up to today.
- **The `account` row** says how the last run ended: `last_status` is `ok`,
  `cancelled`, `rate_limited`, `auth_rejected` or `unreachable`, with the code in
  `last_error_code`. After a rate limit `cursor` holds how many came in a row,
  which is what the backoff doubles on; every other status clears it. No row at
  all means the account has never run, and the schedule treats it as due.
- **A new sign-in and a logout delete the `account` row**, so a refused login no
  longer stops the schedule once the user has signed in again. The stream rows
  stay: what was stored is still stored.
- The tokens are **not** here, nor anywhere in the database. They are a file in
  the data folder, see [security.md](security.md).

## Sets and lengths: two hands writing one row

`activity_set` and `activity_length` ([ADR 0010](../adr/0010-sets-and-lengths.md),
migration 0004) are the only child tables whose rows the athlete also writes to.
Their columns split by whose they are:

- **The file's**: order, type, start, seconds, reps or strokes, `weight_kg`,
  `watch_category`, `swim_stroke`, `cadence_spm`, and the computed `swolf`.
  Written by `garmin/fit_import.py` and nothing else.
- **The athlete's**: `exercise_label`, `load_kg`, `excluded`, `edited_at`.
  Written by `analytics/sets_and_lengths.py` on a request from the athlete, and
  by nothing else; no MCP tool writes them.

The importer inserts these rows with `INSERT OR IGNORE` and never deletes them,
unlike laps, zones and records, which a re-import replaces. So a row already
stored keeps every column, the athlete's included, and a duplicate upload adds
only the rows that are missing. That is how an activity imported before
migration 0004 gets its sets: the same file, uploaded again.

- **`weight_kg` is the file's weight only when it is above zero.** FIT writes
  0.0 for "not entered", and every measured strength file did; stored as 0 it
  would make a volume of nothing lifted read as a measurement.
- **`watch_category` and `watch_category_subtype` are lists** (`VARCHAR[]`,
  `INTEGER[]`), kept as the file had them, gaps as `NULL` inside the list. They
  are the first list columns in the schema, so the sample rows that every
  backup and export test seeds include one with a gap in it.
- **`activity.pool_length_m`** is metres whatever the pool was built in, beside
  `pool_length_unit` (`metric` or `statute`); **`num_lengths`** and
  **`total_reps`** are the session's own counts, kept to compare with the rows,
  not to replace them.

## Schema

Generated by `scripts/generate_docs.py` from a database with every migration
applied. CI fails when the committed listing differs, so do not edit below this
line by hand.

<!-- generated: schema -->
Schema version **6**, 25 tables, read from a database
with every migration applied.

### `activity`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `source` | `VARCHAR` | no |  |
| `sport` | `VARCHAR` | no |  |
| `sub_sport` | `VARCHAR` | yes |  |
| `name` | `VARCHAR` | yes |  |
| `start_time` | `TIMESTAMP WITH TIME ZONE` | no |  |
| `local_date` | `DATE` | no |  |
| `duration_s` | `DOUBLE` | yes |  |
| `moving_duration_s` | `DOUBLE` | yes |  |
| `distance_m` | `DOUBLE` | yes |  |
| `elevation_gain_m` | `DOUBLE` | yes |  |
| `elevation_loss_m` | `DOUBLE` | yes |  |
| `avg_hr_bpm` | `INTEGER` | yes |  |
| `max_hr_bpm` | `INTEGER` | yes |  |
| `avg_speed_mps` | `DOUBLE` | yes |  |
| `max_speed_mps` | `DOUBLE` | yes |  |
| `avg_power_w` | `INTEGER` | yes |  |
| `max_power_w` | `INTEGER` | yes |  |
| `normalized_power_w` | `INTEGER` | yes |  |
| `avg_cadence_rpm` | `DOUBLE` | yes |  |
| `kcal` | `INTEGER` | yes |  |
| `training_load` | `DOUBLE` | yes |  |
| `aerobic_te` | `DOUBLE` | yes |  |
| `anaerobic_te` | `DOUBLE` | yes |  |
| `avg_temperature_c` | `DOUBLE` | yes |  |
| `dedupe_key` | `VARCHAR` | no |  |
| `fit_file_id` | `VARCHAR` | yes |  |
| `has_records` | `BOOLEAN` | no | `false` |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `pool_length_m` | `DOUBLE` | yes |  |
| `pool_length_unit` | `VARCHAR` | yes |  |
| `num_lengths` | `INTEGER` | yes |  |
| `total_reps` | `INTEGER` | yes |  |

- CHECK: `CHECK(("source" IN ('garmin', 'fit', 'manual')))`
- PRIMARY KEY: `PRIMARY KEY(activity_id)`
- INDEX UNIQUE: `activity_dedupe_key_idx`
- INDEX: `activity_local_date_idx`
- INDEX: `activity_sport_idx`

### `activity_hr_zone`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `zone_index` | `INTEGER` | no |  |
| `lower_bpm` | `INTEGER` | yes |  |
| `upper_bpm` | `INTEGER` | yes |  |
| `duration_s` | `DOUBLE` | yes |  |

- PRIMARY KEY: `PRIMARY KEY(activity_id, zone_index)`

### `activity_lap`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `lap_index` | `INTEGER` | no |  |
| `start_time` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `duration_s` | `DOUBLE` | yes |  |
| `distance_m` | `DOUBLE` | yes |  |
| `avg_hr_bpm` | `INTEGER` | yes |  |
| `max_hr_bpm` | `INTEGER` | yes |  |
| `avg_speed_mps` | `DOUBLE` | yes |  |
| `avg_power_w` | `INTEGER` | yes |  |
| `avg_cadence_rpm` | `DOUBLE` | yes |  |
| `elevation_gain_m` | `DOUBLE` | yes |  |
| `kcal` | `INTEGER` | yes |  |

- PRIMARY KEY: `PRIMARY KEY(activity_id, lap_index)`

### `activity_length`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `length_index` | `INTEGER` | no |  |
| `length_type` | `VARCHAR` | yes |  |
| `start_time` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `duration_s` | `DOUBLE` | yes |  |
| `strokes` | `INTEGER` | yes |  |
| `swim_stroke` | `VARCHAR` | yes |  |
| `cadence_spm` | `DOUBLE` | yes |  |
| `swolf` | `DOUBLE` | yes |  |
| `excluded` | `BOOLEAN` | no | `false` |
| `edited_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |

- PRIMARY KEY: `PRIMARY KEY(activity_id, length_index)`

### `activity_record`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `elapsed_s` | `DOUBLE` | no |  |
| `recorded_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `hr_bpm` | `SMALLINT` | yes |  |
| `cadence_rpm` | `SMALLINT` | yes |  |
| `speed_mps` | `DOUBLE` | yes |  |
| `power_w` | `INTEGER` | yes |  |
| `altitude_m` | `DOUBLE` | yes |  |
| `distance_m` | `DOUBLE` | yes |  |
| `temperature_c` | `DOUBLE` | yes |  |
| `latitude` | `DOUBLE` | yes |  |
| `longitude` | `DOUBLE` | yes |  |

- PRIMARY KEY: `PRIMARY KEY(activity_id, elapsed_s)`

### `activity_session_type`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `sport` | `VARCHAR` | no |  |
| `session_type` | `VARCHAR` | yes |  |
| `rule` | `VARCHAR` | yes |  |
| `features` | `JSON` | yes |  |
| `thresholds` | `JSON` | yes |  |
| `window_first_day` | `DATE` | yes |  |
| `window_last_day` | `DATE` | yes |  |
| `window_sessions` | `INTEGER` | yes |  |
| `classifier_version` | `INTEGER` | yes |  |
| `classified_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `override_type` | `VARCHAR` | yes |  |
| `overridden_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |

- CHECK: `CHECK((override_type IN ('recovery', 'easy', 'long', 'tempo', 'threshold', 'intervals', 'sprint', 'race', 'unclassified')))`
- CHECK: `CHECK((session_type IN ('recovery', 'easy', 'long', 'tempo', 'threshold', 'intervals', 'sprint', 'race', 'unclassified')))`
- PRIMARY KEY: `PRIMARY KEY(activity_id)`

### `activity_set`

| Column | Type | Null | Default |
|---|---|---|---|
| `activity_id` | `VARCHAR` | no |  |
| `set_index` | `INTEGER` | no |  |
| `set_type` | `VARCHAR` | yes |  |
| `start_time` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `duration_s` | `DOUBLE` | yes |  |
| `repetitions` | `INTEGER` | yes |  |
| `weight_kg` | `DOUBLE` | yes |  |
| `watch_category` | `VARCHAR[]` | yes |  |
| `watch_category_subtype` | `INTEGER[]` | yes |  |
| `exercise_label` | `VARCHAR` | yes |  |
| `load_kg` | `DOUBLE` | yes |  |
| `excluded` | `BOOLEAN` | no | `false` |
| `edited_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |

- PRIMARY KEY: `PRIMARY KEY(activity_id, set_index)`

### `chart_layout`

| Column | Type | Null | Default |
|---|---|---|---|
| `chart_layout_id` | `BIGINT` | no | `nextval('chart_layout_id_seq')` |
| `name` | `VARCHAR` | no |  |
| `layout` | `JSON` | no |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- PRIMARY KEY: `PRIMARY KEY(chart_layout_id)`
- INDEX UNIQUE: `chart_layout_name_idx`

### `daily_summary`

| Column | Type | Null | Default |
|---|---|---|---|
| `day` | `DATE` | no |  |
| `steps` | `INTEGER` | yes |  |
| `distance_m` | `DOUBLE` | yes |  |
| `floors_climbed` | `INTEGER` | yes |  |
| `active_kcal` | `INTEGER` | yes |  |
| `bmr_kcal` | `INTEGER` | yes |  |
| `total_kcal` | `INTEGER` | yes |  |
| `resting_hr_bpm` | `INTEGER` | yes |  |
| `min_hr_bpm` | `INTEGER` | yes |  |
| `max_hr_bpm` | `INTEGER` | yes |  |
| `avg_stress` | `INTEGER` | yes |  |
| `max_stress` | `INTEGER` | yes |  |
| `body_battery_min` | `INTEGER` | yes |  |
| `body_battery_max` | `INTEGER` | yes |  |
| `intensity_minutes_moderate` | `INTEGER` | yes |  |
| `intensity_minutes_vigorous` | `INTEGER` | yes |  |
| `spo2_avg_pct` | `DOUBLE` | yes |  |
| `respiration_avg_brpm` | `DOUBLE` | yes |  |
| `source` | `VARCHAR` | no |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(("source" IN ('garmin', 'fit', 'manual')))`
- PRIMARY KEY: `PRIMARY KEY("day")`

### `fast`

| Column | Type | Null | Default |
|---|---|---|---|
| `fast_id` | `BIGINT` | no | `nextval('fast_id_seq')` |
| `started_at` | `TIMESTAMP WITH TIME ZONE` | no |  |
| `ended_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `goal_hours` | `DOUBLE` | yes |  |
| `note` | `VARCHAR` | yes |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(((ended_at IS NULL) OR (ended_at > started_at)))`
- CHECK: `CHECK(((goal_hours IS NULL) OR ((goal_hours >= 1) AND (goal_hours <= 168))))`
- CHECK: `CHECK(((note IS NULL) OR (length(note) <= 500)))`
- PRIMARY KEY: `PRIMARY KEY(fast_id)`
- INDEX: `fast_started_at_idx`

### `food_item`

| Column | Type | Null | Default |
|---|---|---|---|
| `food_item_id` | `BIGINT` | no | `nextval('food_item_id_seq')` |
| `ean` | `VARCHAR` | yes |  |
| `name` | `VARCHAR` | no |  |
| `brand` | `VARCHAR` | yes |  |
| `kcal_100g` | `DOUBLE` | no |  |
| `protein_100g` | `DOUBLE` | no | `0` |
| `carbs_100g` | `DOUBLE` | no | `0` |
| `fat_100g` | `DOUBLE` | no | `0` |
| `sugars_100g` | `DOUBLE` | yes |  |
| `saturated_fat_100g` | `DOUBLE` | yes |  |
| `fiber_100g` | `DOUBLE` | yes |  |
| `salt_100g` | `DOUBLE` | yes |  |
| `serving_g` | `DOUBLE` | yes |  |
| `source` | `VARCHAR` | no |  |
| `off_updated_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(("source" IN ('off', 'manual')))`
- CHECK: `CHECK((carbs_100g >= 0))`
- CHECK: `CHECK((fat_100g >= 0))`
- CHECK: `CHECK((kcal_100g >= 0))`
- CHECK: `CHECK((protein_100g >= 0))`
- PRIMARY KEY: `PRIMARY KEY(food_item_id)`
- INDEX UNIQUE: `food_item_ean_idx`
- INDEX: `food_item_name_idx`

### `food_log`

| Column | Type | Null | Default |
|---|---|---|---|
| `food_log_id` | `BIGINT` | no | `nextval('food_log_id_seq')` |
| `day` | `DATE` | no |  |
| `meal_slot_id` | `BIGINT` | no |  |
| `food_item_id` | `BIGINT` | yes |  |
| `recipe_id` | `BIGINT` | yes |  |
| `name` | `VARCHAR` | no |  |
| `grams` | `DOUBLE` | no |  |
| `kcal` | `DOUBLE` | no |  |
| `protein_g` | `DOUBLE` | no | `0` |
| `carbs_g` | `DOUBLE` | no | `0` |
| `fat_g` | `DOUBLE` | no | `0` |
| `estimated` | `BOOLEAN` | no | `false` |
| `estimate_basis` | `VARCHAR` | yes |  |
| `confirmed` | `BOOLEAN` | no | `true` |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(((NOT estimated) OR (estimate_basis IS NOT NULL)))`
- CHECK: `CHECK(((food_item_id IS NULL) OR (recipe_id IS NULL)))`
- CHECK: `CHECK((carbs_g >= 0))`
- CHECK: `CHECK((estimated OR (food_item_id IS NOT NULL) OR (recipe_id IS NOT NULL)))`
- CHECK: `CHECK((fat_g >= 0))`
- CHECK: `CHECK((grams > 0))`
- CHECK: `CHECK((kcal >= 0))`
- CHECK: `CHECK((protein_g >= 0))`
- PRIMARY KEY: `PRIMARY KEY(food_log_id)`
- INDEX: `food_log_day_idx`

### `hrv`

| Column | Type | Null | Default |
|---|---|---|---|
| `day` | `DATE` | no |  |
| `last_night_avg_ms` | `DOUBLE` | yes |  |
| `last_night_5min_high_ms` | `DOUBLE` | yes |  |
| `weekly_avg_ms` | `DOUBLE` | yes |  |
| `baseline_low_ms` | `DOUBLE` | yes |  |
| `baseline_high_ms` | `DOUBLE` | yes |  |
| `status` | `VARCHAR` | yes |  |
| `source` | `VARCHAR` | no |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(("source" IN ('garmin', 'fit', 'manual')))`
- PRIMARY KEY: `PRIMARY KEY("day")`

### `import_log`

| Column | Type | Null | Default |
|---|---|---|---|
| `import_log_id` | `BIGINT` | no | `nextval('import_log_id_seq')` |
| `kind` | `VARCHAR` | no |  |
| `filename` | `VARCHAR` | yes |  |
| `result` | `VARCHAR` | no |  |
| `detail` | `VARCHAR` | yes |  |
| `activity_id` | `VARCHAR` | yes |  |
| `started_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `finished_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |

- CHECK: `CHECK((result IN ('imported', 'duplicate', 'unsupported', 'error')))`
- PRIMARY KEY: `PRIMARY KEY(import_log_id)`
- INDEX: `import_log_started_at_idx`

### `meal_slot`

| Column | Type | Null | Default |
|---|---|---|---|
| `meal_slot_id` | `BIGINT` | no | `nextval('meal_slot_id_seq')` |
| `name` | `VARCHAR` | no |  |
| `position` | `INTEGER` | no |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- PRIMARY KEY: `PRIMARY KEY(meal_slot_id)`
- INDEX UNIQUE: `meal_slot_position_idx`

### `nutrition_target`

| Column | Type | Null | Default |
|---|---|---|---|
| `weekday` | `SMALLINT` | no |  |
| `kcal` | `DOUBLE` | no |  |
| `protein_g` | `DOUBLE` | yes |  |
| `carbs_g` | `DOUBLE` | yes |  |
| `fat_g` | `DOUBLE` | yes |  |
| `water_ml` | `INTEGER` | yes |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(((carbs_g IS NULL) OR (carbs_g >= 0)))`
- CHECK: `CHECK(((fat_g IS NULL) OR (fat_g >= 0)))`
- CHECK: `CHECK(((protein_g IS NULL) OR (protein_g >= 0)))`
- CHECK: `CHECK(((water_ml IS NULL) OR (water_ml > 0)))`
- CHECK: `CHECK((kcal > 0))`
- CHECK: `CHECK((weekday BETWEEN -1 AND 6))`
- PRIMARY KEY: `PRIMARY KEY(weekday)`

### `off_product`

| Column | Type | Null | Default |
|---|---|---|---|
| `barcode` | `VARCHAR` | no |  |
| `code` | `VARCHAR` | no |  |
| `name` | `VARCHAR` | no |  |
| `brand` | `VARCHAR` | yes |  |
| `kcal_100g` | `DOUBLE` | no |  |
| `protein_100g` | `DOUBLE` | no |  |
| `carbs_100g` | `DOUBLE` | no |  |
| `fat_100g` | `DOUBLE` | no |  |
| `sugars_100g` | `DOUBLE` | yes |  |
| `saturated_fat_100g` | `DOUBLE` | yes |  |
| `fiber_100g` | `DOUBLE` | yes |  |
| `salt_100g` | `DOUBLE` | yes |  |
| `imported_at` | `TIMESTAMP WITH TIME ZONE` | no |  |

- CHECK: `CHECK((carbs_100g >= 0))`
- CHECK: `CHECK((fat_100g >= 0))`
- CHECK: `CHECK((kcal_100g >= 0))`
- CHECK: `CHECK((protein_100g >= 0))`

### `privacy_key`

| Column | Type | Null | Default |
|---|---|---|---|
| `id` | `INTEGER` | no |  |
| `key` | `BLOB` | no |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no |  |

- CHECK: `CHECK((id = 1))`
- CHECK: `CHECK((octet_length("key") = 32))`
- PRIMARY KEY: `PRIMARY KEY(id)`

### `recipe`

| Column | Type | Null | Default |
|---|---|---|---|
| `recipe_id` | `BIGINT` | no | `nextval('recipe_id_seq')` |
| `name` | `VARCHAR` | no |  |
| `total_weight_g` | `DOUBLE` | yes |  |
| `portions` | `DOUBLE` | no | `1` |
| `note` | `VARCHAR` | yes |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(((total_weight_g IS NULL) OR (total_weight_g > 0)))`
- CHECK: `CHECK((portions > 0))`
- PRIMARY KEY: `PRIMARY KEY(recipe_id)`

### `recipe_ingredient`

| Column | Type | Null | Default |
|---|---|---|---|
| `recipe_id` | `BIGINT` | no |  |
| `position` | `INTEGER` | no |  |
| `food_item_id` | `BIGINT` | no |  |
| `grams` | `DOUBLE` | no |  |

- CHECK: `CHECK((grams > 0))`
- PRIMARY KEY: `PRIMARY KEY(recipe_id, "position")`

### `schema_migration`

| Column | Type | Null | Default |
|---|---|---|---|
| `version` | `INTEGER` | no |  |
| `name` | `VARCHAR` | no |  |
| `applied_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- PRIMARY KEY: `PRIMARY KEY("version")`

### `sleep`

| Column | Type | Null | Default |
|---|---|---|---|
| `day` | `DATE` | no |  |
| `start_time` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `end_time` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `duration_s` | `DOUBLE` | yes |  |
| `deep_s` | `DOUBLE` | yes |  |
| `light_s` | `DOUBLE` | yes |  |
| `rem_s` | `DOUBLE` | yes |  |
| `awake_s` | `DOUBLE` | yes |  |
| `sleep_score` | `INTEGER` | yes |  |
| `avg_hr_bpm` | `INTEGER` | yes |  |
| `avg_spo2_pct` | `DOUBLE` | yes |  |
| `avg_respiration_brpm` | `DOUBLE` | yes |  |
| `avg_hrv_ms` | `DOUBLE` | yes |  |
| `restless_count` | `INTEGER` | yes |  |
| `source` | `VARCHAR` | no |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(("source" IN ('garmin', 'fit', 'manual')))`
- PRIMARY KEY: `PRIMARY KEY("day")`

### `sync_state`

| Column | Type | Null | Default |
|---|---|---|---|
| `stream` | `VARCHAR` | no |  |
| `last_synced_through` | `DATE` | yes |  |
| `last_run_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `last_status` | `VARCHAR` | yes |  |
| `last_error_code` | `VARCHAR` | yes |  |
| `cursor` | `VARCHAR` | yes |  |

- PRIMARY KEY: `PRIMARY KEY(stream)`

### `water_log`

| Column | Type | Null | Default |
|---|---|---|---|
| `water_log_id` | `BIGINT` | no | `nextval('water_log_id_seq')` |
| `day` | `DATE` | no |  |
| `ml` | `INTEGER` | no |  |
| `logged_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK((ml > 0))`
- PRIMARY KEY: `PRIMARY KEY(water_log_id)`
- INDEX: `water_log_day_idx`

### `weight`

| Column | Type | Null | Default |
|---|---|---|---|
| `day` | `DATE` | no |  |
| `source` | `VARCHAR` | no |  |
| `kg` | `DOUBLE` | no |  |
| `body_fat_pct` | `DOUBLE` | yes |  |
| `muscle_mass_kg` | `DOUBLE` | yes |  |
| `bone_mass_kg` | `DOUBLE` | yes |  |
| `body_water_pct` | `DOUBLE` | yes |  |
| `bmi` | `DOUBLE` | yes |  |
| `measured_at` | `TIMESTAMP WITH TIME ZONE` | yes |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | no | `now()` |

- CHECK: `CHECK(("source" IN ('garmin', 'manual', 'fit')))`
- CHECK: `CHECK(((body_fat_pct IS NULL) OR ((body_fat_pct >= 0) AND (body_fat_pct <= 100))))`
- CHECK: `CHECK(((kg > 0) AND (kg < 500)))`
- PRIMARY KEY: `PRIMARY KEY("day", "source")`
<!-- /generated: schema -->
