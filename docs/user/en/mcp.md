# Connecting another program (MCP)

MCP (Model Context Protocol) is a way for another program, usually an AI
assistant such as Claude Desktop, to ask this application questions and write a
few things into it. It can only use the handful of actions listed below, each of
which this application carries out itself, by its own rules.

The address to give the program is in **Settings**, under **Connecting another
program**. It is on your own computer, needs no account and no password, and
nothing outside your computer can reach it.

## What it can read

- Your list of activities, and one activity's summary, laps and time in each
  heart-rate zone. **Never the route itself**: no GPS position is handed to the
  program, so it cannot see where you started or finished.
- The type of each run, ride and session on the water -- easy, long, intervals
  and so on -- with the reason it was given, exactly as the Activities screen
  shows it. Where you chose the type yourself, it sees your choice beside what
  the rules said. It can read the type, never change it.
- Your progress inside one type -- how your easy runs or your interval sessions
  have changed -- with the same figures, the same line and the same reasons for
  drawing no line as the app. It is told to say which sessions it compared and
  what they had in common.
- Week-by-week sums of what your watch recorded: how many sessions, how long,
  how far and how much climbing, per sport. These are plain sums, not a score.
- Your recovery figures and your body weight over a period, with a trend line
  only when there are enough days for one, exactly as on the screens.
- The energy balance and one day of the nutrition diary.
- Anything else in your own tables, through a question written in SQL, a
  language for asking a database questions. Such a question can only read, can
  reach no file on your computer, and still gets no GPS position: the route
  columns are simply not there for it. A question that runs longer than five
  seconds is stopped.
- Your own products and the product catalogue, searched by name, and a product
  looked up by barcode. Online, a barcode that is in neither is looked up in Open
  Food Facts, as the **Look up** button does, and the product found is added to
  your products, exactly as when you press it. Only the barcode is sent.

Every figure comes from the same calculation the screens use, so the program and
the application cannot disagree.

## What it can write

- **A portion of one of your products or recipes, in grams.** The program cannot
  give an energy or protein figure at all: this application works it out from
  the product, exactly as when you add the portion yourself.
- **A guess**, for a dish that is in none of your products. It is stored as a
  guess, with what the guess rests on, and it stays marked **to confirm** in the
  diary until you accept or correct it. The day's total keeps guessed energy
  apart from the rest. A guess that no food could contain, such as more than
  900 kcal in 100 g, is refused.
- A drink of water, and your body weight for a day. A weight replaces the one
  you entered yourself for that day, as entering it twice on the screen does; a
  weight from your scale is kept beside it.

Everything it writes appears on the **Nutrition** or **Body weight** screen, and
you can remove it there like anything you entered yourself.

## What it cannot do

- Delete anything, or change a diary entry, a target or a product already
  stored.
- Change your settings, or the type of a session.
- Read your Garmin password, which is never stored, or your Garmin sign-in,
  which is kept outside the database.

On connecting, the program is also told to take every figure from this
application rather than work out a pace, an average or a trend of its own. That
is an instruction, not a lock: a program can ignore it, which is why the rules
that matter above are built into the actions themselves.

## Adding the address to a program

1. Open **Settings** and find **Connecting another program**.
2. Press **Copy**. The address is now on your clipboard.
3. In the other program, find the setting for an MCP server (some programs call
   it a connector) and paste the address there.

The steps in the other program differ from one program to the next, and this
guide does not describe any of them, because none has been tried with this
application yet.

A program that runs **inside a web browser** cannot connect, even one running on
your own computer. The application refuses every page that is not its own, so
that a website open in another tab cannot reach your data. A program that talks
to the address directly rather than through a web page is not affected; that
has been checked with the official MCP client library, but not yet with any
particular desktop program.

## What leaves your computer

**That depends on the program you connect, not on this application.** What a
tool answers goes to the program that asked. If that program sends it on to an
online model, it leaves your computer with it: Claude Desktop, for instance,
sends it to Anthropic. A program that uses a model running on your own computer
keeps it there.

In **offline mode** the address keeps working, because it never leaves your
computer. A barcode lookup then answers only from your products and the
catalogue.
