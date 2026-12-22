"""Reading data out of Garmin devices and services.

``fit_import`` works offline and is the fallback whenever the unofficial API
breaks, so it is the one path that must always work.
"""

from . import fit_import, watch
from .auth import GARMIN_CODES
from .sync import CANCELLED as _SYNC_CANCELLED
from .watch import WATCH_CODES, WatchError, activity_folder, import_folder, likely_folders

#: Every code the Garmin login and sync can end with, for the interface's sentences.
SYNC_CODES = frozenset({*GARMIN_CODES, _SYNC_CANCELLED, "no_sync_running"})

__all__ = [
    "SYNC_CODES",
    "WATCH_CODES",
    "WatchError",
    "activity_folder",
    "fit_import",
    "import_folder",
    "likely_folders",
    "watch",
]
