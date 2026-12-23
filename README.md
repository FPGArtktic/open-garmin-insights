# open-garmin-insights

Self-hosted training and nutrition analysis for your own Garmin data. One
person, one computer, one file.

It stores your activities in a local DuckDB database, draws charts, keeps a
nutrition diary and a body-weight log, and exposes the same functions as MCP
tools, so Claude or a local model can analyse your data without you having to
copy anything anywhere.

**English and Polish. Works fully offline.**

> *Not affiliated with, endorsed by, or connected to Garmin Ltd. in any way. The
> name describes what the application reads. "Garmin" is a trademark of its
> owner. Fitatu is a functional reference for the nutrition diary only: no code,
> assets or interface was taken from it.*

---

## Status

**Early. Milestones 1 to 7 of 9 are built, but for the parts that wait on a decision (listed below); milestone 8 needs a real local model to measure and milestone 9 needs Windows.** There is no release yet and
nothing is published to PyPI. Garmin Connect sync is built, as is uploading
activity files, and these screens work against real data: the activity list and
its detail, Recovery, the nutrition diary, body weight, the assistant, Charts,
the Overview, Data and Settings. Every run, ride and session on the water is given a
type from what the watch recorded, with the reason in one sentence, and progress
is shown within one type at a time; sets and lengths for the gym and the pool are
not built yet. The route map is not built. An external MCP client can
read the data and add to the diary. The user guide is bundled and opens on a
Help screen, and an audit opens every screen in offline mode and records that
nothing leaves. Garmin sync has been tested only against a
scripted account, never against Garmin itself, and the assistant only against
scripted model endpoints, never against a real model.

Where it is going: [docs/roadmap.md](docs/roadmap.md). Where it actually is:
[CHANGELOG.md](CHANGELOG.md) and [docs/ai/STATE.md](docs/ai/STATE.md).

## What it looks like

Every picture below is generated from synthetic demo data by
[`tests/robot/ui_readme.robot`](tests/robot/ui_readme.robot), never taken by
hand, so they are regenerated whenever a screen changes. Nothing real is in
them: the only coordinates the fixtures carry are 23.5N 12.25E, empty desert,
and a test fails if anything else ever reaches the database they are made from.

| | |
|---|---|
| ![The activity list](docs/images/activities-en.png) | ![One activity](docs/images/activity-en.png) |
| **Activities** — everything uploaded, filtered by sport. | **One activity** — laps, heart-rate zones on their own ramp, and the trace coloured by the zone it is in. |
| ![The nutrition diary](docs/images/nutrition-en.png) | ![Recovery](docs/images/recovery-en.png) |
| **Nutrition** — a day by meal, against the day's targets. A figure a model guessed is marked as a guess and counted apart. | **Recovery**, in the dark theme — sleep, variability and the day's figures, with their trends. |
| ![Body weight](docs/images/weight-en.png) | ![Adding a product](docs/images/nutrition-add-en.png) |
| **Body weight** — a day can hold two figures. The one you typed is the one it reports, with what the scale recorded printed under it, and neither borrows the other's body fat. Weight is the one trend with no good direction, and it says so. | **Adding a product** — your own products first, then Open Food Facts by name or by the barcode on the packet. In offline mode the two controls that would reach the service are not there to fail. |

## Privacy, and how it is checked

This is a privacy-driven project, which is a claim worth spelling out rather
than asserting. Concretely:

- It binds to `127.0.0.1` and has no authentication layer, because it offers
  nothing to authenticate to. A test fails if that address stops being a
  loopback one.
- Offline mode makes **zero** outbound connections. All outbound traffic goes
  through one module, so the rule is enforced in one place rather than
  remembered in many, and a non-loopback request raises.
- No account, no server, no telemetry, no analytics, nothing phoned home.
- Secrets never reach the database, a log, a backup or a plain export. Every
  written artefact is searched for them by a test.
- Backups are encrypted with AES-256-GCM in the STREAM construction, keyed by
  Argon2id at RFC 9106's second recommended parameter set. No cipher, hash or
  key-derivation function is implemented here.
- The screenshots above are generated from synthetic data, and a test fails if
  anything real ever reaches the database they are made from.

**How the cryptography is checked.** Three ways, because each answers a question
the others cannot: the construction is tested end to end; the primitives are
tested against **published answers** — Project Wycheproof for AES-GCM and
RFC 9106 for Argon2, committed with their provenance and read offline; and the
**format** is read back by a **second implementation**, written in another
language from the written format rather than from the code, which must recover
the bytes and must refuse a wrong password, a flipped byte, an edited header, a
file cut inside its last record and a file whose last record is simply gone —
two different failures, because the first is caught by the record's own tag and
only the second needs the format's end marker. Each of those tests has been
shown to fail when the behaviour it describes is removed; the mutations are
listed in [docs/dev/security.md](docs/dev/security.md).

Those three are deliberately not interchangeable, and the second one is why. The
second reader shares no code with this one, but both runtimes call OpenSSL for
AES-GCM — measured here as 4.1.1 against 4.1.0 — so their agreement says the
*format* is not a private arrangement between this code and itself, and says
nothing at all about the cipher. Only the published vectors speak to the cipher,
because they are answers someone else computed, and they do not care which
library reproduces them.

**What is not claimed.** There is no certification of any kind: not FIPS 140-3,
not Common Criteria, no Evaluation Assurance Level, no evaluation body. There
has been no independent security audit, no penetration test and no side-channel
analysis. [`docs/dev/security.md`](docs/dev/security.md) states the assets, the
threats, the assumptions, **what is explicitly not defended against**, and for
each rule the line of code that enforces it and the test that fails without it.

## What it is for

- **Your data stays yours.** Your activities, meals and weight are never
  uploaded. There is no account, no server, no telemetry. The application binds
  to `127.0.0.1` and is unreachable from anywhere else. What reaches out does
  so only once you set it up or press its button: Garmin sync, which only reads;
  looking a food product up in Open Food Facts, which sends the barcode or the
  words you typed and nothing else; and the assistant's model when it is not on
  this computer -- Claude, or a model at an address you entered. Offline mode
  turns all of them off, and allows a model on this computer only.
- **It works without the internet.** Offline mode makes zero outbound
  connections: FIT files in, a local model for the assistant, and an imported
  Open Food Facts dump for food data.
- **It answers questions instead of showing dashboards.** Ask an assistant, in
  English or Polish, and it answers from the tools, naming the date range and
  the metric it used.

## Built, and not yet

| | Built | Not yet |
|---|---|---|
| Activities | list and detail, charts, heart-rate zones | the route map and the route video, which wait on a decision about the map library |
| Training analysis | session type recognised from the data, with the reason; progress *per type* — an easy run and a sprint session are not one line; grade-adjusted pace beside an outdoor run's pace | gym sets and pool lengths, which wait on a decision; a progress metric for paddling |
| Nutrition | a diary modelled on Fitatu, recipes, targets, water, Open Food Facts online and from an imported dump | the fasting counter, which waits on a decision; reading a meal from a photograph (milestone 8) |
| Body weight | log and trend | |
| Charts | a builder with saved layouts | selecting a range to read its averages, which waits on the owner |
| Assistant | Claude, or a local model over an OpenAI-compatible endpoint | measured results for local models (below) |
| Backup | encrypted, cloud-folder friendly, plus plain CSV and JSON export | |
| Watch import | from a mounted folder, read-only | talking to the watch directly, which needs a decision first |
| Help and guide | bundled, offline, in both languages | the map chapter, with the map |

### Local models

A self-hosted application whose assistant needs a paid API is only half
self-hosted, so local models are measured and the results published here: which
ones call tools correctly, and what each gets wrong. First on the list are **Gemma 4 E4B**, whose card claims native function calling, **Bielik
4.5B v3.0 Instruct**, the Polish model — half the interface is Polish and the
assistant answers in whichever language you are using — and **BitNet b1.58** for
the floor, a machine with no GPU and little memory.

Tool calling is the thing being measured, not fluency: every rule that matters
is enforced in the tool contract, so a model that writes well and cannot call a
tool is listed here as failing.

The application itself gains nothing from either: it talks to an
OpenAI-compatible endpoint, so the runtime is yours to choose. The check is
`tests/robot/llm.robot`: five questions in each language, judged on the tools
called, the rows written and the figures stated, never on wording.

| Model | Size | Endpoint | Tool calling | What it got wrong |
|---|---|---|---|---|
| BitNet b1.58 | | | not measured yet | |
| Gemma 4 E4B | | | not measured yet | |
| Bielik-4.5B-v3.0-Instruct | | | not measured yet | |
| gpt-oss 20B, the larger control | 20B; MXFP4 experts, BF16 elsewhere; 13.8 GB | llama-server (llama.cpp build 12190), CPU only, 6 threads, the gpt-oss chat template published for 120B | works: 9 of 10 | Logged the oat flakes twice — first to 12 August 2023, a date nobody mentioned, then to today — and reported only the second. In the run before it guessed meal slot 1 for "dinner" instead of reading the id from `nutrition_day`: it fails about one case a run, not always the same one. |
| Llama 3.1 8B Instruct, not on the list, measured because it was at hand | 8B; Q4_K_M; 4.9 GB | the same | fails: 3 of 10 | In four cases it wrote Python's `None` inside the JSON of a tool call; that is not JSON, the runtime could not read it, and the chat failed with a 502. Sends numbers as strings and puts a tool's name where an id belongs (`"search_food"` as a product), which the application refuses. Logged a portion to the diary when asked only for its energy. Searched in Polish for words the product does not carry, then said it was not there without trying again. |

Measured on 2026-12-23, both rows on commit `56c057a` (the assistant's rules at
version 2), with no GPU. Each row is **one run** at the runtime's default
temperature — the application sends none — so results move between runs: Llama
3.1 8B scored 4 and 6 of 10 in two earlier runs, on the application before its
last search fix and judged by checks that were still being corrected.

Measuring found faults on this side too, all fixed before the final runs. In the
application: a search for a brand and a name together, or with punctuation in
it, found nothing; the rules allowed an estimate nobody had asked for; and
`log_food_estimate` did not say where a meal's id comes from. gpt-oss went from 5
to 7 to 9 of 10 as those were fixed. In the checks themselves: dinner was taken
for lunch, `"1"` was compared with `1`, a reply that stated no figure passed, and
a terse English answer was judged not English.

Settings still marks every model unmeasured. An endpoint lists a model under
whatever name it was given — `llama3.1-8b` here, `llama3.1:8b` in Ollama — so the
application cannot tell from a name which row belongs to it.

## Installing

Nothing is published yet, so there is nothing to install. When there is, there
will be exactly two ways and no others: `uv tool install open-garmin-insights`,
or a single downloaded file per operating system that needs no Python.

**Windows and Linux.** macOS is not supported, because it cannot be tested here.

### Installing without an internet connection

The ready-made file is the simplest way: it needs no Python and no network, so
copy it across. For a `uv` install, prepare a folder of wheels on a connected
computer **of the same operating system**, from the source folder (the frontend
built first, as under "Running from source"):

```sh
uv build --wheel --out-dir wheels
uv export --format requirements.txt --no-dev --no-hashes --no-emit-project -o requirements.txt
uvx --python 3.13 pip download -r requirements.txt -d wheels --only-binary=:all:
```

Copy `wheels/` to the offline computer and install from it alone:

```sh
uv tool install --no-index --find-links wheels --python 3.13 open-garmin-insights
```

The offline computer needs `uv` itself and a Python 3.13 already installed,
because `uv` cannot download an interpreter without a network; the
`--python` in both commands must name the same version. Verified on Linux on
2026-12-23 inside a network namespace with no network at all: 57 wheels,
57 MB, installed, started with `--offline` and served the interface and the
guide. **Not yet verified on Windows.** Prepare the folder on the system it is
for: `pip download` judges platform markers by the machine it runs on, so a
folder made on Linux lacks what Windows needs.

## Running from source

```sh
git clone https://github.com/FPGArtktic/open-garmin-insights
cd open-garmin-insights
uv sync
npm --prefix frontend install
npm --prefix frontend run build
uv run open-garmin-insights
```

Add `--offline` to start in offline mode. Your browser opens on `127.0.0.1`.

## Documentation

[docs/index.md](docs/index.md) is the table of contents.

- Users: [English](docs/user/en/index.md) · [polski](docs/user/pl/index.md)
- Developers and agents: [AGENTS.md](AGENTS.md),
  [CONTRIBUTING.md](CONTRIBUTING.md),
  [architecture](docs/dev/architecture.md), [database](docs/dev/database.md),
  [API](docs/dev/api.md), [testing](docs/dev/testing.md),
  [design system](docs/dev/design-system.md), [release](docs/dev/release.md)
- Decisions: [docs/adr/](docs/adr/)

## Licence and credits

GPL-3.0-or-later. See [LICENSE](LICENSE).

Food data from [Open Food Facts](https://world.openfoodfacts.org/), under the
ODbL. Map tiles © OpenStreetMap contributors.

Written by [Mateusz Okulanis](https://github.com/FPGArtktic) <FPGArtktic@outlook.com>.
