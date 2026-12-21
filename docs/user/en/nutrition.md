# The nutrition diary

What you ate, by meal, with the energy and the protein, carbohydrate and fat
that went with it. Open it from **Nutrition** in the menu on the left.

The diary opens on today. Every figure on it comes from a product stored on
this computer — the application never guesses what a food contains, and the one
exception is marked as a guess wherever it appears.

## Finding your way around the day

At the top of the screen is the date, with an arrow on each side.

1. Click the left arrow to go back a day.
2. Click the right arrow to go forward.
3. When you are not on today, a **Today** button appears. Click it to come
   straight back.

Your browser's own Back button works too, so stepping back a few days and
returning is never more than one click.

## Adding something you ate

Each meal — breakfast, lunch and the rest — has its own panel with an **Add**
button.

1. Click **Add** in the meal you want.
2. Type part of the product's name and click **Search**. You can also pick from
   **Recently used**, which is offered straight away and is usually faster: a
   diary is mostly the same twenty products.
3. Click the product you mean.
4. Type how many grams. The field accepts a decimal comma, so `12,5` is fine.
5. Click **Add**.

The entry appears in the meal and the day's totals move by exactly what that
product contains. The application works the energy out from the product and the
weight; nothing you type decides it except the weight.

> **Why it is grams and not "a portion".** A portion is different in every
> kitchen. Grams are the only amount two people would agree on, so that is what
> the diary stores — in both the metric and the imperial interface, because a
> kitchen scale reads grams either way.

### If the product is not there yet

This version has no online food database, so the products are the ones you add.

1. Click **Add** in the meal.
2. Click **New product**.
3. Fill in the name and the figures **per 100 grams**. They are on the packet.
   The **barcode** is optional. If you give one, no other product may carry it:
   the whole point of a barcode is that it names exactly one product, and the
   application says so rather than storing a second.
   A macronutrient you leave blank is stored as **zero**, and then printed as
   `0.0` beside every portion of that product. The form says so above the Save
   button, because a zero nobody typed looks exactly like a zero somebody
   measured.
4. Click **Save**.

The product is saved and chosen in one step, so you can type the weight and add
it immediately. It is in your search and your recently-used list from then on.

> The **per 100 grams** part matters. Packets usually print both "per 100 g" and
> "per portion"; the diary wants the first one, and it works the portion out for
> itself from the weight you type.

## Changing or removing an entry

- To change the weight, **click the weight itself** — the grams, which is a
  button. Type a new weight, then **Save**, or **Cancel** to leave it alone. The
  figures are worked out again from the product, not scaled from what was there
  before.
- To remove it, click the bin icon beside it.

**An estimate has no weight to click.** Its grams are printed as plain text,
because there is no stored product behind a guess for a new weight to be worked
out from. To correct one, remove it and add the product instead.

Correcting a product later never changes what an old day said. The diary records
what you ate, not what the product's label says today.

### The three letters beside each entry

Each entry prints its energy and then its three macronutrients, each behind one
letter: **P** for protein, **C** for carbohydrate and **F** for fat. The Polish
interface uses its own initials — **B**, **W** and **T** — for the same three.
They are labelled because three bare numbers side by side cannot be read: the
order differs from country to country, and nothing in "55.8 · 0.0 · 6.5" says
which is which.

## The names of your meals

The six meals — breakfast, second breakfast, lunch, afternoon snack, dinner and
snacks — are set up when the application first runs, **in the language it was
started in**. They are yours from then on: switching the interface to another
language does not rename them, because they are your rows and not the
application's words. Renaming them, and adding or removing one, is a later
version's work.

## Your targets

The top panel shows the day against a daily goal, as a bar per figure: energy,
protein, carbohydrate and fat.

1. Click **Set a target**.
2. Type the daily energy. The three macronutrients and a water goal are
   optional — leave one empty and no bar is drawn for it.
3. Click **Save**.

This sets your **everyday** target. A different target for one weekday — a
lighter Sunday, for example — is set on the Settings screen, where the whole
week is visible at once.

Nothing on this screen judges you. It shows how much of the goal is used and
how much is left, and the bar simply turns amber when you go past it.

## Water

The water panel has three buttons — 250 ml, 330 ml and 500 ml — and each adds
that much. **Undo** removes the last one.

If you set a water goal, the panel shows the day against it.

## When a figure is a guess

One kind of entry is not measured: one the assistant wrote from a description,
where there was no product to read. Those entries are marked, and the day's
totals say so in two separate lines:

- **how much of the day's energy was estimated**, kept apart from the rest; and
- **how many entries are still waiting for you to accept them**.

Click **Accept** on such an entry when the figure is roughly right. Accepting
stops it asking — it does not turn it into a measurement, and the day keeps
reporting that part as estimated for ever. That is deliberate: a number nobody
weighed should not be able to disguise itself as one that was.

If a figure is wrong, correct the weight or remove the entry and log the product
instead.

> **This is the rule the whole application is built on.** The assistant cannot
> put an energy figure into your diary; it can only point at a product you
> already have, or offer a guess that stays visibly a guess. There is no way
> around it, including for other programs that connect to the application.

## Copying a day

Monday's breakfast is often Tuesday's too.

1. Click **Copy day**.
2. Type the date to copy onto, as `2026-12-21`.
3. Click **Add**.

The screen says how many entries were written.

Copying **adds** to the day you copied onto; it never clears it. There is no
undo for clearing a day, so the application does not offer one.

## What is not here yet

- Looking a product up online, or by barcode with a camera.
- Recipes: several products saved as one dish.
- Reading a meal from a photograph.

Each is planned. Until then, your own products and the recently-used list are
the whole food database, and they work with no internet connection at all.
