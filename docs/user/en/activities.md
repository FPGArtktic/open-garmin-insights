# Your activities and their session types

**Activities** lists everything you have recorded, newest first. Press a name to
open that activity: its figures, its heart-rate zones, its laps, and charts of
what the watch measured along the way. An activity with GPS shows its route, a
gym session its sets, and a pool swim its lengths.

![One activity, with its session type explained](../../images/activity-en.png)

## The session type

An easy run and a set of fast repeats are different by design, so comparing one
with the other says nothing about whether you are getting fitter. That is why
each run, ride and session on the water gets a **session type**: recovery, easy,
long, tempo, threshold, intervals, sprint or race. It is shown in the **Type**
column of the list and in the **Session type** panel of the activity.

The type is worked out from what the watch recorded, never from the activity's
name: names are filled in automatically and often say nothing. It is also worked
out **against your own earlier sessions** of the same sport from the 90 days
before. A pace that is easy for one person is hard for another, so the
application never uses a fixed number.

The panel says in one sentence why the session got its type, with the figures
it used, for example: "6 work segments of about 513 m at 4:02 /km, with
recoveries of 1:56, so: intervals." Below it, it says how many of your earlier
sessions it compared with and over which days.

A few things to know:

- **Unclassified is a real answer.** A session shorter than 10 minutes, or one
  with fewer than 5 earlier sessions of the same sport to compare with, is
  unclassified, and the panel says which of the two it was. After a break, your
  first few sessions are unclassified until there is enough to compare with.
- **On the water, only heart rate counts.** A current or a wind moves a boat far
  more than effort does, so a kayak or paddleboard session is typed by your heart
  rate alone, never by its speed.
- **A race is never recognised automatically.** If a session was a race, choose
  it yourself, as described below.
- Walks, hikes, swims and other sports have no session type, and their cell in
  the list is empty.

## Choosing the type yourself

If the type is wrong, or the session was a race:

1. Open the activity.
2. In the **Session type** panel, open the list under **Your type** and choose
   the type.

The choice is saved at once. The badge changes, the panel says that you set the
type and what the rules said, and the list shows the type followed by "(yours)".
Your choice stays for good: importing the same file again or a new version of the
application never replaces it.

To go back to the rules' answer, choose the first entry in the list, **The
rules' answer**.

## The route

An activity your watch recorded with GPS shows a **Route** panel: the way you
went, drawn in the sport's colour from the positions the watch saved.

![The route of a run, with a gap where it starts and ends](../../images/route-en.png)

**The part of the route near its start and its finish is left out**, because a
route usually starts and ends at your front door. Under the drawing the panel says
how much was left out: at least 300 metres unless you changed it, and more on one
side, so the middle of the gap is not your door (see
[Maps and route videos](privacy.md#maps-and-route-videos)). If you pass your own
door in the middle of a run, that stretch is left out too, and the line simply
breaks there. How to change the distance is in
[Settings](settings.md#route-privacy).

The route is drawn over a street map from OpenStreetMap, credited in the
corner. Zoom in and out with the **+** and **−** buttons or the mouse wheel, and
move the map by dragging it or with the arrow keys once it has focus. The map's
pieces are fetched the first time an area is shown and kept on your computer, so
opening the activity again fetches nothing; what that tells OpenStreetMap is in
[What leaves your computer](privacy.md#what-leaves-your-computer). In offline
mode the route is drawn on a plain background instead, with north up and the
shape never stretched, and nothing is fetched. If the whole activity stayed close to
home — a few laps of the block — the panel says that all of it is hidden instead
of drawing an empty box. A treadmill run, or anything recorded without GPS, has
no Route panel at all.

### The route as a video or an image

To share a route, make a short video of it or a single picture. The application
writes a file on your computer and does nothing else with it: it posts nothing
and is connected to no social network.

1. Under the route, press **Video or image**.
   A window opens and says, before anything is made, what the file will hold.

   ![The export window, saying what the file will hold](../../images/route-export-en.png)

2. Read the list at the top. The file holds the route with the same stretch near
   its start and finish left out as on the screen, the sport, the date, and the
   distance, moving time, average pace or speed and, if your watch recorded one,
   the elevation gain. It holds no name, no heart rate and no map.
3. Under **Export**, choose **Video** or **Image**.
4. Under **Size**, choose the shape: **Portrait** (1080 × 1920, for a story),
   **Square** (1080 × 1080) or **Landscape** (1920 × 1080).
5. For a video, choose its **Length**: 10, 15, 20 or 30 seconds. The whole route
   is fitted into that time, however long the activity was.
6. Press **Make the video** or **Save the image**.
   A video shows how many frames are done. **Stop** cancels it, and then no file
   is written at all.
7. When it is done the window says the file's name and the folder it is in.
   Press **Open folder** to see it.

In the video a pointer travels along the route from start to finish and turns
through the corners. The part already covered is drawn in the sport's colour and
the part still ahead stays faint. The distance, the moving time, the average and
the elevation gain count up as the pointer moves, over the part of the route that
is shown only, so they say nothing about the hidden stretch near home, and the
figures always belong to the point it has reached. In the last second the view
draws back to the whole route. The image is that last moment.

![The image of a run, as it is saved](../../images/route-image-en.png)

Good to know:

- The files go to the **exports** folder, the one the [plain export](export.md)
  uses: `Documents/open-garmin-insights/exports`. Their names say the activity's
  date and the size, for example `route-20261220-square.mp4`. Nothing already
  there is ever replaced: a second one gets `-2` added to its name.
- The video is made in your browser, frame by frame, and on an older computer a
  30-second video can take a few minutes. The rest of the application keeps
  working meanwhile.
- In Chromium and Firefox on Linux, where this was tested, the video is an
  **MP4**, which social sites accept. A browser that cannot make one records a **WebM** video
  instead, and the window says so before you start: that takes as long as the
  video itself.
- The video and the image use the colours you have chosen for the application, so
  in the dark theme they are dark.
- They use the language and the units you have chosen, so a video made with
  imperial units shows miles.
- If the privacy distance hides the whole route, there is nothing to show, and no
  video or image can be made.

## One stretch of the charts

The charts of an activity show what the watch measured along the way. To read the
figures for one part of it -- a climb, a hard kilometre, the last ten minutes --
select that part:

1. Press on any of the charts where the stretch begins, drag to where it ends and
   let go.
   The stretch is shaded on every chart of the activity, and the **Selection**
   panel under the charts shows its figures.
2. To change it, drag again, or move the **Start of the selection** and **End of
   the selection** sliders. With the keyboard, press Tab until a slider has focus
   and use the arrow keys; Home and End move it to the beginning or the end of the
   activity.
   The figures follow a moment later.
3. To remove it, press **Clear selection**.
   The shading goes and the panel explains how to select again.

![A stretch selected on the charts, and its figures](../../images/selection-en.png)

What the panel shows, and how it is worked out:

- **Stretch used** is the part the figures cover, from the first sample the watch
  recorded inside your selection to the last, with how many samples that was. A
  selection of a few seconds may hold only one or two, and the panel then says
  it is too short to measure rather than showing figures that mean nothing.
- The averages are **weighted by time**. A watch does not record at an even
  rhythm -- often once a second, sometimes once every few seconds -- so a plain
  average of its samples would lean toward the moments it recorded most often.
- **Pace or speed** is the distance covered divided by the moving time, not an
  average of the speeds the watch wrote down.
- **Moving time** leaves out every gap longer than 10 seconds and every moment
  you stood still. Over a whole walk or hike it can therefore be shorter than the
  moving time at the top of the screen, which is the watch's own timer and keeps
  running while you stand.
- Altitude has no average: the panel shows the climb and the descent within the
  stretch, and the altitude at either end.
- **Time in zones** uses your own zone limits from the watch. A heart rate exactly
  on a limit counts in the lower zone, as the watch defines it.
- In the **Laps** table, the laps the stretch shares time with are marked.

The figures are worked out on your computer from every sample the watch
recorded, not from the line on the chart: on a long activity the chart draws
averages of groups of samples, and an average of those would be wrong. Nothing
about a selection is saved or leaves your computer.

## A gym session: its sets

![The sets of a gym session: an exercise and a load entered, a load from the watch, and two sets marked](../../images/strength-en.png)

A session recorded as strength training has a **Sets** panel: every set in the
order the watch recorded it, with the rests between them.

The figures come from two places, and the panel says which:

- **From the watch**: the reps in each set and how long each set and each rest
  lasted. From these come the **time under load** (all the sets together), the
  **rest** (all the rests together) and **work to rest**, the first divided by
  the second.
- **From the watch only if it was told, or from you**: the load. A set shows a
  load only where the watch recorded one, marked *from the watch*, or where you
  entered one, marked *entered*. The **volume** -- load times reps, added up over
  the sets -- appears only when at least one set has a load. A session where no
  set has one shows no volume at all rather than a volume of zero, because zero
  kilograms would look like something that was measured.

**The watch does not know what you lifted.** Under **Exercise** it shows what it
guessed, for example *the watch suggested: curl, bench press*. The guesses change
from set to set and are often wrong, so the application never treats one as the
exercise.

To name the exercise or enter the load:

1. Press **Edit** beside the set.
   A form opens below the table.
2. Type the exercise in **Exercise** and the load in **Load**, in kilograms or
   pounds, whichever **Settings** use. Leave the load empty if there was none.
3. Press **Save**.
   The table shows your name for the exercise and the load marked *entered*, and
   the volume changes.

What you enter stays for good: importing the same file again never overwrites
it.

**A set that cannot be right is marked**, with the reason in **Check**:

- more than 2 reps a second: the watch counted movement, not lifts;
- more than a minute for each rep, or a set without reps longer than 10 minutes:
  the timer was left running;
- a rest longer than 30 minutes: a session paused and forgotten.

A marked set still counts until you leave it out. Press **Edit** beside it, turn
on **Leave out of every figure** and press **Save**. The set stays in the list,
marked *Left out*, and every figure above the table is worked out without it.
Turn the switch off again to bring it back.

## A pool swim: its lengths

![The lengths of a pool swim, split by stroke, with two lengths marked](../../images/pool-en.png)

A pool swim has a **Pool lengths** panel: every length the watch detected, with
its stroke, time, strokes, SWOLF and pace, and the rests between them.

- **Pace is per 100 m**, the way swimmers read it, or per 100 yd when
  **Settings** use imperial units.
- **SWOLF** is a length's seconds plus its strokes: lower means faster, or fewer
  strokes, or both. The average counts the lengths you swam, not the rests.
- **The pool keeps its own length.** A 25 m pool stays 25 m when the rest of the
  application shows miles, and a 25-yard pool is shown in yards.
- **By stroke** gives the figures for each stroke separately, because one average
  over freestyle and breaststroke together describes neither of them.
- Pace and SWOLF can only be compared between swims in the same length of pool
  and the same stroke.

**The distance is the watch's count, not a measurement.** The watch notices each
length from your turns; it does not measure 25 metres. Now and then it counts a
turn that was not there, or misses one. The distance is therefore the number of
lengths times the pool length set on the watch, and the panel says so.

**A length that does not fit is marked**, with the reason in **Check**. Once a
stroke has at least 4 lengths in the session, a length with far fewer strokes
than is usual for that stroke (less than 60 % of it) or far more (over 160 %) is
marked: a turn counted that was not there, a length not finished, or a turn the
watch missed. It still counts until you press **Leave out** beside it, in the
column **In the figures**. **Count again** brings it back.

If the session's own total of lengths differs from the lengths listed in the
file, the panel says so, and every figure comes from the list.

**A gym session or a pool swim imported before this version** shows a short note
instead of its sets or lengths, with a link to the **Data** screen. How to add
them without losing anything is in
[Gym sessions and pool swims you imported earlier](upload.md).

## Your progress inside one type

**Progress by type**, at the top of the list, shows whether you are getting
fitter, one type at a time: your easy runs against your easy runs, your interval
sessions against your interval sessions.

![Progress of easy runs, with every session and the line through them](../../images/progress-en.png)

1. Open **Activities** and press **Progress by type**.
   The screen opens on the sport and type with the most sessions.
2. Choose the **Sport**, the **Type** and the **Measure** you want to see.
   The number after each type is how many sessions of it you have.

What each measure means is written under the choices. For easy, long and
recovery sessions it is **efficiency** -- how far you go per heartbeat -- or
**decoupling** -- how much that drops from the first half of a session to the
second. For intervals it is the pace of the fast repeats, and for a race the time.

Every session is drawn as a point and listed in the table below the chart, with
the climbing per kilometre beside it, because hills slow anyone down.

For a run outdoors the table also shows its **pace** and its **grade-adjusted
pace**: the pace the same effort would have given on level ground. It comes from
a published measurement of how much more running uphill costs, and how much less
running downhill does (Minetti and colleagues, 2002, measured on elite mountain
runners), so it is an estimate for you, not a measurement of you. It is there to
show how much of a slow day was the hills; the line is still drawn from the
measure you chose. A treadmill run, a run with too little altitude recorded, and
any sport other than running have none.

A few things to know:

- **A line needs seven comparable sessions.** Below that, the points are shown
  and the screen says how many there are and how many are needed. A line through
  three points would say more than the points do.
- **Only like is compared with like.** Indoor and outdoor sessions get separate
  charts, and so do repeats of different lengths: 8 x 400 m and 5 x 1000 m are
  not one series.
- **On the water no line is drawn from speed.** Current and wind move a boat
  more than your form does, so a kayak or paddleboard session is shown, but no
  line is drawn through its speed.
- **A session that cannot be measured is listed, with the reason.** For example,
  one with too little heart rate recorded. It is never quietly left out.
- A session whose type you chose yourself is measured like any other, and the
  table says that you set its type.
