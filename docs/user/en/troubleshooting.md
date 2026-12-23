# If something goes wrong

Start with the log: it is where the application writes down what it did and
why something failed. Most of the problems below are answered by one sentence in
it.

## Where the log is

The **log** is a plain text file the application writes while it runs, called
`open-garmin-insights.log`. It is in the folder that holds your data:

- Windows: `C:\Users\<you>\AppData\Local\open-garmin-insights\`
- Linux: `~/.local/share/open-garmin-insights/`

Open it with any text editor, such as Notepad. The newest lines are at the
bottom. When it grows past about 2 MB it is renamed with `.1` at the end and a
new one is started, so the three files before it are kept as well.

On Windows the log is the only place to look, because the application has no
window. On Linux, if you started it from a terminal, the same lines appear
there too.

**What the log holds.** Your Garmin password is never written to it; that is
checked by a test. It does contain the names of folders on your computer, which
usually include your user name, and the names of files you uploaded. Read it
before you send it to anyone.

## The browser does not open

The application is probably running anyway. Open your browser yourself and go
to:

```
http://127.0.0.1:8777/
```

If that address was taken by another program when the application started, it
picked the next free one instead; the log names the one it used, in a line that
contains `listening on`. See also
[Starting it for the first time](first-start.md#if-something-is-already-using-the-address).

## I started it twice

That is fine. Only one copy can use your data at a time, so the second one does
not start: it finds the copy already running and opens your browser on it. On
Windows, where the application has no window, double-clicking it again is a
quick way to bring the page back after you closed the tab.

## It stops as soon as it starts

On Windows this looks like nothing happening at all. The log says why, in its
last lines. These are the reasons it gives:

- **The data folder is inside OneDrive, Dropbox or a similar folder.** See
  [Starting it for the first time](first-start.md#if-it-refuses-to-start-and-mentions-onedrive-or-dropbox).
- **The database is newer than this version understands.** A newer version has
  been used on this data; an older one cannot open it. See
  [Updating](updating.md#going-back-to-an-older-version).
- **A backup had to be written before an update, and could not be.** Usually the
  disk is full or the backup folder cannot be written to. Nothing has been
  changed. Free some space, or choose another backup folder in
  [Settings](settings.md#where-backups-go), and start again.
- **The database could not be opened.** Usually something other than this
  application has the database file open, for example a backup program copying
  it: close it, or wait for it to finish, and start again. If nothing else has
  it open, the file itself may be damaged; the same line in the log quotes the
  database's own words, which say which it is.

## Garmin stopped syncing

See [Connecting your Garmin account](garmin.md#when-something-goes-wrong). The
rest of the application keeps working while Garmin does not, and uploading files
from the watch is always there as the other way in.

## A file from the watch was not imported

Each file gets its own result after an upload, and each result is explained in
[Uploading files from your watch](upload.md#what-each-result-means). A file that
was already imported is reported as a duplicate and changes nothing, apart
from adding the sets or pool lengths an older version did not keep, so
uploading the same file twice is harmless.

## A backup will not open

The application tells a wrong password apart from a damaged file wherever it
can, and says which it is. See
[Backing up and restoring your data](backup.md#restoring-a-backup).

## The assistant does not answer

See [Settings](settings.md#if-nothing-answers). Everything else in the
application works without the assistant.

## Asking for help

Problems are reported on the project's page on GitHub, under **Issues**. Please
include:

1. The version you are running. It is in [Settings](settings.md#about), in the
   last panel.
2. Your operating system: Windows or Linux, and which version.
3. What you did, what you expected, and what happened instead.
4. The last lines of the log, if it says anything about the problem. Read them
   first, as explained above.

Never include your Garmin password, a backup file or an export: they hold your
data, and nobody needs them to help you.
