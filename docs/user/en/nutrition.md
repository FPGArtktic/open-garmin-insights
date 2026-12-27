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
2. Type part of the product's name and click **Search**. Words from the name
   and the brand can be mixed, in any order: "pinewood oat" finds Oat Flakes by
   Pinewood. You can also pick from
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
application's words. You can rename them, add one, change their order or
remove an empty one in Settings: see [Your meals](settings.md#your-meals).

## Your targets

The top panel shows the day against a daily goal, as a bar per figure: energy,
protein, carbohydrate and fat.

1. Click **Set a target**.
2. Type the daily energy. The three macronutrients and a water goal are
   optional — leave one empty and no bar is drawn for it.
3. Click **Save**.

This sets your **everyday** target. A different target for one weekday — a
lighter Sunday, for example — is set on the Settings screen, where the whole
week is visible at once: see [Weekday targets](settings.md#weekday-targets).
On a day that has a target of its own, **Change the target** says so: it still
changes the everyday target, and the day keeps its own.

Nothing on this screen judges you. It shows how much of the goal is used and
how much is left, and the bar simply turns amber when you go past it.

## Water

The water panel has three buttons — 250 ml, 330 ml and 500 ml — and each adds
that much. **Undo** removes the last one.

If you set a water goal, the panel shows the day against it.

## When a figure is a guess

One kind of entry is not measured: one the assistant wrote from a description,
where there was no product to read, or one read from a photograph (below). Those entries are marked, and the day's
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

## Reading a meal from a photograph

A model on your computer can look at a photograph of your plate and propose
what is on it: each food, a weight, and energy, protein, carbohydrate and fat
per 100 g. **You correct every figure before anything is saved**, and what you
save is kept as a guess, never as a measurement.

It needs a local model that can see pictures, chosen in **Settings** (see
[Asking the assistant](assistant.md#before-you-start)). Without one the button
below is not shown, and the rest of the diary works as before.

1. Under a meal, click **From a photograph**.
   A panel opens under that meal.
2. Click the file button and choose a photograph of the plate.
   The photograph appears in the panel, with the words "Reading the photograph".
3. Wait for the answer. With a graphics card it takes a few seconds; on a
   computer without one it takes one to several minutes, and the first
   photograph after starting the model takes longest, because the model is
   loaded first. To give up, click
   **Stop waiting**.
   A table appears, one row for each food the model saw.
4. Check every row. Click into any name, weight or figure and type the right
   value. Remove a food the model invented with the bin icon. Add one it missed
   with **Add a food the model missed**.
   A row with a figure that cannot be right is outlined in red, with the reason
   underneath — for example protein, carbohydrate and fat that add up to more
   than 100 g in 100 g of food.
5. When no row is red, click **Save … as estimates**.
   The foods appear in the meal, each marked **Estimate** and **To confirm**.

![A photograph read into rows, one of them marked for correction](../../images/nutrition-photo-en.png)

### Using one of your own products

When a food on the plate is one you already keep in your products, its figures
per 100 g can come from your product instead of from the model's guess. Only
the weight stays the model's.

1. Under the row, click **Match to a stored product**.
   A search box appears, already holding the model's name for the food.
2. Correct the words if you need to, and click **Search**.
   Your products that match are listed, each with its energy per 100 g.
3. Click the product it really is.
   The row shows your product's name and figures, which cannot be edited here;
   only the weight can. The words under it say that only the weight is the
   model's guess.

Nothing is matched until you click a product: the model's name is only where
the search starts. To go back, click **Use the model's figures**; the model's
own figures come back as it wrote them.

A matched food is still saved as an **Estimate** and **To confirm**, because
its weight is still a guess from a picture. Accept it in the diary once you are
sure of the weight.

### What happens to the photograph

- Before it is sent, it is made smaller (640 pixels on its longer side) and
  drawn again as a new picture. Anything the camera wrote into the file, such as
  the place where the photograph was taken, is left behind.
- It is sent only to the model on your computer. Never to Claude, and never to a
  model on another computer, even one in your own home.
- It is not saved anywhere: not in the database, not in a backup, not in an
  export. Beside each saved food the diary keeps the name of the model and what
  it proposed, so you can always see how far your correction moved it.

### When the button is not there

- No model is chosen in **Settings**, or **Claude** is chosen. A photograph is
  never sent to Claude.
- The model's address is not on this computer — for example another computer on
  your home network. Choose a model running on this computer.

### When it says the model cannot read images

The model answers questions but cannot see pictures. A model that can see needs
its image part loaded as well: in llama-server that is the file given with
`--mmproj`. Which models were measured, and how well they did, is in the README.

### What it does not do

- It does not weigh anything. Every weight is the model's guess from a picture.
- It does not pick a product for you. A food takes your product's figures only
  when you choose the product, and only your own products are searched, not the
  imported catalogue.
- It does not read nutrition labels or brands. For a packet, the barcode is
  better: it gives the maker's own figures.

## Recipes

A recipe is several of your own products saved as one dish, so you can write
"porridge" in the diary instead of oats, milk and honey three times a week.

1. Scroll to **Recipes** at the bottom of the Nutrition screen.
2. Click **New recipe**.
3. Type a **Name**, and how many **Portions** the dish makes.
4. Under **Add an ingredient**, type part of a product's name and click
   **Search**. Click the product in the list. It appears above with a weight you
   can change.
5. Repeat for every ingredient.
6. Click **Save**.

The recipe now shows what 100 g of it holds and what one portion holds.

### The weight when it is finished

There is a field called **Weight when finished**, and it is worth a minute.

Two hundred grams of dry rice become about six hundred grams of cooked rice,
because the rice takes water up. Three hundred grams of cake batter become about
two hundred and fifty grams of cake, because water leaves it in the oven. So the
weight of a finished dish is usually **not** the weight of what went into it.

Weigh the dish when it is ready and type that figure here. The application then
knows what 100 g of the finished dish holds, which is what you put on a plate.
When both weights are known and they differ, the recipe shows both, like this:

```
200 g of ingredients · 600 g when finished
```

If you leave the field blank, the weight of the ingredients is used instead.
That is right for anything you do not cook, such as a salad or a dressing.

### Putting a portion in the diary

1. Click **Log a portion** beside the recipe.
2. Choose the meal.
3. The weight is filled in with one portion. Change it if you ate more or less.
4. Click **Add**.

The entry appears in that meal with the recipe's name, and the day's totals move
by exactly what you logged. It is not marked as a guess: every figure in it came
from your own products.

### Correcting a product corrects every recipe

A recipe keeps no energy figures of its own. It adds them up from your products
every time it is shown. So if you find that one of your products was wrong and
fix it, every recipe using that product is right again at once, and you do not
have to touch any of them.

### Changing and deleting

**Edit** opens the recipe with everything you entered, so you can rename it,
change a weight, add an ingredient or take one out.

Editing a recipe does **not** change entries already in your diary. Last
Tuesday's porridge keeps the figures it had when you ate it, because the diary is
a record of what happened.

**Delete** removes the recipe. Entries made from it stay in your diary, with the
name and the figures they were written with. The only thing you cannot do
afterwards is change the weight of one of those entries, because the recipe it
would be recalculated from is gone. Delete the entry and add it again instead.

## Looking a product up in Open Food Facts

Open Food Facts is a free database of food products that anybody can add to. If
a product is in it, the application can fetch its name, brand and figures
instead of you typing them.

**This is the one part of the application that contacts anything outside your
computer.** Everything else reads only your own database. Two things are sent
when you use it: the barcode or the words you searched for, and nothing else.
Not your name, not your diary, not your weight.

![The panel that adds an entry, with the barcode box](../../images/nutrition-add-en.png)

### By barcode

1. Open **Nutrition** and press **Add** in the meal you want.
2. Type or paste the barcode from the packet into the **Barcode** box.
3. Press **Look up**.
4. If the product is found, its name, brand and figures appear. Check them
   against the packet, then press **Add**.

A product you have looked up once is kept, so scanning the same packet next
week costs nothing and sends nothing.

### By name

1. Type what the product is called — "oat flakes", "płatki owsiane" — and
   press **Search Open Food Facts**.
2. A list of products appears, with the brand and the packet size, so you can
   tell two similar ones apart.
3. Press the one you meant. The application then fetches that exact product by
   its barcode and shows you its figures before anything is saved.

The search has its own button and does not run as you type. Open Food Facts
asks everyone not to search on every keystroke, and keeping to that is part of
being a good guest in somebody else's free service.

### When it says no

Open Food Facts is filled in by volunteers, so plenty of products are missing
and some are only half filled in. The application tells you which it is:

- **"That barcode is not in Open Food Facts."** Nobody has added that product.
  Add it yourself from the packet — it takes a minute, and it is then yours for
  good.
- **"Open Food Facts does not record the energy and all three macronutrients
  for that product."** Somebody added the product but not its figures, or the
  figures recorded cannot be true. The application will not guess the missing
  ones and will not record a zero as though it had been measured. Add the
  product yourself from the packet.
- **"Open Food Facts allows a limited number of requests a minute."** You have
  looked several things up quickly. Wait a moment and try again.
- **"Offline mode is on."** Open Food Facts is not contacted in offline mode,
  and the barcode is not in your products or in the product catalogue (see
  below). Add the product yourself, or turn offline mode off.
  Your own products and the recently-used list work exactly as they always do.

### What it does not do

A product already in your database is never quietly updated from Open Food
Facts. If you corrected a figure, your figure stays — including inside every
recipe that uses it. If you want the service's version instead, delete your
product and look the barcode up again.

The data comes from Open Food Facts and is used under the Open Database
Licence; the application shows that where the products are listed.

## Finding products without the internet: the product catalogue

Open Food Facts publishes its whole database as one file. If you download that
file once and import it, the application can find those products by barcode and
by name **with no internet connection at all**, and in offline mode too. This
is called the **product catalogue**.

You do not need it. Without it, everything in this chapter works as described
above. It is for people who use offline mode, or who would rather nothing was
sent anywhere when they look a product up.

### Getting the file

The file is large: about 8 GB when this was written. Download it once, when
you have a good connection.

1. In your web browser, open `https://world.openfoodfacts.org/data`.
2. Find the part called **Parquet Data Export on Hugging Face**.
3. Download the file it links to. It is called `food.parquet`.
4. Leave it in your **Downloads** folder. That is where the application looks
   for it.

Open Food Facts calls this file a beta. The application checks it before
importing anything, and tells you if it is not a file it can read.

### Importing it

1. Open **Data** and find **Product catalogue**.
2. The **File** box already shows the file found in your Downloads folder. If
   you saved it somewhere else, type its full location instead.
3. Press **Check the file**. You see how many rows it has and how big it is.
   Nothing has been imported yet.
4. Press **Import**. A bar shows how many rows have been read.

![The product catalogue panel after an import, with what was skipped and why](../../images/catalogue-en.png)

The bar shows how far it has got. While it runs, the application uses more
memory than usual. On the computer this was tried on, the whole file took from
half a minute to three minutes, depending on the disk it was read from, used up
to about 3.7 GB of memory, and left about 3.3 million products, taking about
190 MB of disk space. An older computer takes longer. You can leave the screen and come back; the import carries
on. **Cancel** stops it, and leaves the catalogue exactly as it was, because
products are added only once the whole file has been read.

Once the import has finished you can delete the file: the products are kept
inside the application. You will need the file again after restoring a backup
(see below), so keep it if you have the space, or download it again then.

When it finishes, the panel says how many products were imported and how many
rows were skipped, with the reason for each kind. A row is skipped when it has
no usable barcode, no name, a figure that cannot be true, or no energy or
macronutrient figure. The application will not guess a missing figure.

### Using it

Nothing changes in how you add an entry:

- **By barcode**: type the barcode and press **Look up**. The catalogue is
  asked first, before anything is sent anywhere. If the product is there, the
  screen says it was found on this computer and that nothing was sent.
- **By name**: press **Search**. The catalogue's products are listed under
  **From the product catalogue**, beside your own.

Choosing a product from the catalogue copies it into your own products, so it
then works exactly like one you added yourself, and stays even if you remove
the catalogue later.

In offline mode, the barcode box is shown only when the catalogue holds
products, and the Open Food Facts search button stays hidden.

### What to know about the catalogue

- **It is not part of a backup or an export.** It is a public database you can
  download again, and including it would make every backup gigabytes larger.
  After restoring a backup, import the file again. The products you already
  chose from it are in your own products, so they are in the backup.
- **Product names are taken in the language the application is set to** when
  you import, where the file has a name in that language. Change the language
  first if you want the other one.
- **Importing a newer file** updates the products both files hold and keeps
  the rest.
- **Remove the catalogue** at the bottom of the panel empties it. Your own
  products are not touched.

## Copying a day

Monday's breakfast is often Tuesday's too.

1. Click **Copy day**.
2. Type the date to copy onto, as `2026-12-21`.
3. Click **Add**.

The screen says how many entries were written.

Copying **adds** to the day you copied onto; it never clears it. There is no
undo for clearing a day, so the application does not offer one.

## Energy balance

Below the day's energy, the **Energy balance** panel sets what you ate against
what Garmin says you burned: for the day you are looking at, and in a table for
the week that ends on it.

- **Eaten** is the total of your diary for that day.
- **Burned** is Garmin's own figure for the whole day, resting and active
  together. Your watch estimates it from your heart rate, movement and profile;
  it is not a measurement.
- **Balance** is eaten minus burned. A **deficit** is written with a minus sign,
  a **surplus** with a plus.

A day gets a balance only when both figures are there and the day is over:

- **not logged** — nothing is in the diary for that day. A day you did not write
  down is not a day you ate nothing, so it gets no balance rather than a false
  deficit.
- **no Garmin figure** — the energy burned comes only from Garmin Connect
  (see [Connecting your Garmin account](garmin.md)). The application never makes
  one up. In offline mode nothing new arrives from Garmin.
- **not over** — today, until midnight: both figures still grow.

Under the table, one sentence says how many of the seven days have a balance
and what their average is, so an average over two days is never mistaken for
one over a week. If some of the energy eaten on those days was a guess, the
panel says how much.

## What is not here yet

- Scanning a barcode with a camera. You can look a barcode up by typing it,
  but nothing reads one off a packet yet.

It is planned. Your own products, the recently-used list and the product
catalogue, if you imported one, are the part of the food database that works
with no internet connection at all, and in offline mode they are the whole of
it.
