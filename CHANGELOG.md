# Changelog

All notable, user-visible changes to this project are recorded here, following
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Milestone 1, the skeleton, and the start of milestone 2. Nothing is released
yet: there is no version to install and most screens are still placeholders.

### Added

- The application starts, serves its interface on `127.0.0.1` and opens a
  browser. If the port is taken it picks the next free one and says which.
- A local DuckDB database with the full version-1 schema, created and migrated
  on first start.
- Offline mode, by setting or by the `--offline` flag. In it, the outbound HTTP
  client refuses every non-loopback address.
- An MCP endpoint at `/mcp`, so an external client can be pointed at the
  application before any tools exist.
- English and Polish interfaces, chosen from the system language and switchable
  without restarting.
- A light and a dark theme, following the system until you choose.
- A component gallery at `/dev/components`, showing every shared component in
  both themes and both languages.
- An HTTP API: health, application metadata, reading and writing settings, and
  the meal slots.
- **Upload FIT files.** Activity files from a Garmin watch are read in full:
  the session, its laps, its heart-rate zones and the whole recorded series.
  Uploading the same file twice changes nothing. A file that is not an activity
  is reported as unsupported instead of failing the rest of the batch.
- **An Activities screen.** A dense, paged table of every session, filtered by
  sport, and a detail view for one: its figures, its laps, its time in each
  heart-rate zone, and charts of heart rate, pace or speed, altitude and
  cadence.
- **Heart-rate zones are coloured, coolest to warmest**, on the zone bars and on
  the heart-rate chart itself, which changes colour as the trace crosses from
  one zone into the next. The zone boundaries are the ones your own watch
  recorded for that session.
- **Imperial units.** Metric stays the default everywhere. Imperial switches the
  whole interface to miles, yards, feet, pounds, minutes per mile, miles per
  hour and Fahrenheit. The two settings are independent of the language: Polish
  still writes a decimal comma in imperial.

### Notes

- Windows and Linux. macOS is not supported, because it cannot be tested.
- Charts never receive more than about 2 000 points. A longer activity is
  averaged into that many before it is sent, and the screen says how many
  records it came from.
- Nothing leaves your computer. There is no account and no telemetry.
