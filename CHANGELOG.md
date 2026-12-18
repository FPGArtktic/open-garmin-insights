# Changelog

All notable, user-visible changes to this project are recorded here, following
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). This project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Milestone 1, the skeleton. Nothing is released yet: there is no version to
install and the screens other than the component gallery are placeholders.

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

### Notes

- Windows and Linux. macOS is not supported, because it cannot be tested.
- Nothing leaves your computer. There is no account and no telemetry.
