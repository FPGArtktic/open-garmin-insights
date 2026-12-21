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
already in the database.

This is the same switch as the `--offline` option described in
[Installing the application](installation.md). Changing it here takes effect at
once and is remembered, so you do not have to start the application differently
next time.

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

## Connecting another program

A program that speaks MCP — Claude Desktop, for instance — can read this data
through the address shown here. **Copy** puts it on your clipboard.

The address is on your own computer and needs no account and no password.
Nothing outside your computer can reach it.

## About

The last panel is for when something goes wrong and you need to say what you are
running: the version of the application, the version of the database inside it,
and the two folders it uses — one for the database itself and one for the files
it writes for you.
