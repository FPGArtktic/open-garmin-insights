# Documentation

[roadmap.md](roadmap.md) — the nine milestones and what the larger ones mean.

## For users

The end-user guide, written for someone who has never used a terminal:

- [English](user/en/index.md)
- [polski](user/pl/index.md)

Every chapter is written except the route map and video, which waits for the
map itself. The contents page of each language lists them; the guide is also
bundled with the application and shown on its Help screen.

## For developers and agents

Start at [AGENTS.md](../AGENTS.md) in the repository root: the hard constraints,
the commands and where to look next. [CONTRIBUTING.md](../CONTRIBUTING.md) is the
other half: the process, the bar a change has to clear, and what never enters the
repository.

| Document | What it covers |
|---|---|
| [architecture.md](dev/architecture.md) | components, data flow, process model |
| [database.md](dev/database.md) | schema, conventions, and the generated listing |
| [api.md](dev/api.md) | the HTTP API |
| [mcp-tools.md](dev/mcp-tools.md) | the MCP tools (generated from the code) |
| [design-system.md](dev/design-system.md) | tokens, components, chart theme |
| [testing.md](dev/testing.md) | how the tests are built and run |
| [local-models.md](dev/local-models.md) | which local models can run the assistant, as measured |
| [security.md](dev/security.md) | assets, threats, and the line of code enforcing each rule |
| [release.md](dev/release.md) | wheel, executables, checksums |

Agent-facing notes, read at the start of a session:

| Document | What it covers |
|---|---|
| [ai/STATE.md](ai/STATE.md) | current milestone, done, next, known issues |
| [ai/CONVENTIONS.md](ai/CONVENTIONS.md) | patterns to follow, with file references |
| [ai/PITFALLS.md](ai/PITFALLS.md) | mistakes already made, and what disproved them |

## Decisions

One decision per file in [adr/](adr/), never edited once accepted, superseded
instead.

| ADR | Decision |
|---|---|
| [0001](adr/0001-python-fastapi-duckdb-and-two-distribution-paths.md) | Python, FastAPI, DuckDB, and two distribution paths |
| [0002](adr/0002-svelte-and-no-ui-framework.md) | Svelte 5, hand-written components, no UI framework |
| [0003](adr/0003-no-foreign-keys-in-duckdb.md) | No foreign keys in the schema |
| [0004](adr/0004-robot-framework-for-backend-tests.md) | Robot Framework is the backend test framework |
| [0005](adr/0005-dependencies-outside-the-stack-table.md) | Dependencies not in the stack table |
| [0006](adr/0006-sha-256-repository.md) | SHA-256 repository, so the workflows check out by hand *(superseded by 0009)* |
| [0007](adr/0007-leaflet-for-the-route-map.md) | Leaflet for the route map *(accepted)* |
| [0008](adr/0008-mtp-watch-import.md) | Reading the watch over MTP *(proposed)* |
| [0009](adr/0009-sha-1-repository.md) | SHA-1 repository, and `actions/checkout` again |
| [0010](adr/0010-sets-and-lengths.md) | Storing sets and lengths, and who names the exercise *(proposed)* |
| [0011](adr/0011-backup-encryption.md) | The backup encryption is specified, not designed *(proposed)* |
| [0012](adr/0012-the-backup-file.md) | A backup is Parquet in a ZIP, and a cloud folder holds exactly two *(proposed)* |
| [0013](adr/0013-the-plain-export.md) | The plain export is CSV and JSON, unencrypted, and never a restore path *(proposed)* |
| [0014](adr/0014-the-backup-schedule-and-the-password.md) | The backup schedule is one asyncio task, and its password lives only in the OS keyring *(proposed)* |
| [0015](adr/0015-reading-a-meal-from-a-photograph.md) | A meal is read from a photograph by a local model that proposes, never records *(accepted by the agent at the owner's request)* |
| [0016](adr/0016-verifying-the-cryptography.md) | The cryptography is checked against published vectors and read back by a second implementation |
| [0017](adr/0017-open-food-facts.md) | Open Food Facts is read from v3 and Search-a-licious, and a figure that cannot be true is refused *(proposed)* |
| [0018](adr/0018-the-open-food-facts-dump.md) | The dump goes in a table of its own, out of the backup, and the importer cannot be given a URL |
| [0019](adr/0019-background-jobs-and-the-progress-stream.md) | Background jobs run in a thread, and report on one stream that ends when they do |
| [0020](adr/0020-garmin-connect-sync.md) | Garmin Connect sync: one guarded way in, and nothing claimed that was not seen *(proposed)* |
| [0021](adr/0021-query-sql.md) | `query_sql`: DuckDB's own parser decides, and a query sees no position *(proposed)* |
| [0022](adr/0022-the-assistant.md) | The built-in assistant: one loop over the MCP server's own tools *(proposed)* |
| [0023](adr/0023-charts.md) | Charts: a declared catalogue, layouts of identifiers, and the Overview *(proposed)* |
| [0024](adr/0024-session-types.md) | Session types from the samples, against the athlete's own earlier sessions *(proposed)* |
| [0025](adr/0025-progress.md) | Progress inside one session type, measured at read time *(proposed)* |
| [0026](adr/0026-a-documentation-site.md) | A documentation site built from `docs/` with Sphinx and MyST, built and published nowhere while the repository is private *(accepted by the agent at the owner's request; the repository is public since 2026-12-28, the site is not yet hosted)* |
| [0027](adr/0027-the-route-and-its-privacy-radius.md) | The route is served with its ends already removed, and drawn without tiles *(proposed)* |
| [0028](adr/0028-the-route-video-and-image.md) | The route video and image are drawn in the browser and written to the exports folder *(proposed)* |
| [0029](adr/0029-another-site-is-kept-out.md) | Another site open in the same browser is kept out of the server *(proposed)* |
| [0030](adr/0030-the-hidden-circle-is-shifted-by-a-secret.md) | The circle hidden round a route's ends is moved off them by a secret *(proposed; the remedy is the owner's)* |
| [0031](adr/0031-selecting-a-range-on-a-chart.md) | Selecting a range on a chart: the figures come from the records, by the rules the rest of the application uses *(proposed; the feature is the owner's request)* |
| [0032](adr/0032-a-fasting-counter.md) | A fasting counter: a recorded span, counted in the browser, with no stages *(the feature is the owner's; the design was decided by the agent at the owner's request)* |
| [0033](adr/0033-a-photograph-never-leaves-this-computer.md) | A photograph of a meal never leaves this computer *(accepted by the agent at the owner's request)* |
| [0034](adr/0034-the-documentation-tools-need-python-3-13.md) | The documentation tools are installed on Python 3.13 and later only *(accepted by the agent at the owner's request)* |

## Conventions for these documents

Plain Markdown that reads correctly on GitHub as it is. A documentation site is
built from these same files, never written beside them
([ADR 0026](adr/0026-a-documentation-site.md)): `docs/conf.py` adds the
navigation and points links that leave the site at the repository, in memory, and
no page carries Sphinx syntax. The build is a test, with warnings as errors, so a
link to a missing page or heading fails it. One source of truth: do not repeat content
between files, link instead. Each `docs/dev/` file opens with a three-line
summary and names the source files it describes.

`dev/mcp-tools.md` and the schema listing in `dev/database.md` are **generated**:

```sh
uv run python scripts/generate_docs.py
```

CI runs it with `--check` and fails when a committed file differs.
