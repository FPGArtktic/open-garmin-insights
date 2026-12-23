# Backing up and restoring your data

A backup is your way back. Make one, and a new computer, a broken disk or a
mistake costs you nothing. This chapter is about making one, and about putting
one back.

It is not the same thing as the
[export to CSV or JSON](export.md). An export is for *reading* your data
somewhere else; a backup is for *restoring* it. You cannot restore from an
export, and you cannot open a backup in a spreadsheet.

## Making a backup

1. Open the **Data** screen from the list on the left.
2. Find the panel called **Write a backup**. The line above the fields tells you
   the folder the file will go into, and **Open folder** beside it shows that
   folder in your computer's file manager.
3. If you want a password on it, type the same password in both boxes. If you do
   not, leave both boxes empty.
4. Press **Write a backup**.
5. A window appears explaining what you are about to make. Read it. It says
   something different depending on whether you chose a password; both are
   explained below.
6. Press the button in that window to go ahead.

   *You should see:* the name of the file that was written, whether it is
   encrypted, how many rows it holds and how big it is. The file now appears in
   the list lower down the screen.

### If you chose no password

The window warns you that **the backup is not encrypted**. Everything in it can
be read by anyone who gets the file, including your **exact GPS positions** —
which, for most people, includes their own front door.

That is fine for a file that stays on your own computer. It is not fine for a
file you put in cloud storage, or send to anybody.

### If you chose a password

The window warns you about the password instead, because that is what matters
here: **a lost password cannot be recovered**. Not by you, and not by us. There
is no reset, no recovery code and no back door. A backup whose password is gone
is a file of random bytes.

Save the password in a password manager before you close the window.

The password must be at least **12 characters**. There are no rules about
capitals or symbols — length is what helps. The button stays greyed out until
both boxes match and the password is long enough.

## Looking after your backups

- One backup on the same disk as the application protects you from a mistake,
  not from a broken disk. Copy a backup to a memory stick or to cloud storage as
  well.
- **A backup you put anywhere other than your own computer should have a
  password.** See above for what is in an unencrypted one.
- Make a new one after anything you would hate to lose — a long import, a month
  of meals. Or let the application do it for you, below.

### Backups on a schedule

On the **Data** screen, under **Scheduled backup**, you can choose **every day**
or **every week** instead of **never**. The application then makes a backup for
you, into the same folder, and deletes its oldest ones so that only the number
you chose is kept.

What it deletes is narrow on purpose. It only ever removes backups **it** made on
a schedule. A backup you uploaded yourself, the copy it writes before restoring,
and one that arrived from another computer are all left alone, however many there
are.

Three things worth knowing:

1. If your computer was switched off when a backup was due, it is made shortly
   after you next start the application — not at the next midnight. A laptop that
   is off every night would otherwise never get one.
2. **If a backup cannot be written, the next attempt is at the next due time, not
   straight away.** If the folder is gone — an unplugged drive, a full disk — the
   Data screen says so and the application waits rather than trying again every
   few seconds. Fix the problem and the next backup goes through; you do not have
   to restart anything.
3. **If your backup folder is one your cloud client uploads, the application needs
   to remember your password.** Nobody is at the keyboard when a scheduled backup
   runs, and a backup going into a cloud folder must be encrypted. The password is
   kept in your operating system's own password store — the same place your
   browser keeps its saved passwords — and nowhere else.

   Until you let it remember one, the Data screen says the schedule cannot run,
   and why. It will not write somewhere else instead and leave you believing your
   backups are going to the cloud.

   To let it remember one:

   1. On the **Data** screen, find **Scheduled backup**.
   2. Press **Remember a password**. A window opens that says exactly what will
      be kept, where, and what it lets happen.
   3. Read it. The last sentence is the one that matters: **a password nobody
      remembers cannot be recovered**, and every backup encrypted with it stays
      unreadable — by this application and by everything else.
   4. Type the password twice and press **Store the password**. Nothing is stored
      until you press it; closing the window stores nothing.

   Afterwards the screen says **Stored**, and offers three things: **Change it**,
   which asks again from the start, because agreeing to keep one password is not
   agreeing to keep another; **Forget it**, which takes it straight back out of
   the password store; and **Printable reminder**, a page you can print to remind
   yourself to keep the password in a password manager. The reminder does not
   contain your password and never will — write it in yourself.

   On some computers there is no password store at all — a machine with no one
   logged in, for instance. The Data screen says so plainly, and manual backups
   with the password typed each time still work.

### If your backup folder is in OneDrive or Dropbox

The application notices, and then it **requires a password**. The "I understand"
tick box is no longer enough on its own, and the screen says which service it
found.

The reason is simple. That tick box is about a file that stays on your computer,
where you decide who sees it. A file in a synchronised folder is uploaded within
seconds, and after that it is on somebody else's computer too. An unencrypted
backup contains everything, including the exact places you started and finished
every activity — your home among them.

Two things worth knowing:

- **The application only guesses**, and there is one miss worth knowing by name:
  **Google Drive on Windows**. By default it does not make a folder at all — it
  adds a whole drive letter, usually `G:`, and the application cannot tell that
  drive apart from an ordinary one. **pCloud** does the same, usually as `P:`. **If
  your backups go to a drive like that, set a password yourself**, because nothing
  will ask you to. The same goes for any folder synchronised in a way the
  application has not heard of.
- **It can also guess wrongly**, and there is no switch to turn it off. If it
  insists on a password for a folder that is not synchronised, type one anyway;
  nothing is lost by it, and you can choose a folder it will not mistake for a
  synchronised one on the Settings screen.

On Windows this comes up more often than you would expect, because the Documents
folder — where backups go by default — is frequently moved into OneDrive without
you ever choosing that.

### The copies the application makes by itself

There are two it takes without asking: one just before it restores a backup over
your data, and one just before it changes the shape of the database when you
update the application. Both exist so that a step which cannot be undone has an
undo anyway.

Neither of them can have a password, because nobody is there to type one — the
second happens while the application is still starting up. So if your backup
folder is synchronised, **those two are written next to the database instead**,
where nothing uploads them. After a restore the screen tells you the name of the
copy and, when it went to that other place, the folder it is in.

Nothing is lost by this. Both folders are listed together on the Data screen and
the folder is named once underneath, so a copy kept there is restored exactly like
any other. It is simply not in the folder you would find on disk.

Which rows are in the other folder is marked under the file's name, **when some of
them are**. If your backup folder has been synchronised since you started, every
backup on that list may be in the other folder; then the sentence underneath says
so for all of them instead of repeating it on every line.

The same applies to a backup you **add from another computer** while your folder
is synchronised: it is put in the other folder too, so that choosing a file to
restore from does not quietly upload a readable copy of everything you have.

## Restoring a backup

> **Restoring replaces everything.** Every activity, every meal and every weight
> in the application is replaced by what is in the backup. The application saves
> a copy of what is there now *before* it does this, so a restore can itself be
> undone — but it is still the most serious thing on this screen.

1. Open the **Data** screen.
2. Find the panel called **Restore a backup**. It lists every backup in the
   folder, with the date and time each was made, whether it is encrypted, and
   how big it is.
3. If the backup you want is encrypted, type its password into **Password for
   this backup** first. This box only appears when there is an encrypted backup
   in the folder.
4. Press **Restore…** on the row you want.

   *Nothing has been replaced yet.* The application reads the file, checks that
   it has not been damaged, and shows you what is in it.

5. A window appears naming the file, when it was made, which version of the
   application made it, and how many rows it holds. **Check the date and the
   name.** This is the moment to notice that you picked last month's backup
   instead of yesterday's.
6. If it is the right one, press **Replace everything**. If it is not, press
   **Cancel** and nothing happens.

   *You should see:* how many rows were restored, and the name of the copy the
   application saved of your old data. That copy ends in `-before-restore`, so
   you can find it in the list afterwards without having written the name down.
   It is how you undo this.

7. The other screens are still showing the data that was just replaced. Press
   **Reload** to refresh them.

## Bringing a backup from another computer

1. Open the **Data** screen and find **Restore a backup**.
2. Press **Add a backup from elsewhere** and choose the `.ogibackup` file.
3. The file is copied into the backup folder. **Nothing is restored yet.**
4. It now appears in the list, and you restore it exactly as above.

If a file of that name is already in the folder, the application does **not**
overwrite it: the new file is added under a slightly different name, and the
screen tells you so. Use the name the screen shows, not the one the file had.

## When a backup turns up on its own

If you use two computers with the same cloud folder, a backup made on one of them
arrives in the other's folder by itself. When that happens, the next time you
start the application a line appears above the screen: a backup is in the folder
that this computer did not make, with the date it was made.

**Nothing has been restored.** The line is only telling you the file is there.

- Press **Open the Data screen** to look at it. You then restore it in the
  ordinary way, with the usual summary and confirmation, or leave it alone.
- Press **Dismiss** if you do not want it. That dismisses this backup and every
  older one; you will only be told again when a newer one arrives.

**While that line is on screen, scheduled backups to a cloud folder pause**, and
the Data screen says they are paused and why. They have to: a cloud folder holds
exactly two backup files under fixed names, and writing a new one would overwrite
the file the line is telling you about — which may be the only copy of what your
other computer held. Answering the line, either way, starts the schedule again
within the minute. Backups to an ordinary folder are not paused; they get a new
file of their own and overwrite nothing.

If the backup was made by a newer version of the application, the line says so
and restoring is not offered. Update this computer first.

One thing to know about how this works, because it decides what you see: the
application can tell **which backups it made itself**, and it tells you about any
other one it finds. It cannot tell whether that backup is newer than the data you
have. So if you have entered a day of meals here and a week-old backup then
arrives from the other computer, you are still told about it — the application
cannot see that your meals are newer. What it can see, and always shows before
replacing anything, is how many rows the backup holds.

## What the application will not do

- It will not restore a backup made by a **newer** version of the application.
  Update first, then restore. A backup made by an older version is fine: it is
  brought up to date as it is restored, and the window says so beforehand.
- It will not restore a backup that has been **damaged**. Every file inside a
  backup is listed with a fingerprint, and all of them are checked before
  anything is touched. A damaged backup is refused with nothing changed.
- It will not tell you a wrong password is a damaged file. Those are two
  different problems with two different answers, and you are told which one you
  have.

## What is not in a backup

**No passwords and no keys.** Not your Garmin password, not your Garmin sign-in
tokens, not any API key. After restoring on a new computer you sign in to Garmin
again. This is deliberate: a backup travels, and a file that travels should not
carry the keys to your accounts.

**No product catalogue.** If you imported the Open Food Facts file as a product
catalogue, the catalogue itself is left out: it is a public database you can
download again, and it would make every backup several gigabytes larger. After
restoring, import the file again on the **Data** screen. Every product you
already chose from the catalogue is in your own products, so it is in the
backup.
