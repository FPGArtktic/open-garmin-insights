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
- Nothing here is implemented. Backup lands in milestone 2, and this ADR stays
  **Proposed** until there is code to accept it against.
