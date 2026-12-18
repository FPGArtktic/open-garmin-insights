"""Entry point for ``python -m open_garmin_insights`` and for the PyInstaller build."""

from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
