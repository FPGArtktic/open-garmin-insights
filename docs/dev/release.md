# Release

Two distribution paths and nothing else: a wheel on PyPI, and one self-contained
executable per operating system attached to the GitHub release. No installer, no
container, no shell script.

Describes: `.github/workflows/release.yml`, `pyproject.toml`.

## Platforms

**Windows and Linux.** macOS is not supported: it cannot be tested, and an
untested platform in the release list is a promise the project cannot keep. The
code stays free of POSIX-only APIs, so it can be added by whoever is able to test
it.

## What a release contains

| Artifact | Built on |
|---|---|
| `open_garmin_insights-<version>-py3-none-any.whl` | ubuntu-latest |
| `open_garmin_insights-<version>.tar.gz` | ubuntu-latest |
| `open-garmin-insights-windows-x86_64.exe` | windows-latest |
| `open-garmin-insights-linux-x86_64` | ubuntu-latest |
| `SHA256SUMS` | ubuntu-latest |

Executables are never cross-compiled: each is built on the system it runs on.
Every published file carries a SHA-256 checksum. The binaries are unsigned, and
the README explains the Windows SmartScreen prompt rather than pretending it will
not appear.

## The wheel must contain the frontend

`hatchling` honours `.gitignore`, and the built frontend is git-ignored, so
without help the wheel ships with no user interface at all. `pyproject.toml`
therefore declares:

```toml
[tool.hatch.build]
artifacts = ["src/open_garmin_insights/static/**"]
```

Build the frontend before building the wheel, and the release workflow does so in
a separate job whose artifact the others download.

## Triggering

A tag matching `v*` runs the workflow and publishes a **draft** release, so the
notes can be checked before anyone can download anything. `workflow_dispatch`
runs the same build without publishing, which is how to try it safely.

> The release workflow has not yet produced a release. Run the
> `workflow_dispatch` dry run and confirm that a built executable starts and
> answers `/api/health` before pushing a `v*` tag.

**Every workflow stays runnable on a fork that has no secrets.** A job that
needs one is **skipped when the secret is absent, never failed**: a contributor
who forks this repository and pushes a branch should see their tests run, not a
wall of red caused by credentials they were never going to have. No job holds a
secret today, so the rule is cheap to keep and easy to break the first time one
does.

## One-file specifics

- Bundled resources are loaded with `importlib.resources`, never relative to
  `__file__` or the working directory, because the bundle unpacks into a
  temporary directory.
- User data stays in the `platformdirs` directory, never beside the executable.
- The Windows build has no console window, so logs go to a file in the data
  directory and the UI carries a Quit action.
- The one-file build is exempt from the 2 s start-up target: it unpacks first.
  If start-up or antivirus false positives become a problem, switch to a zipped
  one-dir build. Do not add an installer.

## Version

`__version__` in `src/open_garmin_insights/__init__.py` is the single source.
`CHANGELOG.md` is Keep a Changelog, user-visible changes only.
