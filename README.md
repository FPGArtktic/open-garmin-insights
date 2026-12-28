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

**Early. Milestones 1 to 8 of 9 are built, but for the parts that wait on a decision (listed below); milestone 9 has been run on Windows 11, and CI passes on GitHub on Windows and Linux.** The first release, 0.1.0, is one
ready-made file per operating system on the
[Releases page](https://github.com/FPGArtktic/open-garmin-insights/releases);
nothing is published to PyPI. Garmin Connect sync is built, as is uploading
activity files, and these screens work against real data: the activity list and
its detail, Recovery, the nutrition diary, body weight, the assistant, Charts,
the Overview, Data and Settings. Every run, ride and session on the water is given a
type from what the watch recorded, with the reason in one sentence, and progress
is shown within one type at a time; a gym session shows its sets and a pool swim
its lengths. A meal can be read from a photograph by a model on this computer
and corrected before it is saved. A route is drawn from the watch's positions with
the stretch around its start and finish left out, over an OpenStreetMap street
map (on a plain background offline), and it can be saved as a short video or a
picture to share, with the same stretch left out. An external MCP
client can read the data and add to the diary. The user guide is bundled and opens on a
Help screen, and an audit opens every screen in offline mode and records that
nothing leaves. Garmin sync has been tested only against a
scripted account, never against Garmin itself. The assistant and the photograph
have been measured against real local models on one desktop
([results](#local-models)), never against Claude.

Where it is going: [docs/roadmap.md](docs/roadmap.md). Where it actually is:
[CHANGELOG.md](CHANGELOG.md) and [docs/ai/STATE.md](docs/ai/STATE.md).

## What it looks like

Every picture below is generated from synthetic demo data by
[`tests/robot/ui_readme.robot`](tests/robot/ui_readme.robot), never taken by
hand, so they are regenerated whenever a screen changes. Nothing real is in
them: every coordinate the fixtures carry lies within about five kilometres of
23.5N 12.25E, empty desert, and a test fails if anything else ever reaches the
database they are made from.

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
| Activities | list and detail, charts, a stretch selected on them and read from every recorded sample, heart-rate zones, the route without its ends over an OpenStreetMap street map, and the route as a video or a picture, made on this computer | |
| Training analysis | session type recognised from the data, with the reason; progress *per type* — an easy run and a sprint session are not one line; grade-adjusted pace beside an outdoor run's pace; the sets of a gym session and the lengths of a pool swim | a progress metric for paddling |
| Nutrition | a diary modelled on Fitatu, recipes, targets, water, Open Food Facts online and from an imported dump; a meal read from a photograph by a model on this computer, corrected before it is saved | matching a photographed food to your own products, which waits on a decision |
| Body weight | log and trend | |
| Fasting | a counter with a goal you choose, both directions at once, and a list of past fasts | |
| Charts | a builder with saved layouts | |
| Assistant | Claude, or a local model over an OpenAI-compatible endpoint | measured results for local models (below) |
| Backup | encrypted, cloud-folder friendly, plus plain CSV and JSON export | |
| Watch import | from a mounted folder, read-only | talking to the watch directly, which needs a decision first |
| Help and guide | bundled, offline, in both languages | |

### Local models

A self-hosted application whose assistant needs a paid API is only half
self-hosted, so local models are measured and the results published here: which
ones call tools correctly, which can read a meal from a photograph, and what
each gets wrong. Tool calling is the thing
being measured, not fluency: every rule that matters is enforced in the tool
contract, so a model that writes well and cannot call a tool is listed here as
failing.

The application itself gains nothing from any of them: it talks to an
OpenAI-compatible endpoint, so the runtime is yours to choose. The check is
`tests/robot/llm.robot`: five questions in each language, judged on the tools
called, the rows written and the figures stated, never on wording.

| Model | Size | Endpoint | Tool calling | Reads a photograph | What it got wrong |
|---|---|---|---|---|---|
| Gemma 4 E4B | 4B effective; Q4_0; 5.2 GB | llama-server | works: 50 of 50 | works: 57 of 60 | Took a breaded pork cutlet for potato pancakes, three times in ten. |
| Gemma 4 12B | 12B; Q4_K_M; 7.4 GB | llama-server | works: 49 of 50 | works: 50 of 60 | Once gave ten times the protein the stored product has. Took scrambled eggs for potatoes every time. |
| Gemma 4 26B A4B | 26B, 4B active; Q4_K_M; 17.1 GB | llama-server | works: 50 of 50 | works: 60 of 60 | Nothing in the final runs. Needs part of its experts on the processor beside a 16 GB card. |
| gpt-oss 20B | 21B, 3.6B active; MXFP4; 13.8 GB | llama-server | works: 48 of 50 | takes no images | Once estimated and logged a dish nobody had asked it to estimate. Once logged a dinner to the wrong meal. |
| Qwen3-VL 8B | 8B; Q4_K_M; 5.0 GB and a 1.2 GB projector | llama-server | works: 48 of 50 | works: 48 of 60 | Twice gave or logged a figure for a dish nobody had stored. Called scrambled eggs a potato salad seven times in ten. |
| Llama 3.1 8B Instruct | 8B; Q4_K_M; 4.9 GB | llama-server | fails: 16 of 50 | takes no images | Calls `log_food` when asked only for figures. Fills arguments with text that is not a value. Replies the runtime could not read. Once logged a stored product and two litres of water in place of a dish it lacked. |
| Bielik 4.5B v3.0 Instruct | 4.5B; Q8_0; 5.1 GB | llama-server | none: 0 of 10 | not tried | Never called a tool; wrote calls out as text, with ids it made up. Its own template has no place for tools, and in its base model's format the tool definitions do not fit its 8 192-token context. |
| PLLuM 4B chat 2512 | 4B; Q8_0; 4.1 GB | llama-server | none: 0 of 10 | not tried | Never called a tool; stated figures no tool had given it. |
| PLLuM 12B chat 2512 | 12B; Q4_K_M; 7.5 GB | llama-server | none: 0 of 10 | not tried | Never called a tool, even given its base model's tool template, whose tokens it has. |
| BitNet b1.58 2B4T | 2B; 1.58-bit; 1.2 GB | Microsoft's `bitnet.cpp` | none: 0 of 10, on the processor | not tried | Never called a tool. Its own template drops the tools and, in Microsoft's GGUF, the rules too; in the Llama 3 format the tool definitions take 7 216 tokens of its 4 096-token context. Under the rules alone every answer ran on until it was cut off. |

Measured on 2026-12-23 on one desktop with llama-server (llama.cpp build
12190): five runs of all ten cases per model on an RTX 5070 Ti, on commit
`27edaaf`, and one run of each Polish model; for photographs, five runs of
twelve cases, six photographs in two languages, judged on the name of what is on
the plate and never on a figure. On the processor alone, Gemma 4 E4B read a
photograph in a median of 55 s, the longest in 103 s, and named 11 of 12. On the processor alone, six
threads, an answer took a median of 39 s with gpt-oss 20B, 62 s with Gemma 4
E4B and 67 s with Gemma 4 12B, and Gemma 4 E4B passed all ten cases there in a
run after the fixes below. **On a laptop without a graphics card, Gemma 4 E4B is
the one to try first.** How it was measured, the speeds, the files, what
each model did and what the measurement does not show are in
[docs/dev/local-models.md](docs/dev/local-models.md).

Measuring found faults on this side too, all fixed before the final runs. In the
application: a search for a brand and a name together, or with punctuation in
it, found nothing; a product asked for by its Polish name was reported as not
stored; the rules allowed an estimate nobody had asked for, and a model asked
for one was told to ask first; and `log_food_estimate` did not say where a
meal's id comes from. In the checks themselves: dinner was taken for lunch,
`"1"` was compared with `1`, a reply that stated no figure passed, and a terse
English answer was judged not English. When the tool list grew from sixteen to
eighteen, the check read "kcal: 565.5" as no figure at all, and was fixed; and a
model that said in Polish it had added an entry it never wrote turned out to do
so with sixteen tools as well. A rule now tells every client to say something
was logged only after the tool has answered, which cut that from 13 times in 50
to 4.

Settings still marks every model unmeasured. An endpoint lists a model under
whatever name it was given — `llama3.1:8b` in Ollama, anything at all in
llama-server — so the application cannot tell from a name which row belongs to it.

## Installing

There are exactly two ways and no others: a single downloaded file per
operating system that needs no Python, from the
[Releases page](https://github.com/FPGArtktic/open-garmin-insights/releases), or
`uv tool install open-garmin-insights`. The second waits for the project to be
on PyPI, which it is not yet. Step by step, including the one extra step on
Linux: [Installing the application](docs/user/en/installation.md).

**Windows and Linux.** macOS is not supported, because it cannot be tested here.

### Installing without an internet connection

The ready-made file is the simplest way: it needs no Python and no network, so
copy it across. For a `uv` install, prepare a folder of wheels on a connected
computer **of the same operating system**, from the source folder (the frontend
built first, as under "Running from source"):

```sh
uv build --wheel --out-dir wheels
uv export --format requirements.txt --no-default-groups --no-hashes --no-emit-project -o requirements.txt
uvx --python 3.13 pip download -r requirements.txt -d wheels --only-binary=:all:
```

Copy `wheels/` to the offline computer and install from it alone:

```sh
uv tool install --no-index --find-links wheels --python 3.13 open-garmin-insights
```

The offline computer needs `uv` itself and a Python 3.13 already installed,
because `uv` cannot download an interpreter without a network; the
`--python` in both commands must name the same version. Verified on
2026-12-27 on both systems, each with no network at all while installing: on
Linux inside a network namespace, 57 wheels and 58 MB; on Windows 11 with every
outbound connection blocked by its firewall, 58 wheels and 44 MB. Both
installed, started with `--offline` and served the interface and the guide.
Prepare the folder on the system it is for: `pip download` judges platform
markers by the machine it runs on, so a folder made on Linux lacks what Windows
needs.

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
