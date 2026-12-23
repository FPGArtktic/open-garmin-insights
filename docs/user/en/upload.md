# Uploading files from your watch

Your watch writes one file for every run, ride, paddle or swim it records. This
screen takes those files and turns them into the activities the rest of the
application draws. It is the way your training gets in, and in this version it
is the only way.

The files are called **FIT files**. Their names end in `.fit`, and they are what
your watch stores internally rather than something you have to create.

## Where to find it

Open the **Data** screen from the list on the left. The first panel is called
**Upload activity files**.

## Getting the files off the watch

1. Plug the watch into your computer with its charging cable.
2. Open it as you would a memory stick. On Windows it appears under *This PC*;
   on Linux your file manager lists it down the side.
3. Open the folder called `GARMIN`, and inside it the folder called `Activity`.
4. The files in there are your activities, one per session.

Copy them somewhere you can find them — your Desktop will do — and close the
window. The application never writes to your watch and never deletes anything on
it, so nothing you do here can cost you a recording.

If the watch does not appear at all, you can get the same files by asking Garmin
for a copy of your data; see *Uploading the whole export Garmin gives you*
below.

## Letting the application read the watch for you

Copying the files by hand always works, and it is worth knowing how. But if the
watch is open on your computer already, you can point the application straight
at it instead.

1. Plug the watch in and open it in your file manager, as above.
2. Copy the folder's address. In Windows Explorer, click the empty space at the
   end of the address bar at the top and the address turns into text you can
   copy. In most Linux file managers, pressing `Ctrl` and `L` together does the
   same.
3. On the **Data** screen, find *Import from watch* and paste the address into
   the **Folder** box.
4. Press **Import from this folder**.

You can give it either the watch itself or the `Activity` folder inside it;
both work. The files are read with the same importer as a dropped file, so
anything already here is reported as *Already here* and nothing is added twice.

If the application can find the watch by itself, it lists what it found under
*Found on this computer* and you can click one instead of pasting anything. If
it finds nothing, that does **not** mean the watch is not connected: until you
open it in your file manager there is often nothing on the computer to find.
Open it there first, then come back.

The next time you plug the watch in, the box is already filled in with the
folder you used last time.

**Your watch is only ever read from.** Nothing on it is changed, moved or
deleted, so a failed import can never cost you a recording that exists nowhere
else.

## Dropping the files in

1. Select the files you copied.
2. Drag them onto the dotted box that says **Drop files here, or choose them**.
3. Let go.

The box accepts several files at once, so you do not have to do them one at a
time. If you would rather not drag anything, click the box instead and pick the
files in the window that opens — it does exactly the same thing, and it works
from the keyboard.

While the files are being read the box says **Working…**. When it finishes, a
row of counts appears, and under it one line per file.

## What each result means

| Result | What happened |
|---|---|
| **Imported** | The file was read and is now an activity you can open. |
| **Already here** | You have uploaded this one before. Nothing was changed, unless a note beside it says sets or pool lengths were added (see below). |
| **Not supported** | The file is not an activity — see below. |
| **Failed** | The file could not be read at all. |

Each result is shown in its own colour, so in a batch of forty you can see at a
glance which two need your attention.

**Already here is not a problem.** Uploading the same file twice does nothing at
all: the application recognises it and moves on. That is deliberate, so you can
copy the same folder again next month without having to remember what you have
already done.

**Gym sessions and pool swims you imported earlier.** Older versions of the
application kept only the summary of a gym session or a pool swim, not its sets
or its lengths. To get them, upload the same files again:

1. Drop the files, or import the watch folder, exactly as the first time.
2. Look at the results. A gym session or a pool swim that was missing its sets or
   lengths says *Already here*, with the note *Its sets or pool lengths were
   missing, and have been added*.

A session that came from Garmin Connect rather than from a file is not filled
in by the next sync: the sync never downloads an activity a second time. Import
the watch folder instead, or upload the activity from Garmin's export of your
account data. It is the same recording, so it is recognised, and only the sets
or lengths are added.

Nothing else about the activity changes, and nothing you have typed about a set
is ever overwritten. There is no need to clear your data first, and you should
not: clearing it would delete what you have typed, which exists nowhere else.

**Not supported** usually means the file holds something other than a workout.
Your watch also records your sleep, your daily step count and its own settings,
and it writes those as `.fit` files too. This version reads workouts only, so
the rest are listed and skipped. The reason is shown beside each one.

## Uploading the whole export Garmin gives you

If you ask Garmin for a copy of your data, what arrives is a single `.zip` file
holding hundreds of smaller ones. You do not have to unpack it.

1. Drop the `.zip` file onto the same box.
2. The application opens it and reads every activity inside.
3. Each one gets its own line in the result list.

Expect a long list, and expect many lines to say **Not supported**: a Garmin
export carries your sleep and daily figures as well as your workouts, and this
version keeps the workouts.

A large archive takes a while. The panel says **Working…** for the whole time
and does not count the files off as it goes; it is not stuck.

## The import history

Below the upload panel is **Import history**, which lists every upload you have
ever made, newest first.

It exists because of what it remembers. A file that became an activity can be
found on the Activities screen; a file that was already here, or that could not
be read, leaves nothing behind anywhere else. This list is the only record of
it, so you can always find out why something you uploaded did not appear.

## If something goes wrong

- **Nothing happened when I dropped the files.** Check that they end in `.fit`
  or `.zip`. Anything else is ignored by the box itself.
- **Everything says "Already here".** You have uploaded these before. Open the
  Activities screen; they are there.
- **A file says "Failed".** The file is damaged. The reason is shown beside it.
  The rest of the batch is unaffected — one bad file never stops the others.
- **I uploaded the right files and the Recovery screen is still empty.** That is
  expected. Sleep and heart-rate variability do not travel in activity files; see
  [The Recovery screen](recovery.md).
