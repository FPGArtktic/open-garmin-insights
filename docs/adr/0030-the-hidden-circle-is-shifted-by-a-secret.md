# 0030 — The circle hidden round a route's ends is moved off them by a secret

Status: Proposed
Date: 2026-12-23

**The remedy is the owner's**: on 2026-12-23, asked how to close the finding below, the owner
chose "tajne przesunięcie środka", a secret shift of the circle's middle, over a radius each
user sets for themselves and over leaving the rule as it was with a warning in the guide.
**Every parameter below is the agent's**, chosen while carrying out that decision, and this
record is Proposed for them: the share of the radius, the grid, the distribution, keying the
shift on the radius, and where the key is kept. **Two further decisions are the owner's**,
taken on 2026-12-24 because each changes a rule of theirs rather than a parameter: the figures on
a share video or image count the drawn route only (decision 6), and the key may stay in the
database and in every backup as an exception to hard constraint 7 (decision 5).

## Context

[ADR 0027](0027-the-route-and-its-privacy-radius.md) hides every recorded position within the
privacy radius *R* of an activity's first or last position. That leaves the hidden stretch
exactly round the front door, and so every place where a drawn track begins or ends lies on a
circle of radius *R* round it. Three such points fix the circle and its middle is the door.
Measured on 2026-12-23 over the author's own activities, in a throwaway copy and as distances
only: the visible ends lay 300 to 310 m from the start or finish, median 304 m
(`docs/dev/security.md`, section 4). A shared video or image has no coordinates and no map,
but a route shape is easy to place on one by hand, and from there the door follows.

## Decision

**1. The hidden circle is moved and widened.** For each end *E* the application hides every
position within (1 + *s*)·*R* of a middle *C* = *E* moved by a shift *v*, where |*v*| ≤ *s*·*R*
and *s* = 0.5. By the triangle inequality everything within *R* of *E* is still hidden,
whichever way *v* points, so the promise of ADR 0027 is kept as a minimum: the hidden area
reaches at least *R* from the end and at most 2*R*. At the default of 300 m the middle lies
within 150 m of the door and the hidden circle has a radius of 450 m, which on one straight
road from the door hides between 300 and 600 m of it.

**2. The shift comes from a key and the place, never from the activity.** The key is 32 bytes
from `secrets`, made with the database (`db.initialise`, so before any backup can be written
without it), stored in the table `privacy_key` (migration 0005) and never replaced. Neither
simpler choice works:

- *A shift drawn afresh for each activity* scatters the middles round the door, and their
  average closes in on it as the videos pile up.
- *One shift for the whole installation* is given away by a single activity from a place the
  viewer knows exactly, such as a race start: its middle minus the place is the shift, and the
  door's middle minus the shift is the door.

**3. The shift changes smoothly from place to place.** It is drawn on a grid of 200 m cubes laid
in Earth-centred coordinates, so a cell is the same size at the equator, in the far north and
across the antimeridian. Each node gets two independent standard normal numbers from HMAC-SHA256
of the key over `route-shift:<radius in mm>:<x>:<y>:<z>`, by Box-Muller. A place blends the
eight corners of its cube trilinearly and divides by the root of the summed squared weights,
which leaves a standard normal pair at every place while letting it change continuously across
cell faces; its length is then mapped by *r* = *s*·*R*·sqrt(1 − exp(−|*u*|²/2)), which spreads
the shift evenly over the disc of radius *s*·*R*. A shift that jumped at a cell face would give
a door on that face two or more circles, and the door would lie where their discs overlap.

The cell size is a trade between two measured things:

- **One door's starts scatter.** On the author's 184 activities with positions (distances
  only), the first and last fixes round the home lay within 44 m of their middle in nine cases
  out of ten and within 100 m at most. Across that scatter the shift has to move little, or the
  circles of one door would disagree.
- **A place the viewer knows near the door shares part of its shift**, because the shift is
  smooth. The smaller the cell, the less it shares.

Measured on synthetic runs, 2026-12-23. A first draft used a grid of 0.01 degrees (about a
kilometre); there, a known place 300 m from the door gave the door back to a median of 32 m.

| Grid | Fitted middle from the door, median | Known place 100 m away: guess misses by | 300 m away | 600 m away |
|---|---|---|---|---|
| 0.01 degrees | 97 m | 14 m | 32 m | 57 m |
| 400 m cubes | 110 m | 28 m | 86 m | 123 m |
| 200 m cubes (chosen) | 103 m | 55 m | 136 m | 123 m |

Two shifts drawn independently within 150 m lie a median of about 130 m apart, so from 300 m
outward a known place says little more about the door than an unrelated one. At 200 m the drawn
ends still lie round one circle: nine keys in ten leave them within 25 to 34 m of it (RMS),
against 57 to 68 m for a shift that jumps.

**The figures depend on the latitude**, because the cubes meet the ground at a different angle
in each place. Measured with 20 keys at 23.5 and 52, 62 and 69.9 degrees north and 35 south:
the fitted middle lay a median of 81 to 122 m from the door (at most 3 of 20 within 30 m, at
52 degrees north); a known place 100 m away left the guess a median of 52 to 74 m off, and one
300 m away 97 to 148 m (97 m at 62 degrees north); and nine keys in ten left the ends within
27 to 51 m of one circle.

**4. The radius is part of what the shift is drawn from.** A different radius gives an unrelated
shift. Scaling one shift with the radius instead would put the middles of two videos made at two
radii on one line through the door, at distances in the ratio of the radii, and the door would
follow exactly.

**5. The key goes where the routes go and nowhere else.** It travels in the backup
(`export.backed_up_tables`), so a restore keeps every circle where it was: a new key would give
the same door a second, unrelated middle. A backup from before migration 0005 holds no key, and
restoring one keeps the key in use for the same reason; a key a backup does hold wins, because
its routes were drawn with it. It is kept out of the plain export
(`export.KEY_TABLES`) and out of `query_sql` (`query.HIDDEN_TABLES`, with an empty view in its
place). No API or MCP answer carries it, the middle or the shift: the route answer holds the
drawn points and the radius the person chose.

**The key is kept in the database, as an exception to hard constraint 7 the owner accepted on
2026-12-24.** The constraint says secrets never reach the database. The argument put to the
owner: the key unlocks nothing and protects nothing its holder could not already read, because
every place it is kept -- the database and every backup, encrypted or not -- holds every
recorded position exactly. It hides a door from someone who has only a picture of a route, and
only from them. The alternative, the operating system's keyring, would not travel in a backup,
so a restore on a new computer would make a new key and give every door a second middle.

**6. The figures on a video or an image count the drawn route only.** The owner's decision of
2026-12-24, taken when the measurements under Consequences showed that the figures gave the door
away where the circle did not. With anything hidden, the route answer's distance, moving time,
climb and elapsed time start at zero on the first drawn point, add nothing across a hidden gap
-- a pass by the front door mid-run included, whose length would otherwise say how deep into
the circle the street went -- and `totals` are the drawn stretches' sums, with the average
speed their distance over their moving time. `elapsed_s` is counted the same way, so the
answer carries no duration of a hidden stretch either; the video places its frames by distance
along the drawn route, never by time, so nothing in the file stalls where a stretch was taken
out. A video of a 7.89 km run with its ends hidden therefore shows something like 7.2 km. With
the radius off, nothing is hidden and the figures are the activity's own, as
[ADR 0028](0028-the-route-video-and-image.md) first specified.

## Consequences

- **The door is narrowed, not hidden.** Someone who fits the middle knows the door lies within
  *s*·*R* of it, 150 m by default, with every part of that disc equally likely. Measured with 40
  keys on twelve synthetic runs from one door: the fitted middle lay a median of 103 m from it,
  never within 30 m, at most 150 m; with 48 runs, a median of 97 m and never within 56 m.
  Streets and buildings on a map narrow it further. On the author's own files (85 ends round
  one home, an in-memory copy, distances only) the fit did far worse, a median of 308 m off
  over ten keys and never within 50 m, because real routes leave home by a few streets and
  their ends lie on a short arc that fixes no circle well.
- **Closed by decision 6: the figures on a share video or image told the hidden length.**
  Until 2026-12-24 the route answer carried each drawn point's distance from the real start,
  and a video's counters showed it, so the first frame said how far the hidden stretch was. An image, and a
  video's last frame, show the activity's total distance; less the drawn length, which can be
  measured on a map, that is both hidden stretches together, and on a run out and back along one
  street each is about half. A viewer who follows the road back that far from the first drawn
  point finds the door from one file, no circle needed. On straight synthetic runs the guess
  missed by a median of 22 m from the first counter and 19 m from the totals. On the author's
  own files, walking back in a straight line, which ignores the streets a viewer with a map
  would follow, it missed by a median of 88 m and 81 m, and landed within 50 m about one time
  in five. With the figures counted over the drawn route, both attacks walk back nothing and
  stop on the first drawn point, which is never within the radius of the door:
  `route_privacy.robot` ("The First Counter Of A Video Says Nothing About The Door", "The
  Totals On An Image Say Nothing About The Door") holds every guess at least the radius away,
  and `route.robot` holds every counter and the elapsed time still across a hidden gap mid-run
  and leaves a climb inside the radius uncounted. On the author's own files (184 activities
  with positions, an in-memory copy, distances only), every counter started at zero, none fell,
  none moved across any of the 28 hidden gaps mid-run, no total exceeded the activity's own,
  and the first drawn point lay a median of 482 m from the real start, never closer than
  328 m. The drawn distance was a median of 0.76 of the activity's own.
- **The direction of approach is not hidden, and cannot be by any circle.** The first drawn
  stretch points back the way it came. Twelve straight synthetic runs, each heading out in its
  own direction, had their first drawn stretches meet a median of 7 m from the door. On the
  author's own files they met a median of 193 m from it, because streets bend: what the
  direction gives away there is the street, not the point. It is a limit of hiding a stretch
  round the ends, stated rather than tested away.
- **More of every route is hidden**: between *R* and 2*R* round each end instead of exactly *R*.
- **Videos and images made before this change** were cut exactly at *R* round the door and
  still give it away. Nothing has been released, so only development copies ever made one, but
  nothing done now changes a file that has already left the computer.
- **A place the viewer knows close to the door teaches them part of its shift.** Measured with
  a known place in four directions and 40 keys at 23.5 degrees north: from 100 m away the guess
  at the door missed by a median of 55 m (7 of 40 within 30 m); from 300 m, 136 m (none within
  30 m), about what an unrelated shift gives; five kilometres away, nothing (tested). Other
  latitudes are in decision 3. Several known places round the
  door, each with a shared video that starts there, would tell more than one.
- **Two videos made at two radii** give two unrelated middles, both within their share of the
  door, and the door lies where the two discs overlap.
- The interface now says "at least *R*" wherever it said "within *R*".
- `tests/robot/route_privacy.robot` attacks the design the way a viewer would, from the drawn
  ends alone, and each of its tests was seen to fail on the flaw it names: no shift, a shift per
  run, one shift for the installation, one shift per cell, the nearest corner instead of a
  blend, cells of a kilometre, a shift that grows with the radius, a circle that is moved
  without being widened, a key made only when a route is first drawn, and a restore that makes
  a new key.

## Alternatives

- **A radius set per user**: not chosen by the owner. It moves the circle's size, not its
  middle, so the middle stays the door.
- **Leaving the rule and warning in the guide**: not chosen by the owner.
- **A larger share than 0.5**: a wider disc to hide the door in, and more of every route hidden;
  at *s* = 1 the hidden area would reach up to 3*R* from the end.
