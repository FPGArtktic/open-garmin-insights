# 0008. Reading the watch over MTP

Status: Proposed

Date: 2026-12-18

## Context

The watch (a Fenix 7 was measured) exposes **MTP only**, not USB mass storage.
It therefore gets no drive letter on Windows and no mount point of its own on
Linux until a desktop service mounts it. Drag-and-drop of `.fit` files already
covers every platform and remains the documented fallback.

Measured on the author's device, 2026-12-18:

- Layout is `GARMIN/Activity/<YYYY-MM-DD-HH-MM-SS>.fit` (191 files, 27 MB),
  `GARMIN/Monitor/*.FIT` and `GARMIN/device.fit`. `Sleep/` and `HRVStatus/`
  existed but were **empty**, so neither may be assumed present.
- Every activity file parses with `garmin-fit-sdk` with zero errors and carries
  session, laps, records, `time_in_zone` and GPS positions.
- On Linux a desktop MTP backend claims the USB interface exclusively. With KDE's
  `kiod` holding it, `libmtp` and gvfs both failed to open the device. **Two MTP
  clients cannot share a watch.**

## Decision

Stage 1, in scope: **import from a mounted folder.** An "Import from watch"
action takes a folder, looks for `GARMIN/Activity`, and runs the files through
the same importer and deduplication as drag-and-drop. It remembers the last
folder and offers likely locations: a volume whose root contains `GARMIN/`, and
on Linux the desktop's own MTP mounts under `$XDG_RUNTIME_DIR/gvfs` and
`$XDG_RUNTIME_DIR/kio-fuse`.

Read-only, always. The application never writes to or deletes anything on the
watch, so a failed import cannot cost data that exists nowhere else.

Stage 2, **not** decided here: talking MTP directly. Windows needs the Windows
Portable Devices COM API and Linux needs `libmtp` — two platform-specific
implementations plus a packaging problem, for something drag-and-drop already
covers. **Do not add an MTP dependency without superseding this ADR.**

## Consequences

- Stage 1 is one folder scan over an existing code path, so it needs no new
  tests beyond the scan itself.
- The application must never assume it can open the device while a file manager
  is connected, and must say so clearly instead of failing with an error from the
  depths of a USB library.
- If stage 2 is ever built it must degrade to stage 1 when the device is busy or
  the backend is missing, must not block start-up, and must stay available in
  offline mode: a USB cable is not a network connection.
- Out of scope entirely: installing watch apps, changing watch settings, writing
  workouts to the watch, ANT+ and Bluetooth.
