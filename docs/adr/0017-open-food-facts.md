# 0017 — Reading Open Food Facts, and what the service actually answers

Status: Proposed
Date: 2026-12-22

## Context

The nutrition diary works today on products the user types in. Open Food Facts
is how it stops being a data-entry exercise: a barcode scanned off a packet, or
a name searched for, and the figures come from the manufacturer's label rather
than from somebody squinting at one.

It is also the **first feature of this application that sends anything out of
the house**. Every other screen reads a local database. So the question is not
only "does it work" but "what leaves, how often, and what comes back".

The service's own documentation was read first and then measured against the
live service on 2026-12-22. **It disagreed with the service on two points, and
both of them decide code.** That is the whole reason this ADR exists: a client
written from the documentation would have been wrong in a way that looks right.

## What was measured

All of the following was probed directly, with the application's own
User-Agent, and the probe output is what the fixtures are shaped from.

| Question | What the documentation says | What the service did |
|---|---|---|
| A barcode that does not exist | HTTP 200 with `status: 0` | **HTTP 404** with `status: "failure"` and `result.id: "product_not_found"` |
| Full-text search | "Legacy `/cgi/search.pl`" | **HTTP 503** with an HTML page titled "Page accessible to users with an Open Food Facts account" |
| `energy_100g` | not stated | **kilojoules**: 539 in `energy-kcal_100g` against 2252 in both `energy_100g` and `energy-kj_100g` |
| `brands` | one field | a **comma-joined string** from the product API (`"Ferrero, Nutella"`), a **prefixed list** from search (`["xx:Młyn Kopytowa"]`) |
| Rate limits | — | 15 product reads a minute per address, 10 searches; 503 beyond the global limit |
| Barcode normalisation | — | asked for `0000000000017`, answered `code: "00000017"` |

Two further things were measured rather than assumed:

- **A search hit carries 32-bit figures.** 6.8 g of fat comes back as
  `6.80000019073486`. Some hits carry no `nutriments` at all, and some carry no
  name.
- **The published Parquet dump holds figures that cannot be true.** Over 3000
  sampled rows, 2858 carried energy and all three macronutrients; of those, 7
  claimed more than 900 kcal per 100 g — the worst 4590 — and 22 claimed over
  100 g of one macronutrient in 100 g, the worst 510 g of fat. Each traces to a
  serving size the service could not parse (`"1 Serving(s) (14 G"`).

## Decision

**Lookup goes to API v3**, which the documentation marks current and which
answers a clear `result.id`. v2 is marked deprecated. **Search goes to
Search-a-licious** at `search.openfoodfacts.org`, a different host, because v2
has no full-text search and the legacy endpoint now requires an account.

**Not found is decided by the body, never by the status code.** A status code
is a hint. A body that is not JSON is `off_unreachable` and never "not found":
telling somebody their product does not exist, when in truth a page about
accounts came back, is the worst answer available.

**Energy is read from `energy-kcal_100g` and from nothing else.** Reading
`energy_100g` would overstate every meal by about 4.18 times, and the result
would look like a plausible number.

**All four figures, or the product is refused.** `food_item` stores the three
macronutrients as `NOT NULL DEFAULT 0`, so a missing protein figure would be
written as zero grams — a number nobody measured, which hard constraint 6
exists to prevent. The product is reported as incomplete and the user may add
it from the packet.

**A figure that cannot be true is refused.** Energy per 100 g above 900 kcal
(pure fat) and any macronutrient above 100 g per 100 g are rejected. This is
physics, not taste, and it caught the kilojoule mistake a second time: when the
energy field was deliberately swapped during testing, the 900 ceiling stopped
the request before anything was stored.

**A search returns candidates, never products.** Nothing is written until a
barcode is confirmed, which fetches the product itself. Two reasons: the search
index answers rounding artefacts rather than the manufacturer's figures, and a
hit may carry no figures at all.

**The limiter refuses rather than sleeps.** One process owns the database, so a
request that slept four seconds would hold a worker for four seconds; and a
person told to wait knows what happened, while a request that silently takes
four seconds looks broken. Offline mode is refused **before** the limiter is
touched, so a request that never leaves does not spend one of the minute's
fifteen.

**A product already in the database is never refreshed.** Recipes recompute
their figures from `food_item` every time they are read, so a silent refresh
would silently change the energy of every recipe the product appears in, and a
product the user corrected themselves would lose their correction. Their row
wins, whatever the service now says.

**The barcode asked for is the barcode stored**, not the one the service
normalised it to, so the next scan of the same packet finds the cached row.

**The User-Agent identifies the application and nothing about its user.** The
service asks for `AppName/Version (ContactEmail)`, and that is what it gets:
`open-garmin-insights/<version> (<the project's address>)`. The address is the
project's own, **chosen by the owner on 2026-12-24**, and it is one constant,
`CONTACT_EMAIL` in `http.py`, which the owner writes in, so it is the same in
every copy: never the address of whoever runs one, and nothing in the header
depends on a setting. While the constant is empty the header names the
repository instead, `open-garmin-insights/<version> (+<repository URL>)`, and a
test asserts whichever of the two forms applies.

## Consequences

- Two hosts are contacted, both over `http.py`, so offline mode blocks both
  without this module knowing how. Online controls are hidden in offline mode
  rather than left to fail, as everywhere else.
- Search cannot be wired to a keystroke. Ten a minute, and the service says in
  as many words not to use it as you type, so it gets a button of its own.
- A product whose figures the service does not record stays a manual entry.
  That is a worse experience than inventing a zero and a far better diary.
- `CreateFoodRequest` still allows the user's own energy figure up to
  1000 kcal per 100 g while a fetched one is capped at 900. That is
  deliberate: a figure the user typed is their own claim about their own food,
  and a figure an outside service got wrong is not.
- Nobody has yet measured how often the all-four rule refuses a product that a
  person actually scans. The 95% figure above is over a sample of the dump,
  which is not the same population as a shopping basket.

## Alternatives rejected

**API v2 for lookup.** Still works, and its envelope is simpler, but the
documentation calls it deprecated and v3 states its outcome in a field built
for the purpose.

**`/cgi/search.pl`.** Measured as 503 behind an account wall, so it is not a
path an anonymous self-hosted application can take at all.

**Storing a search hit directly.** One fewer request, at the cost of recording
a 32-bit rounding artefact as a manufacturer's figure, and of storing products
with no figures.

**Sleeping to stay inside the rate limit.** Blocks the one process that owns
the database, and makes a slow answer indistinguishable from a broken one.

**Deriving kilocalories from kilojoules when the kcal field is absent.** The
arithmetic is sound, but the service computes that field itself whenever it
can, so an absent one means the figures are not there — and the conversion
would put a number on screen that the service never stated.
