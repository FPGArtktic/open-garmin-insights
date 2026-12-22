# 0021 — `query_sql`: DuckDB's own parser decides, and a query sees no position

Status: Proposed
Date: 2026-12-22

Written by the agent for milestone 5. Nothing in it has been put to the owner,
so it is proposed, not accepted.

## Context

The brief names `query_sql` among the MCP tools: "single `SELECT` only, enforced
row limit". It is the one tool whose input is a program, so it is the one place
where the contract has to hold against the input itself rather than follow from
the shape of the arguments. Whoever writes the query may be a model following an
instruction it read inside the data -- an activity name, a product name from Open
Food Facts -- so the guard is written against a hostile query, not a clumsy one.

What a query must not be able to do, in this application:

- read a file, above all the Garmin tokens in the data directory;
- read a setting that names a local path, or another database;
- write anything, a sequence step included;
- return a GPS position, which every other tool already withholds
  (`analytics/training.py`), because with the Claude backend a tool result leaves
  the computer;
- run for ever, or return an answer of unbounded size.

Measured on DuckDB 2.0.1, the installed version, before anything was written:

- `json_serialize_sql` returns the parse tree for a `SELECT` and refuses every
  other statement kind with "Only SELECT statements can be serialized": `COPY`,
  `ATTACH`, `PRAGMA`, `SET`, `INSERT`, `EXPLAIN`, `PIVOT` and `CALL` included.
  Two statements come back as two entries.
- It does **not** refuse a `SELECT` that reads a file. `FROM '/etc/hostname.csv'`
  parses as a `BASE_TABLE` named like a path, and `read_text`, `glob`, `query()`
  and the `duckdb_*()` functions are `TABLE_FUNCTION` nodes. `nextval` and
  `current_setting` are ordinary function calls inside a `SELECT`.
- `enable_external_access` cannot be a layer. Set on one cursor it applies to the
  whole database, and setting it back fails with "Cannot enable external access
  while database is running". The backup, the export and the catalogue import
  all need local files.
- `BEGIN TRANSACTION READ ONLY` exists, and `nextval` inside it is refused by
  DuckDB itself.
- A temporary view named like a table shadows it for unqualified names on that
  one cursor and no other -- but `memory.main.activity_record` reaches past it.
- DuckDB's Python client resolves an unknown table name to a **Python variable**
  of that name in the calling frame (it found a `DuckDBPyRelation`), and
  `SET python_enable_replacements = false` on a cursor stops that on that cursor
  only.
- `cursor.interrupt()` from a timer stops a running query: 0.5 s after it was
  asked to, in the measurement.
- `histogram('memory.main.activity_record', latitude)` is a table macro that
  takes a table **by name, as a string**; with the table-function rule removed,
  it returned the real latitude.

## Decision

`query.py` runs a query through five layers. Each is tested on its own in
`query_sql.robot`, and each was shown red by removing it.

1. **DuckDB's parser decides what the text is.** `json_serialize_sql` must return
   exactly one statement. The same parser then runs the same text, so no second
   reading of the string can disagree with the first, which is what a regular
   expression over SQL would be.
2. **The tree is walked, and what is not allowed is refused.**
   - Every node `type` is on a list in `query.py`; an unreviewed construct is
     refused by name.
   - A table reference names one of the person's own tables, or a CTE of the same
     query, as a plain identifier with **no schema and no catalog**.
   - A table function is `range`, `generate_series` or `unnest`.
   - A function is one the installed DuckDB lists as scalar, aggregate, macro or
     window, minus **every function DuckDB marks as having a side effect** but a
     reviewed few that only draw a random value, and minus `current_setting`.
     The list is read from the installed catalogue, not written from memory, so
     a function an upgrade adds with a side effect is refused without anyone
     naming it.
3. **The positions are not there.** On a cursor of the query's own
   (`Database.separate_cursor`), each table in `HIDDEN_COLUMNS` is shadowed by a
   temporary view without its position columns. A star, `COLUMNS('lat.*')`, a
   whole-row reference, `#3`, `DESCRIBE` and `SUMMARIZE` all find nothing to
   return. A test holds every column named like a coordinate to that list.
4. **The transaction is read-only**, and the Python variable scan is off on that
   cursor.
5. **The answer is bounded**: at most 1 000 rows (100 by default), fetched one
   past the limit to say whether it cut; at most about 200 kB of JSON, because
   `string_agg` puts a table in one row; at most 5 s, after which the query is
   interrupted. One query runs at a time and a second is refused, not queued.

The tool is annotated read-only and closed-world, which is now true by
construction rather than by intention.

## Alternatives rejected

- **A regular expression or keyword list over the text.** A second parser of SQL
  that is not DuckDB's. Comments, quoting and DuckDB's own extensions to the
  grammar are exactly where two parsers disagree.
- **`enable_external_access = false`.** Database-wide and one-way, measured
  above. It would take the backup and the export with it.
- **A function denylist written from memory.** The catalogue has over a thousand
  entries in this version and gains more with each release; the side-effect flag
  is DuckDB's own statement about which ones matter.
- **Refusing any query that mentions the record table.** Records are what a
  question about one stretch of one run needs. Removing the two columns keeps
  the rest usable.

## Consequences

- A model can answer questions no fixed tool anticipated, over every table but
  the two position columns, and cannot write, read a file, read a setting or
  reach another database.
- **The guard trusts DuckDB's parser and binder.** A bug there is a bug here, and
  no test can rule that out; the layers are there so that one failure is not
  enough. Upgrading DuckDB means rerunning `query_sql.robot`, which CI does.
- **A new position column must be added to `HIDDEN_COLUMNS`.** A test fails when
  a column named like a coordinate exists without being listed, so it cannot be
  forgotten silently -- but only for names that look like one.
- A query is not made cheap. A cross join of the records with themselves is a
  legal `SELECT`; the time limit is what stops it, and one query at a time is
  what keeps two from running.
- An error from DuckDB is passed on in one line, because the model needs it to
  correct its query. It can repeat a name the query used; it cannot carry a value
  the query was not allowed to read.
