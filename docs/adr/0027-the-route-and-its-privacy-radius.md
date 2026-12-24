# 0027 — The route is served with its ends already removed, and drawn without tiles

Status: Proposed
Date: 2026-12-23

The privacy radius, its 300 m default and the rule that turning it off takes an
explicit choice with the consequence spelled out are the owner's, written in the
project's specification. Everything else here, the endpoint, the geometry and
the drawing, is the agent's and has not been put to the owner.

**Changed in part by [ADR 0030](0030-the-hidden-circle-is-shifted-by-a-secret.md):** the
circle that hides each end is no longer centred on it, because a circle centred on the door
gives the door away. Everything within the radius is still hidden; this record's "within the
radius" is now the minimum.

**Changed in part by [ADR 0007](0007-leaflet-for-the-route-map.md), accepted by the owner on
2026-12-24:** online, the same drawn route now lies over OpenStreetMap tiles the server fetches
and caches; the endpoint, the radius and the geometry below are unchanged. The hand-drawn SVG
below remains what offline mode shows, and what is shown whenever the mode cannot be read.
"Tiles are not available yet" in the context is history, kept as it was written.

## Context

An activity's positions are already stored, one per record in
`activity_record`, but nothing served them: the detail screen said only that a
route was recorded. A route starts and ends at home far more often than not, so
the first thing any map of it shows is where the athlete lives, and the
specification requires every map and every video to hide the track within a
radius of the first and the last point.

Two further facts shaped the decision:

- **Map tiles are not available yet.** Leaflet is the proposed library for them
  ([ADR 0007](0007-leaflet-for-the-route-map.md)), still Proposed, and no tile
  may be fetched before it is accepted. The specification already requires the
  route to be drawn without tiles in offline mode, from the track alone, so that
  drawing is needed whatever happens to ADR 0007.
- **A long activity has tens of thousands of positions**, and a chart receives at
  most about 2 000 points per series.

## Decision

**The server removes the ends; the browser never receives them.** A new endpoint,
`GET /api/activities/{activity_id}/route`, returns the positions with every point
within the privacy radius of the first **or** the last stored position already
taken out. A browser that is never sent the front door cannot draw it, cache it
or leak it in a screenshot of developer tools, so the rule does not depend on
every screen remembering to apply it. The radius comes from the setting alone;
the request has no parameter that could ask for less.

- **Distance is great-circle distance**, the haversine formula on a sphere of
  6 371 008.8 m (the IUGG mean radius), computed in DuckDB. At the size of a
  privacy radius its error against the ellipsoid is far below a GPS fix's own.
- **A stretch hidden in the middle is a break, not a bridge.** A run that passes
  its own front door half-way through has that stretch removed too, and the line
  resumes after it as a separate segment. Joining the two ends with a straight
  line would draw a stretch nobody ran, pointing at the place that was hidden.
- **Thinning keeps real points.** When more positions remain than the requested
  number of points (at most 2 000), every *n*-th kept position is sent, so every
  point drawn is a stored record. Averaging buckets, as the charts do, would
  place points where the athlete never was, which on a map is a fabrication.
- **The setting is `privacy_radius_m`**, an integer from 0 to 5 000, default 300.
  0 is off. A stored value outside that range, or not an integer, is read as 300,
  never as 0: a damaged settings file must fail toward hiding the ends, not
  toward showing them.
- **Turning it off is a confirmation, not a click.** Every distance is saved as
  it is chosen; "off" opens a dialog that says every map will show where each
  activity started and ended, which for most is home, before anything is saved.
  **The confirmation lives in the screen only**, unlike the plain export's, which
  `POST /api/export` refuses without an acknowledgement. The difference is who
  can call: the export writes a file anything on the machine could then read, and
  is reachable by any client of the API, while this setting changes only what the
  application's own screens draw, and no MCP tool can reach it. A program on this
  computer that sends `{"privacy_radius_m": 0}` to `PUT /api/settings` turns it
  off without being told anything; it could equally read `activity_record` from
  the database file.

**The route is drawn by hand in SVG, without a library and without tiles.** A
polyline per segment, in Web Mercator — the projection map tiles use, so tiles
can later lie under the same coordinates without the drawing changing — scaled
uniformly so the shape is never stretched, in the sport's colour on a plain
background. The panel states the radius that was applied and links to the
setting. This is the offline drawing the specification asks for, and in online
mode it is what is shown until ADR 0007 is decided.

## Consequences

- The map exists in both modes and fetches nothing, so it needs no exception to
  offline mode and adds no dependency or bundle weight beyond one small screen
  component.
- What the map lacks is context: no streets, no water, no place names. That is
  ADR 0007's to add, under the same endpoint and the same radius.
- The radius applies to the endpoint, so the share video and the static image,
  when they are built, inherit it by reading the same answer rather than by
  reimplementing it.
- The positions in a plain export and in a backup are **not** affected: those
  carry the whole database by design, and the export dialog already says that
  they contain exact GPS positions, among them the ones at the athlete's door.
- The endpoint is read-only and an MCP client gets nothing new: no tool returns
  positions. A model receives numbers, and a route's coordinates are not a number
  the assistant needs.
