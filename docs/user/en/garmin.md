# Connecting your Garmin account

Once you sign in, the application downloads your data from **Garmin Connect** —
Garmin's website and phone app, where your watch sends everything it records.
It fetches four kinds of data:

- **Activities** — every run, ride, paddle or other session, as the original
  file your watch recorded. They appear on the Activities screen.
- **Daily summaries** — steps, distance, floors, energy burned, resting pulse,
  stress, Body Battery and intensity minutes, one line per day.
- **Sleep** — when you fell asleep and woke up, and how the night was split.
- **Heart-rate variability** — the overnight reading your watch takes, and its
  normal range for you.

The last three fill the Recovery screen. Uploading activity files never could,
because the watch does not put them in those files.

The application **only reads**. It never changes, deletes or posts anything in
your Garmin account.

![The Garmin Connect panel after a sync](../../images/garmin-en.png)

## Before you start

- You need the email address and password you use for Garmin Connect.
- If your account asks for a code when you sign in (Garmin calls this two-step
  verification), keep the phone or mailbox that receives it at hand.
- **Offline mode** must be off. In offline mode the panel only says so, because
  the application does not connect to anything then.

Garmin offers no public way for a program like this one to read your account,
so the application uses an **unofficial** one, through a library other people
maintain for exactly this. If Garmin changes how its service answers, syncing
stops working until the application is updated. Uploading files from the watch keeps working whatever
Garmin does, so your data is never stuck.

## Signing in

1. Open **Data** in the menu on the left.
   The **Garmin Connect** panel is at the top of the screen.
2. Type your Garmin email address in the first field.
3. Type your Garmin password in the second field.
4. Press **Sign in**.
   If the panel now shows **Last attempt** and **Next sync**, you are signed in;
   skip to *The first sync*.
5. If the panel asks for a **Code from Garmin** instead, open the email or text
   message Garmin has just sent you.
6. Type the code and press **Confirm**.
   The panel shows **Last attempt** and **Next sync**: you are signed in.

If the code is refused, or you take longer than 10 minutes to type it, the panel
says so and shows the sign-in form again. Start from step 2; Garmin sends a new
code.

## What happens to your password

Your password is sent to Garmin **once**, to sign in, and is cleared from the
form the moment Garmin has answered — whether it accepted it or not.

It is **not stored anywhere**: not in the database, not in the log, not in a
backup. What Garmin sends back after a successful sign-in is a *token*, a long
code that lets the application read your account without your password. Only
that is kept, in a file in this application's data folder that only your user
account can open. It is never put into a backup or an export, so after
restoring a backup on another computer you sign in again.

## The first sync

As soon as you are signed in, the first sync starts by itself and the panel
shows its progress. Later you can also press **Sync now** at any time.

The first sync goes back **90 days**, one day and one kind of data at a time —
about 270 questions to Garmin, plus one file per activity — so it takes a while.
How long has not been measured yet. A bar shows how many steps are done.

- You can leave the screen. The sync carries on, and the panel picks it up again
  when you come back.
- **Cancel** stops it before the next request to Garmin. Every day it has
  already stored stays stored, and the next sync continues from there.

When it finishes, the panel says how many activities it imported and how many
daily readings it stored. Each activity also appears in the import history
further down the screen, named `garmin-` followed by a number.

An activity you already uploaded from the watch is recognised and **not**
imported twice.

## After that

The application syncs by itself **every 6 hours** while it is running. To change
that, open **Settings** and choose another interval under **Garmin sync**.

Each sync fetches only what is new, plus the last three days once more: a watch
often reaches Garmin hours after the night or the run it recorded, and fetching
those days again catches what arrived late. Today is fetched too, but counted as
complete only from tomorrow on.

The panel lists, for each kind of data, the last complete day stored.

## When something goes wrong

The panel says what happened in plain words. The usual cases:

- **Paused by Garmin.** Garmin asked the application to slow down. It waits an
  hour before trying again, then two, then four, and so on up to a day. You do
  not need to do anything.
- **Sign-in refused.** Garmin no longer accepts the sign-in — for example after
  you changed your Garmin password. Syncing stops, and the sign-in form appears
  again. Sign in once more.
- **Garmin unreachable.** The internet connection or Garmin itself was down. The
  next attempt happens at the usual time.

In every case everything already downloaded stays, and the rest of the
application keeps working.

## Logging out

1. Press **Log out of Garmin** at the bottom of the panel.
   A window explains what happens.
2. Press **Log out**.
   The sign-in form appears again.

The sign-in is deleted from this computer and syncing stops. **Everything
already downloaded stays.** Garmin is not told about it; to sync again, sign in
again.

## What is not downloaded

- **Body weight** recorded by a Garmin scale is not downloaded yet. Weights you
  type on the Body weight screen are not affected.
- **An activity with no original file** — one typed in by hand on the Garmin
  website, for example — has nothing to import. It appears in the import history
  as not supported.
