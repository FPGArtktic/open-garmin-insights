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

The build also writes the licence of every runtime dependency of the interface
(Leaflet, uPlot) into `static/licenses/<name>.txt`, read from `package.json`, and
stops if a dependency ships no licence file. Leaflet's licence asks that its
notice travel with every copy, and the minifier removes the comment that carried
it, so these files are how the wheel and the executable carry it.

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

- PyInstaller freezes `scripts/executable_entry.py`, not the package's
  `__main__.py`. It runs its entry file as a plain script with that file's folder
  first on `sys.path`, and from inside the package that broke twice on the first
  release dry run (2026-12-23): the relative import had no parent package, and
  the package's `http.py` shadowed the standard library's `http`, which Starlette
  imports. `startup.robot` runs the entry file the same way, so this fails
  locally now rather than in the release build.
- `uv build` builds the wheel **from the sdist**, so the git-ignored frontend is
  named as an `artifacts` entry on both targets in `pyproject.toml`. With only
  the wheel target naming it, the release's wheel shipped without
  `static/index.html` while CI's `smoke`, which builds with `--wheel`, passed.
- Bundled resources are loaded with `importlib.resources`, never relative to
  `__file__` or the working directory, because the bundle unpacks into a
  temporary directory.
- User data stays in the `platformdirs` directory, never beside the executable.
- The Windows build has no console window, so logs go to a file in the data
  directory and the UI carries a Quit action.
- On Linux the bootloader puts its unpacked folder at the front of
  `LD_LIBRARY_PATH` and keeps the value it found in `LD_LIBRARY_PATH_ORIG`
  (PyInstaller's "Launching External Programs from the Frozen Application").
  Every program the application starts would inherit that -- the browser opened
  at start, `xdg-open` behind Open folder -- and a system program can fail on
  the bundle's copy of a library. `restore_library_path()` in `app.py` therefore
  puts the original back, or removes the variable when there was none, as the
  first thing `main()` does, and only when `sys.frozen` is set. The process
  itself is unaffected, because the loader reads the variable once, at start;
  that was measured rather than assumed. The tests stand in for the bootloader
  (`frozen_launcher.py`) and a real one-file build has not yet been run with it,
  so the failure it prevents has not been seen either: it is the one the
  PyInstaller documentation describes.
- Built and started on Windows 11 on 2026-12-27, by hand, as `release.yml` would
  (see `docs/ai/STATE.md`): 55 MB with `--noconsole`, healthy after 11 to 12 s,
  and Microsoft Defender on current signatures found nothing in it. SmartScreen
  was not exercised, because a file built on the machine carries no mark of the
  web; the README's note on the SmartScreen prompt still stands untested.
- The one-file build is exempt from the 2 s start-up target: it unpacks first.
  If start-up or antivirus false positives become a problem, switch to a zipped
  one-dir build. Do not add an installer.

## Version

`__version__` in `src/open_garmin_insights/__init__.py` is the single source.
`CHANGELOG.md` is Keep a Changelog, user-visible changes only.
