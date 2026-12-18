# 0007. Leaflet for the route map

Status: Proposed

Date: 2026-12-18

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

Proposed, not accepted: no map code exists yet and the dependency is not in
`package.json`. Accept it in the commit that adds Leaflet, with the measured
gzipped size of the screen filled in here.
