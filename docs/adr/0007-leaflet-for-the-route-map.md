# 0007. Leaflet for the route map

Status: Accepted

Date: 2026-12-18, accepted 2026-12-24

## Context

An activity with GPS needs a map on its detail screen, with raster
OpenStreetMap tiles, and the same track has to be drawn with no tiles at all in
offline mode. No map library is in the project yet, and the per-screen budget is
60 kB gzipped.

## Decision

Use **Leaflet**, loaded lazily on the one screen that needs it.

MapLibre GL is rejected for version 1: its gzipped bundle alone is several times
the per-screen budget, and it would spend that on vector rendering for raster
tiles that do not need it.

**The map is flat and seen from above.** A flyover camera over 3D terrain — the
shape Relive and komoot's route videos take — was put to the project owner on
2026-12-18 and declined: the flat map stays and a flyover is not wanted. That
settles the budget question above rather than merely postponing it, because the
only reason to pay for a vector renderer here would have been the third
dimension. The route animation is therefore a 2D replay on a `<canvas>`, with
Apple Fitness as its reference.

## Consequences

- Only the Activities detail screen pays for it, because the import is dynamic.
- The route animation does not use Leaflet. It is drawn on a `<canvas>` frame by
  frame, so the two share the track data and nothing else.
- `© OpenStreetMap contributors` must be visible on every map, and ODbL
  attribution burned into every exported image and video frame. That is a licence
  condition, not decoration.
- Tiles are fetched only through `http.py` and cached on disk. **Never prefetch
  an area or walk a zoom range**: the OSM tile policy forbids bulk downloading.
- Offline mode draws the track on a plain background from the GPS alone, with the
  elevation profile beside it, and hides the tile controls rather than letting
  them fail. Already-cached tiles may still be reused.

## Status note

Accepted by the project owner on 2026-12-24 ("tak", asked whether Leaflet and
OpenStreetMap tiles could be added as this record proposes), and built in the
same commit. What was measured and decided while building it:

- **Size.** Leaflet 1.9.4 (BSD-2-Clause) is the one runtime dependency added,
  with `@types/leaflet` 1.9.23 as a development dependency for its types. It is
  in a chunk of its own, `RouteTileMap`, fetched only when an online activity
  screen draws a route: **46.2 kB gzipped** with its stylesheet carried inside
  it, against the 60 kB per-screen budget, as `check_bundle_budget.py` counts it.
  The Activities screen itself stays at 13.4 kB. The stylesheet is carried in the
  chunk rather than imported, because the build puts every imported stylesheet
  into the one file the first screen loads, and the map's would have cost every
  screen, offline ones included.
- **Offline, Leaflet is never loaded.** The screen reads offline mode first and
  keeps the existing SVG drawing (ADR 0027); a failure to read the mode counts
  as offline.
- **The browser never asks the tile server.** It asks the application for
  `/api/tiles/{z}/{x}/{y}.png`, and `tiles.py` answers from the disk or fetches
  that one tile through `http.py`, so the offline guard and the User-Agent hold
  in one place and the page loads nothing from another origin.
- **The tile policy, read on 2026-12-24** at
  `operations.osmfoundation.org/policies/tiles/`, and how each point is met is
  in the module's docstring: only tiles in view, a stable User-Agent and no
  Referer, the caching headers honoured with seven days when there are none,
  conditional requests for an expired tile, a back-off after `403` or `429`.
  The User-Agent names the application and its repository, which is private at
  the time of writing, so it is not yet the contact the policy asks for. That is
  the same open question as the contact address for Open Food Facts, and it is
  the owner's to answer.
- **The video and the image stay without tiles**, so no ODbL credit is burned
  into them yet and the export window's "no map" remains true. If tiles are ever
  drawn into an export, the credit goes in with them.
- **Leaflet's licence ships with every copy**: the build strips the comment that
  carried it, so every runtime dependency's licence file is written beside the
  interface as `licenses/<name>.txt`, read from `package.json`.
