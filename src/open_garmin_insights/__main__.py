"""Entry point for ``python -m open_garmin_insights``.

The one-file executable starts from ``scripts/executable_entry.py`` instead: run as a plain script,
this file has no parent package, and its folder on ``sys.path`` lets ``http.py`` shadow the
standard library.
"""

from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
