# 0012. A backup is Parquet in a ZIP, and a cloud folder holds exactly two

Status: Proposed

Date: 2026-12-20

## Context

[ADR 0011](0011-backup-encryption.md) fixes how a backup is encrypted. This one
fixes what is inside it and how it is written, which is a separate decision: an
unencrypted local export uses the same format, and the rotation below applies
whether or not a file is encrypted.

Nothing about either was published. Before this ADR the string `.ogibackup` did
not appear anywhere in the repository, and the only trace of rotation was one
noun in [testing.md](../dev/testing.md) — "cloud rotation on a simulated clock" —
naming a test for behaviour that was written down nowhere.

The backup target may be any folder, including one a sync client watches. The
application writes files and the user's own client uploads them: no OAuth, no
provider SDK, and no outbound request of our own, which is why this works
unchanged in offline mode.

## Decision

### What a backup contains

A ZIP holding:

- **one Parquet file per table**, produced by DuckDB's own
  `EXPORT DATABASE ... (FORMAT PARQUET)` inside the application process;
- the **non-secret settings** as JSON;
- **`manifest.json`**: application version, schema version, creation time,
  per-table row counts, and a SHA-256 for every file in the archive.

**The raw `.duckdb` file is never shipped as a backup.** Parquet stays readable
across DuckDB versions and by other tools, so a backup outlives the version of
this application that wrote it. A database file does not: it is readable by one
library, at compatible versions, and a backup nobody can open is not a backup.

Secrets are excluded exactly as everywhere else — no tokens, no API keys — so
after restoring onto a new machine the user signs in to Garmin again.

### How a cloud folder is rotated

A sync client mirrors a folder, so a backup written under a fresh timestamped
name every night fills the user's cloud quota with copies. The cloud target
therefore keeps **exactly two files under fixed names**, which the sync client
overwrites in place:

- `open-garmin-insights-latest.ogibackup` — every cloud backup, scheduled or
  manual.
- `open-garmin-insights-last-week.ogibackup` — refreshed at most once per
  7 days.

The order is what makes it safe, and it is not the obvious order:

1. Write the new backup under a **temporary name in the same folder**.
2. **Reopen that file, decrypt it, and verify the manifest checksums.**
3. Only then, if `last-week` is missing or `latest` is at least 7 days newer
   than it, rename `latest` to `last-week`.
4. Rename the temporary file to `latest`.

**If step 2 fails, delete the temporary file and keep both existing files.** A
backup is verified before anything is promoted, so a corrupt write costs
nothing; verifying afterwards would have already destroyed the older copy.

**Promotion is decided on the creation time in the backup's own header, never on
the file's modification time.** Sync clients rewrite modification times when they
download, so a `last-week` copy that arrived from another computer this morning
would look newer than the `latest` beside it.

Local backups in `<documents>/open-garmin-insights/backups/` are separate: they
keep the last N files under timestamped names and are not rotated this way.

### What "newer" means when a backup is offered on start

Two computers sharing one folder means a backup can appear that this computer did
not write, and the rule is to **offer it and never apply it**. Deciding what to
offer needs a definition of "newer", and the obvious one — newer than this
computer's data — is not available: nothing in the database records when it last
changed, and adding such a stamp would mean every present and future write path
remembering to bump it. The first one that forgot would make the application
stop offering a backup that really is newer, silently.

So the question asked is the one that can be answered honestly: **does the folder
hold a backup this installation neither wrote nor dismissed?** A small file beside
the database, `backup-seen.json`, keeps those two answers apart:

- `write_backup` records the creation time of the backup it just wrote, so no
  caller can forget — a copy this computer made is never offered back to it,
  however it was triggered.
- Dismissing the offer moves a separate forward-only mark to that backup's
  creation time, which dismisses it and everything older in one go. Dismissal is
  by creation time, not by name, because the name of a rotated cloud file is
  reused.
- `restore_backup` moves the same mark, so a restored backup is not offered again.

**One watermark for both was tried first and is wrong.** Advancing a single
"seen through" mark on every write also silences every *older* backup in the
folder, and that was measured: a backup that had arrived from another computer an
hour earlier, never dismissed, went quiet the moment this computer wrote one of
its own. Worse, it breaks the flow this very document prescribes — a backup from a
newer build says "update first", the update brings a migration, the migration
writes a safety copy nobody asked for, and the file the user was told to come back
for has disappeared. Remembering which backups were written here costs a short
list, bounded by the dismissal mark and a cap, and removes that failure entirely.

The folder is then searched **newest first, skipping the files written here**,
rather than by looking at its newest file alone: a backup this computer wrote a
minute ago sits on top of one that arrived yesterday.

**The file that really arrives is encrypted**, because the folder two computers
share is a mirrored one and an unencrypted backup is refused there. The check runs
at start-up with no password and no user present, which is exactly why the creation
time and the schema version are in the plaintext header rather than only in the
manifest.

It is **not in the database**, for two reasons that both matter. It describes
this installation rather than the user's data, so it must not travel inside a
backup and come back meaning something false on another machine. And the offer
is computed at start-up, before any screen is open and while a restore may be
about to replace every table, so reading it must not depend on the database
being in any particular state. Failing to write it is logged and never fatal: a
marker that cannot be written costs one spurious offer, while a marker that
blocks start-up costs the application.

The consequence to state plainly, in the user guide as well: this answers
**"newer than anything this computer has made"**, not "newer than this
computer's data". A user who adds a day of food entries and then takes a week-old
backup out of the folder is still shown that backup, because the application
cannot see that the entries are newer than it. What it can see, and does, is the
row counts in the restore summary before anything is replaced.

## Settled while building it

Four details the decision above did not fix, each settled against what DuckDB
and ZIP actually do rather than against what they were assumed to do.

- **The migration log is not carried.** `EXPORT DATABASE` writes
  `schema_migration.parquet` along with the rest, and restoring it would collide
  on the primary key with the rows the migration runner writes as it applies the
  same migrations. It is dropped, and the schema version in the manifest is what
  a restore reads. That makes it the one table a backup does not hold, which the
  [database notes](../dev/database.md#what-a-backup-file-is) say in as many
  words.
- **`schema.sql` and `load.sql` are not shipped.** DuckDB writes both beside the
  Parquet files, and `load.sql` spells out the **absolute path of every Parquet
  file on the machine that wrote it**. So shipping them would put a local path
  inside a file the user may hand to someone else, for no gain: the archive is
  not restored by running SQL out of it, and SQL that arrived inside an uploaded
  file is never executed here at all.
- **Verification is file by file, and says so.** The manifest covers the members,
  not the ZIP structure around them, so a byte changed in the central
  directory's trailing fields can leave every member intact and verification
  passing. That is the honest limit of a plain archive; an encrypted one is
  tamper-evident as a whole because the cipher authenticates the byte stream.
  Stating the limit is the point — a check that is described as proving more
  than it does is worse than one that proves less.
- **A damaged member fails to decompress before its hash can differ.** A flipped
  bit inside a compressed Parquet file comes back as a `zlib` error, not as a
  different SHA-256, so verification catches that too and answers the same way.
  Either way the file in the archive is not the file that was written.

## Consequences

- The `last-week` copy is between **1 and 8 days old**, not exactly a week. The
  user guide has to say so, or it reads as a bug.
- Step 2 means every cloud backup is written, read back and decrypted, so a
  cloud backup costs roughly twice a local one. That is the price of knowing the
  file is good, and it is paid on a schedule rather than in front of the user.
- Two computers sharing one cloud folder is **last-backup-wins**. The
  application offers a newer backup it finds on start and never applies one by
  itself; see [database.md](../dev/database.md#restoring-replaces-everything).
- Parquet per table means a restore reads tables independently, which is what
  lets a backup from an older schema version be migrated forward.
- Writing a backup, checking one, restoring one, encrypting one and the
  two-file rotation above are all implemented in
  `src/open_garmin_insights/backup.py`, with `tests/robot/backup.robot`,
  `crypto.robot` and `rotation.robot` behind them. The ADR stays **Proposed**
  because **nothing calls the rotation yet**: the schedule that would turn it
  every night is not written. The detection of a folder a sync client mirrors
  now is, in `src/open_garmin_insights/cloud.py` with `tests/robot/cloud.robot`
  behind it, and it already decides two things — whether the application will
  run from a folder at all, and whether an unencrypted backup may be written
  into one. A decision is accepted when the thing it decides is in use.
- **A copy the application takes by itself is kept out of a synchronised folder by
  moving it, not by refusing it.** The copy before a restore and the copy before a
  migration do not pass through the endpoint that refuses an unencrypted write, and
  refusing them is not available: the migration copy is written at start-up with
  nobody present to type a password, so a refusal would be a locked-out application
  rather than a protected one. When such a copy would be unencrypted and the backup
  folder is mirrored it goes to `<data>/backups/` instead — the one folder the
  application knows is not mirrored, since `main()` refuses to start when it is. An
  *encrypted* copy does not move: that is the case this whole feature is for. The
  restore endpoint reports the folder only when it differs from the one on screen,
  because the file in question is the undo and a name alone would send the user to
  the wrong place. This departs from the stated default location for automatic
  backups, deliberately and only in the mirrored case, and the user guide says so in
  both languages.
- **Moving a file costs a second folder everywhere it is read, and that cost is
  paid rather than avoided.** The first version of the relocation moved the undo
  and left every endpoint resolving names inside the configured folder alone, so
  the relocated file was listed nowhere, inspected `404` and could not be restored
  from — the application had written somebody's only undo to a place it would not
  itself look. So the endpoints resolve an allow-list of **exactly two** folders,
  the fallback second, and the listing carries a `directory` per file. Two, not a
  search: the reason a name is checked at all is that nothing outside these folders
  can be reached, and a folder worked out per request would give that back. The
  cost, once paid, decides the upload question below as well.
- **A name has to identify one file, and two mechanisms are needed for that.** Every
  writer passes the other folder to `unique_path` as `avoid`, so nothing the
  application writes collides. That alone is not enough, because the configured folder
  is written by a sync client, which can drop a file there under a name the fallback is
  already using. So the listing says which folder each file is in and a request repeats
  it back (`elsewhere`), deciding which folder is tried first; both are always tried, so
  a caller that sends nothing still reaches every file. Without the second half a row
  marked "kept in the other folder" restores the file in the configured one — observed,
  with one encrypted and one not.
- **An uploaded backup is placed in the second folder too, not the mirrored one.**
  It is the user's own file, handed over deliberately — but handed over *to restore
  from*, not to publish, and nothing in that gesture asks for a readable copy of
  their whole history to be uploaded within seconds of them choosing it. Refusing
  the upload instead would mean an unencrypted backup could not be restored at all
  on a machine whose Documents are in OneDrive, which is most Windows machines. The
  second folder was already being listed and restored from by then, so routing the
  upload there costs the user nothing and the answer says where it went.
- **The second folder exists only while the first looks mirrored.** If the backup
  folder stops looking synchronised — the environment variable is gone, the folder
  was renamed — the allow-list shrinks back to one and files already relocated stop
  being listed. They are not lost — they are in `<data>/backups/` — but nothing on
  screen points at them, since the only two elements that name that folder are the
  ones that vanish with it. Keeping the fallback in the list for ever instead would mean every
  installation reads a second folder for ever to cover a case almost none of them
  are in.
- The seven days are measured **between the two files**, `latest` against
  `last-week`, not between the new backup and either of them. Written out as
  dates it is obvious; read quickly it is not, and the first set of tests here
  asserted the wrong one of the two and was itself corrected rather than the
  code. With a daily backup `last-week` is one day old just after a promotion
  and eight just before the next, which is where "between 1 and 8 days" comes
  from.
- `last-week` missing counts as reason to promote, so the **second** backup ever
  written already gives the user two files. The alternative leaves somebody with
  a single copy through their whole first week, which is when a restore is most
  likely to be wanted.
- Parquet per table did what it was chosen for: a restore reads each table
  independently and loads it **by column name**, which is what lets a backup
  written before a column existed load with NULLs rather than fail.
