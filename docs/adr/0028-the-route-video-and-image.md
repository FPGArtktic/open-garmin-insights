# 0028 — The route video and image are drawn in the browser and written to the exports folder

Status: Proposed
Date: 2026-12-23

What the video shows, its three sizes, its 10 to 30 seconds, MP4 through
`VideoEncoder` with WebM through `MediaRecorder` as the fallback, no ffmpeg, no
server-side rendering, rendering that can be cancelled and shows its progress,
the privacy radius and a dialog that says what the file holds are the owner's,
written in the project's specification. Everything else here is the agent's and
has not been put to the owner.

**Since [ADR 0007](0007-leaflet-for-the-route-map.md) was accepted on 2026-12-24** the map on
the screen draws tiles, but the video and the image still do not: they draw the route on a
plain background, so they carry no OpenStreetMap content and no attribution, and the export
dialog's "no map" stays true. If tiles are ever drawn into an export, the ODbL attribution
goes into every frame with them, as below.

## Context

[ADR 0027](0027-the-route-and-its-privacy-radius.md) serves an activity's route
with every position near either end already removed, and draws it on the
activity screen without tiles. The specification also asks for the same route
as a short animated video and as a still image, the one feature whose output is
meant to leave the computer.

Four facts shaped what follows:

- **`VideoEncoder` produces encoded frames, not a file.** An MP4 needs a
  container written around them. A muxing library would be a new frontend
  dependency, which the project may not add without an ADR and the owner's yes;
  this one is meant to be decided without waiting.
- **`MediaRecorder` is clocked in real time.** It records a canvas as it is
  painted, so a slow machine drops frames and the file differs from a fast
  one's. The specification wants a fixed frame rate whose output is identical
  everywhere, which only `VideoEncoder`, fed frame by frame with its own
  timestamps, can give: the same frames at the same times. The encoded bytes
  may still differ between machines, since an encoder is free to choose
  differently; what is fixed is what is drawn and when. Measured in the test browser (headless Chromium 159):
  `MediaRecorder` also offers `video/mp4`, still clocked in real time, and
  `VideoEncoder` accepts H.264 at 1080x1920 only from level 4.0, refusing the
  level 3.1 strings, so the codec string cannot be hard-coded.
- **A browser download cannot report where it landed**, and the specification
  wants both a file in `<documents>/open-garmin-insights/exports/` and the
  interface saying where it is. The plain export already writes there and says
  so, with an "Open folder" action.
- **Map tiles are still not available** ([ADR 0007](0007-leaflet-for-the-route-map.md)
  is Proposed), so the video, like the map, draws the route on a plain
  background.

## Decision

**One renderer, in the browser, for both outputs.** A frame is a pure function
of the route, the chosen size, the frame number and the colours and words of
the interface; frame *i* is the moment *i / 30* seconds, never the clock. The
still image is the last frame, written with `canvas.toBlob` as PNG. Fonts are
awaited before the first frame, colours are read from the design tokens of the
theme in use, so a video made in the dark theme is dark, and every word comes
from the translations, `Intl` and the units module, so the image is in the
interface's language and unit system.

**What the counters show comes from the server.** The route endpoint gains two
lists beside the ones it has: the moving time and the elevation gain from the
start of the activity to each point, computed in DuckDB over every record, the
hidden ones included, with the same moving rule the session types use. Both are
scaled so the activity's last record carries the activity's own figure, which
is what the activity screen shows; the shape between start and finish is the
records'.

*Changed by the owner on 2026-12-24 ([ADR 0030](0030-the-hidden-circle-is-shifted-by-a-secret.md),
decision 6):* counted from the start of the activity, the first counter and the
totals told how long the hidden stretches were and gave the door away. With
anything hidden, every counter and the totals now count the drawn route only;
with the radius off they are as described here.

Climb is not a plain sum of every rise. Measured over the author's 183
activities with an elevation gain (2026-12-23), that sum came to 3.3 times the
watch's own figure at the median and 25 times on one paddle: it is the
barometer's noise, and scaled down to the watch's figure it would make the
counter climb steadily with time instead of where the athlete climbed. A rise
counts only once the altitude stands 1 m above a reference height, which then
moves up to it, and the reference follows a fall only once the fall reaches 1 m;
over the same activities that sum came to 1.22 times the watch's figure at the
median, 1.05 to 1.72 from the tenth to the ninetieth percentile. It is a
sequential rule, so it runs in Python over the activity's records rather than in
SQL. An activity with no elevation gain of its own gets no climb counter at all,
because the records alone are not trusted to say how much was climbed, and the
video then leaves the figure out; a gain of 0 counts 0 throughout. The browser interpolates between the points it is sent and never
integrates anything itself. Because the stretch near home is removed, the first
frame does not start at zero: it shows the distance and time already covered
when the track becomes visible. The final second, as the camera draws back to
the whole route, shows the activity's totals.

**The marker never crosses a gap.** It travels each unbroken stretch in turn
and jumps between them; neither the trail nor the route ahead is drawn across a
gap, and its heading is taken inside the stretch it is on. A straight line
across the stretch removed at a mid-run pass by home would point at the place
it hides, exactly as on the map.

**The camera** follows the marker with more of the route ahead of it than
behind, eased frame by frame so it pans rather than cuts, and for the last
second draws back to show every visible stretch. It is deterministic: the same
route and size always give the same frames.

**MP4 is written by hand.** A small writer in the frontend wraps the encoded
H.264 frames in a video-only ISO base media file: `ftyp`, then `moov` with one
track, then `mdat`, so the file can start playing before it has all been read.
The codec string is the first that `VideoEncoder.isConfigSupported` accepts for
the chosen size, from a list running from High to Baseline at level 4.0 and
above. Where none is accepted, or `VideoEncoder` is missing, the video is
recorded with `MediaRecorder` as WebM in real time, and the dialog says that
this browser records it as it plays, so it takes as long as the video and a
busy machine may drop frames.

**The file lands where the plain export lands.** The finished bytes are sent to
the local server, which checks that they are a PNG, an MP4 or a WebM by their
first bytes, refuses anything larger than 256 MiB, and writes them to a free
name in `<documents>/open-garmin-insights/exports/` through a partial file
renamed into place. The dialog then shows the folder and the file's name and
offers "Open folder". This is this ADR's reading of "written through the normal
download path; the UI shows where it landed": the server writes bytes it was
given and renders nothing, so no rendering happens in the process that owns the
database.

An endpoint that writes a file is one another site's page could try to call, in
the same browser, without the user knowing. A browser lets any page send a POST
to any address without asking only when it declares one of the three content
types an HTML form can send, so those three are refused, as is a request that
declares none; the page declares the file as what it is. A request with any other
type needs the server's permission first, and this server never gives it. The
rest of the API has no such guard and no check of the `Host` header; that is
recorded in `docs/dev/security.md` and is not this ADR's to fix. (Since fixed for
the whole server by [ADR 0029](0029-another-site-is-kept-out.md); this rule stays
behind it.)

**The dialog says what the file will hold before anything is drawn**: the route
without its first and last stretch and how long that stretch is, or, with the
radius off, that the whole track is drawn including where it starts and ends;
the date, distance, moving time, pace or speed and elevation gain; and that it
holds no name, no heart rate and no map, and is not uploaded anywhere. An
activity whose whole route is inside the radius cannot be exported: its panel
already says that everything is hidden, and offers no export.

**No tiles and no attribution yet.** Nothing from OpenStreetMap is drawn, so
there is nothing to attribute. Once tiles exist, the ODbL attribution must be
burnt into every frame and every image; that is a condition on ADR 0007, not an
option.

The export code is a chunk of its own, loaded when the dialog opens, inside the
60 kB budget for a lazily loaded screen. Rendering can be cancelled at any
frame, which closes the encoder, and shows its progress. Offline mode changes
nothing: no step reaches the network.

## Consequences

- An MP4 writer is code this project now owns. It covers exactly one case, a
  single H.264 track at a constant frame rate, and is checked by parsing what it
  writes and by decoding the file in the browser; it is not a general muxer and
  must not grow into one.
- The video differs between browsers that take the WebM path, and says so; the
  MP4 path draws the same frames at the same times on a fast and a slow machine.
- The counters scale the records' moving time and climb to the activity's own
  figures. Where the two disagree a great deal, the shape between start and
  finish is stretched to fit, and the figures at the finish are the ones the
  activity screen shows.
- The figures say how much is hidden. The first frame's distance and moving time
  are what was covered before the track appears, and the jump at the finish to
  the activity's totals is what was covered after it disappears, so a viewer can
  read how far from its ends the track was cut. That is not where home is, and
  the radius is stated in the same dialog. **The cut itself is a weaker
  guarantee than it looks**: every visible stretch ends on a circle round home,
  so a shape placed on a map gives home back. Measured and recorded as open in
  `docs/dev/security.md` section 4a; the rule is ADR 0027's, and changing it is
  the owner's decision.
- The figures a frame shows are the activity's own, the climb included: a paddle
  whose watch counted 249 m of climbing on a river shows 249 m. Nothing here
  second-guesses the watch, exactly as the activity screen does not.
- The encoder used is whatever the browser offers. Chromium's own, measured on
  2026-12-23, accepted every listed profile in software and none in hardware, so
  the MP4 path needs no graphics card. The first two frames of a video it writes
  can show faint blocks in a flat background, gone by the third.
- **Constrained Baseline is asked for first, because the MP4 carries no
  composition offsets.** Found when the browser suites were first run in
  Firefox (Playwright's Firefox 159), the same day: its encoder at Main or High
  returned 145 of 300 frames out of display order, the writer refused them, and
  no video was made. At Baseline it reorders none. Chromium reorders none at any
  profile, and its file was the same size at Baseline as at High, which the fixed
  bitrate would make true anyway: **picture quality at the two profiles was not
  compared**, and Baseline is now what Chromium writes too. Firefox also has
  `requestFrame` on the captured stream rather than on its track, so the WebM
  fallback failed there too; it now finds either, and its WebM decodes to 300
  distinct frames, as Chromium's does. All of this is Playwright's Firefox build on
  this Linux machine; Firefox takes H.264 from the platform, so whether it reorders
  frames on Windows is not known, which is one more reason the writer keeps
  refusing a reordered file rather than writing a broken one.
- The server accepts a file from the page. It never interprets one beyond its
  first bytes and never serves it back, and the route endpoint is still the only
  place positions leave the database.
- When tiles arrive, the renderer gains a background layer and the attribution;
  the rest stays.
