# 0015. A meal is read from a photograph by a local model that proposes, never records

Status: Accepted (2026-12-27, by the agent on the owner's behalf under "podejmuj
sam decyzje"; the open question below is answered in "Decided, 2026-12-27")

Date: 2026-12-21

## Context

The project owner asked, on 2026-12-21, for three things, in these words and in
this order:

1. "DO ROZPOZNANIA DAN i kcal mozna byloby uzyc lokalnego modelu wizyjnego" — a
   **local** vision model could be used to recognise dishes and energy.
2. "i oszacowac kcal bialko itd" — and to estimate the energy, the protein and
   so on.
3. "i zeby byla korekcja jak w fitatu" — and that there be a **correction step,
   the way Fitatu has one**.

Everything else in this document is a consequence drawn here, not something the
owner asked for. The three above are the requirement; the rest is this
repository's reading of how to meet it without breaking what it already
promises. Where a reading could reasonably have gone the other way, it is marked.

The constraint it has to be read against is hard constraint 6, which this
project has kept since its first commit: **the model never invents a nutrition
value.** Energy and macronutrients come from a stored product. The diary
enforces it in the tool contract rather than in a prompt, because an external
MCP client never sees the built-in system prompt: `log_food` has no energy
argument at all, and `log_food_estimate` is the only route by which a guessed
figure can be stored, always with `estimated = true` and a `basis` text.

A photograph of a plate is a description. A description is not a measurement.
So the question this decision answers is not "may a model read a photograph" —
it may — but "what may the reading be allowed to do".

## Decision

**The model proposes; the user records.** Every figure a vision model returns —
the dish, the weight, the energy, the protein, the carbohydrate, the fat —
arrives on screen as an editable proposal, and nothing reaches the database
until the user accepts it. This is hard constraint 6 applied unchanged, not an
exception carved out of it.

**The photograph goes to a loopback address by default.** A picture of a plate
is a picture of somebody's kitchen, their table and sometimes their family. It
is sent to the same OpenAI-compatible endpoint the assistant already uses, with
an image part in the message, so the application gains no dependency: a
vision-capable model served by Ollama or llama.cpp is the user's own business,
exactly as the text model is. The Claude backend may be offered for this only
behind an explicit, per-use choice that says the photograph leaves the computer.
In offline mode it is not offered at all, while a loopback vision model keeps
working, because a local model is not a network service.

**A proposal that matches a stored product uses the product's figures.** If the
model says "oats, about 80 g" and `food_item` holds oats, the energy comes from
the stored row and only the *weight* stays a guess.

> This is the one reading in this document that reverses an earlier sentence,
> and it is this repository's reading, not the owner's. The first draft of this
> specification said that an entry from a photograph is flagged `estimated`. Taken literally, that would mark an entry whose energy
> came from a stored product as a guess, which is the opposite of what the flag
> means everywhere else in the application. The reading adopted here is that the
> flag follows the *figures*, not the camera: a measured product with a guessed
> weight is an ordinary entry whose weight the screen says was guessed. **It
> needs the owner's confirmation**, because the other reading — that anything a
> photograph started is an estimate for ever — is defensible too, and is simpler
> to explain.
>
> **Answered on 2026-12-27 the other way**: a matched food takes the product's
> figures and stays an estimate. See "Decided, 2026-12-27" at the end.

**What is saved from a guess is saved as one.** A dish in no product at all goes
through `log_food_estimate` and no other route, with `estimated = true` and a
`basis` naming the photograph and what the model claimed. The entry stays "to
confirm" until the user accepts or corrects it, and the day's totals keep
guessed energy apart from measured energy, which they already do.

**Correction is the feature, not an escape hatch.** The proposal screen shows
one row per dish with its weight and its four figures, each editable, each
removable, plus "add a dish the model missed". A model that names three dishes
out of four is useful; a model whose output cannot be fixed is worse than no
model, because it writes wrong numbers confidently.

**The photograph is not stored.** It is read, proposed from, and dropped. The
diary keeps the entry and the basis text, never the image. A food diary is not a
photo album, and an image on disk is one more thing a backup or a plain export
could carry out of the house.

**Which models can do this is measured, not assumed**, exactly as tool calling
is. A model that describes a plate beautifully and returns no usable structure
fails the check. The results table in the README gains a column for it, and an
unmeasured model is shown as unmeasured.

It is scheduled for **milestone 8**, after the local-model conformance suite.

> Milestone 8, the never-stored photograph, the per-use Claude opt-in, and the
> exclusion of label reading are this repository's readings, taken for the
> reasons given beside each. The owner asked for a local model, an estimate of
> the figures, and a correction step.

## Consequences

- No new dependency. The vision call is the OpenAI-compatible chat endpoint with
  an image part; `http.py` already refuses a non-loopback host in offline mode,
  and a loopback endpoint is already allowed there.
- The diary needs nothing new to store the result. `log_food_estimate`,
  `estimated = true`, the `basis` text, the "to confirm" state, the split in the
  day's totals and the accept action all exist and are tested, including in the
  browser.
- The proposal screen is new work: a per-dish editable table with add and
  remove, which is more interface than the estimate path has today.
- A user with no vision model has no feature and a complete diary. Nothing on
  any other screen may depend on a model being reachable.
- Reading a nutrition label off a packet stays out of scope: the barcode already
  does that, and does it from the manufacturer's own figures rather than from a
  photograph of them.
- Naming a brand or a recipe from a photograph stays out of scope, as does
  weighing anything without the user confirming the weight.

## As built, 2026-12-23

Recorded here while the decision is still proposed, so the document says what
the code does. Each point is this repository's choice, not the owner's.

- **Local means this computer, in either mode.** The photograph goes only to an
  endpoint on a loopback address, judged from the address alone, and the client
  carries the same rule on every request, so a redirect cannot carry it on. This
  is stricter than "a loopback address by default": online, a model on another
  machine -- the person's own network included -- is refused too, because it
  would take the photograph out of the computer as surely as Claude would. The
  per-use choice that could allow either is not built.
- **A wrong figure marks its row, not the answer.** Measured: Gemma 4 12B gave a
  biscuit 103 g of macronutrients per 100 g beside four correct foods. Refusing
  the whole answer would have thrown away four correct rows to reject one, so the
  row is returned with the reason and the screen will not save it until it is
  corrected. The answer is refused whole only when it cannot be read as rows.
- **One meal, one write.** The accepted rows go through
  `diary.log_food_estimates`, the writer `log_food_estimate` itself now
  delegates to, with the same checks, in one transaction: all of them or none.
  It is the same route, taken several rows at a time, not a second one.
- **Product matching is not built.** Whether a photographed food found in
  `food_item` becomes an ordinary entry with a guessed weight, or stays an
  estimate, is the owner's question above. Until it is answered every row is
  saved as an estimate, which is the reading that can never mark a guess as a
  measurement. *(Built on 2026-12-27: see the next section.)*
- The photograph is reduced in the browser to 640 pixels on its longer side and
  drawn again as a JPEG before it is sent, which is the size every model was
  measured at and leaves behind anything the camera wrote into the file.

## Decided, 2026-12-27: a matched food takes the product's figures and stays an estimate

The open question above -- whether a photographed food matched to a stored product becomes an
ordinary entry or stays an estimate -- was put to the owner, who answered on 2026-12-27
"podejmuj sam decyzje": decide it. **This is the agent's decision, taken on the owner's behalf,
and it is theirs to overrule.** It takes the second reading, the one the first draft had, and
reverses the reading this record proposed:

- **A row is matched by the person, never by the screen.** The model's name is only the first
  search, over the person's own products; nothing is picked until the person picks it, and no
  candidate is ever preselected. A match made silently from a name would record a guess as a
  product's measurement, and the decoy probe in `docs/dev/local-models.md` already showed a
  search offering a plausible wrong product.
- **The figures of a matched row are read by the server, from the product.** The request names
  the product (`food_item_id`), a weight and a basis, and nothing else: a row that names a
  product and also carries a name or a figure is refused, so the browser cannot send the
  product's figures, or any others, in its place.
- **It is still an estimate.** Stored with `estimated = true`, `confirmed = false`, the product's
  id and a basis naming the model, what it proposed and the product the person picked. The
  portion's energy is the weight times the figures, and a guessed weight makes a guessed energy
  however well the figures were measured. Hard constraint 6 says an entry based on a model's
  estimate is stored as one; the weight is the model's estimate, so the entry is. The day's
  totals therefore count its energy as estimated until the person accepts it, as they do for
  every other estimate.
- **Why not the ordinary entry.** It would make the flag mean "the per-100 g figures were
  measured" in one place and "the energy was measured" everywhere else, and it would let a
  photograph's guess count as confirmed energy the moment it was saved. The person loses
  nothing by the stricter reading: the matched row's figures are now the product's rather than
  the model's, which was the accuracy the match was for, and accepting the entry in the diary is
  one press.

Built: `diary.GuessedPortion`, written by `log_food_estimates` beside ordinary estimates in one
transaction; `POST /api/nutrition/estimates` takes either form per row; the proposal panel's
"Match to a stored product". Out of scope for now: matching to the imported catalogue (only the
person's own products, the ones in `food_item`, are searched), and matching through MCP.

**Also decided that day: no model off this computer, not even behind a choice.** The
per-use option for Claude, and a model elsewhere on the person's own network, stay unbuilt.
The owner asked for a *local* model; a photograph of a plate is a photograph of a kitchen and
sometimes of a family; and a confirmation asked before every photograph soon stops being
read. A person who wants a bigger model can run one on this computer, which every model
in the measurements did.
