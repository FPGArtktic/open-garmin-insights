# Your body weight

This screen does three things: it records what you weigh, it lists what has been
recorded, and it draws how it has moved over the last weeks.

![The Body weight screen](../../images/weight-en.png)

## Recording a weight

1. Check the day at the top left. It opens on today.
2. If you are entering a weight from an earlier day, press the **‹** arrow until
   the right date is shown. The **›** arrow cannot go past today.
3. Type your weight into the **Weight** box. The unit beside the box — `kg` or
   `lb` — is the one the application is currently set to, and you type in that
   unit.
4. If you know your body fat percentage, type it into the box beside it. You can
   leave it empty.
5. Press **Save**.

A line saying *Saved.* appears, and the day shows up in the log below.

**Save stays greyed out** until there is something sensible to save: an empty
box is not a weight of nothing, and a figure the application will not store —
nought, a negative, or anything from 500 kg upward — leaves the button
unavailable rather than producing an error after you press it.

**A comma works as a decimal point.** If you type `81,5`, that is 81.5. The
application writes a comma in Polish, so it reads one back in both languages.

## Correcting a weight

Record the same day again, with the right figure. The second entry replaces the
first; it does not sit beside it. There is no limit on how often you can do
this.

To remove a figure entirely, press **Remove** on its row in the log and confirm.
The confirmation says exactly what will disappear.

## Two figures for one day

A day can hold more than one weight. If a scale sends your weight through Garmin
and you also type one in, that day has two.

The application shows **the one you typed**, because you meant it. Under it, in
smaller grey text, it says what the other source recorded, like this:

> 79.0
> Also recorded: Garmin 79.4 kg

Nothing is hidden and nothing is thrown away. If you remove the figure you
typed, the scale's figure appears again in its place.

**The figures are never mixed.** If the scale recorded 79.4 kg with 18 % body
fat, and you typed 79.0 kg with no body fat, the screen shows 79.0 kg and *no*
body fat figure — not 79.0 with the scale's 18 %, which would describe a
measurement nobody ever took.

Only a figure you typed yourself can be removed from here. A figure that arrived
from a sync shows no **Remove** button, because removing it would simply be
undone the next time the application syncs.

## The trend

The chart draws every day that has a weight, and a dashed line through them when
there are enough of them.

Below the chart, two lines:

- The change across the days actually measured, with its sign — for example
  *−2.0 kg over 39 days*. **Over the days measured, not over the window**: if you
  weigh yourself on forty days inside a ninety-day window, the figure is the
  change across those forty.
- *Neither direction is called better here.*

That second line is deliberate. Every other trend in this application says which
way is the good way — a lower resting pulse, a higher heart-rate variability.
Body weight does not work like that. The same half a kilogram is a win to one
person and a loss to another, and this application does not decide which you
are. It reports the number and the direction, and that is all.

### When no line is drawn

Below seven measured days there is no line, only the days themselves, and the
screen says how many it needs. A line through four days is a drawing of the last
four showers rather than of anything you did: body weight moves with how much
water you are carrying far more than with training, so a handful of days cannot
show a trend and the application will not pretend otherwise.

## The window

The **Window** box above the chart chooses how far back to look: 30, 90 or 365
days. It changes both the chart and the list.

The list shows at most 200 days at a time. If the window holds more, it says so
underneath, and the chart above still draws every one of them.

## Units

Switching between **Metric** and **Imperial** at the top of the window changes
how every weight is shown, and nothing else. Your weights are always stored in
kilograms; pounds are a way of reading them.

The conversion is exact in both directions. If you type 165 lb, close the
application and come back, it still reads 165 lb — not 164.9.

## What fills this screen today

Everything on it works by hand, right now, with no account and no connection.
The Garmin connection does **not** bring weights yet: a weight recorded by a
Garmin scale stays in Garmin Connect for now, and only the weights you type
appear here.

Activity files from your watch do not contain your body weight, so uploading
them does not fill this screen.

## Offline mode

This screen is identical with the internet switched off. A set of scales and a
keyboard need no connection.
