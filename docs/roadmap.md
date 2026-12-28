# Roadmap

Nine milestones. One is finished and tested before the next begins, so the
application is always in a state where what exists works.

Describes intent, not code. For what is actually built right now, read
[ai/STATE.md](ai/STATE.md); for what users can see, read
[../CHANGELOG.md](../CHANGELOG.md).

| # | Milestone | State |
|---|---|---|
| 1 | **Skeleton** — packaging, config, database and migrations, FastAPI on `127.0.0.1`, MCP endpoint, Svelte shell, i18n, tokens, component gallery, documentation | **done** |
| 2 | **Data in** — FIT upload, backup export and import, plain CSV and JSON export, Activities and Recovery screens | **done** |
| 3 | **Garmin** — login and incremental sync | **built**, tested against a scripted account only, never against Garmin itself |
| 4 | **Nutrition** — diary, recipes, targets, water, Open Food Facts, body weight, energy balance | **built**; the Open Food Facts dump has not been imported at full size yet. The fasting counter, added to this milestone later, was built on 2026-12-27 after the owner said yes ([ADR 0032](adr/0032-a-fasting-counter.md)) |
| 5 | **Assistant** — the MCP tools complete, the Assistant screen, both backends, model discovery in Settings | **built**, tested against scripted endpoints, and the local backend measured against real local models in milestone 8; never against Claude. 14 MCP tools then, 19 now: milestone 7 added `session_types`, `progress_trend`, `strength_sets` and `pool_lengths`, and selecting a range added `activity_range`; `save_training_plan` was decided on 2026-12-27 not to be built (no table, no screen to show a plan) |
| 6 | **Charts** — the chart builder with saved layouts, Overview, and [selecting a range on a chart](#selecting-a-range-on-a-chart-6) | **built**. Selecting a range was built on 2026-12-27 after the owner said to carry on ([ADR 0031](adr/0031-selecting-a-range-on-a-chart.md), proposed). Thirteen metrics from the screens' own functions; layouts of identifiers, strict on write and tolerant on read ([ADR 0023](adr/0023-charts.md), proposed). No pace or efficiency across sessions: that is milestone 7's |
| 7 | **Training analysis** — session types and per-type progress trends, then sets and lengths for strength training and pool swimming | **in progress**: session types are stored, explained on the Activities screen, settable by the athlete and readable through `session_types` ([ADR 0024](adr/0024-session-types.md), proposed); progress inside a type is shown on its own screen and readable through `progress_trend` ([ADR 0025](adr/0025-progress.md), proposed). Grade-adjusted pace is built; temperature and race equivalents are open, for reasons in ADR 0025. Sets and lengths are stored, flagged and readable through the API and `strength_sets` and `pool_lengths` ([ADR 0010](adr/0010-sets-and-lengths.md), proposed), and shown on the activity screen, where the athlete names the exercise, enters the load and leaves out a recording that cannot be right; swims are read per 100 m |
| 8 | **Local models** — the conformance suite and the published results, then reading a meal from a photograph | **in progress**: the conformance suite runs, and nine local models are measured on a graphics card and on a processor alone, four of them with photographs too, with the results in the README and [the report](dev/local-models.md). BitNet b1.58 was measured on 2026-12-27 on Microsoft's own runtime, built from source: it calls no tool, and the tool definitions do not fit its 4 096-token context. The meal photograph is built ([ADR 0015](adr/0015-reading-a-meal-from-a-photograph.md), accepted by the agent at the owner's request): the diary sends it to a model on this computer, shows the proposal as rows to correct, lets the person match a row to one of their own products, and saves every row as an estimate. It is never sent off this computer ([ADR 0033](adr/0033-a-photograph-never-leaves-this-computer.md)) |
| 9 | **Polish** — offline audit, Windows verification, the complete user guide with generated screenshots, bundled and reachable from a Help screen, wheel and executables published from CI | **in progress**: the guide is bundled and reachable from Help, a Quit action stops the windowless Windows build, the offline audit walks every screen with the server's sockets recorded and finds nothing, and the guide has every chapter but the map's; Windows 11 was run on 2026-12-27 in a virtual machine, with every Windows step of CI repeated by hand and passing, and the offline install as well; since the repository went public on 2026-12-28 CI runs on GitHub and passes on both systems, and a dry run of the release workflow built the wheel and both executables; nothing is published |

Everything from milestone 2 onwards works in offline mode from the day it is
written. Offline is not a mode that gets added afterwards.

## What some of these mean

### Training analysis (7)

A single trend line across every run is meaningless: an easy run and a sprint
session differ by design, not by form. So the **session type is derived from the
recorded data** — speed distribution, lap structure, work segments, time in heart
rate zones — and never from the activity's name, which is unreliable. Thresholds
are percentiles of **that athlete's own history**, because one person's easy pace
is another's threshold.

Progress is then trended **inside one type**, with a metric that suits it: speed
per heartbeat for easy runs, pace held at a given heart rate for tempo, mean
work-segment pace at matched interval length for intervals.

Rule-based and explainable; **no machine-learning model**. The interface states
which features decided the type, the user can override it, and the override wins
for ever. Below a minimum number of comparable sessions no trend line is drawn at
all.

The types are `recovery`, `easy`, `long`, `tempo`, `threshold`, `intervals`,
`sprint`, `race` and **`unclassified`**. The last is a real answer and is shown
as one: a session that fits no rule is never pushed into the nearest type,
because the whole point is to compare comparable sessions and a wrong label
destroys that.

**The window and the thresholds that fired are stored with each
classification.** An athlete who gets fitter moves their own percentiles, so
without that snapshot a session silently reclassifies itself months later and a
figure can never be reproduced.

Running and paddling first. **Confounders are shown rather than hidden**:
grade-adjusted pace where there is elevation, the indoor flag, and temperature
where it is known, which is online only. Paddling trends prefer heart-rate
metrics, because current and wind move boat speed far more than form does.

Two more rules hold wherever a trend is drawn. **The individual sessions are
always plotted, not only the fit**, so the athlete can see the spread the line
was drawn through. And **the fit is robust** — Theil-Sen or a rolling median —
so one bad day does not swing it.

### Sets and lengths (7)

A run is a distance and a pace. A gym session is sets, reps and rest; a pool
session is lengths, strokes and turns. The importer reads neither today — every
`set` and `length` message in a file is discarded — so this is as much about
stopping data loss as it is about analysis.

Measured against real files rather than assumed, because two facts decide the
whole shape of it:

**No load is recorded in any of these files.** `weight` is `0.0` where present
and absent otherwise, on every set. The field can hold a load and a watch can be
told the weight per set, so this is nobody having entered one rather than a limit
of the format. Either way the load comes from the athlete here, and a session
without one never gets a volume figure — not even zero, which would read as a
measurement.

**The exercise label cannot be trusted.** `category` is a three-entry array whose
order changes between successive sets, with `unknown` inside most of them. What it
means is undocumented; that it does not identify the exercise reliably is
measured. So no entry is promoted to "the exercise": the array is stored verbatim
and shown as a suggestion, and the athlete's own label wins over it for ever,
exactly as a session-type override does.

Pool swimming is the richer half. Per length the file gives strokes, stroke type,
cadence and time, and **SWOLF is simply a length's seconds plus its strokes** —
computed here rather than trusted, verified against the sessions' own reported
averages. But **a "length" is the watch deciding a turn happened**, not a measured
25 m: in one session the strokes per length ran from 5 to 47 while the stroke rate
only doubled, which no fixed distance explains. The distance, the SWOLF and every
pace inherit that, so they are shown as the watch's count of lengths and a length
that cannot be true is flagged rather than averaged in. SWOLF and pace compare
only within one pool length and one stroke.

Swimming's **unit** is already built, ahead of the rest of this milestone: a swim
is read in min/100 m, or min/100 yd under imperial, as a third case beside pace
and speed, because showing a swim in km/h is showing it in a unit no swimmer
uses. A pool is 25 m in an imperial interface too, because its length belongs to
the pool and not to the display setting.

No trends here yet, and the honesty rule says why: trends need comparable
sessions, and there are not enough of either sport to draw one.

### Local models (8)

A self-hosted application whose assistant needs a paid API is only half
self-hosted. **Tool calling is what gets measured, not fluency**: every rule that
matters is enforced in the tool contract, so a model that writes beautifully and
cannot call `search_food` is useless here and is published as failing.

Candidates: Gemma 4 E4B, Bielik 4.5B v3.0 Instruct for Polish, BitNet b1.58 for
the floor, and one larger model as a control.

### Route map and share video (2) — built

An activity with GPS gets a map on its detail screen, and its route can be
exported as a short animated video. Both are drawn from positions already in
`activity_record`, so neither stores anything new.

**Built on 2026-12-23**: the route, served by
`GET /api/activities/{activity_id}/route` with everything within the privacy
radius of either end removed on the server, and drawn by hand in SVG on a plain
background — the drawing offline mode requires, and what is shown online until
the tiles are decided. The radius is a setting, 300 m by default, and "off" asks
first ([ADR 0027](adr/0027-the-route-and-its-privacy-radius.md), Proposed).
**Since 2026-12-24 the route lies over OpenStreetMap tiles online**, through
Leaflet and the application's own `/api/tiles/` cache
([ADR 0007](adr/0007-leaflet-for-the-route-map.md), accepted by the owner);
offline, the plain drawing stays.

**The video and the image, built on 2026-12-23** on the same answer, without
tiles ([ADR 0028](adr/0028-the-route-video-and-image.md), Proposed): drawn in the
browser at 30 frames a second, encoded to MP4 by `VideoEncoder` in a file the
frontend writes itself, or recorded as WebM where WebCodecs is missing, and
written by the server to the exports folder. What the frame shows is measured
on the server: moving time and climb from the start to each point, scaled to the
activity's own figures. The video and the image still draw no tiles; if they
ever do, the frames gain a background layer and the OpenStreetMap attribution
burnt into each of them.

**The map is flat, seen from above, and stays that way.** Raster OpenStreetMap
tiles through Leaflet, lazily loaded on the one screen that needs it
([ADR 0007](adr/0007-leaflet-for-the-route-map.md)). A flyover camera over 3D
terrain — what Relive and komoot's route videos do — was put to the project
owner on 2026-12-18 and declined. **That decision is the reason, and the bundle
budget is not**: the vector renderer a flyover needs would cost several times
the 60 kB per-screen budget, but a renderer that came free tomorrow would not
bring the flyover back. It is out of scope, not deferred.

The video is an Apple Fitness-style replay: a pointer-shaped marker travels the
track oriented to its current bearing, the trail behind it in the sport's colour
while the route ahead stays faint, the camera following with more of the route
ahead than behind, and a stats overlay that counts up so the figure shown always
matches the point on the track. Rendered frame by frame on a `<canvas>` at a
fixed frame rate, so a fast machine and a slow one produce the same file.
**No ffmpeg and no server-side rendering**: encoding is a browser API, so nothing
is bundled and nothing heavy runs in the process that owns the database.

Rendering is genuinely heavy, and on a slow machine it is slow, so it **must be
cancellable and must show progress**. An export that cannot be stopped and gives
no sign of life is indistinguishable from one that has hung, and this is the one
part of the application where a user is asked to wait.

The output contract: 1080x1920 portrait, 1080x1080 square or 1920x1080
landscape, and a duration the athlete chooses between 10 and 30 seconds. The
track is **resampled to the frame count** rather than played back in real time,
so a four-hour ride and a twenty-minute run both become a watchable clip. MP4
through `VideoEncoder` (WebCodecs) where the browser has it, because that is
what social platforms accept, falling back to `MediaRecorder` and WebM where it
does not. Both are browser APIs, so neither adds anything to the download.

**Privacy comes first here, because this is the one feature whose output leaves
the computer.** A route starts and ends at the athlete's home far more often than
not, so every map and every frame hides the track within a radius of the first
and last point — 300 m by default, switched off only by an explicit choice that
spells out the consequence. The export dialog states what the file will contain
before it is written. Nothing is uploaded and no social network is integrated: a
file is written and the athlete decides what happens to it.

### Plain export (2) — built

CSV and JSON, readable by anything, written with DuckDB's own `COPY`. Explicitly
**not** a restore path and explicitly **not encrypted** — the dialog says so,
names the GPS positions the file contains, and requires a confirmation that
states the consequence. The rule is in the contract as well as the dialog:
`POST /api/export` refuses without an acknowledgement, because anything may call
an endpoint. [ADR 0013](adr/0013-the-plain-export.md) records what was decided
and what building it changed.

### Selecting a range on a chart (6)

Press on a chart, drag across a stretch and let go. The selection stays and the
application reports what that stretch was: average heart rate, the pace or speed
actually held, elevation gained and lost, time in each heart-rate zone, and how
long it lasted. Dragging on one chart selects the same stretch on all of them,
so heart rate, speed and altitude are read against one piece of the activity.

**The figures are computed over the stored records, not over the points on
screen**, and the reason is measured rather than assumed. Across 191 real
activities only 36.5% of the intervals between records are one second; the
median is 3 s and the longest single gap is nearly two hours, which is a watch
left running rather than training. So:

- Every average over a time range is **time-weighted**. A plain mean of the
  samples would drift toward whatever the watch sampled most densely.
- Average speed is **the selected distance over the selected moving time**, not
  the mean of the speed samples. Those two differ whenever sampling is uneven.
- Gaps longer than the moving-time threshold are excluded rather than bridged.
- A chart receives at most 2 000 points, and 45 of those 191 activities hold
  more, so for a quarter of them the browser never sees the real series. It sees
  bucket averages. The drawn points decide what was selected; the server decides
  what the answer is.

Altitude gets gain and loss rather than an average, because a selection has no
meaningful mean altitude. Every summary states how many records it covers, which
is the honest answer when a selection is too short to mean anything.

Selecting is reachable from the keyboard, not only by dragging.

**Built on 2026-12-27.** [ADR 0031](adr/0031-selecting-a-range-on-a-chart.md)
records the rules and what the author's own activities showed: a whole-activity
selection matches the watch's distance and climb, while its moving time is
shorter than the watch's timer on walks and hikes, because the timer keeps
counting while the athlete stands still and the selection, like the session
types, does not. The panel says so in one sentence.

### Reference machine

Four cores, 16 GB, no discrete GPU, 1366x768. The application idles under 250 MB,
so a 4-to-8-billion-parameter model at 4-bit quantisation fits beside it, which
is the size where tool calling begins to work. The assistant is never on the
critical path: a machine with no model configured loses one screen out of nine
and nothing else.

## Out of scope

Real-time activity data, LiveTrack, badges, social features, writing anything
back to Garmin Connect, multi-user support, remote access, a mobile app, and
shipping a food database inside the repository.

For the map and the video specifically: **3D terrain and a flyover camera**,
music, route editing, heat maps across many activities, posting to any platform,
and turning a video back into data. For strength and swimming: inventing a load
the watch never recorded, naming a gym exercise ourselves, prescribing sets,
weights or swim sessions, and stroke-fault detection. For training analysis:
predicting a race time from training load, prescribing a workout of any sport, and
a fitness or readiness score of this project's own invention.
