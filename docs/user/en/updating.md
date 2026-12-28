# Updating

A new version replaces the program and keeps your data. Your activities, diary,
weight and settings live in a separate folder (see
[Your privacy](privacy.md#where-your-files-are)), so replacing the program never
touches them.

> **Version 0.1.0 is the first release**, so there is nothing to update from
> yet. The project is not on PyPI either, so "The command" below does not work
> yet.

The application never checks for a new version by itself, and never updates
itself. You decide when.

## Before you update

1. Stop the application: choose **Quit** at the bottom of the menu on the left
   and confirm.

   *The page says that the application has stopped.*

2. If you want a copy of your data from before the update that you chose
   yourself, write a backup first, as described in
   [Backing up and restoring your data](backup.md#making-a-backup). The new
   version also writes one by itself when it needs to, as explained below, so
   this step is optional.

## The ready-made file

1. Download the new file from the project's Releases page, exactly as the first
   time.
2. Replace the old file with it, or keep both and use the new one from now on.
   On Linux, allow the new file to run first, exactly as the first time
   ([Installing the application](installation.md#way-1-the-ready-made-file)).
3. Double-click the new file.

   *Your browser opens on the same data as before.*

## The command

If you installed with `uv tool install`, type this in a terminal:

```
uv tool upgrade open-garmin-insights
```

Then start the application as usual:

```
open-garmin-insights
```

If you start it with `uvx open-garmin-insights` instead, ask for the newest
version by adding `@latest`:

```
uvx open-garmin-insights@latest
```

## What happens the first time the new version starts

A new version sometimes has to change how the data is laid out inside the
database. When it does, it **writes a backup first**, before it changes
anything, into your backup folder. Its name ends in `before-migration`
followed by a number, for example
`open-garmin-insights-20270105-0930-before-migration-3.ogibackup`.

This copy has no password, because nobody is there to type one while the
application starts. If your backup folder is copied to the internet by OneDrive,
Dropbox or a similar program, the copy goes into the application's own data
folder instead, so an unprotected copy of your data is never uploaded.

If that backup cannot be written, the new version does not change anything and
does not start; the log says why (see
[If something goes wrong](troubleshooting.md#where-the-log-is)).

## Going back to an older version

Once a newer version has changed the database, an **older version refuses to
open it**. It does not start, and its log says that the database is newer than
it understands. This is deliberate: an older program writing into a layout it
does not know would damage your data quietly.

The way back is the backup the newer version wrote before it changed anything.
Restoring it into the older version needs that older version to start on an
empty data folder, which today means moving the database file out of the data
folder yourself. If you are not sure how, it is safer to keep using the newer
version and ask for help (see
[If something goes wrong](troubleshooting.md#asking-for-help)).
