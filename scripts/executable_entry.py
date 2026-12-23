"""The script PyInstaller freezes into the one-file executable.

It lives outside the package on purpose. PyInstaller runs its entry file as a top-level script and
puts that file's folder first on ``sys.path``. Pointed at ``src/open_garmin_insights/__main__.py``,
that broke twice: the relative import there has no parent package, and the package's own
``http.py`` shadowed the standard library's ``http``, which Starlette imports. From here the
package is imported by its full name and nothing in this folder shadows anything.
"""

from open_garmin_insights.app import main

if __name__ == "__main__":
    raise SystemExit(main())
