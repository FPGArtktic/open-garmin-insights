# 0013. The plain export is CSV and JSON, unencrypted, and never a restore path

Status: Proposed

Date: 2026-12-20

## Context

[ADR 0012](0012-the-backup-file.md) fixes the backup file: Parquet in a ZIP,
checksummed, manifested, and the only thing the application will restore from.
This is the other half, and a different decision: a dump anyone can open, so the
user's data is never trapped in this application's choices.

It had no ADR, while being both a data-format decision and a security
trade-off — an unencrypted file holding every GPS position in the database,
including the ones at the user's front door. The rules below were already
settled and written in [testing.md](../dev/testing.md),
[PITFALLS.md](../ai/PITFALLS.md), the roadmap and the privacy chapter; this
records them in one place rather than deciding them afresh.

Everything stated as measured was measured against the installed DuckDB 2.0.1
and Python 3.13, not assumed.

## Decision

**One action, "Export everything", writes a ZIP to
`<documents>/open-garmin-insights/exports/`.** Single tables can be exported
from the same screen. The destination comes from the configuration and never
from a request, so there is no path for a caller to traverse.

**CSV**: one `.csv` per table, for a spreadsheet. **JSON**: one `.json` per
table, a JSON array of objects, for a script. Time-series tables —
`activity_record` above all — are written as newline-delimited `.jsonl`
instead, because a single 200 000-element array has to be parsed whole before
anything can be read from it.

**DuckDB's own `COPY` writes the files**, `(FORMAT CSV, HEADER)` and
`(FORMAT JSON, ARRAY true)`, so a long time series never passes through Python
row by row. Measured output, which is what the rest of this rests on:

- **No byte-order mark in any format.** DuckDB writes none and will not be made
  to.
- CSV: `NULL` is an empty unquoted field, the decimal separator is `.`, and
  quoting is RFC 4180 — a quote inside a value is doubled.
- JSON: `NULL` is `null`, and quotes are backslash-escaped.
- Timestamps are `YYYY-MM-DD HH:MM:SS[.ffffff]+00`, in UTC, which holds only
  because `db.py` pins every cursor to UTC. Dates are `YYYY-MM-DD`.

**The CSV writer prepends the UTF-8 byte-order mark itself. The JSON writer
never does.** This looks inconsistent and is deliberate, because the two formats
have opposite readers:

- Without a mark, Excel on Windows reads the CSV in the system code page and
  turns `Śniadanie` into `Åšniadanie` — on the machines this application is
  written for, on the user's own meal names.
- With a mark, `json.loads` refuses the file outright, with an error that names
  `utf-8-sig`. The file that looks more correct is the one nobody can open.

**The mark is not free, and the cost is documented rather than hidden.**
Measured: a CSV with a mark read by Python's `csv.DictReader` gives the first
column the name `'\ufeffid'` unless the file is opened with `encoding='utf-8-sig'`.
So the mark helps the spreadsheet reader and charges the script reader one
keyword argument. `README.txt` inside the archive says so, because that is who
needs to know.

**Timestamps need no format string.** Measured: Python's
`datetime.fromisoformat` reads `2026-12-20 06:25:00+00` and the fractional form
directly, so a script works without one. The format is not ISO 8601 — a space
rather than `T`, and `+00` rather than `+00:00` — and nothing in it is changed
to make it so, because changing it would break the reader that already works.

**These are interchange conventions, not display conventions.** The interface
still writes a decimal comma in Polish. The user guide explains, with a
screenshot, how to open the file in a spreadsheet set to a Polish locale.

**The export is not encrypted, and the dialog says so before the file is
written**, in plain words: the file contains everything in the database in
readable form, including exact GPS positions, among them the ones at the user's
front door; anyone who gets the file can read all of it; it is not protected by
the backup password. Writing it needs an explicit confirmation naming that
consequence, never a single click, and `README.txt` repeats the warning so it
travels with the file.

**Encryption is not offered for it.** A format whose whole point is that any
program can open it cannot also be encrypted. Someone who wants an encrypted
copy wants `.ogibackup`, which is encrypted and which ADR 0011 specifies.

**Secrets are excluded exactly as in a backup**: no tokens, no API keys, no
password. Nothing is uploaded; a file is written and the user decides what
happens next.

**Neither format is a restore path, and the interface must never offer one as
such.** They lose types, cannot tell an empty string from `NULL` without
convention, and carry no checksums and no manifest, so a restore would silently
produce a subtly different database. Import stays `.ogibackup` only, and the
export dialog says this in one sentence, so nobody keeps plain dumps believing
they are backups.

**`README.txt` inside the archive** lists the tables, their row counts, the
units behind each numeric column, the schema version and the export time, plus
the `utf-8-sig` note and the warning above.

### Settled while building it

These were not decided in advance. Each is here because writing the code or the
tests showed that the obvious choice was wrong.

**`acknowledged` is part of the contract, not of the dialog.** `POST /api/export`
refuses with `not_acknowledged` unless the caller says the user was shown what
the file holds. A dialog can be clicked through, and anything may call an
endpoint, so the rule lives where it cannot be bypassed — the same reason
`log_food` has no kcal argument.

**No export ever overwrites a file already there.** The name is stamped to the
minute, so two exports in one minute collided and the second silently replaced
the first — and a one-table export replaced a whole archive. The chosen table is
now named in the file name when exactly one is chosen, and a counter is appended
until the name is free.

**Staging happens under the data directory, never beside the archive and never
in the system temporary folder.** The destination is the Documents folder, which
on Windows is often inside OneDrive, where a sync client or an antivirus scanner
can hold a staged file open. And on Linux `/tmp` is often a RAM disk: 300 000
records are 76 MB as JSON lines, so staging there would put the export in memory
on the machines with the least of it. The data directory holds the database, so
it is always on disk and never in a synchronised folder.

**The row count comes from `COPY` itself**, which answers `Count` on DuckDB
2.0.1, not from a second `SELECT count(*)`. The number in `README.txt` therefore
cannot disagree with the number of rows in the file beside it. All the `COPY`
statements run in one transaction, so every table is written from one snapshot.

**The byte-order mark is written as the file is streamed into the archive**, not
by reading the finished file back to put three bytes in front of it. A 30 MB
time series does not belong in memory for that. The entry is opened with
`force_zip64=True`, because streaming means the size is unknown when the entry
is opened and a member over 2 GiB would otherwise raise.

**An error carries its own code.** `not_acknowledged`, `no_such_table`,
`no_tables_chosen`, `write_failed`, `destination_unwritable`. Before this every
400 collapsed into `bad_request`, and the screen could not tell "you have not
acknowledged the warning" from "there is no such table".

**The cleanup after a failure can never become the failure.** Removing the
partial file raised and replaced the real reason the export failed. It is
suppressed now, because on Windows that happens exactly where this writes.

### Decided, and worth stating plainly

**`README.txt` is in English only**, while the interface and the user guide are
in English and Polish. It is a developer-facing note inside a developer-facing
file, and translating it would mean a second file in the archive or a language
setting baked into an interchange format. The warning a user must read is in the
dialog, in their own language; the file repeats it so it travels, not so it is
the only place it appears. If this proves wrong, the fix is a second
`README.pl.txt`, not a translated single file.

**The file name is stamped in UTC**, not in the user's own clock, so the name
matches the `created_at` inside the archive and two machines in different zones
cannot produce names that sort against each other wrongly. The consequence: an
export made at 01:00 Central European Time is named `...-0000-...`.

## Consequences

- The export is written by the one process that owns the database, like the
  backup, and `COPY` keeps it off the Python heap.
- The CSV and the JSON of one table disagree about the byte-order mark for ever.
  The test asserts the mark is **present in the CSV and absent from the JSON**,
  so a well-meaning change that makes them consistent fails.
- A reader who scripts against the CSV must pass `encoding='utf-8-sig'`. That is
  the price of the spreadsheet working, and it is written where they will see it.
- Changing the timestamp format later would break scripts that rely on
  `fromisoformat`, so it is fixed by this ADR rather than by accident.
- The unencrypted file is the user's own file and their own responsibility once
  written: where they put it, who they send it to, what their cloud client does
  with it. The application's duty ends at saying so clearly first.
