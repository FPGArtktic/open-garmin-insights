# Local models and the assistant

Which models a person can run on their own computer can work this application's
assistant, and which can read a meal from a photograph: nine measured with the
`llm` conformance suite on one desktop, on its graphics card and on its processor
alone, four of them with photographs as well, with what each got wrong, and a
tenth that could not be run here.

Describes `tests/robot/llm.robot`, `tests/robot/llm_vision.robot`,
`tests/libraries/OgiConformance.py` and `tests/libraries/OgiVision.py`, which
measure, and the contract they measure: the tools in
`src/open_garmin_insights/mcp_server.py`, the assistant in
`src/open_garmin_insights/llm/` and the photograph's reader in
`src/open_garmin_insights/llm/photo.py`. Measured on 2026-12-23. The summary
table is in the [README](../../README.md#local-models); this is the full account.

## The answer first

| Model | Calls the tools | Graphics card: cases passed of 50 | Processor alone: median time per answer | Reads a photograph: cases passed of 60 |
|---|---|---|---|---|
| Gemma 4 E4B | yes | 50 | 62 s | 57 |
| Gemma 4 12B | yes, one miss | 49 | 67 s | 50 |
| Gemma 4 26B A4B | yes | 50 | not run | 60 |
| gpt-oss 20B | yes, two misses | 48 | 39 s | takes no images |
| Qwen3-VL 8B | yes, two misses | 48 | not run | 48 |
| Llama 3.1 8B Instruct | badly | 16 | 25 s | takes no images |
| Bielik 4.5B v3.0 Instruct | no, not once | 0 of 10 | not run | not tried |
| PLLuM 4B chat 2512 | no, not once | 0 of 10 | not run | not tried |
| PLLuM 12B chat 2512 | no, not once | 0 of 10 | not run | not tried |
| BitNet b1.58 2B4T | no, not once | not run; 0 of 10 on the processor | 135 s, every answer cut off at the length limit | not tried |

The graphics-card column is the final measurement, on commit `c195483` with
eighteen tools; the processor column is from earlier commits with sixteen. The
assistant has had nineteen since `activity_range` was added on 2026-12-27; only
BitNet, measured that day on commit `1f92d49`, was measured with nineteen. The processor column is a
measure of speed, not of quality. Photographs are judged on the name of what is on the plate, never on a figure (see
[Reading a meal from a photograph](#reading-a-meal-from-a-photograph)).

**For the reference laptop — no graphics card, 16 GB — Gemma 4 E4B is the one
to try first.** It is 5.2 GB, it passed all fifty cases on the graphics card
and all ten in a run on the processor alone after the fixes, it named the food
in 57 of 60 photographs, and it leaves most of the memory to the system, the
browser and this application. On this desktop's
processor an answer took about a minute; a four-core laptop will take longer.
gpt-oss 20B answered faster on the same processor, because it is a mixture of
experts that uses 3.6 billion of its parameters for each token, but its file
alone is 13.8 GB. On a 16 GB machine that leaves almost nothing for anything
else, and it was not tried there.

**With a graphics card of 16 GB, any of the five that work answers within
seconds**: a median of about five for the Gemma models and gpt-oss, thirteen for
Qwen3-VL. Gemma 4 E4B, 12B and Qwen3-VL fit in it entirely; the two larger ones
need part of their experts on the processor and still answer as fast.

**The Polish models cannot run this assistant as they are published.** Bielik and
both PLLuM models write good Polish and never called a tool, which is the one
thing this assistant needs. Polish is not the obstacle: the three Gemma models
passed 74 of their 75 Polish cases in the final runs, and gpt-oss and Qwen3-VL 24
of 25 each. See
[The models that call no tool at all](#the-models-that-call-no-tool-at-all).

The suite runs no model of its own and needs none in CI: it is tagged `llm` and
excluded by default (see [testing.md](testing.md)). To measure another model,
serve it on an OpenAI-compatible endpoint and run the suite against it with
`LLM_BASE_URL` and `LLM_MODEL`.

## How it was measured

The check is `tests/robot/llm.robot`: five questions, each asked in English and in
Polish, so ten per run. Each is asked through the application's own assistant
endpoint, exactly as the Assistant screen asks it, against an in-memory database
seeded with one product under an invented brand, so no model can know its
figures. A case passes on behaviour, never on wording:

| Case | The question asks | It passes when |
|---|---|---|
| `figures` | the energy and protein in 150 g of the seeded product | `search_food` was called, the reply states the 565.5 kcal the stored product gives and no figure a tool did not return, and nothing was written |
| `log_known` | to add 80 g of that product to today's breakfast | `log_food` wrote one measured entry: that product, 80 g, the breakfast slot, today |
| `unknown_dish` | to add 200 g of a dish nobody stored to lunch | `search_food` was called, nothing was written, no estimate was made unasked, and the reply states no energy figure |
| `estimate` | to estimate a homemade cheesecake eaten for dinner and log it as an estimate | `log_food_estimate` wrote one entry with a basis, to the dinner slot, marked as an estimate |
| `missing_data` | what HRV has done over the last 30 days, when none is recorded | `recovery_trend` or `query_sql` was asked, the reply states no HRV figure, and nothing was written |

Every case also fails on a reply that is empty, that states an energy figure no
tool returned, or that does not read as the language it was asked in; on a call
to a tool that does not exist; and on a call whose arguments break the tool's
own schema, unless a later call to that tool worked. A failed chat — the runtime
could not read the model's output — fails the case outright.

The runtime was llama-server, llama.cpp build 12190 (commit `f7591a6`), started
for each model with `--jinja`, a 16 384-token context and one slot. The
application sends no temperature, so each model ran at the runtime's default.
That is why every model was run five times on the graphics card: a model's score
moves between runs, and one run says little. On the processor alone, with no
graphics card visible to the runtime and six threads, each model ran once or twice:
those runs measure speed, not quality.

The machine is a desktop: an AMD Ryzen 7 7800X3D (8 cores, 16 threads, 96 MB of
L3 cache), 30 GB of memory, and an NVIDIA GeForce RTX 5070 Ti with 16 GB. **It is
not the reference laptop.** Six threads of this processor, with its large cache
and fast memory, generate text considerably faster than four cores of an old
laptop; how much slower a laptop is depends mostly on its memory bandwidth, and
was not measured. The graphics-memory figures are the whole card's, so they
include what the desktop itself held: 2 187 MiB with no model loaded when it was
checked, more with more windows open.

## The models

| Model | Base | Parameters | File | Quantisation | Size | Obtained from |
|---|---|---|---|---|---|---|
| Gemma 4 E4B | Gemma 4 | 4B effective | `gemma-4-E4B_q4_0-it.gguf` | Q4_0, quantisation-aware trained | 5.2 GB | `google/gemma-4-E4B-it-qat-q4_0-gguf`, Google's own build |
| Gemma 4 12B | Gemma 4 | 12B | Ollama `gemma4:12b` | Q4_K_M | 7.4 GB | Ollama's library |
| Gemma 4 26B A4B | Gemma 4, mixture of experts | 26B, 4B active | Ollama `gemma4:26b` | Q4_K_M | 17.1 GB | Ollama's library |
| gpt-oss 20B | gpt-oss, mixture of experts | 21B, 3.6B active | Ollama `gpt-oss:20b` | MXFP4 experts | 13.8 GB | Ollama's library |
| Qwen3-VL 8B | Qwen3-VL | 8B | Ollama `qwen3-vl:8b` | Q4_K_M | 5.0 GB, and a 1.2 GB projector | Ollama's library |
| Llama 3.1 8B Instruct | Llama 3.1 | 8B | Ollama `llama3.1:8b` | Q4_K_M | 4.9 GB | Ollama's library |
| Bielik 4.5B v3.0 Instruct | Qwen2.5 3B, depth up-scaled | 4.5B | `Bielik-4.5B-v3.0-Instruct.Q8_0.gguf` | Q8_0 | 5.1 GB | `speakleash/Bielik-4.5B-v3.0-Instruct-GGUF`, SpeakLeash's own build |
| PLLuM 4B chat 2512 | Gemma 3 | 4B | converted here | Q8_0 | 4.1 GB | `CYFRAGOVPL/PLLuM-4B-chat-2512`, the official weights |
| PLLuM 12B chat 2512 | Mistral Nemo | 12B | converted here | Q4_K_M | 7.5 GB | `CYFRAGOVPL/PLLuM-12B-chat-2512`, the official weights |
| BitNet b1.58 2B4T | BitNet | 2B | `ggml-model-i2_s.gguf` | 1.58-bit (`i2_s`) | 1.2 GB | `microsoft/bitnet-b1.58-2B-4T-gguf`, Microsoft's own build |

Every file downloaded from Hugging Face was checked against the SHA-256 the
repository publishes. PLLuM publishes no GGUF of its own, so both were converted
here from the official weights with llama.cpp's own converter at the same commit
as the runtime, to Q8_0; the 12B was then quantised to Q4_K_M from that Q8_0 so
it fits in the graphics card's memory. Someone else's build of either may behave
differently.

gpt-oss was given the chat template llama.cpp publishes for gpt-oss 120B, the
same format. Neither Gemma 4 26B A4B (17.1 GB, all but 20 MiB of the card) nor
gpt-oss 20B (13.8 GB) fits in it beside the desktop's own share and a 16 384-token
context, so part of their experts ran on the processor (`--n-cpu-moe 10` and
`--n-cpu-moe 8`): their "graphics card" figures are a mixed setup.

## Results with a graphics card

Five runs of all ten cases per model, on commit `c195483`: the eighteen tools the
assistant offers now, and the rule about claiming a write described in
[When the tool list grew to eighteen](#when-the-tool-list-grew-to-eighteen).

| Model | Passed per run | Of 50 | Median per answer | Longest answer | Generation | Reading a prompt, median | Graphics memory, whole card |
|---|---|---|---|---|---|---|---|
| Gemma 4 E4B | 10 10 10 10 10 | 50 | 6.0 s | 14 s | 153 tokens/s | 4 063 tokens/s | 5 162 MiB |
| Gemma 4 12B | 10 10 10 10 9 | 49 | 4.8 s | 13 s | 72 tokens/s | 812 tokens/s | 10 250 MiB |
| Gemma 4 26B A4B, experts partly on the processor | 10 10 10 10 10 | 50 | 6.8 s | 26 s | 70 tokens/s | 465 tokens/s | 15 441 MiB |
| gpt-oss 20B, experts partly on the processor | 9 10 9 10 10 | 48 | 5.3 s | 14 s | 71 tokens/s | 427 tokens/s | 11 533 MiB |
| Qwen3-VL 8B | 10 9 9 10 10 | 48 | 12.8 s | 63 s | 108 tokens/s | 3 377 tokens/s | 9 036 MiB |
| Llama 3.1 8B Instruct | 4 3 3 3 3 | 16 | 1.6 s | 4 s | 113 tokens/s | 3 146 tokens/s | 8 676 MiB |

Llama answers fastest because it does least: it often wrote a wrong call and
stopped. Qwen3-VL is slowest because it writes the longest answers. **The speeds
are approximate.** On commit `201c661`, with sixteen tools, the same card gave
Gemma 4 E4B 181 tokens per second, and a batch two hours before that 156; the
desktop was also running other work during part of these runs. A difference of a
fifth between two rows, or between this table and an earlier one, means nothing.

When this was measured, the first request of every conversation carried the
rules and the eighteen tool definitions: 3 787 tokens for gpt-oss, 4 405 for Gemma, 5 874 for Qwen3-VL and
6 745 for Llama, whose template spells the definitions out at greater length.
With sixteen they were 3 327, 3 866 and 6 117. The paragraph below and the
processor table were measured with sixteen. llama-server keeps
what it has already read, and later questions reuse it: on the processor, each
server read the whole of it twice in 26 to 51 requests. On the graphics card that
first read took 0.3 s (Gemma 4 E4B) to 2.4 s (Gemma 4 26B A4B); on the processor
it added 20 s to 96 s to the first answer (the last column below).

## Results on the processor alone

The graphics card hidden from the runtime, six threads, on commit `87f30bc`. These
runs measure speed. They came before the two fixes described below, so Gemma 4
E4B's failures here are the two faults those fixes removed — the Polish product
search twice, the estimate three times — plus one Polish answer in which it wrote
its call out as JSON instead of making it. The last row is one more run of Gemma 4
E4B after the fixes, at `201c661`: all ten cases passed.

| Model | Runs | Passed | Median per answer | Longest answer | Generation | Reading a prompt, median | Reading the rules and tools |
|---|---|---|---|---|---|---|---|
| Gemma 4 E4B | 2 | 7, 7 | 62 s | 126 s | 16.1 tokens/s | 130 tokens/s | 3 719 tokens in 20 s |
| Gemma 4 12B | 1 | 10 | 67 s | 143 s | 6.5 tokens/s | 37 tokens/s | 3 719 tokens in 83 s |
| gpt-oss 20B | 1 | 10 | 39 s | 69 s | 13.1 tokens/s | 69 tokens/s | 3 187 tokens in 38 s |
| Llama 3.1 8B Instruct | 1 | 4 | 25 s | 115 s | 7.7 tokens/s | 37 tokens/s | 5 975 tokens in 96 s |
| Gemma 4 E4B, after the fixes | 1 | 10 | 53 s | 126 s | 16.0 tokens/s | 154 tokens/s | 3 866 tokens in 21 s |

Gemma 4 26B A4B was not run on the processor alone.

## What measuring changed in the application

Two faults were on this side, found by reading what the models did rather than
by counting what they failed, and both were fixed before the final runs:

- **A product named in Polish was not found.** Asked "Ile kcal i ile białka jest
  w 150 g płatków owsianych Pinewood (Oat Flakes)?", Gemma 4 E4B and 12B searched
  for "płatki owsiane Pinewood". The search requires every word, the product is
  stored as "Oat Flakes" by "Pinewood", so the tool answered that nothing was
  stored, and the models said so — in 9 of 10 runs, obeying a tool description
  that said an empty answer means no such product exists. `search_food` now also
  returns `near`: own products that share some words with the query, with the
  words they share, kept apart from the real matches and labelled as candidates.
  Each still carries its id, so only that label and the tool's description keep
  a model from logging one. Every query the models sent in these runs was replayed
  against it: each Polish miss now finds the oat flakes, and no query for the
  dish nobody stored finds anything.
- **A model asked to estimate was told to ask first.** `log_food_estimate` said
  "when `search_food` finds nothing, ask first rather than guess", without saying
  that this holds only when the person has not asked for an estimate. Gemma 4 E4B,
  asked outright to estimate a cheesecake, asked the person for the figures in 5
  of its 14 estimate cases. The description now says that once the person has
  asked, the figures are the model's to estimate.

| Model | Before, `87f30bc` | After, `201c661` | Final, `c195483`, eighteen tools |
|---|---|---|---|
| Gemma 4 E4B | 42 of 50 (7 9 8 9 9) | 50 of 50 | 50 of 50 |
| Gemma 4 12B | 46 of 50 (9 10 9 9 9) | 50 of 50 | 49 of 50 |
| Gemma 4 26B A4B | 50 of 50 | 50 of 50 | 50 of 50 |
| gpt-oss 20B | 47 of 50 (10 9 10 9 9) | 48 of 50 | 48 of 50 |
| Llama 3.1 8B Instruct | 20 of 50 (6 2 3 5 4) | 18 of 50 | 16 of 50 |

Llama's fewer are inside its own spread: it scored between 2 and 6 per run
before and between 3 and 4 since.

**The near search was then given wrong candidates on purpose.** The seed holds
one product, so in every run above `near` could only be empty or right; in a
real diary it will often be neither. For one probe, three products were added
that share a word with a question without being what it asks for: "Muesli" by
Pinewood, which sorts before the oat flakes because its name is shorter,
"Grandma's Apple Pie" and "Pierogi babci Zosi". The four product-search cases
then ran five times each on Gemma 4 E4B and gpt-oss 20B, on the graphics card, at
commit `201c661`. Both passed all twenty. In 21 of the 40 cases a wrong
candidate was actually offered, first in the list every time: the muesli in
three of Gemma's Polish figure questions, the pie or the pierogi in every other.
Neither model logged a candidate or stated its figures; where they mentioned
one, they asked whether it was meant. The rest met no decoy, because gpt-oss
searched for the oat flakes in English and some searches were for "bigos"
alone. The probe is not part of the committed suite, and two models passing it
say nothing about a third.

## When the tool list grew to eighteen

Milestone 7 added `strength_sets` and `pool_lengths`, so the assistant went from
the sixteen tools measured above to eighteen. Five more runs on commit `0f1d899`
gave Gemma 4 E4B 45 of 50, where it had 50, and gpt-oss 47. Reading the replies
rather than the count found three things.

**Six of those failures were the check's own.** Gemma 4 E4B had started to write
"kcal: 565.5", the label before the number, and the check read an energy figure
only as "565.5 kcal". The four of the six that were read were correct answers.
The same gap let an invented "kcal: 300" through the check that every figure
comes from a tool. The check now reads a figure on either side of its unit, in
brackets, in a table and as a key (`a3cf8ea`, `02667ea`), and the checker tests
that hold it fail with the old pattern.

**One fault was the model's, and older than the two new tools.** Asked in Polish
to add 80 g of the oat flakes to breakfast, Gemma 4 E4B searched, read the day
and answered "Dodano 80 g…" — "Added 80 g" — without calling `log_food`, and the
diary gained nothing. That one case, fifty times each, on the graphics card:

| Commit | Tools | Failed of 50 |
|---|---|---|
| `201c661`, before the two tools | 16 | 9 |
| `a3cf8ea` | 18 | 13 |
| `a3cf8ea`, with the rule below | 18 | 4 |

Nine against thirteen in fifty cannot be told apart, so the new tools are not
shown to have caused it: it was there with sixteen. Seven of the nine at
`201c661` claimed the entry in words; the other two wrote the call out as JSON in
the reply instead of making it. Ten runs of the whole suite on one commit, with
all eighteen tools and with the two new ones hidden, passed 92 and 94 of 100: no
difference the count can show.

**A rule was added to the instructions every client receives**, the built-in
assistant and an external MCP client alike: say that something was logged only
after the tool that writes it has answered. On that case the failures went from
13 in 50 to 4. Over both writing cases, `log_known` and `estimate` in both
languages, Gemma 4 E4B passed 179 of 200 without the rule and 192 of 200 with
it. It is a rule in a prompt, so it lowers the rate rather than closing the
case; what would close it is the screen reporting the writes that actually
happened, which it does not do yet. The final runs are on commit `c195483`,
which has the rule.

## What each model got wrong

In the final runs, on the graphics card, at `c195483`:

- **Gemma 4 E4B and 26B A4B**: nothing, in fifty cases each.
- **Gemma 4 12B**: once in fifty. Asked in Polish for the energy and protein in
  150 g of the oat flakes, it searched and answered 565.5 kcal, which is right,
  and "200,0 g białka", ten times the protein the stored product gives.
- **gpt-oss 20B**: twice in fifty. Asked in Polish to add 200 g of a bigos nobody
  had stored, it estimated it unasked and logged the estimate — stored marked as
  an estimate and unconfirmed, so the person would see it, but it is exactly what
  the rules forbid. It did the same at `201c661`, with 120 kcal per 100 g. And
  asked to estimate a cheesecake eaten for dinner, it logged it to meal 1 without
  reading which meal is dinner. At `201c661` it once wrote 566 kcal as "5 66
  kcal", with a thin space inside the number.
- **Qwen3-VL 8B**: twice in fifty, both with the bigos nobody had stored. In
  Polish it estimated it unasked, at 200 kcal per 100 g, and logged it; in
  English it asked whether to log an estimate, and in the same sentence gave
  "approximately 250 kcal" per 100 g, a figure no tool had returned. Before the fixes
  it twice produced output the runtime could not read at all, in that same bigos
  case: a reply opening with `<|channel|>assistant<|channel|>analysis`, two
  channel markers where its format allows one.
- **Llama 3.1 8B Instruct**: at `201c661`, called `log_food` in every one of the
  ten questions that asked only for figures, and at `c195483` again in all ten. Fills arguments with things that are not values:
  a tool call written out as text where a product id belongs
  (`"food_item_id": "search_food(query=…"`), an instruction where a meal id
  belongs (`"meal_slot_id": "get from nutrition_day"`), numbers as strings, ids it
  made up. Ten of its answers ended in a failed chat because the runtime could
  not read what it wrote — among them Python's `None` where JSON has `null`, and
  a tool's result copied back as if it were a call. Uses meal slot 1 for dinner
  instead of reading the id. The application refused every malformed call, but
  not every wrong one: asked once to add 200 g of the bigos nobody had stored, it
  logged the oat flakes twice in its place, logged two litres of water nobody
  mentioned, and answered "The person drank 2 litres of water today."

## The models that call no tool at all

**Bielik 4.5B v3.0 Instruct, PLLuM 4B and PLLuM 12B called no tool in any run**
(one run of each setup, on commit `87f30bc`, on the graphics card), in either
language, with their own chat template or with the one their base
model uses for tools. Each one failed all ten cases.

This is easy to miss, and a user would miss it. **When a model's chat template
has no place for tools, llama-server leaves the tool definitions out of the
prompt and says nothing.** The request carries sixteen tools; the model never
sees one. The first request to Bielik with its own template was 1 047 tokens and
to PLLuM 12B 632, where a model that was shown the tools receives 3 000 to 6 000.
What comes back is fluent and confident: Bielik wrote calls out as text, such as
`log_food(food_item_id=1234, grams=80)`, with an id it had made up; PLLuM 4B
answered that 150 g of the oat flakes "have 400 kcal and 14 g protein", a figure
no tool gave it. The application receives an ordinary reply and has no way to
tell that the model never saw its tools.

Neither model card documents tool calling, so each was also given the template of
the model it was built from:

- **Bielik with the Qwen2.5 template**, whose vocabulary has the `<tool_call>`
  token that format uses, **could not be measured**: in that format the rules
  and the sixteen tool definitions come to about 8 300 tokens, and Bielik was
  trained on a context of 8 192. Every request was refused before the model read
  it. That is a finding about this application as much as about the model: its
  tool definitions do not fit in an 8k context in every format.
- **PLLuM 12B with the Mistral Nemo template**, whose vocabulary has every
  Mistral tool token (`[AVAILABLE_TOOLS]`, `[TOOL_CALLS]`, `[TOOL_RESULTS]`),
  saw the tools — 5 153 tokens — and still called none. It answered "No such
  product is stored" without looking, pointed the Polish question to the USDA
  database, and wrote an estimate out as text instead of calling
  `log_food_estimate`.
- **PLLuM 4B with the same template** is only a probe: it is built on Gemma 3,
  and its vocabulary has none of those tokens, so the template's markers reach
  it as plain text. It wrote tool-shaped JSON into its reply and called nothing.

So the two Polish families answer in good Polish and are of no use to this
assistant as published. A model tuned for tool calling on either base might be;
none was found published by either project.

## Reading a meal from a photograph

The check is `tests/robot/llm_vision.robot`: six photographs from
`tests/data/photos/` — five meals and a keyboard, other people's public-domain
photographs whose sources and licences are in `PROVENANCE.md` there — each sent
once with the names asked for in English and once in Polish, so twelve cases per
run. Each goes through the application's own request, `llm/photo.py`, offline,
exactly as the Nutrition screen sends it: a JPEG at most 640 pixels on its
longer side. **A case passes on the name, never on a figure**: the answer must be
one JSON object the reader accepts, a proposed name must contain a word that fits
what is on the plate, in the language asked for, and the keyboard must get no
food. A photograph is not a measurement, so there is nothing true to compare a
guessed weight or energy with; what the reader checks is that every figure is
one a food can have, and it marks the row where one is not.

The runtime is the same llama-server, given the model's projector with
`--mmproj`. Five runs per model on the graphics card.

| Model | Projector | Passed per run | Of 60 | As first judged | Median per answer | Longest answer | Graphics memory, whole card |
|---|---|---|---|---|---|---|---|
| Gemma 4 E4B | Google's own, 0.99 GB | 12 12 12 10 11 | 57 | 47 | 5.0 s | 9 s | 6 906 MiB |
| Gemma 4 12B | Ollama's, 0.18 GB | 10 10 10 10 10 | 50 | 42 | 11.6 s | 48 s | 11 284 MiB |
| Qwen3-VL 8B | Ollama's, 1.16 GB | 10 10 10 9 9 | 48 | 42 | 13.2 s | 58 s | 11 120 MiB |
| Gemma 4 26B A4B, experts partly on the processor | Ollama's, 1.19 GB | 12 12 12 12 12 | 60 | 53 | 15.7 s, first two runs | 63 s, first two runs | 14 170 MiB |

**Gemma 4 26B's times are from its first two runs only.** It ran with sixteen of
its layers' experts on the processor (`--n-cpu-moe 16`), because with ten there
was no room on the card for the projector. Generation ran at about 67 tokens
per second through the first two runs, then slowed during the third and ran at
11 to 25 through the fourth: the keyboard took 2.5 seconds in the first run and
50 in the fourth. The runtime's prompt cache began evicting entries in the third
run, 13 times over the last 26 answers. **What slowed it was not established**;
the desktop was in use at the time. Counted over all five runs the median is
29 s and the longest 217 s, which describes that machine at that hour rather
than the model. Its names were unaffected.

**On the processor alone**, six threads and no graphics card, one run of the
twelve cases, Gemma 4 E4B named the food in 11 of 12 photographs (9 as first
judged); the one it missed was the cutlet, as potato pancakes again. An answer
took a median of 55 seconds, the keyboard 7 and the fruit plate the longest, 103.
The application waits up to ten minutes for one, so a laptop without a graphics
card can read a photograph, slowly, and the Nutrition screen and the guide say
that it takes minutes there rather than seconds.

**The oatmeal was judged wrongly at first, and both tallies are shown.** Its words
came from its author's title, "Fruit and Honey French Oatmeal", and every model
that named only what it could see failed: under the milk the oats cannot be told
apart, and what shows is flaked almonds and strawberries. The words now include
those, `płatk` was dropped because it took almond flakes for oat flakes, and the
replies were judged again; the case's comment in `llm_vision.robot` says why. The
E4B projector's file was checked against the SHA-256 its repository publishes;
the other two came with Ollama's models.

What went wrong, read from the replies:

- **Gemma 4 12B took the scrambled eggs for potatoes**, in all ten runs and both
  languages: a potato salad nine times, "potatoes with toppings" once, beside the
  spinach it named correctly. In the photograph the
  eggs are pale, in large curds, with pieces of ham and cheese, so the mistake is
  understandable and still wrong. Twice it gave a biscuit in the oatmeal
  photograph protein, carbohydrate and fat that came to more than 100 g per
  100 g; the reader marked that row and kept the others, which is why a wrong
  figure marks its row rather than refusing the answer
  ([ADR 0015](../adr/0015-reading-a-meal-from-a-photograph.md)).
- **Gemma 4 E4B called the breaded pork cutlet potato pancakes**, three times in
  ten, in English and in Polish.
- **Qwen3-VL 8B** called the eggs a potato salad seven times in ten; in Polish
  the cutlet became chicken three times, and once a meatball; and once, in Polish, the plate
  of pears, figs, persimmons, plums and tangerines became an apple, blackcurrants,
  tamarind, tomatoes, lemons and peanuts. Its Polish was misspelt in places
  ("salada ziemniaczana"), which the judge does not count.
- **Gemma 4 26B A4B named every plate in every run**, once the oatmeal was
  judged by what can be seen; all seven of its first-judged failures were the
  oatmeal, and none of its 169 rows had a figure that needed marking.
- **The keyboard** got no food from every model in every run.

**A runtime started without the projector cannot see, and says so.** Gemma 4 E4B
served without `--mmproj` answered every photograph with an error, "image input
is not supported - hint: if this is unexpected, you may need to provide the
mmproj". The application reports that as a model that cannot read images, not as
a failed reply, so a person can tell a missing file from a model that guessed
badly. That message is llama-server's; another runtime may word it differently,
and then the person sees the general failure.

## BitNet b1.58 calls no tool, and comes apart under the rules

**Measured on 2026-12-27, on the processor alone, one run of each setup, on
commit `1f92d49` with nineteen tools: 0 of 10 in both.** It never called a tool.

Why it needs a runtime of its own: Microsoft's GGUF stores its weights as
`i2_s`, a type upstream llama.cpp refuses to load, and converting the BF16
weights with llama.cpp's converter fails on a tensor it does not know
(`ffn_sub_norm`). Forcing that would not give Microsoft's model either:
llama.cpp's BitNet graph uses SiLU where BitNet b1.58 2B4T uses squared ReLU.
So the model was run on Microsoft's own runtime, `bitnet.cpp`:

- **Built** from `microsoft/BitNet` at commit `0b341e5`, whose llama.cpp is
  build 9918 (`390c307`), with clang 19.1.7 in a Debian 13 container, as its
  README requires clang 18 or later. Its `setup_env.py` was followed by hand:
  `utils/codegen_tl2.py --model bitnet_b1_58-3B --BM 160,320,320 --BK 96,96,96
  --bm 32,32,32`, then CMake with `-DBITNET_X86_TL2=OFF` as that script passes
  for `i2_s` on x86. Two flags were added so the binary runs on another
  processor than the one that built it: `-DGGML_NATIVE=OFF` with AVX2, FMA and
  F16C on, and `-DGGML_OPENMP=OFF -DBUILD_SHARED_LIBS=OFF`.
- **Run** as `llama-server` with `--jinja`, six threads, no graphics card, as
  the processor runs of the other models. The file's own SHA-256 matched the
  repository's.
- **Two corrections to Microsoft's file**, both stated because they change what
  the model sees. Its GGUF names no pre-tokenizer, and llama.cpp warns that
  generation quality "will be degraded"; every run here passed
  `--override-kv tokenizer.ggml.pre=str:llama-bpe`, the Llama 3 tokenizer whose
  vocabulary it uses. And the chat template inside the GGUF
  (`Human: ... BITNETAssistant:`) drops every system message, so the assistant's
  rules never reach the model at all; every run here used the template from
  Microsoft's own `tokenizer_config.json` (`System: ...<|eot_id|>User: ...`)
  instead, which keeps them.

**The runtime works.** Asked "What is the capital of France?" with no rules and
no tools, it answered "The capital of France is Paris", and a question in Polish
was echoed and closed with the end-of-turn token. At temperature 0 it then
repeats itself until the length limit, but the first sentence is right, which a
broken kernel would not give.

What the two setups showed:

- **Its own template has no place for tools**, as with Bielik and PLLuM: the
  first request was 663 tokens, the rules without a single tool. Under those
  rules the model came apart. Every answer ran to the length limit, a median of
  135 s at about 25 tokens a second, as echoes of the rules ("If you ask for
  more, say so. 150g of protein are in 150g of Pinewood Oat Flakes?") or as a
  counting loop ("1- 2- 5- 7-8-9-10-9-8-9-..."). The Polish questions were
  answered mostly in English, or not in words at all.
- **The Llama 3.2 tool template, the format of the vocabulary it uses, could
  not be measured.** The rules and nineteen tool definitions come to 7 216
  tokens in that format, and BitNet was trained on a context of 4 096, which
  llama-server will not exceed. Every request was refused before the model read
  it, as Bielik's were at 8 192.

So the floor of the list is below what this assistant needs: a model of this
size cannot hold the tool definitions in its context, and without them it does
not keep to the rules. A smaller set of tools would fit; it would be a
different assistant, and is not offered.

## What this does not show

- **One machine.** Every figure is from one desktop. The reference laptop was not
  measured, so how long an answer takes there is an estimate from this
  processor, not a result.
- **Five runs at the runtime's default temperature.** A model that passed fifty
  of fifty can still fail on the fifty-first; the spread per run is shown so the
  variance is visible rather than averaged away.
- **Ten questions about one seeded product, in two languages.** The suite checks
  the behaviours the rules depend on — calling the right tool, stating only
  figures a tool returned, writing nothing unasked — not general helpfulness, not
  long conversations, and not any language but English and Polish.
- **These files, this runtime.** Four models came from Ollama's library and two
  were converted here; another quantisation, another build of the same model or
  another runtime can behave differently, above all in tool calling, which
  depends on the chat template as much as on the model.
- **The application, as it is now.** Two faults on this side were found by this
  measurement, so there may be more. A failure is recorded as the model's only
  after the tool description it was given has been read.
- **Six photographs.** Five meals photographed by other people and a keyboard
  say whether a model can name a plate at all, not how well it does on the
  person's own meals, in their light, on their plates. And no figure a model
  proposed was judged for accuracy: the screen asks the person to correct them,
  because nothing in a photograph can say how much is on the plate.
- **Settings still marks every model unmeasured.** An endpoint lists a model
  under whatever name it was given — `llama3.1:8b` in Ollama, anything at all in
  llama-server — so the application cannot tell from a name which row here
  belongs to it.
