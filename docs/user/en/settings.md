# Settings

The Settings screen is where you tell the application how to behave. Everything
on it takes effect straight away; nothing needs a restart.

**Nothing here changes a single measurement.** Your watch recorded metres,
seconds and kilograms, and that is what stays in the database whatever you
choose below. The settings change how those numbers are shown to you, and where
new files are written — never what was recorded.

## Language

English or Polish. The application picks one from your computer's own language
the first time it starts, and you can change it here or in the bar at the top of
the window. **Both do exactly the same thing**, and both are remembered: the
language you choose is the one the application starts in next time, in this
browser and in any other.

This screen exists for the things that have nowhere else to live, not because
the control in the bar is somehow lesser. If you only ever use the bar, you will
never need this panel.

## Units

Metric or imperial (US). **Metric unless you change it**, on an English
interface as much as a Polish one, because that is what the watch records.

Imperial shows distances in miles, shorter ones in yards, height in feet, pace
per mile, speed in miles per hour, weight in pounds and temperature in
Fahrenheit.

Language and units are independent of each other. Polish with imperial units is
a perfectly ordinary combination, and it still writes a decimal comma, because
the language decides how a number is written and the units decide which number
it is.

## Offline mode

Switch this on and **nothing leaves this computer at all**. Garmin sync, food
lookups, map tiles and update checks are switched off and hidden, rather than
left on screen to fail when you press them. A route is still drawn from the
positions your watch recorded; it simply has no map behind it.

Everything that does not need the internet carries on exactly as before: the
files you upload from your watch, every screen, every chart and every number
already in the database. Products can still be found by barcode and by name if
you imported the product catalogue: see
[The nutrition diary](nutrition.md#finding-products-without-the-internet-the-product-catalogue).

This is the same switch as the `--offline` option described in
[Working without the internet](offline.md#switching-it-on). Changing it here takes effect at
once and is remembered, so you do not have to start the application differently
next time.

### How often Garmin syncs

Below the switch, **Garmin sync** sets how often the application downloads new
data from Garmin by itself: every hour, every 3, 6, 12 or 24 hours. The default
is every 6 hours. **Sync now** on the Data screen works at any time, whatever
you choose here. In offline mode this choice is hidden, because nothing syncs.
See [Connecting your Garmin account](garmin.md).

## Route privacy

A route usually starts and ends at your home, so every route map leaves out the
part of the track close to its first and its last point. **Hidden around the
start and the finish** sets how much: 100, 200, 300, 500 metres or 1 kilometre
(in yards and miles if you chose imperial units). The default is 300 metres.
That is the least that is hidden: the hidden area reaches up to twice as far on
one side, so that its middle is not your door. Why, and what that does and does
not protect, is in [Maps and route videos](privacy.md#maps-and-route-videos).

1. Open the list under **Hidden around the start and the finish** and choose a
   distance.
   It is saved at once, and every route map, route video and route image uses it,
   including activities you imported before.

**Off: show the whole track** is in the same list, and it is not saved straight
away. A window first says what it means: every route map will then show exactly
where each activity started and ended, which for most of them is your home, and
anyone who sees your screen or a screenshot of it can see that place.

2. To turn it off anyway, choose **Off: show the whole track**, read the window,
   and press **Show the whole track**.
   Under the list the panel now says that it is off.

Press **Cancel** instead and nothing changes. Choose a distance again at any time
to turn it back on.

## Your meals

**Meals** lists the meals of your nutrition diary, in the order the diary shows
them. They were named when the application first ran, in the language it was
started in, and this is where you change that.

To rename a meal:

1. Type the new name in its field.
2. Click **Save name**.

   The new name is shown on the Nutrition screen on every day, together with
   everything you had already logged under the old one.

To add a meal:

1. Type its name in **New meal**.
2. Click **Add meal**.

   It appears last in the list, and last on the Nutrition screen.

To move a meal, click the arrow pointing up or down beside it. The Nutrition
screen shows the meals in the new order.

The bin beside a meal removes it, and it is only there for a meal with nothing
logged in it. A meal that holds entries shows how many instead, because removing
it would take those entries off every day you logged them on, and change those
days' totals. Rename such a meal rather than removing it.

Two meals cannot have the same name, even when one is written in capitals and
the other is not. The diary always keeps at least one meal, and holds at most
twelve.

## Weekday targets

**Weekday targets** lists the seven days of the week. Every day is measured
against your everyday target, the one you set on the Nutrition screen, unless
you give it a target of its own here: a lighter Sunday, say, or more energy on
the day of a long run.

To give a day its own target:

1. Click **Set its own** beside the day.

   A form opens below the list, filled in with your everyday target to start
   from.

2. Type the day's energy, and if you want them, its protein, carbohydrate, fat
   and water.
3. Click **Save**.

   The day shows its own figures in the list, and on the Nutrition screen that
   day is drawn against them, with a note that it has a target of its own.

To change a day's own target, click **Change** beside it. To give the day back
to the everyday target, click **Use everyday**: the day's own figures are
removed, and the everyday target applies again.

## Where backups go

Two things live here: the folder backups are written to, and how many of them
are kept. *When* they are written is on the Data screen, together with the
password — see [Backing up and restoring your data](backup.md).

1. Type the full path of a folder, or press **Use the default folder** for the
   one under your Documents.
2. Press **Save**.
3. The screen then says, underneath, where backups are now written.

If the folder does not exist yet, the application creates it. If it cannot — the
path is inside a file, or on a drive you cannot write to — it says so and
changes nothing, so you can correct it rather than discovering the problem the
first time a backup is due.

A relative path, one that does not start at the root of a drive, is refused on
purpose. It would be read as "relative to wherever the application happened to
be started from", which is not a place you chose and not one you could find
again.

**Backups already written stay where they are.** This changes where the next one
goes, nothing more. If you want the old ones in the new folder, move them
yourself; they are ordinary files.

If the folder you chose looks like one your cloud program mirrors, the screen
says so. That matters because a scheduled backup going into such a folder has to
be encrypted and therefore has to have its password remembered; the Data screen
asks you for it.

### How many to keep

Between 1 and 365. Only copies **this computer wrote on a schedule** are tidied
up: a backup you exported by hand, and anything another computer put in the
folder, are left alone.

## Choosing a model for the assistant

The **Assistant** panel says which model answers on the Assistant screen:
nothing (the assistant is off), a local model, or Claude. Nothing else in the
application needs a model: every screen, every chart and every number works with
no model at all. How to ask it something is in
[Asking the assistant](assistant.md).

A local model runs on your own computer, through a program you install separately —
Ollama and llama.cpp are the two this project has tried. The application never
downloads a model and never installs one.

1. Type the address that program listens on. Ollama's is usually
   `http://127.0.0.1:11434`. You can leave out the `http://`.
2. Press **Ask what it offers**. This only looks; it saves nothing.
3. The models that program has are listed. Choose one, and both the address and
   the model are saved together. If the assistant was off, it now uses this
   model; if it uses Claude, it goes on using Claude.

Nobody should have to type a model identifier, which is why there is a button.

Underneath the list is a **Model** field holding the identifier itself. Choosing
one above fills it in, and it is also what shows you tomorrow which model is
saved — the list is only there while the screen is open. You can type into it,
and sometimes you have to: a program that does not answer **Ask what it offers**
can still be the one you want to use, and then the identifier is the only way to
name the model. Press **Save** and the address and the model are stored as a
pair.

They are a pair because one is no use without the other: a model identifier means
nothing without the address it lives at. So **Save** writes both, which is also
how you record a program that has moved to a different port — type the new
address and press Save, and the model you already chose stays as it was.

### What the marks beside a model mean

**unmeasured** is on every model, and it is not a formality. The assistant works
by asking the model to call this application's own functions — to look a food up,
to read a week of training. A model that writes beautifully and never calls them
is useless here, and whether a given model can do it is something this project
measures one model at a time. A few have been measured, and the results are in
the project's README, with what each one got wrong. The application still marks
every model unmeasured, because a name in this list is whatever the program
serving the model chose to call it, and it cannot tell from a name which result
belongs to it. Saying so is more honest than a list that looks like a menu.

**not loaded** means that program knows about the model but has not read it into
memory. Choosing it is fine; just expect the first answer to take far longer than
the rest, while several gigabytes come off the disk.

### If nothing answers

The message says which of the things that can go wrong actually did, because they
need different fixes:

- **That is not an address.** A letter in the port, a bracket left open, a word
  where an address should be. You can leave out the `http://` — `127.0.0.1:11434`
  is understood — but the rest has to look like an address.
- **Nothing answered at that address.** The program is not running, or the
  address or port is wrong.
- **It answered too slowly.** Often it is busy loading a model; try again when it
  has finished.
- **Something answered, but not with a list of models.** Usually a different
  program is listening on that port.
- **Offline mode allows a model on this computer and nothing else.** Offline mode
  lets you use a local model on purpose — a model on your own computer is not an
  internet connection. An address anywhere else stays refused, and in offline
  mode it is refused when you press Save too, rather than stored and left to fail
  later.

### Using Claude instead

Claude is a service of the company Anthropic, on the internet, and it is paid for
by use. To use it you need an Anthropic account and an **API key** — a password
for programs — which you create in the Claude Console, under **API keys**.

1. In the **Assistant** panel, under **The assistant uses**, choose
   **Claude (Anthropic)**. A **Claude** panel appears below.
2. Paste the key into **API key** and press **Store key**. The panel says **A key
   is stored in the system keyring**, and the field empties: the key is never
   shown again.
3. Press **List the models this key can use** and choose one. It is saved at
   once.

The key is kept in your system keyring — the password store built into your
operating system, such as Windows Credential Manager — and nowhere else: not in
the database, not in a backup, not in an export, not in a log. **Remove key**
takes it out again. If your computer has no usable keyring, the panel says so and
the key cannot be stored.

With Claude, your questions and the figures the assistant reads to answer them
are sent to Anthropic, and Anthropic bills your account for each answer. In
offline mode Claude is not offered at all; if it was chosen before, the panel
says it is not used.

### Testing the connection

**Test the connection**, in the **Assistant** panel, asks the chosen model one
trivial question and says how long the answer took: "Model gemma3:4b answered in
2.4 s." Nothing of your data goes with it. A local model that is still loading
answers slowly the first time, so this is where to find that out rather than on
the Assistant screen. If it fails, the message says what failed, as in
[If nothing answers](#if-nothing-answers).

### Additional instructions

The assistant follows a fixed set of rules written into the application: answer
from your data, never state a calorie figure that did not come from it, say when
data is missing, give no medical advice. **Additional instructions** are added
after those rules — "answer in short sentences", say — and cannot replace any of
them. **Show the fixed rules** shows the whole text exactly as it is sent, with
your instructions at the end; it cannot be edited.

## Connecting another program

A program that speaks MCP — Claude Desktop, for instance — can read this data,
and add a few things to your diary, through the address shown here. **Copy**
puts it on your clipboard. What it can and cannot do, and what leaves your
computer when it does: [Connecting another program](mcp.md).

The address is on your own computer and needs no account and no password.
Nothing outside your computer can reach it.

## About

The last panel is for when something goes wrong and you need to say what you are
running: the version of the application, the version of the database inside it,
and the two folders it uses — one for the database itself and one for the files
it writes for you.
