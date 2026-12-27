# The fasting counter

The **Fasting** screen counts how long it has been since you started a fast,
and how long is left to the goal you set. When you end a fast, it goes into a
plain list of past fasts.

![The Fasting screen](../../images/fasting-en.png)

## Starting a fast

1. Choose **Fasting** in the menu on the left.
2. Under **Goal**, press one of the buttons: **16 hours**, **18 hours**,
   **20 hours** or **23 hours**. Press **No goal** to count up with no end in
   mind, or **Other** to type any number of hours from 1 to 168.
3. Press **Start now**.

The counter appears straight away.

**Nothing is chosen for you the first time.** **Start now** stays greyed out
until you pick a goal or **No goal**, because the application does not decide how
long you fast. Next time, the goal you used last is already selected. That is
your own choice, offered again.

### If the fast began earlier

You will often start the counter some time after your last meal.

1. Press **It started earlier**.
2. A **Started** box appears, set to the current minute. Change it to when you
   finished eating. The time is in your computer's time zone.
3. Press **Start at this time**.

A time later than now is refused, and so is a time inside a fast you already
recorded.

## While a fast runs

The ring fills towards your goal. The time in its middle is the time elapsed.
Beside it you can read:

- **Elapsed**: how long the fast has lasted so far.
- **Remaining**: how long is left to the goal. Once you pass the goal this line
  changes to **Beyond the goal** and counts upwards.
- **Goal** and **Started**.

Past the goal the ring stays full. With **No goal** the ring stays empty and
only the time counts.

**You can close the application.** The counter keeps no clock of its own. It
remembers when the fast started and works the time out from that, so closing the
window, restarting the computer, or a night when the clocks change does not
upset it. A fast from 20:00 to 12:00 across the night the clocks go back lasts
17 hours, not the 16 the clock on the wall shows.

## Ending a fast

Press **End fast**. The fast moves to **Past fasts**, with its length and the
goal it was held against.

## Correcting a fast

Press **Edit**, on the running fast or on a row of **Past fasts**. You can change
when it started, when it ended, its goal and a note. Press **Save**.

The same rules apply as when starting: an end has to come after the start, no
time can be later than now, and two fasts cannot overlap. If a change breaks one
of these rules, the window tells you which.

A running fast can only be ended with **End fast**, not by giving it an end in
**Edit**. If you ended a fast by mistake, delete it and start it again with **It
started earlier**.

To remove a fast completely, press **Delete** and confirm. This cannot be undone.

## What the counter does not do

The counter shows hours and your goal, and nothing else. Some fasting apps draw
named stages on their ring, such as fat burning, ketosis or autophagy, at fixed
hours. This one does not, because none of those is something it can measure
about you. It is not advice about whether or how long to fast. If fasting
affects your health, ask a doctor.

There are no streaks, no badges and no reminders. The counter reports and does
not chase you.

## Where the fasts are kept

Fasts are stored with the rest of your data. They go into every backup, and into
a CSV or JSON export, as the table `fast`. A fasting log is health information,
so treat an export that contains it with the same care as the rest of the file.

## Offline mode

This screen is identical with the internet switched off. A clock needs no
connection.
